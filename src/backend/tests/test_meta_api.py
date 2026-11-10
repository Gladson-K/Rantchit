"""API-layer contract: product metadata, readiness, request ids, rate-limit headers."""

import hashlib

import httpx

from app.config import settings

SECRET = "m3Xk9QpL2rT8vW1yZ4aB6cD0eF5gH7jK9mN2pQ4s"


def _hash(secret: str) -> str:
    return hashlib.sha256(secret.encode()).hexdigest()


class TestMeta:
    async def test_meta_shape(self, stack):
        async with httpx.AsyncClient(base_url=stack["base_url"], timeout=10) as client:
            r = await client.get("/api/v1/meta")
            assert r.status_code == 200, r.text
            body = r.json()
            assert body["service"] == "Rantchit API"
            assert body["api_version"] == "v1"
            assert body["protocol"]["name"] == "XBF-MKC"
            assert body["protocol"]["cipher"] == "AES-256-GCM"
            assert body["capabilities"]["e2ee"] is True
            assert body["capabilities"]["quick_match"] == settings.QUICK_MATCH_ENABLED
            assert body["limits"]["room_max_participants"] == settings.ROOM_MAX_PARTICIPANTS_LIMIT
            assert body["limits"]["rate"]["join_per_minute"] == settings.RATE_LIMIT_JOIN_PER_MINUTE
            assert r.headers["cache-control"] == "no-cache"

    async def test_version_alias(self, stack):
        async with httpx.AsyncClient(base_url=stack["base_url"], timeout=10) as client:
            r = await client.get("/api/v1/version")
            assert r.status_code == 200
            assert r.json()["version"] == settings.APP_VERSION


class TestRequestId:
    async def test_generated_when_absent(self, stack):
        async with httpx.AsyncClient(base_url=stack["base_url"], timeout=10) as client:
            r = await client.get("/api/v1/meta")
            assert r.status_code == 200
            assert len(r.headers["x-request-id"]) == 32

    async def test_valid_inbound_echoed(self, stack):
        async with httpx.AsyncClient(base_url=stack["base_url"], timeout=10) as client:
            r = await client.get("/api/v1/meta", headers={"X-Request-ID": "edge-abc.123"})
            assert r.headers["x-request-id"] == "edge-abc.123"

    async def test_invalid_inbound_replaced(self, stack):
        async with httpx.AsyncClient(base_url=stack["base_url"], timeout=10) as client:
            r = await client.get("/api/v1/meta", headers={"X-Request-ID": "bad id!"})
            assert r.headers["x-request-id"] != "bad id!"


class TestReadiness:
    async def test_ready_when_dependencies_up(self, stack):
        async with httpx.AsyncClient(base_url=stack["base_url"], timeout=10) as client:
            r = await client.get("/api/v1/ready")
            assert r.status_code == 200, r.text
            body = r.json()
            assert body["status"] == "ready"
            assert body["checks"] == {"postgres": "ok", "redis": "ok"}
            assert r.headers["cache-control"] == "no-store"


class TestRateLimitHeaders:
    async def test_create_reports_budget(self, stack):
        async with httpx.AsyncClient(base_url=stack["base_url"], timeout=10) as client:
            r = await client.post(
                "/api/v1/rooms",
                json={"room_secret_hash": _hash(SECRET), "expires_in_minutes": 15},
            )
            assert r.status_code == 201, r.text
            limit = settings.RATE_LIMIT_CREATE_PER_HOUR
            assert int(r.headers["x-ratelimit-limit"]) == limit
            assert int(r.headers["x-ratelimit-remaining"]) == limit - 1
            assert int(r.headers["x-ratelimit-reset"]) > 0

    async def test_join_429_carries_retry_after(self, stack):
        async with httpx.AsyncClient(base_url=stack["base_url"], timeout=10) as client:
            created = await client.post(
                "/api/v1/rooms",
                json={"room_secret_hash": _hash(SECRET), "expires_in_minutes": 15},
            )
            assert created.status_code == 201
            room_id = created.json()["room_id"]

            last = None
            for _ in range(settings.RATE_LIMIT_JOIN_PER_MINUTE + 1):
                last = await client.post(
                    f"/api/v1/rooms/{room_id}/join-token",
                    json={"room_secret": "w" * 43},
                )
            assert last is not None and last.status_code == 429, last.text if last else None
            assert int(last.headers["retry-after"]) > 0
            assert last.headers["x-ratelimit-remaining"] == "0"
            assert last.headers["x-ratelimit-limit"] == str(settings.RATE_LIMIT_JOIN_PER_MINUTE)

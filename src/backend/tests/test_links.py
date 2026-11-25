import re

import httpx
import pytest

from app.config import settings
from app.ml.url_risk import assess_target


@pytest.mark.asyncio
async def test_create_link_strips_fragment_and_discloses_ai(stack):
    async with httpx.AsyncClient() as client:
        res = await client.post(
            f"{stack['base_url']}/api/v1/links",
            json={"url": "https://example.com/room/abc#room-secret"},
        )
    assert res.status_code == 201
    body = res.json()
    assert len(body["code"]) == settings.LINK_SHORT_CODE_LENGTH
    assert body["target_url"] == "https://example.com/room/abc"
    assert body["fragment_removed"] is True
    assert len(body["manage_token"]) >= 32
    assert res.headers["cache-control"] == "no-store"
    assert "AI-generated" in body["ai"]["disclosure"]
    assert body["ai"]["label"] in {"low", "medium", "high"}
    assert body["ai"]["version"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "url",
    [
        "javascript:alert(1)",
        "http://example.com/plain",
        "https://user:pass@example.com/path",
        "https://127.0.0.1/path",
        "https://localhost/path",
        "https://example.com/callback?token=abc123",
        "not-a-url",
    ],
)
async def test_create_link_rejects_unsafe_targets(stack, url):
    async with httpx.AsyncClient() as client:
        res = await client.post(f"{stack['base_url']}/api/v1/links", json={"url": url})
    assert res.status_code == 400


@pytest.mark.asyncio
async def test_low_risk_link_redirects_and_counts_click(stack):
    async with httpx.AsyncClient() as client:
        created = await client.post(
            f"{stack['base_url']}/api/v1/links",
            json={"url": "https://example.com/document"},
        )
        code = created.json()["code"]
        redirected = await client.get(f"{stack['base_url']}/s/{code}")
        info = await client.get(f"{stack['base_url']}/api/v1/links/{code}")
    assert created.status_code == 201
    assert redirected.status_code == 302
    assert redirected.headers["location"] == "https://example.com/document"
    assert info.json()["click_count"] == 1


@pytest.mark.asyncio
async def test_head_request_redirects_without_body(stack):
    async with httpx.AsyncClient() as client:
        created = await client.post(
            f"{stack['base_url']}/api/v1/links",
            json={"url": "https://example.com/head"},
        )
        code = created.json()["code"]
        redirected = await client.head(f"{stack['base_url']}/s/{code}")
    assert redirected.status_code == 302
    assert redirected.headers["location"] == "https://example.com/head"
    assert redirected.content == b""


@pytest.mark.asyncio
async def test_suspicious_link_requires_single_use_confirmation(stack):
    target = "https://verify-account.xyz/login?secure=1"
    async with httpx.AsyncClient() as client:
        created = await client.post(
            f"{stack['base_url']}/api/v1/links",
            json={"url": target},
        )
        assert created.json()["ai"]["label"] in {"medium", "high"}
        code = created.json()["code"]
        interstitial = await client.get(f"{stack['base_url']}/s/{code}")
        token_match = re.search(r'id="confirm-token"[^>]*value="([^"]+)"', interstitial.text)
        assert token_match
        token = token_match.group(1)
        confirmed = await client.post(
            f"{stack['base_url']}/s/{code}/confirm",
            headers={"Origin": stack["base_url"]},
            json={"confirm_token": token},
        )
        replay = await client.post(
            f"{stack['base_url']}/s/{code}/confirm",
            headers={"Origin": stack["base_url"]},
            json={"confirm_token": token},
        )
        bypass = await client.get(f"{stack['base_url']}/s/{code}?confirm=1")
    assert interstitial.status_code == 200
    assert "AI-generated" in interstitial.text
    assert "I verified this URL" in interstitial.text
    assert confirmed.status_code == 200
    assert confirmed.json()["redirect_url"] == target
    assert confirmed.headers["cache-control"] == "no-store"
    assert replay.status_code == 400
    assert bypass.status_code == 200


@pytest.mark.asyncio
async def test_owner_token_is_required_for_revocation(stack):
    async with httpx.AsyncClient() as client:
        created = await client.post(
            f"{stack['base_url']}/api/v1/links",
            json={"url": "https://example.com/private"},
        )
        body = created.json()
        denied = await client.request(
            "DELETE",
            f"{stack['base_url']}/api/v1/links/{body['code']}",
            json={"manage_token": "x" * 43},
        )
        revoked = await client.request(
            "DELETE",
            f"{stack['base_url']}/api/v1/links/{body['code']}",
            json={"manage_token": body["manage_token"]},
        )
        opened = await client.get(f"{stack['base_url']}/s/{body['code']}")
    assert denied.status_code == 403
    assert revoked.status_code == 204
    assert opened.status_code == 410


def test_ai_scanner_is_local_deterministic_and_disclosed():
    url = "https://paypal-login.example.co/login?verify=account"
    first = assess_target(url)
    second = assess_target(url)
    assert first == second
    assert first.engine == "rantchit-lexical-url-risk"
    assert "AI-generated" in first.disclosure
    assert first.score >= 0 and first.score <= 100
    assert first.label in {"low", "medium", "high"}


@pytest.mark.asyncio
async def test_hard_delete_removes_link(stack):
    async with httpx.AsyncClient() as client:
        created = await client.post(
            f"{stack['base_url']}/api/v1/links",
            json={"url": "https://example.com/delete-me"},
        )
        body = created.json()
        deleted = await client.request(
            "DELETE",
            f"{stack['base_url']}/api/v1/links/{body['code']}",
            json={"manage_token": body["manage_token"], "hard_delete": True},
        )
        info = await client.get(f"{stack['base_url']}/api/v1/links/{body['code']}")
    assert deleted.status_code == 204
    assert deleted.headers["cache-control"] == "no-store"
    assert info.status_code == 404


@pytest.mark.asyncio
async def test_links_disabled_blocks_create_info_and_redirect(stack, monkeypatch):
    monkeypatch.setattr(settings, "LINKS_ENABLED", False)
    async with httpx.AsyncClient() as client:
        created = await client.post(
            f"{stack['base_url']}/api/v1/links",
            json={"url": "https://example.com/disabled"},
        )
        info = await client.get(f"{stack['base_url']}/api/v1/links/AAAAAAAA")
        opened = await client.get(f"{stack['base_url']}/s/AAAAAAAA")
    assert created.status_code == 503
    assert info.status_code == 503
    assert opened.status_code == 503


@pytest.mark.asyncio
async def test_ai_disabled_returns_accurate_disclosure(stack, monkeypatch):
    monkeypatch.setattr(settings, "LINK_AI_ENABLED", False)
    async with httpx.AsyncClient() as client:
        created = await client.post(
            f"{stack['base_url']}/api/v1/links",
            json={"url": "https://example.com/no-ai"},
        )
    body = created.json()
    assert body["ai"]["label"] == "not_scanned"
    assert "no assessment was generated" in body["ai"]["disclosure"]


@pytest.mark.asyncio
async def test_link_rate_limiting_fails_closed():
    from app.utils.rate_limit import consume_rate_limit

    class BrokenRedis:
        def pipeline(self):
            raise RuntimeError("redis down")

    result = await consume_rate_limit(BrokenRedis(), "ratelimit:test", 60, 3600, fail_closed=True)
    assert result.allowed is False
    assert result.degraded is True

import httpx
import pytest

from app.config import settings
from app.endpoints import turn


@pytest.mark.asyncio
async def test_turn_disabled_advertises_stun(stack):
    settings.TURN_KEY_ID = ""
    settings.TURN_API_TOKEN = ""
    async with httpx.AsyncClient() as client:
        res = await client.get(f"{stack['base_url']}/api/v1/turn")

    assert res.status_code == 200
    body = res.json()
    assert body["enabled"] is False
    assert body["provider"] == "stun"
    assert body["iceServers"], "STUN fallback must always be present"
    assert any("stun:" in str(server["urls"]) for server in body["iceServers"])


@pytest.mark.asyncio
async def test_turn_credentials_are_cached(stack, monkeypatch):
    calls = {"count": 0}

    async def fake_fetch():
        calls["count"] += 1
        return [
            {
                "urls": ["turn:turn.example.com:3478?transport=udp"],
                "username": "user",
                "credential": "secret",
            }
        ]

    monkeypatch.setattr(settings, "TURN_KEY_ID", "test-key")
    monkeypatch.setattr(settings, "TURN_API_TOKEN", "test-token")
    monkeypatch.setattr(turn, "_fetch_ice_servers", fake_fetch)
    turn._cache.update({"expires_at": 0.0, "ice_servers": None})

    async with httpx.AsyncClient() as client:
        first = await client.get(f"{stack['base_url']}/api/v1/turn")
        second = await client.get(f"{stack['base_url']}/api/v1/turn")

    assert first.status_code == 200
    assert second.status_code == 200
    body = first.json()
    assert body["enabled"] is True
    assert body["provider"] == "cloudflare"
    assert body["iceServers"][0]["username"] == "user"
    assert body["iceServers"] == second.json()["iceServers"]
    assert calls["count"] == 1

    turn._cache.update({"expires_at": 0.0, "ice_servers": None})


@pytest.mark.asyncio
async def test_turn_upstream_failure_is_503(stack, monkeypatch):
    async def broken_fetch():
        raise RuntimeError("provider down")

    monkeypatch.setattr(settings, "TURN_KEY_ID", "test-key")
    monkeypatch.setattr(settings, "TURN_API_TOKEN", "test-token")
    monkeypatch.setattr(turn, "_fetch_ice_servers", broken_fetch)
    turn._cache.update({"expires_at": 0.0, "ice_servers": None})

    async with httpx.AsyncClient() as client:
        res = await client.get(f"{stack['base_url']}/api/v1/turn")

    assert res.status_code == 503
    assert "unavailable" in res.json()["detail"].lower()

    turn._cache.update({"expires_at": 0.0, "ice_servers": None})

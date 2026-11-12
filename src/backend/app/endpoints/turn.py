"""Short-lived TURN credentials for voice rooms.

Cloudflare Realtime TURN issues time-limited ICE credentials from a TURN key.
The key/secret stay server-side; browsers call this endpoint and pass the
result to `RTCPeerConnection`. When TURN is not configured we advertise public
STUN so voice still works on permissive networks.
"""

import asyncio
import json
import logging
import time
import urllib.request
from typing import Any

from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse

from ..config import settings
from ..redis_client import redis_client
from ..utils.rate_limit import consume_rate_limit, rate_limit_headers

router = APIRouter(tags=["turn"])
logger = logging.getLogger("rantchit.turn")

STUN_ONLY: list[dict[str, Any]] = [
    {"urls": "stun:stun.l.google.com:19302"},
    {"urls": "stun:stun.cloudflare.com:3478"},
]

_cache: dict[str, Any] = {"expires_at": 0.0, "ice_servers": None}
_lock = asyncio.Lock()


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


async def _fetch_ice_servers() -> list[dict[str, Any]]:
    url = f"{settings.TURN_API_URL.rstrip('/')}/{settings.TURN_KEY_ID}/credentials/generate"
    body = json.dumps({"ttl": settings.TURN_CREDENTIAL_TTL_SECONDS}).encode()
    request = urllib.request.Request(
        url,
        data=body,
        method="POST",
        headers={
            "Authorization": f"Bearer {settings.TURN_API_TOKEN}",
            "Content-Type": "application/json",
        },
    )

    def call() -> dict[str, Any]:
        with urllib.request.urlopen(request, timeout=8) as response:
            return json.loads(response.read())

    payload = await asyncio.to_thread(call)
    ice = payload.get("iceServers") if isinstance(payload, dict) else None
    if isinstance(ice, list):
        entries = ice
    elif isinstance(ice, dict):
        entries = [ice]
    else:
        entries = []

    servers: list[dict[str, Any]] = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        urls = entry.get("urls")
        if isinstance(urls, str):
            urls = [urls]
        if not isinstance(urls, list) or not urls or not all(isinstance(u, str) for u in urls):
            continue
        server = {"urls": urls}
        if isinstance(entry.get("username"), str):
            server["username"] = entry["username"]
        if isinstance(entry.get("credential"), str):
            server["credential"] = entry["credential"]
        servers.append(server)

    if not servers:
        raise ValueError("TURN provider returned no ICE servers")
    return servers


@router.get("/api/v1/turn")
async def turn_credentials(request: Request, response: Response):
    configured = bool(settings.TURN_KEY_ID and settings.TURN_API_TOKEN)
    if not configured:
        response.headers["Cache-Control"] = "public, max-age=300"
        return {"enabled": False, "ttl": 0, "provider": "stun", "iceServers": STUN_ONLY}

    status = await consume_rate_limit(
        redis_client,
        f"ratelimit:turn:{_client_ip(request)}",
        settings.RATE_LIMIT_TURN_PER_HOUR,
        3600,
    )
    for key, value in rate_limit_headers(status).items():
        response.headers[key] = value
    if not status.allowed:
        return JSONResponse(
            status_code=429,
            content={"detail": f"Too many TURN credential requests. Retry in {status.reset_after}s."},
        )

    now = time.monotonic()
    async with _lock:
        cached = _cache["ice_servers"]
        if cached is not None and now < float(_cache["expires_at"]):
            ttl = max(1, int(float(_cache["expires_at"]) - now))
            response.headers["Cache-Control"] = f"private, max-age={min(ttl, 300)}"
            return {"enabled": True, "ttl": ttl, "provider": "cloudflare", "iceServers": cached}

        try:
            servers = await _fetch_ice_servers()
        except Exception as exc:
            logger.warning("TURN credential fetch failed: %s", exc)
            response.headers["Retry-After"] = "30"
            return JSONResponse(
                status_code=503,
                content={"detail": "TURN credentials are temporarily unavailable."},
            )

        expires_in = max(60, settings.TURN_CREDENTIAL_TTL_SECONDS)
        _cache["ice_servers"] = servers
        _cache["expires_at"] = now + max(30, expires_in - 60)
        response.headers["Cache-Control"] = f"private, max-age={min(expires_in - 60, 300)}"
        return {"enabled": True, "ttl": expires_in, "provider": "cloudflare", "iceServers": servers}

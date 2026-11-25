"""Product-facing API metadata and readiness probes.

`/health` stays a lenient liveness probe (always 200 with component status).
`/ready` is strict: 503 when Postgres or Redis is unreachable, so orchestrators
and the mobile clients can distinguish "process up" from "can serve traffic".
"""

from datetime import datetime, timezone
from typing import Dict, List, Optional

from fastapi import APIRouter, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import text

from ..config import settings
from ..database import async_session
from ..redis_client import redis_client

router = APIRouter(tags=["meta"])


class ProtocolInfo(BaseModel):
    name: str
    version: int
    key_agreement: str
    key_derivation: str
    cipher: str
    sas: str


class Capabilities(BaseModel):
    e2ee: bool
    voice: bool
    arcade: bool
    quick_match: bool
    turn: bool
    multi_participant: bool
    pwa: bool
    links: bool
    link_ai: bool


class RateLimits(BaseModel):
    create_per_hour: int
    messages_per_minute: int
    signals_per_minute: int
    games_per_minute: int
    join_per_minute: int
    destroy_per_hour: int
    links_create_per_hour: int
    links_open_per_minute: int


class Limits(BaseModel):
    room_default_ttl_minutes: int
    room_max_ttl_minutes: int
    room_default_participants: int
    room_max_participants: int
    message_max_bytes: int
    signal_max_bytes: int
    game_max_bytes: int
    rate: RateLimits


class MetaResponse(BaseModel):
    service: str
    version: str
    api_version: str
    git_sha: str
    protocol: ProtocolInfo
    capabilities: Capabilities
    limits: Limits
    server_time: datetime


class ReadyResponse(BaseModel):
    status: str
    version: str
    checks: Dict[str, str]
    timestamp: datetime


def _meta() -> MetaResponse:
    return MetaResponse(
        service="Rantchit API",
        version=settings.APP_VERSION,
        api_version="v1",
        git_sha=settings.GIT_SHA,
        protocol=ProtocolInfo(
            name="XBF-MKC",
            version=1,
            key_agreement="ECDH-P-256",
            key_derivation="HKDF-SHA256",
            cipher="AES-256-GCM",
            sas="6-word + 6-emoji",
        ),
        capabilities=Capabilities(
            e2ee=True,
            voice=True,
            arcade=True,
            quick_match=settings.QUICK_MATCH_ENABLED,
            turn=bool(settings.TURN_KEY_ID and settings.TURN_API_TOKEN),
            multi_participant=settings.ROOM_MAX_PARTICIPANTS_LIMIT > 2,
            pwa=True,
            links=settings.LINKS_ENABLED,
            link_ai=settings.LINK_AI_ENABLED,
        ),
        limits=Limits(
            room_default_ttl_minutes=settings.ROOM_DEFAULT_TTL_MINUTES,
            room_max_ttl_minutes=settings.ROOM_MAX_TTL_MINUTES,
            room_default_participants=settings.ROOM_DEFAULT_MAX_PARTICIPANTS,
            room_max_participants=settings.ROOM_MAX_PARTICIPANTS_LIMIT,
            message_max_bytes=settings.MESSAGE_MAX_BYTES,
            signal_max_bytes=settings.SIGNAL_MAX_BYTES,
            game_max_bytes=settings.GAME_MAX_BYTES,
            rate=RateLimits(
                create_per_hour=settings.RATE_LIMIT_CREATE_PER_HOUR,
                messages_per_minute=settings.RATE_LIMIT_MESSAGES_PER_MINUTE,
                signals_per_minute=settings.RATE_LIMIT_SIGNALS_PER_MINUTE,
                games_per_minute=settings.RATE_LIMIT_GAMES_PER_MINUTE,
                join_per_minute=settings.RATE_LIMIT_JOIN_PER_MINUTE,
                destroy_per_hour=settings.RATE_LIMIT_DESTROY_PER_HOUR,
                links_create_per_hour=settings.RATE_LIMIT_LINKS_CREATE_PER_HOUR,
                links_open_per_minute=settings.RATE_LIMIT_LINKS_OPEN_PER_MINUTE,
            ),
        ),
        server_time=datetime.now(timezone.utc),
    )


@router.get("/api/v1/meta", response_model=MetaResponse)
async def api_meta(response: Response):
    response.headers["Cache-Control"] = "no-cache"
    return _meta()


async def _readiness() -> tuple[bool, Dict[str, str]]:
    checks: Dict[str, str] = {}

    try:
        async with async_session() as session:
            await session.execute(text("SELECT 1"))
        checks["postgres"] = "ok"
    except Exception:
        checks["postgres"] = "unavailable"

    try:
        await redis_client.ping()
        checks["redis"] = "ok"
    except Exception:
        checks["redis"] = "unavailable"

    return all(v == "ok" for v in checks.values()), checks


@router.get("/ready", response_model=ReadyResponse, responses={503: {"model": ReadyResponse}})
@router.get("/api/v1/ready", response_model=ReadyResponse, responses={503: {"model": ReadyResponse}})
async def readiness():
    ready, checks = await _readiness()
    body = ReadyResponse(
        status="ready" if ready else "not_ready",
        version=settings.APP_VERSION,
        checks=checks,
        timestamp=datetime.now(timezone.utc),
    )
    return JSONResponse(
        status_code=200 if ready else 503,
        content=body.model_dump(mode="json"),
        headers={"Cache-Control": "no-store"},
    )


@router.get("/api/v1/version", response_model=Dict[str, Optional[str]])
async def version():
    return {"service": "Rantchit API", "version": settings.APP_VERSION, "git_sha": settings.GIT_SHA}

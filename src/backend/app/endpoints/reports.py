"""User safety reports for Quick Match.

A report token is minted per side at match time and is single-use. The server
stores only categorical metadata (reason, room id, HMAC'd reporter IP and the
reported peer id) — never message content, which it cannot decrypt anyway.
"""

import json
import logging
import uuid
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import settings
from ..database import async_session
from ..models import Report
from ..redis_client import redis_client
from ..security import get_client_ip, hash_ip
from ..utils.rate_limit import consume_rate_limit, rate_limit_headers

logger = logging.getLogger("rantchit.reports")
router = APIRouter(prefix="/api/v1", tags=["safety"])

ReportReason = Literal["harassment", "spam", "illegal", "other"]


class ReportCreate(BaseModel):
    report_token: str = Field(..., min_length=16, max_length=200)
    reason: ReportReason


class ReportResponse(BaseModel):
    status: str = "accepted"
    report_id: uuid.UUID


async def get_db():
    async with async_session() as session:
        yield session


async def _consume_report_token(token: str) -> dict | None:
    key = f"match:report:{token}"
    try:
        try:
            raw = await redis_client.getdel(key)
        except Exception:
            raw = await redis_client.get(key)
            if raw is not None:
                await redis_client.delete(key)
        return json.loads(raw) if raw else None
    except Exception as e:
        logger.error(f"Report token validation failed: {e}")
        return None


@router.post("/report", response_model=ReportResponse, status_code=status.HTTP_202_ACCEPTED)
async def create_report(
    payload: ReportCreate,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    ip_hash = hash_ip(get_client_ip(request))

    result = await consume_rate_limit(
        redis_client,
        f"ratelimit:ip:{ip_hash}:report",
        settings.RATE_LIMIT_REPORTS_PER_HOUR,
        3600,
    )
    headers = rate_limit_headers(result)
    response.headers.update(headers)
    if result.degraded:
        raise HTTPException(status_code=503, detail="Reporting temporarily unavailable")
    if not result.allowed:
        raise HTTPException(
            status_code=429,
            detail="Too many reports. Please wait before filing another.",
            headers=headers,
        )

    meta = await _consume_report_token(payload.report_token)
    if not meta:
        raise HTTPException(status_code=403, detail="Invalid or already-used report token")

    try:
        room_id = uuid.UUID(meta["room_id"]) if meta.get("room_id") else None
    except (ValueError, TypeError):
        room_id = None

    report = Report(
        id=uuid.uuid4(),
        room_id=room_id,
        reporter_hash=ip_hash,
        reported_peer_id=(meta.get("reported_peer_id") or "")[:32] or None,
        reason=payload.reason,
    )
    db.add(report)
    await db.commit()

    logger.warning(
        f"Safety report filed: id={report.id} room={room_id} reason={payload.reason}"
    )
    return ReportResponse(status="accepted", report_id=report.id)

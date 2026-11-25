import hashlib
import html
import logging
import re
import secrets
import uuid
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import settings
from ..database import async_session
from ..ml.url_risk import DISCLOSURE, DISABLED_DISCLOSURE, RiskAssessment, assess_target
from ..models import ShortLink, ShortLinkClick
from ..redis_client import redis_client
from ..schemas import LinkConfirmRequest, LinkCreate, LinkInfoResponse, LinkResponse, LinkRevokeRequest, RiskAssessmentResponse
from ..security import ensure_aware, generate_join_token, get_client_ip, hash_ip, now_utc, safe_secret_compare
from ..utils.rate_limit import consume_rate_limit, rate_limit_headers
from ..utils.validation import normalize_link_target

logger = logging.getLogger("rantchit.links")

router = APIRouter(prefix="/api/v1/links", tags=["links"])
redirect_router = APIRouter(tags=["links"])

_CODE_RE = re.compile(r"^[A-Za-z0-9]{6,16}$")
_ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


async def get_db():
    async with async_session() as session:
        yield session


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.strip().encode()).hexdigest()


def _new_code(length: int) -> str:
    return "".join(secrets.choice(_ALPHABET) for _ in range(length))


async def _issue_confirmation(code: str, ip_hash: str) -> str:
    token = secrets.token_urlsafe(32)
    key = f"linkconfirm:{_token_hash(token)}"
    await redis_client.setex(key, 120, f"{code}:{ip_hash}")
    return token


async def _consume_confirmation(token: str, code: str, ip_hash: str) -> bool:
    if len(token) < 32:
        return False
    raw = await redis_client.getdel(f"linkconfirm:{_token_hash(token)}")
    if not raw:
        return False
    return safe_secret_compare(str(raw), f"{code}:{ip_hash}")


def _require_same_origin(request: Request) -> None:
    base = str(request.base_url).rstrip("/")
    origin = request.headers.get("origin")
    if origin and origin.rstrip("/") != base:
        raise HTTPException(status_code=403, detail="Invalid confirmation origin")
    referer = request.headers.get("referer")
    if referer and not referer.rstrip("/").startswith(base):
        raise HTTPException(status_code=403, detail="Invalid confirmation origin")
    fetch_site = request.headers.get("sec-fetch-site")
    if fetch_site and fetch_site not in {"same-origin", "none"}:
        raise HTTPException(status_code=403, detail="Invalid confirmation origin")


def _ensure_enabled() -> None:
    if not settings.LINKS_ENABLED:
        raise HTTPException(status_code=503, detail="Secure links are disabled")


async def _record_click(db: AsyncSession, link: ShortLink, request: Request, outcome: str) -> None:
    db.add(ShortLinkClick(
        id=uuid.uuid4(),
        link_id=link.id,
        ip_hash=hash_ip(get_client_ip(request)),
        outcome=outcome,
        ai_label=link.ai_label,
    ))
    link.click_count += 1
    await db.commit()


def _assessment_response(assessment: RiskAssessment, stored=None) -> RiskAssessmentResponse:
    reasons = list(assessment.reasons)
    if stored:
        reasons = [item for item in stored.split("; ") if item]
    return RiskAssessmentResponse(
        label=assessment.label if not stored else assessment.label,
        score=assessment.score,
        engine=assessment.engine,
        version=assessment.version,
        reasons=reasons,
        disclosure=assessment.disclosure,
    )


async def _rate_limit(request: Request, response: Response | None, kind: str) -> None:
    ip_hash = hash_ip(get_client_ip(request))
    limit = (
        settings.RATE_LIMIT_LINKS_CREATE_PER_HOUR
        if kind == "create"
        else settings.RATE_LIMIT_LINKS_OPEN_PER_MINUTE
    )
    window = 3600 if kind == "create" else 60
    result = await consume_rate_limit(
        redis_client,
        f"ratelimit:ip:{ip_hash}:link_{kind}",
        limit,
        window,
        fail_closed=True,
    )
    if response is not None:
        response.headers.update(rate_limit_headers(result))
    if not result.allowed:
        raise HTTPException(
            status_code=429,
            detail="Too many link requests. Please slow down.",
            headers=rate_limit_headers(result),
        )


@router.post("", response_model=LinkResponse, status_code=status.HTTP_201_CREATED)
async def create_link(
    payload: LinkCreate,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    _ensure_enabled()
    await _rate_limit(request, response, "create")

    try:
        target_url, fragment_removed = normalize_link_target(payload.url)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    assessment = assess_target(target_url)
    expires_at = now_utc() + timedelta(
        minutes=min(payload.expires_in_minutes, settings.LINK_MAX_TTL_MINUTES)
    )
    manage_token = generate_join_token()
    code = ""
    for _ in range(6):
        candidate = _new_code(settings.LINK_SHORT_CODE_LENGTH)
        existing = await db.execute(select(ShortLink.id).where(ShortLink.code == candidate))
        if existing.scalar_one_or_none() is None:
            code = candidate
            break
    if not code:
        raise HTTPException(status_code=503, detail="Could not allocate a short code")

    link = ShortLink(
        id=uuid.uuid4(),
        code=code,
        target_url=target_url,
        normalized_url=target_url,
        status="active",
        expires_at=expires_at,
        owner_hash=_token_hash(manage_token),
        ip_hash=hash_ip(get_client_ip(request)),
        fragment_removed=fragment_removed,
        ai_enabled=settings.LINK_AI_ENABLED,
        ai_label=assessment.label,
        ai_score=assessment.score,
        ai_engine=assessment.engine,
        ai_version=assessment.version,
        ai_reasons="; ".join(assessment.reasons)[:512],
        click_count=0,
    )
    db.add(link)
    await db.commit()

    base = str(request.base_url).rstrip("/")
    response.headers["Cache-Control"] = "no-store"
    logger.info("Short link created label=%s", assessment.label)
    return LinkResponse(
        code=code,
        short_url=f"{base}/s/{code}",
        target_url=target_url,
        expires_at=expires_at,
        status=link.status,
        fragment_removed=fragment_removed,
        manage_token=manage_token,
        ai=_assessment_response(assessment),
    )


@router.get("/{code}", response_model=LinkInfoResponse)
async def link_info(
    code: str,
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    _ensure_enabled()
    if not _CODE_RE.match(code):
        raise HTTPException(status_code=404, detail="Link not found")
    result = await db.execute(select(ShortLink).where(ShortLink.code == code))
    link = result.scalar_one_or_none()
    if not link:
        raise HTTPException(status_code=404, detail="Link not found")
    response.headers["Cache-Control"] = "no-store"
    assessment = RiskAssessment(
        label=link.ai_label,
        score=link.ai_score,
        engine=link.ai_engine,
        version=link.ai_version,
        reasons=(),
        disclosure=DISCLOSURE if link.ai_enabled else DISABLED_DISCLOSURE,
    )
    return LinkInfoResponse(
        code=link.code,
        target_url=link.target_url,
        status=link.status,
        created_at=link.created_at,
        expires_at=link.expires_at,
        revoked_at=link.revoked_at,
        click_count=link.click_count,
        fragment_removed=bool(link.fragment_removed),
        ai=_assessment_response(assessment, link.ai_reasons),
    )


@router.delete("/{code}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_link(
    code: str,
    payload: LinkRevokeRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    _ensure_enabled()
    if not _CODE_RE.match(code):
        raise HTTPException(status_code=404, detail="Link not found")
    result = await db.execute(select(ShortLink).where(ShortLink.code == code))
    link = result.scalar_one_or_none()
    if not link:
        raise HTTPException(status_code=404, detail="Link not found")
    if not safe_secret_compare(link.owner_hash, _token_hash(payload.manage_token)):
        raise HTTPException(status_code=403, detail="Invalid management token")
    if payload.hard_delete:
        await db.execute(delete(ShortLinkClick).where(ShortLinkClick.link_id == link.id))
        await db.execute(delete(ShortLink).where(ShortLink.id == link.id))
    else:
        link.status = "revoked"
        link.revoked_at = now_utc()
    await db.commit()
    response.headers["Cache-Control"] = "no-store"
    response.status_code = status.HTTP_204_NO_CONTENT
    logger.info("Short link revoked hard=%s", payload.hard_delete)
    return response


def _needs_confirmation(link: ShortLink) -> bool:
    return (
        settings.LINK_AI_REQUIRE_CONFIRMATION
        and link.ai_enabled
        and link.ai_label in {"medium", "high"}
    )


async def _load_active_link(db: AsyncSession, code: str) -> ShortLink:
    if not _CODE_RE.match(code):
        raise HTTPException(status_code=404, detail="Link not found")
    result = await db.execute(select(ShortLink).where(ShortLink.code == code))
    link = result.scalar_one_or_none()
    if not link:
        raise HTTPException(status_code=404, detail="Link not found")
    if now_utc() > ensure_aware(link.expires_at) and link.status == "active":
        link.status = "expired"
        await db.commit()
    if link.status != "active":
        raise HTTPException(status_code=410, detail="This link is no longer active")
    return link


@redirect_router.get("/s/{code}")
@redirect_router.head("/s/{code}", include_in_schema=False)
async def resolve_link(
    code: str,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    _ensure_enabled()
    await _rate_limit(request, response, "open")
    link = await _load_active_link(db, code)

    if _needs_confirmation(link):
        token = await _issue_confirmation(link.code, hash_ip(get_client_ip(request)))
        await _record_click(db, link, request, "interstitial")
        reasons = "".join(
            f"<li>{html.escape(reason)}</li>"
            for reason in link.ai_reasons.split("; ")
            if reason
        )
        body = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Rantchit link safety check</title>
<script src="/confirm-link.js" defer></script>
<style>body{{font-family:monospace;background:#07070f;color:#d8ffd8;margin:0;padding:2rem;line-height:1.5}}
main{{max-width:44rem;margin:auto;border:1px solid #33ff99;padding:1.5rem}}
button{{font:inherit;padding:.75rem 1rem;background:#33ff99;color:#07070f;border:0;cursor:pointer}}
li{{margin:.35rem 0}}</style></head>
<body><main>
<h1>CHECK THIS LINK</h1>
<p>AI-generated assessment: <strong>{html.escape(link.ai_label.upper())}</strong>
({link.ai_score}/100). This is automated, may be wrong, and is not a legal or
safety guarantee. Verify the destination before continuing.</p>
<ul>{reasons}</ul>
<p>AI disclosure: {html.escape(DISCLOSURE)}</p>
<input id="confirm-token" type="hidden" value="{html.escape(token)}">
<button id="confirm-link-btn" type="button" data-endpoint="/s/{html.escape(link.code)}/confirm">
I verified this URL — continue
</button>
<p id="confirm-error" role="alert"></p>
</main></body></html>"""
        return HTMLResponse(
            content=body,
            status_code=200,
            headers={"Cache-Control": "no-store"},
        )

    await _record_click(db, link, request, "redirect")
    response.headers["Cache-Control"] = "no-store"
    return RedirectResponse(url=link.target_url, status_code=status.HTTP_302_FOUND)


@redirect_router.post("/s/{code}/confirm")
async def confirm_link(
    code: str,
    payload: LinkConfirmRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    _ensure_enabled()
    _require_same_origin(request)
    await _rate_limit(request, response, "open")
    ip_hash = hash_ip(get_client_ip(request))
    if not await _consume_confirmation(payload.confirm_token, code, ip_hash):
        raise HTTPException(status_code=400, detail="Invalid or expired confirmation")
    link = await _load_active_link(db, code)
    if _needs_confirmation(link):
        await _record_click(db, link, request, "confirmed")
    response.headers["Cache-Control"] = "no-store"
    return {"redirect_url": link.target_url}

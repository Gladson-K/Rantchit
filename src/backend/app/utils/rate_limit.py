"""Shared Redis fixed-window rate limiting with observable headers.

The limiter is intentionally simple and approximate (two round-trips, not a
Lua script): a security-relay does not need perfect accounting, only a bounded
blast radius. When Redis is unavailable the caller decides whether to fail
open (availability) or fail closed (secret-guessing surface).
"""

from dataclasses import dataclass
import logging

logger = logging.getLogger("rantchit.rate_limit")


@dataclass(frozen=True)
class RateLimitStatus:
    limit: int
    remaining: int
    reset_after: int
    allowed: bool
    degraded: bool = False


async def consume_rate_limit(
    client,
    key: str,
    limit: int,
    window_seconds: int,
    fail_closed: bool = False,
) -> RateLimitStatus:
    """Atomically-ish consume one token from ``key``.

    ``client`` is injected so endpoints keep their swappable module-level
    handle (tests replace it with fakeredis).
    """
    try:
        pipe = client.pipeline()
        pipe.incr(key)
        pipe.ttl(key)
        current, ttl = await pipe.execute()
        current = int(current)
        ttl = int(ttl)
        if current == 1 or ttl < 0:
            await client.expire(key, window_seconds)
            ttl = window_seconds
        return RateLimitStatus(
            limit=limit,
            remaining=max(0, limit - current),
            reset_after=max(1, ttl if ttl > 0 else window_seconds),
            allowed=current <= limit,
        )
    except Exception as e:
        logger.warning("Rate limit check failed (%s)", "failing closed" if fail_closed else "failing open", exc_info=e)
        return RateLimitStatus(
            limit=limit,
            remaining=0 if fail_closed else limit,
            reset_after=60 if fail_closed else 0,
            allowed=not fail_closed,
            degraded=True,
        )


async def check_rate_limit(client, key: str, limit: int, window_seconds: int) -> bool:
    """Backwards-compatible boolean helper."""
    result = await consume_rate_limit(client, key, limit, window_seconds)
    return result.allowed


def rate_limit_headers(status: RateLimitStatus) -> dict[str, str]:
    headers = {
        "X-RateLimit-Limit": str(status.limit),
        "X-RateLimit-Remaining": str(status.remaining),
    }
    if status.reset_after:
        headers["X-RateLimit-Reset"] = str(status.reset_after)
    if not status.allowed:
        headers["Retry-After"] = str(status.reset_after)
    return headers

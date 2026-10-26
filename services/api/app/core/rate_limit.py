import hashlib
from collections.abc import Awaitable, Callable

from fastapi import HTTPException, Request, status
from redis.asyncio import Redis

from app.core.config import get_settings


def rate_limit(
    scope: str, per_minute: Callable[[], int] | None = None
) -> Callable[[Request], Awaitable[None]]:
    """Fixed-window limiter per client IP. Returns a FastAPI dependency."""

    async def dependency(request: Request) -> None:
        settings = get_settings()
        client = request.client.host if request.client else "unknown"
        key = f"rl:{scope}:{client}"
        redis = Redis.from_url(str(settings.redis_url))
        try:
            count = await redis.incr(key)
            if count == 1:
                await redis.expire(key, 60)
        finally:
            await redis.aclose()
        limit = per_minute() if per_minute else settings.auth_rate_limit_per_minute
        if count > limit:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many requests. Try again in a minute.",
            )

    return dependency


def _failure_key(email: str) -> str:
    return "login_fail:" + hashlib.sha256(email.lower().encode()).hexdigest()


async def login_is_locked(email: str) -> bool:
    """True while the account has had too many failed logins (whatever address they came from)."""
    settings = get_settings()
    redis = Redis.from_url(str(settings.redis_url))
    try:
        value = await redis.get(_failure_key(email))
    finally:
        await redis.aclose()
    return value is not None and int(value) >= settings.login_max_failures


async def record_login_failure(email: str) -> None:
    settings = get_settings()
    redis = Redis.from_url(str(settings.redis_url))
    try:
        key = _failure_key(email)
        count = await redis.incr(key)
        if count == 1 or count == settings.login_max_failures:
            await redis.expire(
                key, settings.login_lock_seconds
            )  # the lock starts at the last strike
    finally:
        await redis.aclose()


async def clear_login_failures(email: str) -> None:
    redis = Redis.from_url(str(get_settings().redis_url))
    try:
        await redis.delete(_failure_key(email))
    finally:
        await redis.aclose()

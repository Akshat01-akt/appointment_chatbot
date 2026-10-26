import secrets
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from redis.asyncio import Redis

from app.core.config import get_settings

_RELEASE = """
if redis.call('get', KEYS[1]) == ARGV[1] then return redis.call('del', KEYS[1]) else return 0 end
"""


@asynccontextmanager
async def try_lock(key: str, ttl_seconds: int) -> AsyncIterator[bool]:
    """Best-effort mutual exclusion across requests. Yields False if someone else holds it.

    The lock expires on its own after `ttl_seconds`, so a crashed request cannot block forever.
    """
    redis = Redis.from_url(str(get_settings().redis_url))
    owner = secrets.token_hex(8)
    acquired = bool(await redis.set(f"lock:{key}", owner, nx=True, ex=ttl_seconds))
    try:
        yield acquired
    finally:
        if acquired:
            await redis.eval(_RELEASE, 1, f"lock:{key}", owner)
        await redis.aclose()

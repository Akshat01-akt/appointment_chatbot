from typing import Any

from arq.connections import RedisSettings

from app.core.config import get_settings


async def heartbeat(_: dict[str, Any]) -> str:
    """Placeholder job proving the worker consumes the queue; real jobs come in later phases."""
    return "ok"


class WorkerSettings:
    functions = [heartbeat]
    redis_settings = RedisSettings.from_dsn(str(get_settings().redis_url))

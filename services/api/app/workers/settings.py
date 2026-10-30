from typing import Any

from arq import cron
from arq.connections import RedisSettings

from app.core.config import get_settings
from app.db.session import get_session
from app.services.reminders import send_due_reminders


async def heartbeat(_: dict[str, Any]) -> str:
    """Placeholder job proving the worker consumes the queue; real jobs come in later phases."""
    return "ok"


async def appointment_reminders(ctx: dict[Any, Any]) -> int:
    """Every minute: email the reminders that have come due."""
    async for db in get_session():
        return await send_due_reminders(db)
    return 0


class WorkerSettings:
    functions = [heartbeat]
    cron_jobs = [cron(appointment_reminders, minute=set(range(60)), run_at_startup=False)]
    redis_settings = RedisSettings.from_dsn(str(get_settings().redis_url))

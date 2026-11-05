"""Send push messages to a person's phones and browsers. Best effort: never raises.

Staff are addressed by user, patients by clinic and verified email. Tokens that FCM reports dead
are deleted so the next event does not try them again. Text must carry no health detail: it
passes through the phone's notification shade and Google's servers.
"""

import uuid
from collections.abc import Iterable

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.messaging.push import PushMessage, PushSender, get_push_sender
from app.repositories.device_tokens import DeviceTokenRepository

log = structlog.get_logger()


async def _deliver(
    db: AsyncSession,
    sender: PushSender,
    tokens: list[str],
    title: str,
    body: str,
    link: str,
    kind: str,
) -> None:
    dead: list[str] = []
    for token in dict.fromkeys(tokens):  # each device once
        try:
            if not await sender.send(PushMessage(token, title, body, link, kind)):
                dead.append(token)
        except Exception:  # noqa: BLE001 - one bad device must not stop the rest
            log.exception("push_send_failed", kind=kind)
    if dead:
        await DeviceTokenRepository(db).delete_tokens(dead)
        await db.commit()


async def push_to_users(
    db: AsyncSession, user_ids: Iterable[uuid.UUID], *, title: str, body: str, link: str, kind: str
) -> None:
    try:
        sender = get_push_sender()
        if sender is None:
            return
        tokens = await DeviceTokenRepository(db).for_users(user_ids)
        await _deliver(db, sender, tokens, title, body, link, kind)
    except Exception:  # noqa: BLE001 - never fail the action over a push
        log.exception("push_to_users_failed", kind=kind)


async def push_to_patient(
    db: AsyncSession,
    organization_id: uuid.UUID,
    email: str,
    *,
    title: str,
    body: str,
    link: str,
    kind: str,
) -> None:
    try:
        sender = get_push_sender()
        if sender is None:
            return
        tokens = await DeviceTokenRepository(db).for_patient(organization_id, email)
        await _deliver(db, sender, tokens, title, body, link, kind)
    except Exception:  # noqa: BLE001 - never fail the action over a push
        log.exception("push_to_patient_failed", kind=kind)

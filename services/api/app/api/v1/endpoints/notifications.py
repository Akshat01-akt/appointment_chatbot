import base64
import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.db.session import get_session
from app.dependencies.auth import TenantContext, get_tenant_context
from app.models.notification import Notification
from app.repositories.device_tokens import DeviceTokenRepository
from app.repositories.notifications import NotificationRepository
from app.schemas.device import DeviceIn, DeviceOut
from app.schemas.notification import (
    MarkedCount,
    NotificationOut,
    NotificationPage,
    UnreadCount,
)

router = APIRouter(prefix="/notifications", tags=["notifications"])

PAGE_SIZE = 50


def _out(n: Notification) -> NotificationOut:
    return NotificationOut(
        id=n.id,
        kind=n.kind,
        title=n.title,
        body=n.body,
        link=n.link,
        created_at=n.created_at,
        read=n.read_at is not None,
    )


def _encode(n: Notification) -> str:
    return base64.urlsafe_b64encode(f"{n.created_at.isoformat()}|{n.id}".encode()).decode()


def _decode(cursor: str) -> tuple[datetime, uuid.UUID]:
    try:
        stamp, raw_id = base64.urlsafe_b64decode(cursor.encode()).decode().split("|")
        return datetime.fromisoformat(stamp), uuid.UUID(raw_id)
    except ValueError:
        raise AppError(400, "invalid_cursor", "That page cursor is not valid.") from None


@router.put("/devices")
async def register_device(
    data: DeviceIn,
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_session),
) -> DeviceOut:
    """Remember this phone or browser so important events reach it as push messages."""
    await DeviceTokenRepository(db).save(data.token, data.platform, user_id=ctx.user.id)
    await db.commit()
    return DeviceOut()


@router.post("/devices/remove", status_code=status.HTTP_204_NO_CONTENT)
async def remove_device(
    data: DeviceIn,
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_session),
) -> Response:
    """Stop push messages to this device (on log out)."""
    await DeviceTokenRepository(db).remove(data.token, user_id=ctx.user.id)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("")
async def list_notifications(
    unread: bool = False,
    limit: int = Query(default=PAGE_SIZE, ge=1),
    cursor: str | None = None,
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_session),
) -> NotificationPage:
    size = min(limit, PAGE_SIZE)
    rows = await NotificationRepository(db).list_for(
        ctx.user.id, ctx.org_id, unread, size, _decode(cursor) if cursor else None
    )
    page = rows[:size]
    return NotificationPage(
        items=[_out(n) for n in page],
        next_cursor=_encode(page[-1]) if len(rows) > size else None,
    )


@router.get("/unread-count")
async def unread_count(
    ctx: TenantContext = Depends(get_tenant_context), db: AsyncSession = Depends(get_session)
) -> UnreadCount:
    return UnreadCount(count=await NotificationRepository(db).unread_count(ctx.user.id, ctx.org_id))


@router.post("/read-all")
async def read_all(
    ctx: TenantContext = Depends(get_tenant_context), db: AsyncSession = Depends(get_session)
) -> MarkedCount:
    marked = await NotificationRepository(db).mark_all_read(ctx.user.id, ctx.org_id)
    await db.commit()
    return MarkedCount(marked=marked)


@router.post("/{notification_id}/read", status_code=status.HTTP_204_NO_CONTENT)
async def mark_read(
    notification_id: uuid.UUID,
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_session),
) -> Response:
    if not await NotificationRepository(db).mark_read(ctx.user.id, ctx.org_id, notification_id):
        raise AppError(404, "not_found", "Notification not found.")
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)

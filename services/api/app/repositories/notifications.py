import uuid
from datetime import datetime

from sqlalchemy import CursorResult, and_, delete, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.notification import Notification


class NotificationRepository:
    """Every read and write is scoped to one user inside one organization."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def add_many(self, rows: list[Notification]) -> None:
        self.db.add_all(rows)
        await self.db.flush()

    async def list_for(
        self,
        user_id: uuid.UUID,
        org_id: uuid.UUID,
        unread: bool,
        limit: int,
        cursor: tuple[datetime, uuid.UUID] | None = None,
    ) -> list[Notification]:
        """Newest first. Fetches `limit` + 1 rows so the caller can tell if more remain."""
        query = select(Notification).where(
            Notification.user_id == user_id, Notification.organization_id == org_id
        )
        if unread:
            query = query.where(Notification.read_at.is_(None))
        if cursor is not None:
            at, last_id = cursor
            query = query.where(
                or_(
                    Notification.created_at < at,
                    and_(Notification.created_at == at, Notification.id < last_id),
                )
            )
        query = query.order_by(Notification.created_at.desc(), Notification.id.desc())
        return list((await self.db.execute(query.limit(limit + 1))).scalars().all())

    async def unread_count(self, user_id: uuid.UUID, org_id: uuid.UUID) -> int:
        result = await self.db.execute(
            select(func.count())
            .select_from(Notification)
            .where(
                Notification.user_id == user_id,
                Notification.organization_id == org_id,
                Notification.read_at.is_(None),
            )
        )
        return int(result.scalar_one())

    async def mark_read(
        self, user_id: uuid.UUID, org_id: uuid.UUID, notification_id: uuid.UUID
    ) -> bool:
        """False when the id is not this user's in this clinic; already-read stays unchanged."""
        owned = await self.db.execute(
            select(Notification.id).where(
                Notification.id == notification_id,
                Notification.user_id == user_id,
                Notification.organization_id == org_id,
            )
        )
        if owned.scalar_one_or_none() is None:
            return False
        await self.db.execute(
            update(Notification)
            .where(Notification.id == notification_id, Notification.read_at.is_(None))
            .values(read_at=func.now())
        )
        return True

    async def mark_all_read(self, user_id: uuid.UUID, org_id: uuid.UUID) -> int:
        result: CursorResult[tuple[()]] = await self.db.execute(  # type: ignore[assignment]
            update(Notification)
            .where(
                Notification.user_id == user_id,
                Notification.organization_id == org_id,
                Notification.read_at.is_(None),
            )
            .values(read_at=func.now())
        )
        return result.rowcount

    async def delete_read_older_than(self, cutoff: datetime) -> int:
        result: CursorResult[tuple[()]] = await self.db.execute(  # type: ignore[assignment]
            delete(Notification).where(
                Notification.read_at.is_not(None), Notification.created_at < cutoff
            )
        )
        return result.rowcount

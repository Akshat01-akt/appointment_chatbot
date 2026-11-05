import uuid
from collections.abc import Iterable

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.device_token import DeviceToken


class DeviceTokenRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def save(
        self,
        token: str,
        platform: str,
        *,
        user_id: uuid.UUID | None = None,
        organization_id: uuid.UUID | None = None,
        patient_email: str | None = None,
    ) -> None:
        """Remember a device. If the token already exists it moves to the new owner."""
        values = {
            "id": uuid.uuid4(),
            "token": token,
            "platform": platform,
            "user_id": user_id,
            "organization_id": organization_id,
            "patient_email": patient_email,
        }
        stmt = insert(DeviceToken).values(**values)
        await self.db.execute(
            stmt.on_conflict_do_update(
                index_elements=[DeviceToken.token],
                set_={
                    "platform": platform,
                    "user_id": user_id,
                    "organization_id": organization_id,
                    "patient_email": patient_email,
                    "last_seen_at": func.now(),
                },
            )
        )

    async def remove(
        self,
        token: str,
        *,
        user_id: uuid.UUID | None = None,
        patient_email: str | None = None,
        organization_id: uuid.UUID | None = None,
    ) -> None:
        """Forget a device, but only if it belongs to the caller."""
        stmt = delete(DeviceToken).where(DeviceToken.token == token)
        if user_id is not None:
            stmt = stmt.where(DeviceToken.user_id == user_id)
        else:
            stmt = stmt.where(
                DeviceToken.patient_email == patient_email,
                DeviceToken.organization_id == organization_id,
            )
        await self.db.execute(stmt)

    async def for_users(self, user_ids: Iterable[uuid.UUID]) -> list[str]:
        ids = list(user_ids)
        if not ids:
            return []
        rows = await self.db.execute(select(DeviceToken.token).where(DeviceToken.user_id.in_(ids)))
        return list(rows.scalars())

    async def for_patient(self, organization_id: uuid.UUID, email: str) -> list[str]:
        rows = await self.db.execute(
            select(DeviceToken.token).where(
                DeviceToken.organization_id == organization_id,
                DeviceToken.patient_email == email.lower(),
            )
        )
        return list(rows.scalars())

    async def delete_tokens(self, tokens: Iterable[str]) -> None:
        dead = list(tokens)
        if dead:
            await self.db.execute(delete(DeviceToken).where(DeviceToken.token.in_(dead)))

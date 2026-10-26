import uuid
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.location import Location


class LocationRepository:
    """Every method takes `org_id` and filters on it: there is no unscoped access path."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def list(self, org_id: uuid.UUID) -> list[Location]:
        result = await self.db.execute(
            select(Location).where(Location.organization_id == org_id).order_by(Location.created_at)
        )
        return list(result.scalars())

    async def list_active(self, org_id: uuid.UUID) -> Sequence[Location]:
        result = await self.db.execute(
            select(Location)
            .where(Location.organization_id == org_id, Location.is_active.is_(True))
            .order_by(Location.created_at)
        )
        return result.scalars().all()

    async def default_for_org(self, org_id: uuid.UUID) -> Location | None:
        """The organization's only active branch; None when there are none or several."""
        active = await self.list_active(org_id)
        return active[0] if len(active) == 1 else None

    async def get(self, org_id: uuid.UUID, location_id: uuid.UUID) -> Location | None:
        result = await self.db.execute(
            select(Location).where(Location.organization_id == org_id, Location.id == location_id)
        )
        return result.scalar_one_or_none()

    async def add(self, location: Location) -> Location:
        self.db.add(location)
        await self.db.flush()
        return location

    async def delete(self, location: Location) -> None:
        await self.db.delete(location)
        await self.db.flush()

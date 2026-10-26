import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.organization import DoctorGrant, MembershipLocation


class AccessRepository:
    """Every method filters on `org_id` as well as the membership."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def grants_for(self, org_id: uuid.UUID, membership_id: uuid.UUID) -> frozenset[uuid.UUID]:
        result = await self.db.execute(
            select(DoctorGrant.staff_id).where(
                DoctorGrant.organization_id == org_id, DoctorGrant.membership_id == membership_id
            )
        )
        return frozenset(result.scalars())

    async def locations_for(
        self, org_id: uuid.UUID, membership_id: uuid.UUID
    ) -> frozenset[uuid.UUID]:
        result = await self.db.execute(
            select(MembershipLocation.location_id).where(
                MembershipLocation.organization_id == org_id,
                MembershipLocation.membership_id == membership_id,
            )
        )
        return frozenset(result.scalars())

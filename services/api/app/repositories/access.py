import uuid

from sqlalchemy import delete, select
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

    async def for_org(
        self, org_id: uuid.UUID
    ) -> tuple[dict[uuid.UUID, list[uuid.UUID]], dict[uuid.UUID, list[uuid.UUID]]]:
        """Grants and branches of every member, keyed by membership id."""
        grants: dict[uuid.UUID, list[uuid.UUID]] = {}
        for membership_id, staff_id in await self.db.execute(
            select(DoctorGrant.membership_id, DoctorGrant.staff_id).where(
                DoctorGrant.organization_id == org_id
            )
        ):
            grants.setdefault(membership_id, []).append(staff_id)
        branches: dict[uuid.UUID, list[uuid.UUID]] = {}
        for membership_id, location_id in await self.db.execute(
            select(MembershipLocation.membership_id, MembershipLocation.location_id).where(
                MembershipLocation.organization_id == org_id
            )
        ):
            branches.setdefault(membership_id, []).append(location_id)
        return grants, branches

    async def replace_grants(
        self, org_id: uuid.UUID, membership_id: uuid.UUID, staff_ids: frozenset[uuid.UUID]
    ) -> None:
        await self.db.execute(
            delete(DoctorGrant).where(
                DoctorGrant.organization_id == org_id, DoctorGrant.membership_id == membership_id
            )
        )
        for staff_id in staff_ids:
            self.db.add(
                DoctorGrant(organization_id=org_id, membership_id=membership_id, staff_id=staff_id)
            )
        await self.db.flush()

    async def replace_locations(
        self, org_id: uuid.UUID, membership_id: uuid.UUID, location_ids: frozenset[uuid.UUID]
    ) -> None:
        await self.db.execute(
            delete(MembershipLocation).where(
                MembershipLocation.organization_id == org_id,
                MembershipLocation.membership_id == membership_id,
            )
        )
        for location_id in location_ids:
            self.db.add(
                MembershipLocation(
                    organization_id=org_id, membership_id=membership_id, location_id=location_id
                )
            )
        await self.db.flush()

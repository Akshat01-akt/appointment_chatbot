import uuid
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import Role
from app.models.organization import Membership
from app.repositories.access import AccessRepository


@dataclass(frozen=True)
class AccessScope:
    """Which doctors and branches a member may act on. None means unrestricted."""

    staff_ids: frozenset[uuid.UUID] | None
    location_ids: frozenset[uuid.UUID] | None
    own_staff_id: uuid.UUID | None

    @property
    def is_unrestricted(self) -> bool:
        return self.staff_ids is None and self.location_ids is None

    def allows_staff(self, staff_id: uuid.UUID) -> bool:
        return self.staff_ids is None or staff_id in self.staff_ids

    def allows_location(self, location_id: uuid.UUID) -> bool:
        return self.location_ids is None or location_id in self.location_ids

    def allows_appointment(self, staff_id: uuid.UUID, location_id: uuid.UUID) -> bool:
        return self.allows_staff(staff_id) and self.allows_location(location_id)


async def build_scope(
    db: AsyncSession, org_id: uuid.UUID, membership: Membership, role: Role
) -> AccessScope:
    own = membership.staff_id
    repo = AccessRepository(db)
    if role in (Role.OWNER, Role.CLINIC_ADMIN):
        return AccessScope(None, None, own)
    if role == Role.BRANCH_ADMIN:
        return AccessScope(None, await repo.locations_for(org_id, membership.id), own)
    grants = await repo.grants_for(org_id, membership.id)
    if role == Role.DOCTOR:
        return AccessScope(grants | {own} if own else grants, None, own)
    return AccessScope(grants, await repo.locations_for(org_id, membership.id), own)

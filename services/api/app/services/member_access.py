import uuid

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.core.permissions import Role, may_assign, may_manage
from app.models.organization import Membership
from app.models.user import User
from app.repositories.access import AccessRepository
from app.repositories.locations import LocationRepository
from app.repositories.organizations import MembershipRepository
from app.repositories.scheduling import StaffRepository
from app.schemas.organization import AccessUpdate, MemberOut
from app.services.access import AccessScope, keeps_outside, visible_staff


def _forbidden() -> AppError:
    return AppError(403, "forbidden", "You do not have permission to do this.")


class MemberAccessService:
    """Roles, doctor links, doctor grants and branches of the people in one organization."""

    def __init__(
        self,
        db: AsyncSession,
        org_id: uuid.UUID,
        actor_role: Role,
        actor_membership_id: uuid.UUID,
        actor_scope: AccessScope,
    ) -> None:
        self.db = db
        self.org_id = org_id
        self.actor_role = actor_role
        self.actor_membership_id = actor_membership_id
        self.actor_scope = actor_scope
        self.access = AccessRepository(db)

    async def change_role(self, user_id: uuid.UUID, role: Role) -> MemberOut:
        membership, user = await self._target(user_id)
        if not may_assign(self.actor_role, role):
            raise _forbidden()
        membership.role = role
        # Access given for the old role must not silently carry over to the new one.
        membership.staff_id = None
        await self.access.replace_grants(self.org_id, membership.id, frozenset())
        await self.access.replace_locations(self.org_id, membership.id, frozenset())
        await self.db.commit()
        return await self._out(membership, user)

    async def update_access(self, user_id: uuid.UUID, data: AccessUpdate) -> MemberOut:
        membership, user = await self._target(user_id)
        changes = data.model_dump(exclude_unset=True)
        visible = await visible_staff(self.db, self.org_id, self.actor_scope)
        staff = StaffRepository(self.db)

        if "staff_id" in changes:
            new = changes["staff_id"]
            if new is not None and await staff.get(self.org_id, new) is None:
                raise _unknown("unknown_staff", "That doctor does not exist.")
            before = {membership.staff_id} - {None}
            if not keeps_outside(visible, before, {new} - {None}):  # type: ignore[arg-type]
                raise _forbidden()
            membership.staff_id = new
        if data.grant_staff_ids is not None:
            wanted = set(data.grant_staff_ids)
            if await staff.ids_in_org(self.org_id, list(wanted)) != wanted:
                raise _unknown("unknown_staff", "One or more doctors do not exist.")
            current = set(await self.access.grants_for(self.org_id, membership.id))
            if not keeps_outside(visible, current, wanted):
                raise _forbidden()
            await self.access.replace_grants(self.org_id, membership.id, frozenset(wanted))
        if data.location_ids is not None:
            wanted = set(data.location_ids)
            if await LocationRepository(self.db).ids_in_org(self.org_id, list(wanted)) != wanted:
                raise _unknown("unknown_location", "One or more branches do not exist.")
            current = set(await self.access.locations_for(self.org_id, membership.id))
            if not keeps_outside(self.actor_scope.location_ids, current, wanted):
                raise _forbidden()
            await self.access.replace_locations(self.org_id, membership.id, frozenset(wanted))
        try:
            await self.db.commit()
        except IntegrityError:  # the doctor profile already belongs to another login
            await self.db.rollback()
            raise AppError(
                409, "staff_already_linked", "That doctor is already linked to another login."
            ) from None
        return await self._out(membership, user)

    async def list_members(self) -> list[MemberOut]:
        grants, branches = await self.access.for_org(self.org_id)
        rows = await MembershipRepository(self.db).list_members(self.org_id)
        return [
            MemberOut(
                user_id=u.id,
                email=u.email,
                full_name=u.full_name,
                role=m.role,
                staff_id=m.staff_id,
                grant_staff_ids=grants.get(m.id, []),
                location_ids=branches.get(m.id, []),
            )
            for m, u in rows
        ]

    async def _target(self, user_id: uuid.UUID) -> tuple[Membership, User]:
        """The member being changed: in this organization, below the actor, and not the actor."""
        found = next(
            (
                (m, u)
                for m, u in await MembershipRepository(self.db).list_members(self.org_id)
                if u.id == user_id
            ),
            None,
        )
        if found is None:
            raise AppError(404, "not_found", "Member not found.")
        membership, _ = found
        if membership.id == self.actor_membership_id or not may_manage(
            self.actor_role, membership.role
        ):
            raise _forbidden()
        return found

    async def _out(self, membership: Membership, user: User) -> MemberOut:
        return MemberOut(
            user_id=user.id,
            email=user.email,
            full_name=user.full_name,
            role=membership.role,
            staff_id=membership.staff_id,
            grant_staff_ids=sorted(
                await self.access.grants_for(self.org_id, membership.id), key=str
            ),
            location_ids=sorted(
                await self.access.locations_for(self.org_id, membership.id), key=str
            ),
        )


def _unknown(code: str, message: str) -> AppError:
    return AppError(422, code, message)

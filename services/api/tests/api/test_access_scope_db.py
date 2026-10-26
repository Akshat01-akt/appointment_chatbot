import uuid

from fastapi import Depends
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import Role
from app.db.session import get_engine
from app.dependencies.auth import CurrentUser, TenantContext, get_current_user, get_tenant_context
from app.models.location import Location
from app.models.organization import DoctorGrant, Membership, MembershipLocation
from app.models.scheduling import Staff
from app.models.user import User
from app.services.access import AccessScope, build_scope
from tests.helpers import register


async def _setup(
    client: AsyncClient,
) -> tuple[AsyncSession, uuid.UUID, Membership, list[Staff], list[Location]]:
    await register(client, "owner@example.com", "Alpha")
    db = AsyncSession(get_engine(), expire_on_commit=False)
    owner = (await db.execute(select(Membership))).scalar_one()
    org_id = owner.organization_id
    locs = [
        (await db.execute(select(Location).where(Location.organization_id == org_id)))
        .scalars()
        .one()
    ]
    locs.append(Location(organization_id=org_id, name="Second", timezone="UTC"))
    db.add(locs[1])
    staff = [Staff(organization_id=org_id, name=n) for n in ("Dr A", "Dr B", "Dr C")]
    db.add_all(staff)
    await db.flush()
    return db, org_id, owner, staff, locs


async def _member(db: AsyncSession, org_id: uuid.UUID, role: Role) -> Membership:
    user = User(email=f"{uuid.uuid4()}@example.com", full_name="X", password_hash="x")
    db.add(user)
    await db.flush()
    m = Membership(user_id=user.id, organization_id=org_id, role=role)
    db.add(m)
    await db.flush()
    return m


async def test_build_scope_per_role(client: AsyncClient) -> None:
    db, org_id, owner, staff, locs = await _setup(client)
    try:
        owner.staff_id = staff[0].id
        await db.flush()
        for role in (Role.OWNER, Role.CLINIC_ADMIN):
            m = owner if role == Role.OWNER else await _member(db, org_id, role)
            scope = await build_scope(db, org_id, m, role)
            assert scope.is_unrestricted
            assert scope.own_staff_id == m.staff_id

        branch = await _member(db, org_id, Role.BRANCH_ADMIN)
        db.add(
            MembershipLocation(
                membership_id=branch.id, location_id=locs[1].id, organization_id=org_id
            )
        )
        await db.flush()
        assert await build_scope(db, org_id, branch, Role.BRANCH_ADMIN) == AccessScope(
            None, frozenset({locs[1].id}), None
        )

        unlinked = await _member(db, org_id, Role.DOCTOR)
        assert await build_scope(db, org_id, unlinked, Role.DOCTOR) == AccessScope(
            frozenset(), None, None
        )
        doctor = await _member(db, org_id, Role.DOCTOR)
        doctor.staff_id = staff[1].id
        db.add(DoctorGrant(membership_id=doctor.id, staff_id=staff[2].id, organization_id=org_id))
        await db.flush()
        assert await build_scope(db, org_id, doctor, Role.DOCTOR) == AccessScope(
            frozenset({staff[1].id, staff[2].id}), None, staff[1].id
        )

        rec = await _member(db, org_id, Role.RECEPTIONIST)
        assert (await build_scope(db, org_id, rec, Role.RECEPTIONIST)).staff_ids == frozenset()
        db.add(DoctorGrant(membership_id=rec.id, staff_id=staff[0].id, organization_id=org_id))
        db.add(
            MembershipLocation(membership_id=rec.id, location_id=locs[0].id, organization_id=org_id)
        )
        await db.flush()
        assert await build_scope(db, org_id, rec, Role.RECEPTIONIST) == AccessScope(
            frozenset({staff[0].id}), frozenset({locs[0].id}), None
        )
        # Rows of another organization are never counted.
        assert (
            await build_scope(db, uuid.uuid4(), rec, Role.RECEPTIONIST)
        ).staff_ids == frozenset()
    finally:
        await db.rollback()
        await db.close()


async def test_tenant_context_scope_reflects_fresh_grants(client: AsyncClient) -> None:
    db, org_id, _owner, staff, _locs = await _setup(client)
    rec = await _member(db, org_id, Role.RECEPTIONIST)
    await db.commit()
    app = client._transport.app  # type: ignore[attr-defined]
    seen: list[TenantContext] = []

    async def probe(ctx: TenantContext = Depends(get_tenant_context)) -> dict[str, str]:
        seen.append(ctx)
        return {}

    app.add_api_route("/_probe", probe)
    user = (await db.execute(select(User).where(User.id == rec.user_id))).scalar_one()
    app.dependency_overrides[get_current_user] = lambda: CurrentUser(user=user, session_token="t")
    try:
        await client.get("/_probe")
        assert seen[-1].membership_id == rec.id and seen[-1].scope.staff_ids == frozenset()
        db.add(DoctorGrant(membership_id=rec.id, staff_id=staff[0].id, organization_id=org_id))
        await db.commit()
        await client.get("/_probe")
        assert seen[-1].scope.staff_ids == frozenset({staff[0].id})
    finally:
        app.dependency_overrides.clear()
        await db.close()

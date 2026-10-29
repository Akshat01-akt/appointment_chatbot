import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.core.permissions import Permission, has_permission
from app.db.session import get_session
from app.dependencies.auth import TenantContext, require_permission
from app.models.scheduling import AvailabilityException, Staff, StaffAvailability
from app.repositories.appointments import AppointmentRepository
from app.repositories.locations import LocationRepository
from app.repositories.scheduling import AvailabilityRepository, ServiceRepository, StaffRepository
from app.schemas.scheduling import (
    AvailabilityRule,
    AvailabilityRules,
    ExceptionCreate,
    ExceptionOut,
    StaffCreate,
    StaffLocationIds,
    StaffOut,
    StaffUpdate,
)
from app.services.access import keeps_outside, visible_staff
from app.services.appointments import lock_staff

router = APIRouter(prefix="/staff", tags=["staff"])


def _not_found() -> AppError:
    return AppError(404, "not_found", "Staff member not found.")


async def _staff(ctx: TenantContext, db: AsyncSession, staff_id: uuid.UUID) -> Staff:
    """A doctor the caller may see; others look like they do not exist."""
    staff = await StaffRepository(db).get(ctx.org_id, staff_id)
    visible = await visible_staff(db, ctx.org_id, ctx.scope)
    if staff is None or (visible is not None and staff_id not in visible):
        raise _not_found()
    return staff


async def _hours_staff(ctx: TenantContext, db: AsyncSession, staff_id: uuid.UUID) -> Staff:
    """A doctor whose hours and time off the caller may change: any visible one, or their own."""
    staff = await _staff(ctx, db, staff_id)
    own = (
        has_permission(ctx.role, Permission.STAFF_WRITE_OWN) and staff_id == ctx.scope.own_staff_id
    )
    if has_permission(ctx.role, Permission.STAFF_WRITE) or own:
        return staff
    raise AppError(403, "forbidden", "You do not have permission to do this.")


async def _check_services(ctx: TenantContext, db: AsyncSession, ids: list[uuid.UUID]) -> None:
    unique = list(dict.fromkeys(ids))
    if unique and await ServiceRepository(db).count_in_org(ctx.org_id, unique) != len(unique):
        raise AppError(422, "unknown_service", "One or more services do not exist.")


async def _out(db: AsyncSession, ctx: TenantContext, staff: Staff) -> StaffOut:
    ids = (await StaffRepository(db).service_ids(ctx.org_id, [staff.id]))[staff.id]
    return StaffOut(
        id=staff.id,
        name=staff.name,
        title=staff.title,
        email=staff.email,
        is_active=staff.is_active,
        service_ids=ids,
    )


@router.get("")
async def list_staff(
    ctx: TenantContext = Depends(require_permission(Permission.STAFF_READ)),
    db: AsyncSession = Depends(get_session),
) -> list[StaffOut]:
    repo = StaffRepository(db)
    visible = await visible_staff(db, ctx.org_id, ctx.scope)
    members = [m for m in await repo.list_all(ctx.org_id) if visible is None or m.id in visible]
    services = await repo.service_ids(ctx.org_id, [m.id for m in members])
    return [
        StaffOut(
            id=m.id,
            name=m.name,
            title=m.title,
            email=m.email,
            is_active=m.is_active,
            service_ids=services[m.id],
        )
        for m in members
    ]


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_staff(
    data: StaffCreate,
    ctx: TenantContext = Depends(require_permission(Permission.STAFF_WRITE)),
    db: AsyncSession = Depends(get_session),
) -> StaffOut:
    if ctx.scope.location_ids is not None and not ctx.scope.location_ids:
        raise AppError(403, "forbidden", "You have not been given a branch yet.")
    await _check_services(ctx, db, data.service_ids)
    repo = StaffRepository(db)
    staff = await repo.add(
        Staff(organization_id=ctx.org_id, name=data.name, title=data.title, email=data.email)
    )
    await repo.set_services(ctx.org_id, staff.id, data.service_ids)
    if ctx.scope.location_ids is not None:  # a branch-scoped admin adds people to their branches
        await repo.set_locations(ctx.org_id, staff.id, sorted(ctx.scope.location_ids, key=str))
    else:
        sole = await LocationRepository(db).default_for_org(ctx.org_id)
        if sole is not None:  # a single-branch clinic: everyone works there
            await repo.set_locations(ctx.org_id, staff.id, [sole.id])
    await db.commit()
    return await _out(db, ctx, staff)


@router.get("/{staff_id}")
async def get_staff(
    staff_id: uuid.UUID,
    ctx: TenantContext = Depends(require_permission(Permission.STAFF_READ)),
    db: AsyncSession = Depends(get_session),
) -> StaffOut:
    return await _out(db, ctx, await _staff(ctx, db, staff_id))


@router.patch("/{staff_id}")
async def update_staff(
    staff_id: uuid.UUID,
    data: StaffUpdate,
    ctx: TenantContext = Depends(require_permission(Permission.STAFF_WRITE)),
    db: AsyncSession = Depends(get_session),
) -> StaffOut:
    staff = await _staff(ctx, db, staff_id)
    changes = data.model_dump(exclude_unset=True)
    service_ids = changes.pop("service_ids", None)
    for field, value in changes.items():
        if value is not None:
            setattr(staff, field, value)
    if service_ids is not None:
        await _check_services(ctx, db, service_ids)
        await StaffRepository(db).set_services(ctx.org_id, staff.id, service_ids)
    await db.commit()
    return await _out(db, ctx, staff)


@router.delete("/{staff_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_staff(
    staff_id: uuid.UUID,
    ctx: TenantContext = Depends(require_permission(Permission.STAFF_WRITE)),
    db: AsyncSession = Depends(get_session),
) -> None:
    staff = await _staff(ctx, db, staff_id)
    where = set(await StaffRepository(db).location_ids(ctx.org_id, staff_id))
    if ctx.scope.location_ids is not None and not where <= ctx.scope.location_ids:
        raise AppError(403, "forbidden", "This person also works at branches you do not manage.")
    try:
        await StaffRepository(db).delete(staff)
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise AppError(
            409, "staff_in_use", "This person has appointments. Deactivate them instead."
        ) from None


@router.get("/{staff_id}/availability")
async def get_weekly_hours(
    staff_id: uuid.UUID,
    ctx: TenantContext = Depends(require_permission(Permission.STAFF_READ)),
    db: AsyncSession = Depends(get_session),
) -> AvailabilityRules:
    await _staff(ctx, db, staff_id)
    rules = await AvailabilityRepository(db).rules(ctx.org_id, [staff_id])
    return AvailabilityRules(
        rules=[
            AvailabilityRule.model_validate(r)
            for r in rules
            if ctx.scope.location_ids is None or r.location_id in ctx.scope.location_ids
        ]
    )


@router.put("/{staff_id}/availability")
async def replace_weekly_hours(
    staff_id: uuid.UUID,
    data: AvailabilityRules,
    ctx: TenantContext = Depends(require_permission(Permission.STAFF_READ)),
    db: AsyncSession = Depends(get_session),
) -> AvailabilityRules:
    await _hours_staff(ctx, db, staff_id)
    if data.overlapping():
        raise AppError(
            422,
            "overlapping_hours",
            "Working intervals on the same day must not overlap, even at different branches.",
        )
    rules = await _with_branches(ctx, db, staff_id, data.rules)
    mine = ctx.scope.location_ids
    if mine is not None:
        if any(r.location_id not in mine for r in rules):
            raise AppError(403, "forbidden", "You can only set hours at your own branches.")
        # Hours at branches the caller does not manage are kept as they are.
        existing = await AvailabilityRepository(db).rules(ctx.org_id, [staff_id])
        rules += [AvailabilityRule.model_validate(r) for r in existing if r.location_id not in mine]
        if AvailabilityRules(rules=rules).overlapping():
            raise AppError(
                422,
                "overlapping_hours",
                "Working intervals on the same day must not overlap, even at different branches.",
            )
    await AvailabilityRepository(db).replace_rules(
        ctx.org_id,
        staff_id,
        [
            StaffAvailability(
                organization_id=ctx.org_id,
                staff_id=staff_id,
                location_id=r.location_id,
                weekday=r.weekday,
                start_time=r.start_time,
                end_time=r.end_time,
            )
            for r in rules
        ],
    )
    await db.commit()
    return AvailabilityRules(rules=rules)


async def _with_branches(
    ctx: TenantContext, db: AsyncSession, staff_id: uuid.UUID, rules: list[AvailabilityRule]
) -> list[AvailabilityRule]:
    """Fill in the sole active branch where none is given, then check every branch."""
    if any(r.location_id is None for r in rules):
        sole = await LocationRepository(db).default_for_org(ctx.org_id)
        if sole is None:
            raise AppError(
                422, "branch_required", "This clinic has several branches. Choose one per interval."
            )
        rules = [
            r if r.location_id else r.model_copy(update={"location_id": sole.id}) for r in rules
        ]
    active = {x.id for x in await LocationRepository(db).list_active(ctx.org_id)}
    allowed = active & set(await StaffRepository(db).location_ids(ctx.org_id, staff_id))
    if any(r.location_id not in allowed for r in rules):
        raise AppError(
            422,
            "staff_not_at_branch",
            "This person does not work at that branch, or the branch is inactive.",
        )
    return rules


@router.get("/{staff_id}/locations")
async def get_staff_locations(
    staff_id: uuid.UUID,
    ctx: TenantContext = Depends(require_permission(Permission.ACCESS_MANAGE)),
    db: AsyncSession = Depends(get_session),
) -> StaffLocationIds:
    await _staff(ctx, db, staff_id)
    return StaffLocationIds(
        location_ids=await StaffRepository(db).location_ids(ctx.org_id, staff_id)
    )


@router.put("/{staff_id}/locations")
async def replace_staff_locations(
    staff_id: uuid.UUID,
    data: StaffLocationIds,
    ctx: TenantContext = Depends(require_permission(Permission.ACCESS_MANAGE)),
    db: AsyncSession = Depends(get_session),
) -> StaffLocationIds:
    """Set the branches a staff member works at. Their hours at a removed branch are deleted."""
    await _staff(ctx, db, staff_id)
    wanted = list(dict.fromkeys(data.location_ids))
    if await LocationRepository(db).ids_in_org(ctx.org_id, wanted) != set(wanted):
        raise AppError(422, "unknown_location", "One or more branches do not exist.")
    repo = StaffRepository(db)
    current = set(await repo.location_ids(ctx.org_id, staff_id))
    if not keeps_outside(ctx.scope.location_ids, current, set(wanted)):
        raise AppError(403, "forbidden", "You can only change branches you manage.")
    # Hold this person's booking lock, so no booking can land at a branch we are removing.
    await lock_staff(db, ctx.org_id, [staff_id])
    removed = [x for x in await repo.location_ids(ctx.org_id, staff_id) if x not in wanted]
    if removed:
        upcoming = await AppointmentRepository(db).has_upcoming(
            ctx.org_id, removed, datetime.now(UTC), staff_id=staff_id
        )
        if upcoming:
            raise AppError(
                409,
                "staff_has_bookings",
                "This person has upcoming appointments at a branch being removed. "
                "Move or cancel them first.",
            )
        await AvailabilityRepository(db).delete_rules_at(ctx.org_id, staff_id, removed)
    await repo.set_locations(ctx.org_id, staff_id, wanted)
    await db.commit()
    return StaffLocationIds(location_ids=await repo.location_ids(ctx.org_id, staff_id))


@router.get("/{staff_id}/exceptions")
async def list_exceptions(
    staff_id: uuid.UUID,
    ctx: TenantContext = Depends(require_permission(Permission.STAFF_READ)),
    db: AsyncSession = Depends(get_session),
) -> list[ExceptionOut]:
    await _staff(ctx, db, staff_id)
    rows = await AvailabilityRepository(db).list_exceptions(ctx.org_id, staff_id)
    return [ExceptionOut.model_validate(r) for r in rows]


@router.post("/{staff_id}/exceptions", status_code=status.HTTP_201_CREATED)
async def add_exception(
    staff_id: uuid.UUID,
    data: ExceptionCreate,
    ctx: TenantContext = Depends(require_permission(Permission.STAFF_READ)),
    db: AsyncSession = Depends(get_session),
) -> ExceptionOut:
    await _hours_staff(ctx, db, staff_id)
    row = await AvailabilityRepository(db).add_exception(
        AvailabilityException(organization_id=ctx.org_id, staff_id=staff_id, **data.model_dump())
    )
    await db.commit()
    return ExceptionOut.model_validate(row)


@router.delete("/{staff_id}/exceptions/{exception_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_exception(
    staff_id: uuid.UUID,
    exception_id: uuid.UUID,
    ctx: TenantContext = Depends(require_permission(Permission.STAFF_READ)),
    db: AsyncSession = Depends(get_session),
) -> None:
    await _hours_staff(ctx, db, staff_id)
    repo = AvailabilityRepository(db)
    row = await repo.get_exception(ctx.org_id, staff_id, exception_id)
    if row is None:
        raise AppError(404, "not_found", "Time off entry not found.")
    await repo.delete_exception(row)
    await db.commit()

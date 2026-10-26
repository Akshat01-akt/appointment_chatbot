import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.core.permissions import Permission
from app.db.session import get_session
from app.dependencies.auth import TenantContext, require_permission
from app.models.scheduling import AvailabilityException, Staff, StaffAvailability
from app.repositories.scheduling import AvailabilityRepository, ServiceRepository, StaffRepository
from app.schemas.scheduling import (
    AvailabilityRule,
    AvailabilityRules,
    ExceptionCreate,
    ExceptionOut,
    StaffCreate,
    StaffOut,
    StaffUpdate,
)

router = APIRouter(prefix="/staff", tags=["staff"])


def _not_found() -> AppError:
    return AppError(404, "not_found", "Staff member not found.")


async def _staff(ctx: TenantContext, db: AsyncSession, staff_id: uuid.UUID) -> Staff:
    staff = await StaffRepository(db).get(ctx.org_id, staff_id)
    if staff is None:
        raise _not_found()
    return staff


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
    members = await repo.list_all(ctx.org_id)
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
    await _check_services(ctx, db, data.service_ids)
    repo = StaffRepository(db)
    staff = await repo.add(
        Staff(organization_id=ctx.org_id, name=data.name, title=data.title, email=data.email)
    )
    await repo.set_services(ctx.org_id, staff.id, data.service_ids)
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
    return AvailabilityRules(rules=[AvailabilityRule.model_validate(r) for r in rules])


@router.put("/{staff_id}/availability")
async def replace_weekly_hours(
    staff_id: uuid.UUID,
    data: AvailabilityRules,
    ctx: TenantContext = Depends(require_permission(Permission.STAFF_WRITE)),
    db: AsyncSession = Depends(get_session),
) -> AvailabilityRules:
    await _staff(ctx, db, staff_id)
    await AvailabilityRepository(db).replace_rules(
        ctx.org_id,
        staff_id,
        [
            StaffAvailability(
                organization_id=ctx.org_id,
                staff_id=staff_id,
                weekday=r.weekday,
                start_time=r.start_time,
                end_time=r.end_time,
            )
            for r in data.rules
        ],
    )
    await db.commit()
    return data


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
    ctx: TenantContext = Depends(require_permission(Permission.STAFF_WRITE)),
    db: AsyncSession = Depends(get_session),
) -> ExceptionOut:
    await _staff(ctx, db, staff_id)
    row = await AvailabilityRepository(db).add_exception(
        AvailabilityException(organization_id=ctx.org_id, staff_id=staff_id, **data.model_dump())
    )
    await db.commit()
    return ExceptionOut.model_validate(row)


@router.delete("/{staff_id}/exceptions/{exception_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_exception(
    staff_id: uuid.UUID,
    exception_id: uuid.UUID,
    ctx: TenantContext = Depends(require_permission(Permission.STAFF_WRITE)),
    db: AsyncSession = Depends(get_session),
) -> None:
    repo = AvailabilityRepository(db)
    row = await repo.get_exception(ctx.org_id, staff_id, exception_id)
    if row is None:
        raise AppError(404, "not_found", "Time off entry not found.")
    await repo.delete_exception(row)
    await db.commit()

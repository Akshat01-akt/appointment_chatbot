import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.core.permissions import Permission
from app.db.session import get_session
from app.dependencies.auth import TenantContext, require_permission
from app.models.location import Location
from app.repositories.appointments import AppointmentRepository
from app.repositories.locations import LocationRepository
from app.repositories.scheduling import StaffRepository
from app.schemas.location import LocationCreate, LocationOut, LocationUpdate
from app.services.appointments import lock_staff

router = APIRouter(prefix="/locations", tags=["locations"])


def _not_found() -> AppError:
    return AppError(404, "not_found", "Location not found.")


def _in_use() -> AppError:
    return AppError(
        409, "branch_in_use", "This branch has appointments. Deactivate it instead of deleting it."
    )


async def _lock_for_closing(ctx: TenantContext, db: AsyncSession, location: Location) -> bool:
    """Lock what closing `location` depends on; return whether it is the last active branch.

    The active-branch rows are locked first, then the booking lock of everyone who works there,
    so no booking at this branch can commit while we check and close it.
    """
    active = await LocationRepository(db).list_active(ctx.org_id, for_update=True)
    await lock_staff(
        db, ctx.org_id, await StaffRepository(db).ids_at_location(ctx.org_id, location.id)
    )
    return [x.id for x in active] == [location.id]


def _last_branch() -> AppError:
    return AppError(
        409, "last_branch", "A clinic needs at least one active branch. Add another branch first."
    )


@router.get("")
async def list_locations(
    ctx: TenantContext = Depends(require_permission(Permission.LOCATIONS_READ)),
    db: AsyncSession = Depends(get_session),
) -> list[LocationOut]:
    return [
        LocationOut.model_validate(x)
        for x in await LocationRepository(db).list(ctx.org_id)
        if ctx.scope.allows_location(x.id)
    ]


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_location(
    data: LocationCreate,
    ctx: TenantContext = Depends(require_permission(Permission.LOCATIONS_WRITE)),
    db: AsyncSession = Depends(get_session),
) -> LocationOut:
    location = await LocationRepository(db).add(
        Location(organization_id=ctx.org_id, **data.model_dump())
    )
    await db.commit()
    return LocationOut.model_validate(location)


@router.get("/{location_id}")
async def get_location(
    location_id: uuid.UUID,
    ctx: TenantContext = Depends(require_permission(Permission.LOCATIONS_READ)),
    db: AsyncSession = Depends(get_session),
) -> LocationOut:
    location = await LocationRepository(db).get(ctx.org_id, location_id)
    if location is None or not ctx.scope.allows_location(location_id):
        raise _not_found()  # same response for "missing" and "someone else's"
    return LocationOut.model_validate(location)


@router.patch("/{location_id}")
async def update_location(
    location_id: uuid.UUID,
    data: LocationUpdate,
    ctx: TenantContext = Depends(require_permission(Permission.LOCATIONS_WRITE)),
    db: AsyncSession = Depends(get_session),
) -> LocationOut:
    location = await LocationRepository(db).get(ctx.org_id, location_id)
    if location is None:
        raise _not_found()
    changes = data.model_dump(exclude_unset=True)
    if changes.get("is_active") is False and location.is_active:
        last = await _lock_for_closing(ctx, db, location)
        upcoming = await AppointmentRepository(db).has_upcoming(
            ctx.org_id, [location.id], datetime.now(UTC)
        )
        if upcoming:
            raise AppError(
                409,
                "branch_has_bookings",
                "This branch has upcoming appointments. Move or cancel them first.",
            )
        if last:
            raise _last_branch()
    for field, value in changes.items():
        if value is not None:
            setattr(location, field, value)
    await db.commit()
    return LocationOut.model_validate(location)


@router.delete("/{location_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_location(
    location_id: uuid.UUID,
    ctx: TenantContext = Depends(require_permission(Permission.LOCATIONS_WRITE)),
    db: AsyncSession = Depends(get_session),
) -> None:
    repo = LocationRepository(db)
    location = await repo.get(ctx.org_id, location_id)
    if location is None:
        raise _not_found()
    last = await _lock_for_closing(ctx, db, location)
    if await AppointmentRepository(db).exists_at_location(ctx.org_id, location.id):
        raise _in_use()
    if last:
        raise _last_branch()
    try:
        await repo.delete(location)
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise _in_use() from None

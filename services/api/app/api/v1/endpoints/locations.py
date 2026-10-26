import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.core.permissions import Permission
from app.db.session import get_session
from app.dependencies.auth import TenantContext, require_permission
from app.models.location import Location
from app.repositories.locations import LocationRepository
from app.schemas.location import LocationCreate, LocationOut, LocationUpdate

router = APIRouter(prefix="/locations", tags=["locations"])


def _not_found() -> AppError:
    return AppError(404, "not_found", "Location not found.")


@router.get("")
async def list_locations(
    ctx: TenantContext = Depends(require_permission(Permission.LOCATIONS_READ)),
    db: AsyncSession = Depends(get_session),
) -> list[LocationOut]:
    return [LocationOut.model_validate(x) for x in await LocationRepository(db).list(ctx.org_id)]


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
    if location is None:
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
    for field, value in data.model_dump(exclude_unset=True).items():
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
    await repo.delete(location)
    await db.commit()

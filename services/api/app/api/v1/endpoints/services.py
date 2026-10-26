import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.core.permissions import Permission
from app.db.session import get_session
from app.dependencies.auth import TenantContext, require_permission
from app.models.scheduling import Service
from app.repositories.scheduling import ServiceRepository
from app.schemas.scheduling import ServiceCreate, ServiceOut, ServiceUpdate

router = APIRouter(prefix="/services", tags=["services"])


def _not_found() -> AppError:
    return AppError(404, "not_found", "Service not found.")


@router.get("")
async def list_services(
    ctx: TenantContext = Depends(require_permission(Permission.SERVICES_READ)),
    db: AsyncSession = Depends(get_session),
) -> list[ServiceOut]:
    return [ServiceOut.model_validate(s) for s in await ServiceRepository(db).list_all(ctx.org_id)]


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_service(
    data: ServiceCreate,
    ctx: TenantContext = Depends(require_permission(Permission.SERVICES_WRITE)),
    db: AsyncSession = Depends(get_session),
) -> ServiceOut:
    service = await ServiceRepository(db).add(
        Service(organization_id=ctx.org_id, **data.model_dump())
    )
    await db.commit()
    return ServiceOut.model_validate(service)


@router.get("/{service_id}")
async def get_service(
    service_id: uuid.UUID,
    ctx: TenantContext = Depends(require_permission(Permission.SERVICES_READ)),
    db: AsyncSession = Depends(get_session),
) -> ServiceOut:
    service = await ServiceRepository(db).get(ctx.org_id, service_id)
    if service is None:
        raise _not_found()
    return ServiceOut.model_validate(service)


@router.patch("/{service_id}")
async def update_service(
    service_id: uuid.UUID,
    data: ServiceUpdate,
    ctx: TenantContext = Depends(require_permission(Permission.SERVICES_WRITE)),
    db: AsyncSession = Depends(get_session),
) -> ServiceOut:
    service = await ServiceRepository(db).get(ctx.org_id, service_id)
    if service is None:
        raise _not_found()
    for field, value in data.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(service, field, value)
    await db.commit()
    return ServiceOut.model_validate(service)


@router.delete("/{service_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_service(
    service_id: uuid.UUID,
    ctx: TenantContext = Depends(require_permission(Permission.SERVICES_WRITE)),
    db: AsyncSession = Depends(get_session),
) -> None:
    repo = ServiceRepository(db)
    service = await repo.get(ctx.org_id, service_id)
    if service is None:
        raise _not_found()
    try:
        await repo.delete(service)
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise AppError(
            409,
            "service_in_use",
            "This service has appointments. Deactivate it instead of deleting it.",
        ) from None

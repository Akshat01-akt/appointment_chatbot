from datetime import UTC, datetime

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import Permission
from app.db.session import get_session
from app.dependencies.auth import TenantContext, require_permission
from app.models.conversation import ReceptionistStatus
from app.repositories.conversations import ReceptionistRepository
from app.schemas.receptionist import ReceptionistOut, ReceptionistUpdate

router = APIRouter(prefix="/receptionist", tags=["receptionist"])


@router.get("")
async def get_receptionist(
    ctx: TenantContext = Depends(require_permission(Permission.RECEPTIONIST_READ)),
    db: AsyncSession = Depends(get_session),
) -> ReceptionistOut:
    config = await ReceptionistRepository(db).get_or_create(ctx.org_id)
    await db.commit()
    return ReceptionistOut.model_validate(config)


@router.put("")
async def update_receptionist(
    data: ReceptionistUpdate,
    ctx: TenantContext = Depends(require_permission(Permission.RECEPTIONIST_WRITE)),
    db: AsyncSession = Depends(get_session),
) -> ReceptionistOut:
    config = await ReceptionistRepository(db).get_or_create(ctx.org_id)
    for field, value in data.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(config, field, value)
    await db.commit()
    return ReceptionistOut.model_validate(config)


@router.post("/publish")
async def publish_receptionist(
    ctx: TenantContext = Depends(require_permission(Permission.RECEPTIONIST_WRITE)),
    db: AsyncSession = Depends(get_session),
) -> ReceptionistOut:
    config = await ReceptionistRepository(db).get_or_create(ctx.org_id)
    config.status = ReceptionistStatus.PUBLISHED
    config.published_at = datetime.now(UTC)
    await db.commit()
    return ReceptionistOut.model_validate(config)


@router.post("/pause")
async def pause_receptionist(
    ctx: TenantContext = Depends(require_permission(Permission.RECEPTIONIST_WRITE)),
    db: AsyncSession = Depends(get_session),
) -> ReceptionistOut:
    config = await ReceptionistRepository(db).get_or_create(ctx.org_id)
    config.status = ReceptionistStatus.PAUSED
    await db.commit()
    return ReceptionistOut.model_validate(config)

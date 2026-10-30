from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import Permission
from app.db.session import get_session
from app.dependencies.auth import TenantContext, require_permission
from app.schemas.mail_settings import MailSettingsIn, MailSettingsOut, MailTestResult
from app.services.mail_settings import MailSettingsService, to_out

router = APIRouter(tags=["mail"])

# Same people who may change the business details: owners and clinic admins.
_manage = require_permission(Permission.ORGANIZATION_WRITE)


def _service(ctx: TenantContext, db: AsyncSession) -> MailSettingsService:
    return MailSettingsService(db, ctx.organization)


@router.get("/organizations/me/mail")
async def get_mail_settings(
    ctx: TenantContext = Depends(_manage), db: AsyncSession = Depends(get_session)
) -> MailSettingsOut | None:
    row = await _service(ctx, db).get()
    return to_out(row) if row else None


@router.put("/organizations/me/mail")
async def save_mail_settings(
    data: MailSettingsIn,
    ctx: TenantContext = Depends(_manage),
    db: AsyncSession = Depends(get_session),
) -> MailSettingsOut:
    return to_out(await _service(ctx, db).save(data))


@router.delete("/organizations/me/mail", status_code=status.HTTP_204_NO_CONTENT)
async def remove_mail_settings(
    ctx: TenantContext = Depends(_manage), db: AsyncSession = Depends(get_session)
) -> Response:
    await _service(ctx, db).remove()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/organizations/me/mail/test")
async def send_test_email(
    ctx: TenantContext = Depends(_manage), db: AsyncSession = Depends(get_session)
) -> MailTestResult:
    """Sends a test to the signed-in user's own address, through the clinic's account only."""
    return await _service(ctx, db).send_test(ctx.user.email)

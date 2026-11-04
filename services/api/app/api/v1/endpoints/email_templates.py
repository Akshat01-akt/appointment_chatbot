import structlog
from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import Permission
from app.db.session import get_session
from app.dependencies.auth import TenantContext, require_permission
from app.integrations.messaging.email import EmailSender, get_email_sender
from app.schemas.email_templates import (
    BrandingIn,
    BrandingOut,
    EmailSettingsOut,
    PreviewOut,
    TemplateIn,
    TemplateOut,
    TestResult,
)
from app.services.email_templates import EmailTemplateService

log = structlog.get_logger()
router = APIRouter(tags=["email templates"])

# Same people who may change the business details: owners and clinic admins.
_manage = require_permission(Permission.ORGANIZATION_WRITE)


def _service(ctx: TenantContext, db: AsyncSession) -> EmailTemplateService:
    return EmailTemplateService(db, ctx.organization)


@router.get("/organizations/me/email-templates")
async def get_email_settings(
    ctx: TenantContext = Depends(_manage), db: AsyncSession = Depends(get_session)
) -> EmailSettingsOut:
    return await _service(ctx, db).listing()


@router.put("/organizations/me/email-branding")
async def save_branding(
    data: BrandingIn, ctx: TenantContext = Depends(_manage), db: AsyncSession = Depends(get_session)
) -> BrandingOut:
    return await _service(ctx, db).save_branding(data)


@router.put("/organizations/me/email-templates/{kind}")
async def save_template(
    kind: str,
    data: TemplateIn,
    ctx: TenantContext = Depends(_manage),
    db: AsyncSession = Depends(get_session),
) -> TemplateOut:
    return await _service(ctx, db).save(kind, data.subject, data.body)


@router.delete("/organizations/me/email-templates/{kind}", status_code=status.HTTP_204_NO_CONTENT)
async def reset_template(
    kind: str, ctx: TenantContext = Depends(_manage), db: AsyncSession = Depends(get_session)
) -> Response:
    await _service(ctx, db).reset(kind)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/organizations/me/email-templates/{kind}/preview")
async def preview_template(
    kind: str,
    data: TemplateIn,
    ctx: TenantContext = Depends(_manage),
    db: AsyncSession = Depends(get_session),
) -> PreviewOut:
    out = await _service(ctx, db).preview(kind, data.subject, data.body)
    return PreviewOut(subject=out.subject, text=out.text, html=out.html)


@router.post("/organizations/me/email-templates/{kind}/test")
async def send_test_template(
    kind: str,
    data: TemplateIn,
    ctx: TenantContext = Depends(_manage),
    db: AsyncSession = Depends(get_session),
    sender: EmailSender = Depends(get_email_sender),
) -> TestResult:
    """Sends the draft, with sample data, to the signed-in user's own address only."""
    message = await _service(ctx, db).test_message(kind, ctx.user.email, data.subject, data.body)
    try:
        await sender.send(message)
    except Exception:  # noqa: BLE001 - the reason stays in the log, not on the page
        log.exception("email_template_test_failed", kind=kind)
        return TestResult(
            ok=False, sent_to=ctx.user.email, error="The test email could not be sent."
        )
    return TestResult(ok=True, sent_to=ctx.user.email)

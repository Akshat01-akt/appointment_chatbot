"""A clinic's email branding and templates, and building a ready-to-send message from them."""

import uuid

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.integrations.messaging.email import EmailMessage
from app.models.email_template import EmailTemplate, OrganizationEmailSettings
from app.models.organization import Organization
from app.schemas.email_templates import BrandingIn, BrandingOut, EmailSettingsOut, TemplateOut
from app.services.email_render import (
    DEFAULTS,
    REQUIRED,
    TEMPLATE_LABELS,
    TEMPLATE_TYPES,
    VARIABLES,
    Branding,
    Rendered,
    TemplateError,
    brand_values,
    render,
    sample_values,
    validate_template,
)

PLATFORM_NAME = "AI Receptionist"  # shown when an email belongs to no clinic yet
_BRANDING_FIELDS = tuple(BrandingIn.model_fields)


def check_kind(kind: str) -> str:
    if kind not in TEMPLATE_TYPES:
        raise AppError(404, "not_found", "That email template does not exist.")
    return kind


def check_template(kind: str, subject: str, body: str) -> None:
    try:
        validate_template(kind, subject, body)
    except TemplateError as exc:
        raise AppError(422, "invalid_template", str(exc)) from exc


def _branding(row: OrganizationEmailSettings | None, org: Organization | None) -> Branding:
    fallback = org.name if org else PLATFORM_NAME
    if row is None:
        return Branding(clinic_name=fallback)
    return Branding(
        clinic_name=row.clinic_name or fallback,
        logo_url=row.logo_url,
        sender_name=row.sender_name,
        support_email=row.support_email,
        clinic_phone=row.clinic_phone,
        clinic_address=row.clinic_address,
        clinic_website=row.clinic_website,
        primary_color=row.primary_color,
    )


async def _row(db: AsyncSession, org_id: uuid.UUID | None) -> OrganizationEmailSettings | None:
    if org_id is None:
        return None
    return (
        await db.execute(
            select(OrganizationEmailSettings).where(
                OrganizationEmailSettings.organization_id == org_id
            )
        )
    ).scalar_one_or_none()


async def _template(db: AsyncSession, org_id: uuid.UUID | None, kind: str) -> EmailTemplate | None:
    if org_id is None:
        return None
    return (
        await db.execute(
            select(EmailTemplate).where(
                EmailTemplate.organization_id == org_id, EmailTemplate.template_type == kind
            )
        )
    ).scalar_one_or_none()


async def build_message(
    db: AsyncSession,
    org: Organization | None,
    kind: str,
    to: str,
    values: dict[str, str],
    *,
    draft: tuple[str, str] | None = None,
) -> EmailMessage:
    """The email for `to`, in the clinic's own words and branding (or the platform default)."""
    org_id = org.id if org else None
    branding = _branding(await _row(db, org_id), org)
    if draft is not None:
        subject, body = draft
    else:
        custom = await _template(db, org_id, kind)
        subject, body = (custom.subject, custom.body) if custom else DEFAULTS[kind]
    merged = dict(values)
    for name, value in brand_values(branding).items():
        if value or not merged.get(
            name
        ):  # the clinic's own setting wins; else what the caller knows
            merged[name] = value
    out = render(kind, subject, body, merged, branding)
    return EmailMessage(
        to=to,
        subject=out.subject,
        body=out.text,
        organization_id=org_id,
        html=out.html,
        from_name=branding.sender_name,
    )


class EmailTemplateService:
    def __init__(self, db: AsyncSession, org: Organization) -> None:
        self.db = db
        self.org = org

    @staticmethod
    def _template_out(kind: str, mine: EmailTemplate | None) -> TemplateOut:
        subject, body = (mine.subject, mine.body) if mine else DEFAULTS[kind]
        return TemplateOut(
            type=kind,
            name=TEMPLATE_LABELS[kind],
            subject=subject,
            body=body,
            is_custom=mine is not None,
            variables=list(VARIABLES[kind]),
            required=list(REQUIRED[kind]),
        )

    async def listing(self) -> EmailSettingsOut:
        branding = _branding(await _row(self.db, self.org.id), self.org)
        custom = {
            t.template_type: t
            for t in (
                await self.db.execute(
                    select(EmailTemplate).where(EmailTemplate.organization_id == self.org.id)
                )
            ).scalars()
        }
        templates = [self._template_out(kind, custom.get(kind)) for kind in TEMPLATE_TYPES]
        return EmailSettingsOut(branding=self._out(branding), templates=templates)

    @staticmethod
    def _out(branding: Branding) -> BrandingOut:
        return BrandingOut(
            clinic_name=branding.clinic_name,
            logo_url=branding.logo_url,
            sender_name=branding.sender_name,
            support_email=branding.support_email,
            clinic_phone=branding.clinic_phone,
            clinic_address=branding.clinic_address,
            clinic_website=branding.clinic_website,
            primary_color=branding.primary_color,
        )

    async def save_branding(self, data: BrandingIn) -> BrandingOut:
        row = await _row(self.db, self.org.id)
        if row is None:
            row = OrganizationEmailSettings(organization_id=self.org.id)
            self.db.add(row)
        for field in _BRANDING_FIELDS:
            setattr(row, field, getattr(data, field))
        await self.db.commit()
        return self._out(_branding(row, self.org))

    async def save(self, kind: str, subject: str, body: str) -> TemplateOut:
        check_template(check_kind(kind), subject, body)
        row = await _template(self.db, self.org.id, kind)
        if row is None:
            row = EmailTemplate(organization_id=self.org.id, template_type=kind)
            self.db.add(row)
        row.subject, row.body = subject.strip(), body
        await self.db.commit()
        return self._template_out(kind, row)

    async def reset(self, kind: str) -> None:
        await self.db.execute(
            delete(EmailTemplate).where(
                EmailTemplate.organization_id == self.org.id,
                EmailTemplate.template_type == check_kind(kind),
            )
        )
        await self.db.commit()

    async def preview(self, kind: str, subject: str, body: str) -> Rendered:
        check_template(check_kind(kind), subject, body)
        branding = _branding(await _row(self.db, self.org.id), self.org)
        return render(kind, subject, body, sample_values(kind, branding), branding)

    async def test_message(self, kind: str, to: str, subject: str, body: str) -> EmailMessage:
        check_template(check_kind(kind), subject, body)
        branding = _branding(await _row(self.db, self.org.id), self.org)
        message = await build_message(
            self.db, self.org, kind, to, sample_values(kind, branding), draft=(subject, body)
        )
        return EmailMessage(
            to=message.to,
            subject=f"[Test] {message.subject}",
            body=message.body,
            organization_id=message.organization_id,
            html=message.html,
            from_name=message.from_name,
        )

import uuid

from sqlalchemy import ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IdTimestampMixin


class OrganizationEmailSettings(IdTimestampMixin, Base):
    """How a clinic's emails look and who they say they are from. Every field is optional."""

    __tablename__ = "organization_email_settings"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        unique=True,
    )
    clinic_name: Mapped[str | None] = mapped_column(
        String(200)
    )  # shown in emails; default: the organization name
    logo_url: Mapped[str | None] = mapped_column(String(500))
    sender_name: Mapped[str | None] = mapped_column(String(100))
    support_email: Mapped[str | None] = mapped_column(String(320))
    clinic_phone: Mapped[str | None] = mapped_column(String(40))
    clinic_address: Mapped[str | None] = mapped_column(String(300))
    clinic_website: Mapped[str | None] = mapped_column(String(300))
    primary_color: Mapped[str | None] = mapped_column(String(7))  # #rrggbb


class EmailTemplate(IdTimestampMixin, Base):
    """A clinic's own wording for one email. No row means the platform default is used."""

    __tablename__ = "email_templates"
    __table_args__ = (
        UniqueConstraint("organization_id", "template_type", name="uq_email_templates_org_type"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    template_type: Mapped[str] = mapped_column(String(40))
    subject: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(Text)

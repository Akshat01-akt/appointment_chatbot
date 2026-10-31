import uuid

from sqlalchemy import Boolean, ForeignKey, Index, Integer, String, Text, func, text
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IdTimestampMixin

_NO_ORG = "'00000000-0000-0000-0000-000000000000'::uuid"


def _org_fk() -> Mapped[uuid.UUID | None]:
    """NULL means a shared row; otherwise the row is private to that clinic."""
    return mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=True,
    )


class Specialty(IdTimestampMixin, Base):
    __tablename__ = "specialties"
    __table_args__ = (
        Index(
            "uq_specialties_org_name",
            func.coalesce(text("organization_id"), text(_NO_ORG)),
            func.lower(text("name")),
            unique=True,
        ),
    )

    organization_id: Mapped[uuid.UUID | None] = _org_fk()
    name: Mapped[str] = mapped_column(String(200))
    slug: Mapped[str] = mapped_column(String(100))
    keywords: Mapped[list[str]] = mapped_column(
        ARRAY(Text), default=list, server_default=text("'{}'")
    )
    symptoms: Mapped[list[str]] = mapped_column(
        ARRAY(Text), default=list, server_default=text("'{}'")
    )
    wording_notes: Mapped[str | None] = mapped_column(Text)
    intake_questions: Mapped[list[str]] = mapped_column(
        JSONB, default=list, server_default=text("'[]'::jsonb")
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")


class SpecialtyStarterService(IdTimestampMixin, Base):
    __tablename__ = "specialty_starter_services"

    specialty_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("specialties.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(String(1000))
    duration_minutes: Mapped[int] = mapped_column(Integer)


class Qualification(IdTimestampMixin, Base):
    __tablename__ = "qualifications"
    __table_args__ = (
        Index(
            "uq_qualifications_org_name",
            func.coalesce(text("organization_id"), text(_NO_ORG)),
            func.lower(text("name")),
            unique=True,
        ),
    )

    organization_id: Mapped[uuid.UUID | None] = _org_fk()
    name: Mapped[str] = mapped_column(String(200))
    field: Mapped[str | None] = mapped_column(String(100))

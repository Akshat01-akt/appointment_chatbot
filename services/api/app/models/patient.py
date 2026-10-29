import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IdTimestampMixin


class PatientOtp(IdTimestampMixin, Base):
    """A one-time sign-in code emailed to a patient of one clinic. Only its hash is stored."""

    __tablename__ = "patient_otps"
    __table_args__ = (Index("ix_patient_otps_org_email", "organization_id", "email"),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE")
    )
    email: Mapped[str] = mapped_column(String(320))  # lower-case
    code_hash: Mapped[str] = mapped_column(String(64))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    attempts: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class PatientSession(IdTimestampMixin, Base):
    """A signed-in patient: one clinic, one verified email. Only the token hash is stored."""

    __tablename__ = "patient_sessions"
    __table_args__ = (Index("ix_patient_sessions_org_email", "organization_id", "email"),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE")
    )
    email: Mapped[str] = mapped_column(String(320))  # lower-case
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

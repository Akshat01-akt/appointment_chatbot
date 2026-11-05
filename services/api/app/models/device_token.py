import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IdTimestampMixin


class DeviceToken(IdTimestampMixin, Base):
    """A phone or browser that can receive push messages (an FCM registration token).

    Staff tokens belong to a user (any of their clinics). Patient tokens belong to a clinic and
    the patient's verified email. A token is unique: signing in as someone else on the same phone
    moves it.
    """

    __tablename__ = "device_tokens"
    __table_args__ = (
        CheckConstraint(
            "(user_id IS NOT NULL) <> (patient_email IS NOT NULL)", name="one_owner_kind"
        ),
        Index("ix_device_tokens_patient", "organization_id", "patient_email"),
    )

    token: Mapped[str] = mapped_column(String(4096), unique=True)
    platform: Mapped[str] = mapped_column(String(20))  # android | ios | web
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    organization_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE")
    )
    patient_email: Mapped[str | None] = mapped_column(String(320))  # lower-case
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

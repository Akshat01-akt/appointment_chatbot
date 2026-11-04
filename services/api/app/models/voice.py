import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IdTimestampMixin


class VoiceLine(IdTimestampMixin, Base):
    """A phone number a clinic owns. The number picks the clinic (and branch) of an inbound call."""

    __tablename__ = "voice_lines"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    location_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("locations.id", ondelete="SET NULL")
    )
    phone_number: Mapped[str] = mapped_column(String(20), unique=True)  # E.164, one clinic only
    transfer_number: Mapped[str | None] = mapped_column(String(20))  # the front desk
    language: Mapped[str] = mapped_column(String(10), default="en", server_default="en")
    recording_enabled: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")


class CallStatus(StrEnum):
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    HANDOFF = "handoff"  # passed to the front desk
    EMERGENCY = "emergency"  # the fixed emergency script was read


class VoiceCall(IdTimestampMixin, Base):
    __tablename__ = "voice_calls"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    line_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("voice_lines.id", ondelete="CASCADE")
    )
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("conversations.id", ondelete="CASCADE")
    )
    provider_call_id: Mapped[str] = mapped_column(String(100), unique=True)
    # Never the full number: a hash to count repeat callers, and the last digits to recognise one.
    caller_hash: Mapped[str] = mapped_column(String(64), index=True)
    caller_hint: Mapped[str] = mapped_column(String(20))
    status: Mapped[CallStatus] = mapped_column(
        Enum(CallStatus, native_enum=False, length=20), default=CallStatus.IN_PROGRESS
    )
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    duration_seconds: Mapped[int] = mapped_column(Integer, default=0, server_default="0")

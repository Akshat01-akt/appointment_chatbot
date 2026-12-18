import uuid
from datetime import datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import DateTime, Enum, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IdTimestampMixin


class ReceptionistStatus(StrEnum):
    DRAFT = "draft"
    PUBLISHED = "published"
    PAUSED = "paused"


class ReceptionistConfig(IdTimestampMixin, Base):
    __tablename__ = "receptionist_configs"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), unique=True
    )
    name: Mapped[str] = mapped_column(String(100), default="Receptionist")
    greeting: Mapped[str] = mapped_column(
        String(500), default="Hi! I can answer questions and book appointments. How can I help?"
    )
    tone: Mapped[str] = mapped_column(String(20), default="friendly")
    language: Mapped[str] = mapped_column(String(50), default="English")
    fallback_message: Mapped[str] = mapped_column(
        String(500),
        default="I'm not sure about that. Let me get a team member to help you.",
    )
    handoff_instructions: Mapped[str | None] = mapped_column(String(1000))
    status: Mapped[ReceptionistStatus] = mapped_column(
        Enum(ReceptionistStatus, native_enum=False, length=20), default=ReceptionistStatus.DRAFT
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


UNAVAILABLE_REASON = "The assistant was unavailable."  # a technical hand-over, not a knowledge gap


class ConversationChannel(StrEnum):
    WEB = "web"
    PREVIEW = "preview"  # staff testing the receptionist from the dashboard
    VOICE = "voice"  # a phone call


class ConversationStatus(StrEnum):
    AI = "ai"
    HUMAN = "human"  # handed to staff: the AI stays silent
    RESOLVED = "resolved"


class Conversation(IdTimestampMixin, Base):
    __tablename__ = "conversations"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    channel: Mapped[ConversationChannel] = mapped_column(
        Enum(ConversationChannel, native_enum=False, length=20)
    )
    status: Mapped[ConversationStatus] = mapped_column(
        Enum(ConversationStatus, native_enum=False, length=20), default=ConversationStatus.AI
    )
    # The visitor's secret. Only its hash is stored; whoever holds the token owns the conversation.
    token_hash: Mapped[str | None] = mapped_column(String(64), unique=True)
    customer_name: Mapped[str | None] = mapped_column(String(200))
    customer_email: Mapped[str | None] = mapped_column(String(320))
    handoff_reason: Mapped[str | None] = mapped_column(String(500))
    # Pending confirmation for a consequential action (book / reschedule / cancel).
    state: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    last_message_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)


class MessageRole(StrEnum):
    CUSTOMER = "customer"
    ASSISTANT = "assistant"
    STAFF = "staff"


class Message(IdTimestampMixin, Base):
    __tablename__ = "messages"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("conversations.id", ondelete="CASCADE"), index=True
    )
    role: Mapped[MessageRole] = mapped_column(Enum(MessageRole, native_enum=False, length=20))
    content: Mapped[str] = mapped_column(Text)
    # What the assistant did to produce this reply: tool names, arguments and outcomes.
    tool_trace: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONB)

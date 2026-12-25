import uuid
from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models.conversation import (
    ConversationChannel,
    ConversationStatus,
    MessageRole,
    ReceptionistStatus,
)
from app.schemas.common import SingleLine, TextBlock

Tone = Literal["friendly", "professional", "casual"]


class ReceptionistOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str
    greeting: str
    tone: str
    language: str
    fallback_message: str
    handoff_instructions: str | None
    status: ReceptionistStatus
    published_at: datetime | None


class ReceptionistUpdate(BaseModel):
    name: Annotated[SingleLine, Field(min_length=1, max_length=100)] | None = None
    greeting: Annotated[TextBlock, Field(min_length=1, max_length=500)] | None = None
    tone: Tone | None = None
    language: Annotated[SingleLine, Field(min_length=2, max_length=50)] | None = None
    fallback_message: Annotated[TextBlock, Field(min_length=1, max_length=500)] | None = None
    handoff_instructions: Annotated[TextBlock, Field(max_length=1000)] | None = None


class ChatRequest(BaseModel):
    message: Annotated[TextBlock, Field(min_length=1)]  # the length cap comes from settings
    conversation_token: Annotated[str, Field(min_length=10, max_length=200)] | None = None


class ChatReply(BaseModel):
    reply: str
    conversation_token: str
    status: ConversationStatus


class PreviewRequest(BaseModel):
    message: Annotated[TextBlock, Field(min_length=1)]
    conversation_id: uuid.UUID | None = None


class PreviewReply(BaseModel):
    reply: str
    conversation_id: uuid.UUID
    status: ConversationStatus
    tool_trace: list[dict[str, Any]]


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    role: MessageRole
    content: str
    created_at: datetime


class ConversationOut(BaseModel):
    id: uuid.UUID
    channel: ConversationChannel
    status: ConversationStatus
    customer_name: str | None
    customer_email: str | None
    handoff_reason: str | None
    last_message_at: datetime | None
    preview: str | None = None


class ConversationDetail(ConversationOut):
    messages: list[MessageOut]


class StaffReply(BaseModel):
    content: Annotated[TextBlock, Field(min_length=1, max_length=2000)]


class UnansweredQuestion(BaseModel):
    conversation_id: uuid.UUID
    question: str
    reason: str


class Insights(BaseModel):
    days: int
    chats: int
    handed_to_person: int
    unanswered: list[UnansweredQuestion]

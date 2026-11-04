import re
import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, field_validator

from app.models.voice import CallStatus
from app.schemas.receptionist import MessageOut

Language = Literal["en", "hi"]
_E164 = re.compile(r"^\+[1-9]\d{9,14}$")


def _number(value: str | None) -> str | None:
    if value is None or value == "":
        return None
    cleaned = re.sub(r"[ \-()]", "", value)
    if not _E164.fullmatch(cleaned):
        raise ValueError("Enter the number with country code, like +918012345678.")
    return cleaned


class LineIn(BaseModel):
    phone_number: str
    transfer_number: str | None = None
    location_id: uuid.UUID | None = None
    language: Language = "en"
    recording_enabled: bool = False

    @field_validator("phone_number")
    @classmethod
    def _phone(cls, v: str) -> str:
        cleaned = _number(v)
        if cleaned is None:
            raise ValueError("Enter the clinic's phone number.")
        return cleaned

    _transfer = field_validator("transfer_number")(lambda cls, v: _number(v))  # noqa: PLW0108


class LinePatch(BaseModel):
    transfer_number: str | None = None
    location_id: uuid.UUID | None = None
    language: Language | None = None
    recording_enabled: bool | None = None
    is_active: bool | None = None

    _transfer = field_validator("transfer_number")(lambda cls, v: _number(v))  # noqa: PLW0108


class LineOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    phone_number: str
    transfer_number: str | None
    location_id: uuid.UUID | None
    language: str
    recording_enabled: bool
    is_active: bool


class CallOut(BaseModel):
    id: uuid.UUID
    conversation_id: uuid.UUID
    caller_number: str
    status: CallStatus
    started_at: datetime
    duration_seconds: int


class CallList(BaseModel):
    calls: list[CallOut]
    minutes_this_month: int


class CallDetail(CallOut):
    messages: list[MessageOut]

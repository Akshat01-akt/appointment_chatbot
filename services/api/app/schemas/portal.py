import uuid
from datetime import time
from typing import Annotated

from pydantic import AwareDatetime, BaseModel, EmailStr, Field, field_validator

from app.schemas.common import SingleLine, TextBlock


class ClinicOut(BaseModel):
    name: str
    timezone: str


class PortalService(BaseModel):
    id: uuid.UUID
    name: str
    description: str | None
    duration_minutes: int
    price_minor: int
    currency: str


class PortalDoctor(BaseModel):
    id: uuid.UUID
    name: str
    title: str | None
    specialty: str | None
    qualifications: list[str]
    service_ids: list[uuid.UUID]
    working_weekdays: list[int]  # 0 = Monday


class CatalogOut(BaseModel):
    clinic: ClinicOut
    services: list[PortalService]
    doctors: list[PortalDoctor]


class PortalSlot(BaseModel):
    staff_id: uuid.UUID
    start_at: AwareDatetime


class FaqOut(BaseModel):
    question: str
    answer: str


class Span(BaseModel):
    start: str
    end: str


class DayHours(BaseModel):
    weekday: int
    spans: list[Span]


class BranchOut(BaseModel):
    name: str
    address: str | None
    phone: str | None
    email: str | None


class ContactOut(BaseModel):
    name: str
    phone: str | None
    email: str | None
    address: str | None
    hours: list[DayHours]
    locations: list[BranchOut]


def hhmm(value: time) -> str:
    return f"{value:%H:%M}"


class CallbackRequest(BaseModel):
    name: Annotated[SingleLine, Field(min_length=1, max_length=200)]
    phone: Annotated[SingleLine, Field(min_length=5, max_length=40)]
    email: EmailStr | None = None
    message: Annotated[TextBlock, Field(max_length=1000)] | None = None
    preferred_time: Annotated[SingleLine, Field(max_length=100)] | None = None
    consent: bool

    @field_validator("consent")
    @classmethod
    def _must_agree(cls, value: bool) -> bool:
        if not value:
            raise ValueError("You must agree to be contacted.")
        return value


class CallbackOut(BaseModel):
    reference: str

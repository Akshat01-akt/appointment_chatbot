import uuid
from typing import Annotated

from pydantic import AwareDatetime, BaseModel, EmailStr, Field, field_validator

from app.schemas.common import SingleLine, TextBlock


class _Email(BaseModel):
    email: EmailStr

    @field_validator("email", mode="after")
    @classmethod
    def _lower(cls, value: str) -> str:
        return value.strip().lower()


class CodeRequest(_Email):
    pass


class CodeVerify(_Email):
    code: Annotated[str, Field(pattern=r"^\d{6}$")]


class PatientOut(BaseModel):
    email: str
    name: str | None = None


class PatientBooking(BaseModel):
    service_id: uuid.UUID
    staff_id: uuid.UUID | None = None  # omit to let the clinic assign a free doctor
    start_at: AwareDatetime
    name: Annotated[SingleLine, Field(min_length=1, max_length=200)]
    phone: Annotated[SingleLine, Field(max_length=40)] | None = None
    notes: Annotated[TextBlock, Field(max_length=500)] | None = None
    consent: bool

    @field_validator("consent")
    @classmethod
    def _must_agree(cls, value: bool) -> bool:
        if not value:
            raise ValueError("You must agree to be contacted about this booking.")
        return value


class PatientReschedule(BaseModel):
    start_at: AwareDatetime
    staff_id: uuid.UUID | None = None


class PatientCancel(BaseModel):
    reason: Annotated[TextBlock, Field(max_length=500)] | None = None


class PatientAppointmentOut(BaseModel):
    id: uuid.UUID
    status: str
    service_id: uuid.UUID
    staff_id: uuid.UUID
    service_name: str
    doctor_name: str
    start_at: AwareDatetime
    end_at: AwareDatetime
    can_change: bool

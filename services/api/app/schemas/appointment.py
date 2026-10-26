import uuid
from typing import Annotated

from pydantic import AwareDatetime, BaseModel, EmailStr, Field

from app.models.booking import AppointmentStatus
from app.schemas.common import SingleLine, TextBlock


class CustomerInput(BaseModel):
    name: Annotated[SingleLine, Field(min_length=1, max_length=200)]
    email: EmailStr | None = None
    phone: Annotated[SingleLine, Field(max_length=40)] | None = None
    consent: bool = False  # the customer agreed to be contacted about this booking


class AppointmentCreate(BaseModel):
    service_id: uuid.UUID
    staff_id: uuid.UUID | None = None  # omit to let the scheduler assign someone free
    start_at: AwareDatetime
    customer: CustomerInput
    notes: Annotated[TextBlock, Field(max_length=1000)] | None = None


class AppointmentReschedule(BaseModel):
    start_at: AwareDatetime
    staff_id: uuid.UUID | None = None


class AppointmentCancel(BaseModel):
    reason: Annotated[TextBlock, Field(max_length=500)] | None = None


class AppointmentOut(BaseModel):
    id: uuid.UUID
    status: AppointmentStatus
    start_at: AwareDatetime
    end_at: AwareDatetime
    service_id: uuid.UUID
    service_name: str
    staff_id: uuid.UUID
    staff_name: str
    location_id: uuid.UUID
    location_name: str
    customer_id: uuid.UUID
    customer_name: str
    customer_email: str | None
    notes: str | None


class CustomerOut(BaseModel):
    id: uuid.UUID
    name: str
    email: str | None
    phone: str | None

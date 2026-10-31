import uuid
from datetime import time
from typing import Annotated

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from app.schemas.common import SingleLine, TextBlock

Name = Annotated[SingleLine, Field(min_length=1, max_length=200)]
Minutes = Annotated[int, Field(ge=0, le=24 * 60)]


class ServiceBase(BaseModel):
    name: Name
    description: Annotated[TextBlock, Field(max_length=1000)] | None = None
    duration_minutes: Annotated[int, Field(gt=0, le=12 * 60)]
    buffer_before_minutes: Minutes = 0
    buffer_after_minutes: Minutes = 0
    price_minor: Annotated[int, Field(ge=0)] = 0
    currency: Annotated[str, Field(min_length=3, max_length=3, pattern="^[A-Z]{3}$")] = "INR"
    lead_time_minutes: Annotated[int, Field(ge=0, le=60 * 24 * 365)] = 60
    max_advance_days: Annotated[int, Field(gt=0, le=730)] = 90
    cancellation_window_hours: Annotated[int, Field(ge=0, le=24 * 30)] = 24


class ServiceCreate(ServiceBase):
    pass


class ServiceUpdate(BaseModel):
    name: Name | None = None
    description: Annotated[TextBlock, Field(max_length=1000)] | None = None
    duration_minutes: Annotated[int, Field(gt=0, le=12 * 60)] | None = None
    buffer_before_minutes: Minutes | None = None
    buffer_after_minutes: Minutes | None = None
    price_minor: Annotated[int, Field(ge=0)] | None = None
    currency: Annotated[str, Field(min_length=3, max_length=3, pattern="^[A-Z]{3}$")] | None = None
    lead_time_minutes: Annotated[int, Field(ge=0, le=60 * 24 * 365)] | None = None
    max_advance_days: Annotated[int, Field(gt=0, le=730)] | None = None
    cancellation_window_hours: Annotated[int, Field(ge=0, le=24 * 30)] | None = None
    is_active: bool | None = None


class ServiceOut(ServiceBase):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    is_active: bool


class StaffCreate(BaseModel):
    name: Name
    title: Annotated[SingleLine, Field(max_length=200)] | None = None
    email: Annotated[SingleLine, Field(max_length=320)] | None = None
    service_ids: list[uuid.UUID] = Field(default_factory=list)
    specialty_id: uuid.UUID | None = None
    qualification_ids: list[uuid.UUID] = Field(default_factory=list)


class StaffUpdate(BaseModel):
    name: Name | None = None
    title: Annotated[SingleLine, Field(max_length=200)] | None = None
    email: Annotated[SingleLine, Field(max_length=320)] | None = None
    is_active: bool | None = None
    service_ids: list[uuid.UUID] | None = None
    specialty_id: uuid.UUID | None = None
    qualification_ids: list[uuid.UUID] | None = None


class StaffOut(BaseModel):
    id: uuid.UUID
    name: str
    title: str | None
    email: str | None
    is_active: bool
    service_ids: list[uuid.UUID]
    specialty_id: uuid.UUID | None
    qualification_ids: list[uuid.UUID]


class AvailabilityRule(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    weekday: Annotated[int, Field(ge=0, le=6, description="0 = Monday")]
    start_time: time
    end_time: time
    location_id: uuid.UUID | None = Field(
        default=None, description="Branch; omit when the organization has one active branch"
    )

    @model_validator(mode="after")
    def _ordered(self) -> "AvailabilityRule":
        if self.start_time >= self.end_time:
            raise ValueError("end_time must be after start_time")
        return self


class AvailabilityRules(BaseModel):
    rules: list[AvailabilityRule]

    def overlapping(self) -> bool:
        """Whether two intervals on one weekday overlap, whatever their branches."""
        by_day: dict[int, list[AvailabilityRule]] = {}
        for rule in self.rules:
            by_day.setdefault(rule.weekday, []).append(rule)
        for day_rules in by_day.values():
            ordered = sorted(day_rules, key=lambda r: r.start_time)
            for a, b in zip(ordered, ordered[1:], strict=False):
                if b.start_time < a.end_time:
                    return True
        return False


class StaffLocationIds(BaseModel):
    location_ids: list[uuid.UUID]


class ExceptionCreate(BaseModel):
    starts_at: AwareDatetime
    ends_at: AwareDatetime
    reason: Annotated[SingleLine, Field(max_length=200)] | None = None

    @model_validator(mode="after")
    def _ordered(self) -> "ExceptionCreate":
        if self.starts_at >= self.ends_at:
            raise ValueError("ends_at must be after starts_at")
        return self


class ExceptionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    starts_at: AwareDatetime
    ends_at: AwareDatetime
    reason: str | None


class SlotOut(BaseModel):
    staff_id: uuid.UUID
    location_id: uuid.UUID
    start_at: AwareDatetime
    end_at: AwareDatetime

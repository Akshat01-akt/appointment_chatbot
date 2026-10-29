import uuid
from typing import Annotated

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.core.permissions import Role
from app.schemas.auth import Timezone
from app.schemas.common import SingleLine


class OrganizationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str
    timezone: str
    industry: str | None


class OrganizationUpdate(BaseModel):
    name: Annotated[SingleLine, Field(min_length=2, max_length=200)] | None = None
    timezone: Timezone | None = None
    industry: Annotated[SingleLine, Field(max_length=100)] | None = None


class MemberOut(BaseModel):
    user_id: uuid.UUID
    email: str
    full_name: str
    role: Role
    staff_id: uuid.UUID | None = None  # the doctor profile this login is
    grant_staff_ids: list[uuid.UUID] = []  # other doctors' calendars they may work on
    location_ids: list[uuid.UUID] = []  # the branches they may work in


class RoleChange(BaseModel):
    role: Role


class AccessUpdate(BaseModel):
    """Fields left out stay as they are; `staff_id: null` unlinks the doctor profile."""

    staff_id: uuid.UUID | None = None
    grant_staff_ids: list[uuid.UUID] | None = None
    location_ids: list[uuid.UUID] | None = None


class InvitationCreate(BaseModel):
    email: EmailStr
    role: Role


class InvitationOut(BaseModel):
    id: uuid.UUID
    email: str
    role: Role


class InvitationAccept(BaseModel):
    token: Annotated[str, Field(min_length=10, max_length=200)]

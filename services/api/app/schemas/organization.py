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


class InvitationCreate(BaseModel):
    email: EmailStr
    role: Role


class InvitationOut(BaseModel):
    id: uuid.UUID
    email: str
    role: Role


class InvitationAccept(BaseModel):
    token: Annotated[str, Field(min_length=10, max_length=200)]

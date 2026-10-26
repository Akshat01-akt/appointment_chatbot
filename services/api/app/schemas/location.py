import uuid
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.auth import Timezone
from app.schemas.common import SingleLine

Name = Annotated[SingleLine, Field(min_length=1, max_length=200)]
Address = Annotated[SingleLine, Field(max_length=500)]
Phone = Annotated[SingleLine, Field(max_length=50)]
Email = Annotated[SingleLine, Field(max_length=320)]


class LocationCreate(BaseModel):
    name: Name
    address: Address | None = None
    timezone: Timezone
    phone: Phone | None = None
    email: Email | None = None


class LocationUpdate(BaseModel):
    name: Name | None = None
    address: Address | None = None
    timezone: Timezone | None = None
    phone: Phone | None = None
    email: Email | None = None
    is_active: bool | None = None


class LocationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    address: str | None
    timezone: str
    phone: str | None
    email: str | None
    is_active: bool

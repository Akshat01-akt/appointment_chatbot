import uuid
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.auth import Timezone
from app.schemas.common import SingleLine

Name = Annotated[SingleLine, Field(min_length=1, max_length=200)]
Address = Annotated[SingleLine, Field(max_length=500)]


class LocationCreate(BaseModel):
    name: Name
    address: Address | None = None
    timezone: Timezone


class LocationUpdate(BaseModel):
    name: Name | None = None
    address: Address | None = None
    timezone: Timezone | None = None


class LocationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    address: str | None
    timezone: str

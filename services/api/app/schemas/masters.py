import uuid
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class StarterServiceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: str | None
    duration_minutes: int


class SpecialtyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID | None
    name: str
    slug: str
    keywords: list[str]
    symptoms: list[str]
    wording_notes: str | None
    intake_questions: list[str]
    is_active: bool
    starter_services: list[StarterServiceOut] = []


class QualificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID | None
    name: str
    field: str | None


class RoleOut(BaseModel):
    value: str
    label: str


class StarterServiceIn(BaseModel):
    name: Name
    description: str | None = Field(default=None, max_length=1000)
    duration_minutes: int = Field(gt=0)


class SpecialtyCreate(BaseModel):
    name: Name
    keywords: list[str] = []
    symptoms: list[str] = []
    wording_notes: str | None = None
    intake_questions: list[str] = []
    starter_services: list[StarterServiceIn] = []


class SpecialtyUpdate(BaseModel):
    name: Name | None = None
    keywords: list[str] | None = None
    symptoms: list[str] | None = None
    wording_notes: str | None = None
    intake_questions: list[str] | None = None
    is_active: bool | None = None
    starter_services: list[StarterServiceIn] | None = None


class QualificationCreate(BaseModel):
    name: Name
    field: str | None = Field(default=None, max_length=100)

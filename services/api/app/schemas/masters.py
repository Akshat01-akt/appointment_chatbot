import uuid

from pydantic import BaseModel, ConfigDict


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

import uuid
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models.knowledge import DocumentKind, DocumentStatus
from app.schemas.common import SingleLine, TextBlock

Title = Annotated[SingleLine, Field(min_length=1, max_length=200)]


class FaqCreate(BaseModel):
    kind: Literal["faq"] = "faq"
    question: Annotated[SingleLine, Field(min_length=3, max_length=500)]
    answer: Annotated[TextBlock, Field(min_length=1, max_length=5000)]


class TextCreate(BaseModel):
    kind: Literal["text"] = "text"
    title: Title
    content: Annotated[TextBlock, Field(min_length=1, max_length=50_000)]


class DocumentUpdate(BaseModel):
    title: Title | None = None
    content: Annotated[TextBlock, Field(min_length=1, max_length=200_000)] | None = None


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    kind: DocumentKind
    source_name: str | None
    status: DocumentStatus
    error: str | None
    chunk_count: int
    content: str


class SearchRequest(BaseModel):
    query: Annotated[TextBlock, Field(min_length=1, max_length=500)]


class SearchHitOut(BaseModel):
    document_id: uuid.UUID
    title: str
    text: str
    score: float

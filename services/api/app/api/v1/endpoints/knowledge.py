import asyncio
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, File, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.providers.base import EmbeddingProvider
from app.ai.providers.factory import get_embedding_provider
from app.ai.retrieval.extract import MAX_UPLOAD_BYTES, extract_text
from app.core.permissions import Permission
from app.db.session import get_session
from app.dependencies.auth import TenantContext, require_permission
from app.models.knowledge import DocumentKind
from app.repositories.knowledge import KnowledgeRepository
from app.schemas.knowledge import (
    DocumentOut,
    DocumentUpdate,
    FaqCreate,
    SearchHitOut,
    SearchRequest,
    TextCreate,
)
from app.services.knowledge import KnowledgeService

router = APIRouter(prefix="/knowledge", tags=["knowledge"])

Read = Depends(require_permission(Permission.KNOWLEDGE_READ))
Write = Depends(require_permission(Permission.KNOWLEDGE_WRITE))


def _service(ctx: TenantContext, db: AsyncSession, embedder: EmbeddingProvider) -> KnowledgeService:
    return KnowledgeService(db, ctx.org_id, embedder)


@router.get("/documents")
async def list_documents(
    ctx: TenantContext = Read, db: AsyncSession = Depends(get_session)
) -> list[DocumentOut]:
    return [
        DocumentOut.model_validate(d) for d in await KnowledgeRepository(db).documents(ctx.org_id)
    ]


@router.post("/documents", status_code=status.HTTP_201_CREATED)
async def create_document(
    data: FaqCreate | TextCreate,
    ctx: TenantContext = Write,
    db: AsyncSession = Depends(get_session),
    embedder: EmbeddingProvider = Depends(get_embedding_provider),
) -> DocumentOut:
    service = _service(ctx, db, embedder)
    if isinstance(data, FaqCreate):
        document = await service.add_text(
            data.question, f"Q: {data.question}\nA: {data.answer}", DocumentKind.FAQ
        )
    else:
        document = await service.add_text(data.title, data.content, DocumentKind.TEXT)
    return DocumentOut.model_validate(document)


@router.post("/documents/upload", status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: Annotated[UploadFile, File()],
    ctx: TenantContext = Write,
    db: AsyncSession = Depends(get_session),
    embedder: EmbeddingProvider = Depends(get_embedding_provider),
) -> DocumentOut:
    name = (file.filename or "upload.txt")[:255]
    data = await file.read(MAX_UPLOAD_BYTES + 1)  # one byte over the limit is enough to reject
    text = await asyncio.to_thread(extract_text, name, data)  # parsing must not stall other calls
    document = await _service(ctx, db, embedder).add_text(name, text, DocumentKind.FILE, name)
    return DocumentOut.model_validate(document)


@router.get("/documents/{document_id}")
async def get_document(
    document_id: uuid.UUID, ctx: TenantContext = Read, db: AsyncSession = Depends(get_session)
) -> DocumentOut:
    from app.core.errors import AppError

    document = await KnowledgeRepository(db).get(ctx.org_id, document_id)
    if document is None:
        raise AppError(404, "not_found", "Document not found.")
    return DocumentOut.model_validate(document)


@router.patch("/documents/{document_id}")
async def update_document(
    document_id: uuid.UUID,
    data: DocumentUpdate,
    ctx: TenantContext = Write,
    db: AsyncSession = Depends(get_session),
    embedder: EmbeddingProvider = Depends(get_embedding_provider),
) -> DocumentOut:
    document = await _service(ctx, db, embedder).update(document_id, data.title, data.content)
    return DocumentOut.model_validate(document)


@router.post("/documents/{document_id}/reindex")
async def reindex_document(
    document_id: uuid.UUID,
    ctx: TenantContext = Write,
    db: AsyncSession = Depends(get_session),
    embedder: EmbeddingProvider = Depends(get_embedding_provider),
) -> DocumentOut:
    return DocumentOut.model_validate(await _service(ctx, db, embedder).reindex(document_id))


@router.delete("/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    document_id: uuid.UUID,
    ctx: TenantContext = Write,
    db: AsyncSession = Depends(get_session),
    embedder: EmbeddingProvider = Depends(get_embedding_provider),
) -> None:
    await _service(ctx, db, embedder).delete(document_id)


@router.post("/search")
async def search_knowledge(
    data: SearchRequest,
    ctx: TenantContext = Read,
    db: AsyncSession = Depends(get_session),
    embedder: EmbeddingProvider = Depends(get_embedding_provider),
) -> list[SearchHitOut]:
    hits = await _service(ctx, db, embedder).search(data.query)
    return [
        SearchHitOut(document_id=h.document_id, title=h.title, text=h.text, score=h.score)
        for h in hits
    ]

import uuid

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.providers.base import EmbeddingProvider
from app.ai.retrieval.chunking import chunk_text
from app.ai.retrieval.extract import MAX_CONTENT_CHARS
from app.core.errors import AppError
from app.models.knowledge import DocumentKind, DocumentStatus, KnowledgeDocument
from app.repositories.knowledge import KnowledgeRepository, SearchHit

log = structlog.get_logger()


class KnowledgeService:
    def __init__(self, db: AsyncSession, org_id: uuid.UUID, embedder: EmbeddingProvider) -> None:
        self.db = db
        self.org_id = org_id
        self.embedder = embedder
        self.repo = KnowledgeRepository(db)

    async def add_text(
        self, title: str, content: str, kind: DocumentKind, source_name: str | None = None
    ) -> KnowledgeDocument:
        if not content.strip():
            raise AppError(422, "empty_content", "Add some content first.")
        if len(content) > MAX_CONTENT_CHARS:
            raise AppError(
                422, "content_too_long", f"Content can be up to {MAX_CONTENT_CHARS} characters."
            )
        document = await self.repo.add(
            KnowledgeDocument(
                organization_id=self.org_id,
                title=title,
                kind=kind,
                source_name=source_name,
                content=content,
                status=DocumentStatus.PROCESSING,
            )
        )
        await self.db.commit()
        await self.index(document)
        return document

    async def index(self, document: KnowledgeDocument) -> None:
        """Chunk, embed and store a document, recording success or the failure reason."""
        document_id = document.id
        try:
            chunks = chunk_text(document.content)
            vectors = await self.embedder.embed(chunks)
            await self.repo.replace_chunks(self.org_id, document_id, chunks, vectors)
            document.status = DocumentStatus.READY
            document.error = None
            document.chunk_count = len(chunks)
        except Exception as error:
            log.exception("knowledge_index_failed", document_id=str(document_id))
            await self.db.rollback()
            document = await self._require(document_id)
            document.status = DocumentStatus.FAILED
            document.error = f"{type(error).__name__}: could not index this document"[:500]
            document.chunk_count = 0
        await self.db.commit()

    async def update(
        self, document_id: uuid.UUID, title: str | None, content: str | None
    ) -> KnowledgeDocument:
        document = await self._require(document_id)
        if title is not None:
            document.title = title
        if content is not None:
            if not content.strip() or len(content) > MAX_CONTENT_CHARS:
                raise AppError(422, "invalid_content", "Content is empty or too long.")
            document.content = content
            document.status = DocumentStatus.PROCESSING
            await self.db.commit()
            await self.index(document)  # edited content is re-indexed, old chunks replaced
        else:
            await self.db.commit()
        return document

    async def reindex(self, document_id: uuid.UUID) -> KnowledgeDocument:
        document = await self._require(document_id)
        document.status = DocumentStatus.PROCESSING
        await self.db.commit()
        await self.index(document)
        return document

    async def delete(self, document_id: uuid.UUID) -> None:
        await self.repo.delete(await self._require(document_id))
        await self.db.commit()

    async def search(self, query: str, limit: int = 4) -> list[SearchHit]:
        if not query.strip():
            return []
        try:
            (vector,) = await self.embedder.embed([query])
        except Exception:  # an outside provider being down must not break the chat
            log.exception("knowledge_search_failed")
            return []
        return await self.repo.search(self.org_id, vector, limit, self.embedder.min_score)

    async def _require(self, document_id: uuid.UUID) -> KnowledgeDocument:
        document = await self.repo.get(self.org_id, document_id)
        if document is None:
            raise AppError(404, "not_found", "Document not found.")
        return document

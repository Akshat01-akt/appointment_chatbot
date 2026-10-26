import uuid
from dataclasses import dataclass

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.knowledge import DocumentStatus, KnowledgeChunk, KnowledgeDocument


@dataclass(frozen=True)
class SearchHit:
    document_id: uuid.UUID
    title: str
    text: str
    score: float  # cosine similarity, 1.0 = identical direction


class KnowledgeRepository:
    """Every method filters by `org_id`; retrieval can never cross tenants."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def documents(self, org_id: uuid.UUID) -> list[KnowledgeDocument]:
        result = await self.db.execute(
            select(KnowledgeDocument)
            .where(KnowledgeDocument.organization_id == org_id)
            .order_by(KnowledgeDocument.created_at.desc())
        )
        return list(result.scalars())

    async def get(self, org_id: uuid.UUID, document_id: uuid.UUID) -> KnowledgeDocument | None:
        result = await self.db.execute(
            select(KnowledgeDocument).where(
                KnowledgeDocument.organization_id == org_id, KnowledgeDocument.id == document_id
            )
        )
        return result.scalar_one_or_none()

    async def add(self, document: KnowledgeDocument) -> KnowledgeDocument:
        self.db.add(document)
        await self.db.flush()
        return document

    async def delete(self, document: KnowledgeDocument) -> None:
        await self.db.delete(document)  # chunks cascade
        await self.db.flush()

    async def replace_chunks(
        self,
        org_id: uuid.UUID,
        document_id: uuid.UUID,
        texts: list[str],
        vectors: list[list[float]],
    ) -> None:
        await self.db.execute(
            delete(KnowledgeChunk).where(
                KnowledgeChunk.organization_id == org_id, KnowledgeChunk.document_id == document_id
            )
        )
        self.db.add_all(
            KnowledgeChunk(
                organization_id=org_id,
                document_id=document_id,
                ordinal=i,
                text=text,
                embedding=vector,
            )
            for i, (text, vector) in enumerate(zip(texts, vectors, strict=True))
        )
        await self.db.flush()

    async def search(
        self, org_id: uuid.UUID, query_vector: list[float], limit: int, min_score: float
    ) -> list[SearchHit]:
        distance = KnowledgeChunk.embedding.cosine_distance(query_vector)
        result = await self.db.execute(
            select(
                KnowledgeChunk.document_id,
                KnowledgeDocument.title,
                KnowledgeChunk.text,
                distance.label("distance"),
            )
            .join(KnowledgeDocument, KnowledgeDocument.id == KnowledgeChunk.document_id)
            .where(
                KnowledgeChunk.organization_id == org_id,
                KnowledgeDocument.organization_id == org_id,
                KnowledgeDocument.status == DocumentStatus.READY,
            )
            .order_by(distance)
            .limit(limit)
        )
        hits = [
            SearchHit(d, title, text, 1.0 - float(dist)) for d, title, text, dist in result.all()
        ]
        return [h for h in hits if h.score >= min_score]

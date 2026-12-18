"""Embed every stored document again, needed after changing EMBEDDINGS_PROVIDER.

python -m app.reindex_knowledge
"""

import asyncio

from sqlalchemy import select

from app.ai.providers.factory import get_embedding_provider
from app.db.session import get_engine, open_session
from app.models.knowledge import DocumentStatus, KnowledgeDocument
from app.services.knowledge import KnowledgeService


async def main() -> None:
    async with open_session() as db:
        rows = await db.execute(
            select(KnowledgeDocument.organization_id, KnowledgeDocument.id)
        )  # all clinics: this is an operator's maintenance task
        documents = rows.all()
        failed = 0
        for org_id, document_id in documents:
            document = await KnowledgeService(db, org_id, get_embedding_provider()).reindex(
                document_id
            )
            failed += document.status != DocumentStatus.READY
    await get_engine().dispose()
    print(f"re-indexed {len(documents) - failed} of {len(documents)} documents")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    asyncio.run(main())

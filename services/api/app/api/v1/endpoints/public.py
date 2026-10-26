from fastapi import APIRouter, Depends, Header
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.providers.base import EmbeddingProvider, LLMProvider
from app.ai.providers.factory import get_embedding_provider, get_llm_provider
from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.core.rate_limit import rate_limit
from app.core.security import hash_token
from app.db.session import get_session
from app.models.conversation import (
    ConversationChannel,
    MessageRole,
    ReceptionistConfig,
    ReceptionistStatus,
)
from app.models.organization import Organization, OrganizationStatus
from app.repositories.conversations import ConversationRepository, ReceptionistRepository
from app.repositories.organizations import OrganizationRepository
from app.schemas.receptionist import ChatReply, ChatRequest, MessageOut
from app.services.chat import ChatService

router = APIRouter(prefix="/public/{slug}", tags=["public"])

chat_limit = Depends(
    rate_limit("chat", per_minute=lambda: get_settings().chat_rate_limit_per_minute)
)


async def _live_receptionist(
    slug: str, db: AsyncSession
) -> tuple[Organization, ReceptionistConfig]:
    """Public access exists only for a published receptionist; otherwise it looks absent."""
    org = await OrganizationRepository(db).get_by_slug(slug)
    config = await ReceptionistRepository(db).get(org.id) if org else None
    if (
        org is None
        or config is None
        or org.status != OrganizationStatus.ACTIVE
        or config.status != ReceptionistStatus.PUBLISHED
    ):
        raise AppError(404, "not_found", "This receptionist is not available.")
    return org, config


@router.get("/widget-config")
async def widget_config(slug: str, db: AsyncSession = Depends(get_session)) -> dict[str, str]:
    org, config = await _live_receptionist(slug, db)
    return {
        "business_name": org.name,
        "receptionist_name": config.name,
        "greeting": config.greeting,
        "language": config.language,
    }


@router.post("/chat", dependencies=[chat_limit])
async def chat(
    slug: str,
    data: ChatRequest,
    db: AsyncSession = Depends(get_session),
    llm: LLMProvider = Depends(get_llm_provider),
    embedder: EmbeddingProvider = Depends(get_embedding_provider),
    settings: Settings = Depends(get_settings),
) -> ChatReply:
    org, config = await _live_receptionist(slug, db)
    service = ChatService(db, org, config, llm, embedder, settings)
    conversation, token, result = await service.visitor_message(
        data.conversation_token, data.message
    )
    return ChatReply(reply=result.reply, conversation_token=token, status=conversation.status)


@router.get("/chat/history", dependencies=[chat_limit])
async def chat_history(
    slug: str,
    x_conversation_token: str = Header(min_length=10, max_length=200),
    db: AsyncSession = Depends(get_session),
) -> list[MessageOut]:
    org, _ = await _live_receptionist(slug, db)
    repo = ConversationRepository(db)
    conversation = await repo.get_by_token(org.id, hash_token(x_conversation_token))
    if conversation is None or conversation.channel != ConversationChannel.WEB:
        raise AppError(404, "conversation_not_found", "This conversation was not found.")
    rows = await repo.messages(org.id, conversation.id)
    return [MessageOut.model_validate(m) for m in rows if m.role in set(MessageRole)]

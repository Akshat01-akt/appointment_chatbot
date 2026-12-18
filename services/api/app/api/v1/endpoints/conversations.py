import uuid
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.providers.base import EmbeddingProvider, LLMProvider
from app.ai.providers.factory import get_embedding_provider, get_llm_provider
from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.core.permissions import Permission
from app.db.session import get_session
from app.dependencies.auth import TenantContext, require_permission
from app.models.conversation import (
    Conversation,
    ConversationChannel,
    ConversationStatus,
)
from app.repositories.conversations import ConversationRepository, ReceptionistRepository
from app.schemas.receptionist import (
    ConversationDetail,
    ConversationOut,
    Insights,
    MessageOut,
    PreviewReply,
    PreviewRequest,
    StaffReply,
    UnansweredQuestion,
)
from app.services.chat import ChatService

router = APIRouter(tags=["conversations"])

Read = Depends(require_permission(Permission.CONVERSATIONS_READ))
Write = Depends(require_permission(Permission.CONVERSATIONS_WRITE))
PreviewWrite = Depends(require_permission(Permission.RECEPTIONIST_WRITE))


def _out(c: Conversation, preview: str | None = None) -> ConversationOut:
    return ConversationOut(
        id=c.id,
        channel=c.channel,
        status=c.status,
        customer_name=c.customer_name,
        customer_email=c.customer_email,
        handoff_reason=c.handoff_reason,
        last_message_at=c.last_message_at,
        preview=preview,
    )


async def _get(ctx: TenantContext, db: AsyncSession, conversation_id: uuid.UUID) -> Conversation:
    conversation = await ConversationRepository(db).get(ctx.org_id, conversation_id)
    if conversation is None:
        raise AppError(404, "not_found", "Conversation not found.")
    return conversation


@router.get("/conversations")
async def list_conversations(
    status_filter: ConversationStatus | None = None,
    ctx: TenantContext = Read,
    db: AsyncSession = Depends(get_session),
) -> list[ConversationOut]:
    repo = ConversationRepository(db)
    out = []
    for c in await repo.list_all(ctx.org_id, status_filter, ConversationChannel.WEB):
        rows = await repo.messages(ctx.org_id, c.id)
        out.append(_out(c, rows[-1].content[:120] if rows else None))
    return out


@router.get("/conversations/needs-attention")
async def needs_attention(
    ctx: TenantContext = Read, db: AsyncSession = Depends(get_session)
) -> dict[str, int]:
    """How many patient chats are waiting for a person: the badge on the inbox."""
    waiting = await ConversationRepository(db).list_all(
        ctx.org_id, ConversationStatus.HUMAN, ConversationChannel.WEB
    )
    return {"count": len(waiting)}


@router.get("/conversations/insights")
async def insights(
    days: int = 30, ctx: TenantContext = Read, db: AsyncSession = Depends(get_session)
) -> Insights:
    """How Maya did lately, and the questions she passed to a person: the owner's to-do list."""
    days = max(1, min(days, 365))
    since = datetime.now(UTC) - timedelta(days=days)
    chats, handed, rows = await ConversationRepository(db).insights(ctx.org_id, since)
    return Insights(
        days=days,
        chats=chats,
        handed_to_person=handed,
        unanswered=[
            UnansweredQuestion(
                conversation_id=c.id, question=(question or "")[:300], reason=c.handoff_reason or ""
            )
            for c, question in rows
        ],
    )


@router.get("/conversations/{conversation_id}")
async def get_conversation(
    conversation_id: uuid.UUID, ctx: TenantContext = Read, db: AsyncSession = Depends(get_session)
) -> ConversationDetail:
    conversation = await _get(ctx, db, conversation_id)
    rows = await ConversationRepository(db).messages(ctx.org_id, conversation.id)
    return ConversationDetail(
        **_out(conversation).model_dump(), messages=[MessageOut.model_validate(m) for m in rows]
    )


@router.post("/conversations/{conversation_id}/messages", status_code=status.HTTP_201_CREATED)
async def staff_reply(
    conversation_id: uuid.UUID,
    data: StaffReply,
    ctx: TenantContext = Write,
    db: AsyncSession = Depends(get_session),
    llm: LLMProvider = Depends(get_llm_provider),
    embedder: EmbeddingProvider = Depends(get_embedding_provider),
    settings: Settings = Depends(get_settings),
) -> MessageOut:
    conversation = await _get(ctx, db, conversation_id)
    if conversation.channel != ConversationChannel.WEB:
        raise AppError(404, "not_found", "Conversation not found.")
    config = await ReceptionistRepository(db).get_or_create(ctx.org_id)
    service = ChatService(db, ctx.organization, config, llm, embedder, settings)
    message = await service.staff_reply(conversation, data.content)
    return MessageOut.model_validate(message)


@router.post("/conversations/{conversation_id}/resolve")
async def resolve_conversation(
    conversation_id: uuid.UUID, ctx: TenantContext = Write, db: AsyncSession = Depends(get_session)
) -> ConversationOut:
    conversation = await _get(ctx, db, conversation_id)
    conversation.status = ConversationStatus.RESOLVED
    await db.commit()
    return _out(conversation)


@router.post("/conversations/{conversation_id}/return-to-assistant")
async def return_to_assistant(
    conversation_id: uuid.UUID, ctx: TenantContext = Write, db: AsyncSession = Depends(get_session)
) -> ConversationOut:
    conversation = await _get(ctx, db, conversation_id)
    conversation.status = ConversationStatus.AI
    conversation.handoff_reason = None
    await db.commit()
    return _out(conversation)


@router.post("/receptionist/preview")
async def preview_receptionist(
    data: PreviewRequest,
    ctx: TenantContext = PreviewWrite,
    db: AsyncSession = Depends(get_session),
    llm: LLMProvider = Depends(get_llm_provider),
    embedder: EmbeddingProvider = Depends(get_embedding_provider),
    settings: Settings = Depends(get_settings),
) -> PreviewReply:
    """Talk to the receptionist as a customer would, before publishing. Uses real data."""
    config = await ReceptionistRepository(db).get_or_create(ctx.org_id)
    await db.commit()
    service = ChatService(db, ctx.organization, config, llm, embedder, settings)
    conversation, result = await service.preview_message(data.conversation_id, data.message)
    return PreviewReply(
        reply=result.reply,
        conversation_id=conversation.id,
        status=conversation.status,
        tool_trace=result.trace,
    )

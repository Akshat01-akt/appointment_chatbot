import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.conversation import (
    UNAVAILABLE_REASON,
    Conversation,
    ConversationChannel,
    ConversationStatus,
    Message,
    MessageRole,
    ReceptionistConfig,
)


class ReceptionistRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get(self, org_id: uuid.UUID) -> ReceptionistConfig | None:
        result = await self.db.execute(
            select(ReceptionistConfig).where(ReceptionistConfig.organization_id == org_id)
        )
        return result.scalar_one_or_none()

    async def get_or_create(self, org_id: uuid.UUID) -> ReceptionistConfig:
        config = await self.get(org_id)
        if config is None:
            config = ReceptionistConfig(organization_id=org_id)
            self.db.add(config)
            await self.db.flush()
        return config


class ConversationRepository:
    """Every method filters by `org_id`."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def add(self, conversation: Conversation) -> Conversation:
        self.db.add(conversation)
        await self.db.flush()
        return conversation

    async def get(
        self, org_id: uuid.UUID, conversation_id: uuid.UUID, *, for_update: bool = False
    ) -> Conversation | None:
        query = select(Conversation).where(
            Conversation.organization_id == org_id, Conversation.id == conversation_id
        )
        if for_update:
            query = query.with_for_update()  # one message at a time per conversation
        return (await self.db.execute(query)).scalar_one_or_none()

    async def get_by_token(
        self, org_id: uuid.UUID, token_hash: str, *, for_update: bool = False
    ) -> Conversation | None:
        query = select(Conversation).where(
            Conversation.organization_id == org_id, Conversation.token_hash == token_hash
        )
        if for_update:
            query = query.with_for_update()
        return (await self.db.execute(query)).scalar_one_or_none()

    async def list_all(
        self,
        org_id: uuid.UUID,
        status: ConversationStatus | None,
        channel: ConversationChannel,
    ) -> list[Conversation]:
        query = select(Conversation).where(
            Conversation.organization_id == org_id, Conversation.channel == channel
        )
        if status is not None:
            query = query.where(Conversation.status == status)
        result = await self.db.execute(
            query.order_by(Conversation.last_message_at.desc().nulls_last()).limit(200)
        )
        return list(result.scalars())

    async def insights(
        self, org_id: uuid.UUID, since: datetime
    ) -> tuple[int, int, list[tuple[Conversation, str | None]]]:
        """Chats since `since` (no previews), and the handed-over ones with their first question."""
        recent = (
            Conversation.organization_id == org_id,
            Conversation.channel != ConversationChannel.PREVIEW,
            Conversation.created_at >= since,
        )
        total = await self.db.scalar(select(func.count()).select_from(Conversation).where(*recent))
        handed_total = await self.db.scalar(
            select(func.count())
            .select_from(Conversation)
            .where(*recent, Conversation.handoff_reason.is_not(None))
        )
        handed = list(
            (
                await self.db.execute(
                    select(Conversation)
                    .where(
                        *recent,
                        Conversation.handoff_reason.is_not(None),
                        Conversation.handoff_reason != UNAVAILABLE_REASON,
                    )
                    .order_by(Conversation.created_at.desc())
                    .limit(50)
                )
            ).scalars()
        )
        rows: list[tuple[Conversation, str | None]] = []
        for c in handed:
            first = await self.db.scalar(
                select(Message.content)
                .where(Message.conversation_id == c.id, Message.role == MessageRole.CUSTOMER)
                .order_by(Message.created_at, Message.id)
                .limit(1)
            )
            rows.append((c, first))
        return total or 0, handed_total or 0, rows

    async def messages(self, org_id: uuid.UUID, conversation_id: uuid.UUID) -> list[Message]:
        result = await self.db.execute(
            select(Message)
            .where(Message.organization_id == org_id, Message.conversation_id == conversation_id)
            .order_by(Message.created_at, Message.id)
        )
        return list(result.scalars())

    async def add_message(self, message: Message, conversation: Conversation) -> Message:
        self.db.add(message)
        conversation.last_message_at = datetime.now(UTC)
        await self.db.flush()
        return message

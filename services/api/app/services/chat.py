import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.orchestration.chat import ChatOrchestrator, ChatResult
from app.ai.providers.base import EmbeddingProvider, LLMProvider
from app.core.config import Settings
from app.core.errors import AppError
from app.core.locks import try_lock
from app.core.security import hash_token, new_token
from app.models.conversation import (
    Conversation,
    ConversationChannel,
    ConversationStatus,
    Message,
    MessageRole,
    ReceptionistConfig,
)
from app.models.organization import Organization
from app.repositories.conversations import ConversationRepository


class ChatService:
    def __init__(
        self,
        db: AsyncSession,
        organization: Organization,
        config: ReceptionistConfig,
        llm: LLMProvider,
        embedder: EmbeddingProvider,
        settings: Settings,
        patient_email: str | None = None,
    ) -> None:
        self.db = db
        self.organization = organization
        self.settings = settings
        self.conversations = ConversationRepository(db)
        self.orchestrator = ChatOrchestrator(
            db, organization, config, llm, embedder, settings, patient_email
        )

    def check_message(self, text: str) -> str:
        text = text.strip()
        if not text:
            raise AppError(422, "empty_message", "Type a message first.")
        if len(text) > self.settings.chat_max_message_chars:
            raise AppError(
                422,
                "message_too_long",
                f"Messages can be up to {self.settings.chat_max_message_chars} characters.",
            )
        return text

    async def visitor_message(
        self, token: str | None, text: str
    ) -> tuple[Conversation, str, ChatResult]:
        """A public chat message. No token starts a conversation; the token is the visitor's key."""
        text = self.check_message(text)
        if token is None:
            token = new_token()
            conversation = await self.conversations.add(
                Conversation(
                    organization_id=self.organization.id,
                    channel=ConversationChannel.WEB,
                    status=ConversationStatus.AI,
                    token_hash=hash_token(token),
                )
            )
            await self.db.commit()
        else:
            found = await self.conversations.get_by_token(self.organization.id, hash_token(token))
            if found is None:
                raise AppError(404, "conversation_not_found", "This conversation was not found.")
            conversation = found
        return conversation, token, await self._handle_exclusively(conversation, text)

    async def voice_message(self, conversation: Conversation, text: str) -> ChatResult:
        """One thing a caller said. The call's conversation already exists."""
        return await self._handle_exclusively(conversation, self.check_message(text))

    async def preview_message(
        self, conversation_id: uuid.UUID | None, text: str
    ) -> tuple[Conversation, ChatResult]:
        text = self.check_message(text)
        if conversation_id is None:
            conversation = await self.conversations.add(
                Conversation(
                    organization_id=self.organization.id,
                    channel=ConversationChannel.PREVIEW,
                    status=ConversationStatus.AI,
                )
            )
            await self.db.commit()
        else:
            found = await self.conversations.get(
                self.organization.id, conversation_id, for_update=True
            )
            if found is None or found.channel != ConversationChannel.PREVIEW:
                raise AppError(404, "not_found", "Conversation not found.")
            conversation = found
        return conversation, await self._handle_exclusively(conversation, text)

    async def _handle_exclusively(self, conversation: Conversation, text: str) -> ChatResult:
        """One message at a time per conversation: a reply may still be in progress."""
        ttl = int(self.settings.llm_timeout_seconds * self.settings.chat_max_tool_rounds) + 30
        async with try_lock(f"conversation:{conversation.id}", ttl) as acquired:
            if not acquired:
                raise AppError(
                    409,
                    "conversation_busy",
                    "Still replying to your last message. Wait a moment, then send it again.",
                )
            await self.db.refresh(conversation)  # another request may have changed it
            return await self.orchestrator.handle(conversation, text)

    async def staff_reply(self, conversation: Conversation, content: str) -> Message:
        """A staff reply takes the conversation over from the assistant."""
        conversation.status = ConversationStatus.HUMAN
        message = await self.conversations.add_message(
            Message(
                organization_id=self.organization.id,
                conversation_id=conversation.id,
                role=MessageRole.STAFF,
                content=content,
            ),
            conversation,
        )
        await self.db.commit()
        return message

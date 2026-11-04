"""Phone calls: a call is a conversation on the voice channel, answered by the same assistant
and tools as text chat. This service owns what is specific to a phone: which clinic a number
belongs to, the spoken notice, the emergency script, handoff to the front desk, and limits."""

import hashlib
from dataclasses import replace
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.providers.base import EmbeddingProvider, LLMProvider
from app.core.config import Settings
from app.core.errors import AppError
from app.integrations.telephony.provider import VoiceAction, VoiceEvent
from app.models.conversation import (
    Conversation,
    ConversationChannel,
    ConversationStatus,
    Message,
    MessageRole,
    ReceptionistConfig,
    ReceptionistStatus,
)
from app.models.organization import Organization, OrganizationStatus
from app.models.voice import CallStatus, VoiceCall, VoiceLine
from app.repositories.conversations import ConversationRepository, ReceptionistRepository
from app.services.chat import ChatService
from app.services.specialty_routing import is_emergency

EMERGENCY_SCRIPT = (
    "This sounds like an emergency. Please hang up and call 112 now, or go to the nearest "
    "emergency room. I cannot assess medical problems. Take care."
)
UNAVAILABLE = "Sorry, this number is not available right now. Goodbye."
BUSY = "Sorry, we are taking many calls right now. Please call again in a few minutes. Goodbye."
ENDED = "This call has ended. Goodbye."
TURN_LIMIT = "We have been talking for a while. Please call back or visit our website. Goodbye."
REPEAT = "Sorry, I did not catch that. Could you say it again?"
NO_FRONT_DESK = "I have noted that you want to speak to our team. They will call you back. Goodbye."
STALE_CALL = timedelta(minutes=30)  # a call whose end event never came stops counting as live


def caller_hash(number: str) -> str:
    return hashlib.sha256(number.encode()).hexdigest()


def caller_hint(number: str) -> str:
    return "******" + number[-4:] if number else "unknown"


class VoiceService:
    def __init__(
        self,
        db: AsyncSession,
        settings: Settings,
        llm: LLMProvider,
        embedder: EmbeddingProvider,
    ) -> None:
        self.db = db
        self.settings = settings
        self.llm = llm
        self.embedder = embedder
        self.language = "en"

    async def handle(self, event: VoiceEvent) -> VoiceAction:
        self.language = "en"
        action = await self._handle(event)
        return replace(action, language=self.language)

    async def _handle(self, event: VoiceEvent) -> VoiceAction:
        line = (
            await self.db.execute(
                select(VoiceLine).where(
                    VoiceLine.phone_number == event.to_number, VoiceLine.is_active.is_(True)
                )
            )
        ).scalar_one_or_none()
        if line is None:
            if event.kind == "start":
                return VoiceAction(UNAVAILABLE, hangup=True)
            raise AppError(404, "not_found", "Unknown call.")
        self.language = line.language
        org = await self.db.get(Organization, line.organization_id)
        config = await ReceptionistRepository(self.db).get(line.organization_id)
        if (
            org is None
            or config is None
            or org.status != OrganizationStatus.ACTIVE
            or config.status != ReceptionistStatus.PUBLISHED
        ):
            if event.kind == "start":
                return VoiceAction(UNAVAILABLE, hangup=True)
            raise AppError(404, "not_found", "Unknown call.")
        if event.kind == "start":
            return await self._start(event, line, org, config)
        call = (
            await self.db.execute(
                select(VoiceCall)
                .where(
                    VoiceCall.provider_call_id == event.call_id,
                    VoiceCall.line_id
                    == line.id,  # a call is only ever reached through its own line
                )
                .with_for_update()
            )
        ).scalar_one_or_none()
        if call is None:
            raise AppError(404, "not_found", "Unknown call.")
        if event.kind == "end":
            return await self._end(call, event)
        return await self._speech(event, call, line, org, config)

    # ---------------------------------------------------------------------------------- start
    async def _start(
        self, event: VoiceEvent, line: VoiceLine, org: Organization, config: ReceptionistConfig
    ) -> VoiceAction:
        existing = (
            await self.db.execute(
                select(VoiceCall).where(VoiceCall.provider_call_id == event.call_id)
            )
        ).scalar_one_or_none()
        if existing is not None:  # the vendor retried the same event
            if existing.line_id != line.id:
                return VoiceAction(UNAVAILABLE, hangup=True)
            return VoiceAction(self._opening(line, config))
        now = datetime.now(UTC)
        live = await self.db.scalar(
            select(func.count())
            .select_from(VoiceCall)
            .where(
                VoiceCall.organization_id == org.id,
                VoiceCall.status == CallStatus.IN_PROGRESS,
                VoiceCall.created_at > now - STALE_CALL,
            )
        )
        if (live or 0) >= self.settings.voice_max_concurrent_calls:
            return VoiceAction(BUSY, hangup=True)
        recent = await self.db.scalar(
            select(func.count())
            .select_from(VoiceCall)
            .where(
                VoiceCall.caller_hash == caller_hash(event.from_number),
                VoiceCall.created_at > now - timedelta(hours=1),
            )
        )
        if (recent or 0) >= self.settings.voice_max_calls_per_caller_hour:
            return VoiceAction(BUSY, hangup=True)
        conversation = await ConversationRepository(self.db).add(
            Conversation(
                organization_id=org.id,
                channel=ConversationChannel.VOICE,
                status=ConversationStatus.AI,
            )
        )
        self.db.add(
            VoiceCall(
                organization_id=org.id,
                line_id=line.id,
                conversation_id=conversation.id,
                provider_call_id=event.call_id,
                caller_hash=caller_hash(event.from_number),
                caller_hint=caller_hint(event.from_number),
            )
        )
        opening = self._opening(line, config)
        await ConversationRepository(self.db).add_message(
            Message(
                organization_id=org.id,
                conversation_id=conversation.id,
                role=MessageRole.ASSISTANT,
                content=opening,
            ),
            conversation,
        )
        await self.db.commit()
        return VoiceAction(opening)

    @staticmethod
    def _opening(line: VoiceLine, config: ReceptionistConfig) -> str:
        recording = (
            "This call may be recorded." if line.recording_enabled else "This call is not recorded."
        )
        return (
            f"You are speaking with an AI assistant. {recording} "
            f"{config.greeting} If this is a medical emergency, hang up and call 112."
        )

    # ---------------------------------------------------------------------------------- speech
    async def _speech(
        self,
        event: VoiceEvent,
        call: VoiceCall,
        line: VoiceLine,
        org: Organization,
        config: ReceptionistConfig,
    ) -> VoiceAction:
        if call.status != CallStatus.IN_PROGRESS:
            return VoiceAction(ENDED, hangup=True)
        text = event.text.strip()[: self.settings.chat_max_message_chars]
        if not text:
            return VoiceAction(REPEAT)
        conversation = await ConversationRepository(self.db).get(
            org.id, call.conversation_id, for_update=True
        )
        if conversation is None:
            raise AppError(404, "not_found", "Unknown call.")
        spoken = await self.db.scalar(
            select(func.count())
            .select_from(Message)
            .where(Message.conversation_id == conversation.id, Message.role == MessageRole.CUSTOMER)
        )
        if (spoken or 0) >= self.settings.voice_max_turns:
            await self._close(call, CallStatus.COMPLETED, event)
            return VoiceAction(TURN_LIMIT, hangup=True)

        if is_emergency(text):  # a fixed script: no model, no triage
            repo = ConversationRepository(self.db)
            for role, content in (
                (MessageRole.CUSTOMER, text),
                (MessageRole.ASSISTANT, EMERGENCY_SCRIPT),
            ):
                await repo.add_message(
                    Message(
                        organization_id=org.id,
                        conversation_id=conversation.id,
                        role=role,
                        content=content,
                    ),
                    conversation,
                )
            call.status = CallStatus.EMERGENCY
            call.ended_at = datetime.now(UTC)
            await self.db.commit()
            return VoiceAction(EMERGENCY_SCRIPT, hangup=True)

        chat = ChatService(self.db, org, config, self.llm, self.embedder, self.settings)
        result = await chat.voice_message(conversation, text)  # no patient identity from a phone
        await self.db.refresh(conversation)
        if conversation.status == ConversationStatus.HUMAN:
            call.status = CallStatus.HANDOFF
            call.ended_at = datetime.now(UTC)
            await self.db.commit()
            if line.transfer_number:
                return VoiceAction(result.reply, transfer_to=line.transfer_number)
            return VoiceAction(f"{result.reply} {NO_FRONT_DESK}", hangup=True)
        return VoiceAction(result.reply)

    # ------------------------------------------------------------------------------------ end
    async def _end(self, call: VoiceCall, event: VoiceEvent) -> VoiceAction:
        await self._close(
            call,
            CallStatus.COMPLETED if call.status == CallStatus.IN_PROGRESS else call.status,
            event,
        )
        return VoiceAction(hangup=True, listen=False)

    async def _close(self, call: VoiceCall, status: CallStatus, event: VoiceEvent) -> None:
        call.status = status
        call.ended_at = call.ended_at or datetime.now(UTC)
        call.duration_seconds = max(call.duration_seconds, event.duration_seconds)
        await self.db.commit()

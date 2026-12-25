"""One customer turn: retrieve knowledge, let the model call tools in a bounded loop, persist."""

import asyncio
import json
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

import structlog
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.prompts.system import _escape, build_system_prompt
from app.ai.providers.base import (
    EmbeddingProvider,
    LLMError,
    LLMMessage,
    LLMProvider,
    LLMResponse,
    ToolResult,
)
from app.ai.tools.definitions import ALL_TOOL_SPECS, ToolContext, run_tool
from app.core.config import Settings
from app.models.booking import Appointment, AppointmentStatus
from app.models.conversation import (
    UNAVAILABLE_REASON,
    Conversation,
    ConversationStatus,
    Message,
    MessageRole,
    ReceptionistConfig,
)
from app.models.masters import Specialty
from app.models.organization import Organization
from app.repositories.appointments import CustomerRepository
from app.repositories.conversations import ConversationRepository
from app.repositories.locations import LocationRepository
from app.repositories.masters import MasterRepository
from app.repositories.scheduling import ServiceRepository, StaffRepository
from app.services.appointments import AppointmentService
from app.services.knowledge import KnowledgeService
from app.services.notifications import notify_staff_handoff
from app.services.specialty_routing import is_emergency

log = structlog.get_logger()

HISTORY_LIMIT = 30
MAX_TOOL_RESULT_CHARS = 6000
REMEMBERED_CHECKS = 3
UNAVAILABLE_REPLY = "I'm having trouble right now. A team member will follow up with you here."
HUMAN_REPLY = "A team member has this conversation and will reply here soon."
HANDOFF_NOTICE = "I've passed this to our team. A team member will reply here soon."
EMERGENCY_NOTICE = "If this is an emergency, call 112 or go to the nearest emergency room now."


@dataclass
class ChatResult:
    reply: str
    trace: list[dict[str, Any]] = field(default_factory=list)


class ChatOrchestrator:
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
        self.patient_email = patient_email
        self.db = db
        self.organization = organization
        self.config = config
        self.llm = llm
        self.embedder = embedder
        self.settings = settings
        self.conversations = ConversationRepository(db)

    async def handle(self, conversation: Conversation, text: str) -> ChatResult:
        """Store the customer's message, then answer it. The caller holds the conversation lock."""
        org_id = self.organization.id
        if conversation.status == ConversationStatus.RESOLVED:
            conversation.status = ConversationStatus.AI  # the customer came back
            conversation.handoff_reason = None
        await self.conversations.add_message(
            Message(
                organization_id=org_id,
                conversation_id=conversation.id,
                role=MessageRole.CUSTOMER,
                content=text,
            ),
            conversation,
        )
        await self.db.commit()  # the customer's words are kept even if everything below fails

        if conversation.status == ConversationStatus.HUMAN:
            return ChatResult(_with_emergency_notice(text, HUMAN_REPLY))

        result = await self._run(conversation, text)
        chose_handoff = any(t.get("tool") == "request_human_handoff" for t in result.trace)
        if chose_handoff and _needs_person(conversation) and "team" not in result.reply.lower():
            result.reply = f"{result.reply}\n\n{HANDOFF_NOTICE}".strip()
        result.reply = _with_emergency_notice(text, result.reply)
        await self.conversations.add_message(
            Message(
                organization_id=org_id,
                conversation_id=conversation.id,
                role=MessageRole.ASSISTANT,
                content=result.reply,
                tool_trace=result.trace or None,
            ),
            conversation,
        )
        await self.db.commit()
        if _needs_person(conversation):
            await notify_staff_handoff(self.db, self.organization, conversation)
        return result

    # ------------------------------------------------------------------------------ internals
    async def _run(self, conversation: Conversation, text: str) -> ChatResult:
        org_id = self.organization.id
        now = datetime.now(UTC)
        trace: list[dict[str, Any]] = []

        hits = await KnowledgeService(self.db, org_id, self.embedder).search(text, limit=3)
        system = build_system_prompt(
            organization=self.organization,
            config=self.config,
            hits=hits,
            now_local=now.astimezone(_tz(self.organization.timezone)),
            directory=await self._directory(conversation) + await self._earlier_facts(conversation),
        )
        history = await self._history(conversation)
        ctx = ToolContext(
            db=self.db,
            org_id=org_id,
            timezone=self.organization.timezone,
            conversation=conversation,
            embedder=self.embedder,
            now=now,
            customer_message_count=await self._customer_message_count(conversation),
            patient_email=self.patient_email,
            customer_text=text,
        )

        for _ in range(self.settings.chat_max_tool_rounds):
            try:
                async with asyncio.timeout(self.settings.llm_timeout_seconds + 5):
                    response = await self.llm.complete(
                        system=system,
                        messages=history,
                        tools=ALL_TOOL_SPECS,
                        max_tokens=self.settings.llm_max_tokens,
                    )
            except (LLMError, TimeoutError, Exception) as error:
                log.exception("llm_failed", conversation_id=str(conversation.id))
                trace.append({"event": "llm_unavailable", "error": type(error).__name__})
                return self._handoff(conversation, UNAVAILABLE_REASON, UNAVAILABLE_REPLY, trace)

            if response.stop == "refusal":
                trace.append({"event": "refusal"})
                return self._handoff(
                    conversation,
                    "The assistant declined to answer.",
                    self.config.fallback_message,
                    trace,
                )

            if response.stop != "tool_use" or not response.tool_calls:
                reply = response.text.strip() or self.config.fallback_message
                return ChatResult(reply, trace)

            history.append(
                LLMMessage(
                    role="assistant",
                    text=response.text,
                    tool_calls=response.tool_calls,
                    provider_data=response.provider_data,
                )
            )
            history.append(
                LLMMessage(
                    role="tool_results", tool_results=await self._execute(ctx, response, trace)
                )
            )

        trace.append({"event": "tool_rounds_exhausted"})
        return self._handoff(
            conversation,
            "The assistant could not finish the request.",
            self.config.fallback_message,
            trace,
        )

    async def _execute(
        self, ctx: ToolContext, response: LLMResponse, trace: list[dict[str, Any]]
    ) -> list[ToolResult]:
        results: list[ToolResult] = []
        for call in response.tool_calls:
            try:
                output, is_error = await run_tool(ctx, call.name, call.arguments)
            except Exception:
                log.exception("tool_crashed", tool=call.name)
                await self.db.rollback()
                output, is_error = (
                    {"error": "internal_error", "message": "That action failed."},
                    True,
                )
            payload = json.dumps(output, default=str)
            if len(payload) > MAX_TOOL_RESULT_CHARS:
                payload = payload[:MAX_TOOL_RESULT_CHARS] + '..."truncated"'
            trace.append(
                {
                    "tool": call.name,
                    "arguments": call.arguments,
                    "result": output,
                    "error": is_error,
                }
            )
            results.append(ToolResult(call.id, payload, is_error))
        return results

    def _handoff(
        self, conversation: Conversation, reason: str, reply: str, trace: list[dict[str, Any]]
    ) -> ChatResult:
        conversation.status = ConversationStatus.HUMAN
        conversation.handoff_reason = reason
        return ChatResult(reply, trace)

    async def _history(self, conversation: Conversation) -> list[LLMMessage]:
        rows = await self.conversations.messages(self.organization.id, conversation.id)
        messages = [
            LLMMessage(
                role="user" if m.role == MessageRole.CUSTOMER else "assistant",
                text=m.content if m.role != MessageRole.STAFF else f"[Team member] {m.content}",
            )
            for m in rows[-HISTORY_LIMIT:]
        ]
        while messages and messages[0].role != "user":
            messages.pop(0)  # the model needs the customer to speak first
        return messages

    async def _directory(self, conversation: Conversation) -> str:
        """The real ids the model needs. Only message text survives between turns, so without
        this a live model invents ids (and confirmation codes) it saw in an earlier turn."""
        org_id = self.organization.id
        services = [s for s in await ServiceRepository(self.db).list_all(org_id) if s.is_active]
        staff = [m for m in await StaffRepository(self.db).list_all(org_id) if m.is_active]
        offered = await StaffRepository(self.db).service_ids(org_id, [m.id for m in staff])
        qualifications = await StaffRepository(self.db).qualification_names(
            org_id, [m.id for m in staff]
        )
        specialties = {s.id: s for s in await MasterRepository(self.db).specialties_for(org_id)}
        names = {s.id: s.name for s in services}
        lines = ["Directory (copy ids exactly; never invent one):", "Services:"]
        lines += [
            f"- {_escape(s.name)}: {s.price_minor / 100:.2f} {s.currency}, "
            f"{s.duration_minutes} minutes; service_id {s.id}"
            for s in services
        ]
        lines.append("Branches (address and contact details):")
        for branch in await LocationRepository(self.db).list_active(org_id):
            details = [branch.address, branch.phone, branch.email]
            known_details = "; ".join(_escape(d) for d in details if d) or "not provided"
            lines.append(f"- {_escape(branch.name)}: {known_details}")
        lines.append("Staff:")
        used: dict[uuid.UUID, Specialty] = {}
        for m in staff:
            offers = ", ".join(_escape(names[i]) for i in offered[m.id] if i in names)
            title = f" ({_escape(m.title)})" if m.title else ""
            extra = ""
            specialty = specialties.get(m.specialty_id) if m.specialty_id else None
            if specialty is not None:
                used[specialty.id] = specialty
                extra += f"; specialty {_escape(specialty.name)}"
            if qualifications[m.id]:
                extra += f"; qualifications {_escape(', '.join(qualifications[m.id]))}"
            lines.append(
                f"- {_escape(m.name)}{title}: staff_id {m.id}; offers {offers or 'nothing'}{extra}"
            )
        if used:
            lines.append("Specialties of these doctors (how to talk, and what to ask once chosen):")
        for specialty in used.values():
            lines.append(f"- {_escape(specialty.name)}: specialty_id {specialty.id}")
            if specialty.wording_notes:
                lines.append(f"  Wording: {_escape(specialty.wording_notes)}")
            if specialty.intake_questions:
                questions = " | ".join(_escape(q) for q in specialty.intake_questions)
                lines.append(f"  Intake questions: {questions}")
        matched = (conversation.state.get("routing") or {}).get("specialty_id")
        if matched and uuid.UUID(matched) in specialties:
            name = _escape(specialties[uuid.UUID(matched)].name)
            lines.append(f"Matched specialty for this patient: {name} (specialty_id {matched})")
        if self.patient_email:
            known = await CustomerRepository(self.db).get_by_email(org_id, self.patient_email)
            name = f" ({_escape(known.name)})" if known else ""
            lines.append(
                f"Signed-in patient: {self.patient_email}{name}, email verified. Use this email "
                "for bookings; do not ask for it again. They may view and change their own "
                "appointments."
            )
        pending = conversation.state.get("pending")
        if pending:
            when = f" at {pending['start_at']}" if pending.get("start_at") else ""
            lines.append(
                f"Pending action waiting for the customer's clear yes: {pending['kind']}{when}, "
                f"confirmation_id {pending['id']}"
            )
        return "\n".join(lines) + "\n"

    async def _earlier_facts(self, conversation: Conversation) -> str:
        """What earlier turns really did. History holds only message text, so without this the
        model doubts times it did check, or calls a time it booked itself "unavailable"."""
        org_id = self.organization.id
        lines: list[str] = []
        rows = await self.conversations.messages(org_id, conversation.id)
        results = [
            (t["tool"], t["result"]) for m in rows for t in m.tool_trace or [] if not t.get("error")
        ]
        checks = [r for tool, r in results if tool == "check_availability"]
        listings = [r for tool, r in results if tool == "list_doctors_for_specialty"]
        if checks or listings:
            lines.append(
                "Availability you checked earlier in this chat (real results, so do not say you "
                "had not checked; a time may have been taken since):"
            )
        for check in checks[-REMEMBERED_CHECKS:]:
            times = ", ".join(a["local_time"] for a in check["available"]) or "nothing free"
            lines.append(f"- {_escape(check['service'])} on {check['date']}: {times}")
        for listing in listings[-1:]:
            for doctor in listing.get("doctors", []):
                slot = doctor["next_free_slot"]
                if slot:
                    lines.append(
                        f"- Next free for {_escape(doctor['name'])}: {slot['local_time']} "
                        f"for {_escape(slot['service'])} only"
                    )

        result = await self.db.execute(
            select(Appointment)
            .where(
                Appointment.organization_id == org_id,
                Appointment.conversation_id == conversation.id,
                Appointment.status == AppointmentStatus.CONFIRMED,
                Appointment.end_at > datetime.now(UTC),
            )
            .order_by(Appointment.start_at)
        )
        booked = list(result.scalars())
        if booked:
            lines.append(
                "Already booked in this chat (done and confirmed). If the customer repeats their "
                "yes or asks for one of these again, tell them it is booked; do not check or book "
                "it again, and do not call that time unavailable:"
            )
            zone = _tz(self.organization.timezone)
            service = AppointmentService(self.db, org_id, self.organization.timezone)
            for a in await service.present(booked):
                when = a.start_at.astimezone(zone).strftime("%a %d %b %Y, %I:%M %p")
                lines.append(f"- {_escape(a.service_name)} with {_escape(a.staff_name)} on {when}")
        return "".join(f"{line}\n" for line in lines)

    async def _customer_message_count(self, conversation: Conversation) -> int:
        result = await self.db.execute(
            select(func.count())
            .select_from(Message)
            .where(
                Message.organization_id == self.organization.id,
                Message.conversation_id == conversation.id,
                Message.role == MessageRole.CUSTOMER,
            )
        )
        return int(result.scalar_one())


def _with_emergency_notice(text: str, reply: str) -> str:
    """The server, not the model, makes sure an apparent emergency always hears about 112."""
    if is_emergency(text) and "112" not in reply:
        return f"{reply}\n\n{EMERGENCY_NOTICE}".strip()
    return reply


def _needs_person(conversation: Conversation) -> bool:
    """Read the status fresh: a tool may have handed the chat over during this turn."""
    return bool(conversation.status == ConversationStatus.HUMAN)


def _tz(name: str) -> Any:
    from zoneinfo import ZoneInfo

    return ZoneInfo(name)

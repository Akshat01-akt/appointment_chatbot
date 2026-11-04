import asyncio
import json
import uuid
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, Request, WebSocket, WebSocketDisconnect, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.providers.base import EmbeddingProvider, LLMProvider
from app.ai.providers.factory import get_embedding_provider, get_llm_provider
from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.core.permissions import Permission
from app.db.session import get_session
from app.dependencies.auth import TenantContext, require_permission
from app.integrations.speech.factory import get_speech
from app.integrations.telephony.provider import get_voice_provider
from app.models.location import Location
from app.models.voice import VoiceCall, VoiceLine
from app.repositories.conversations import ConversationRepository
from app.schemas.receptionist import MessageOut
from app.schemas.voice import CallDetail, CallList, CallOut, LineIn, LineOut, LinePatch
from app.services.voice import VoiceService
from app.services.voice_stream import StreamSession, exotel_authorized

router = APIRouter(prefix="/voice", tags=["voice"])

Read = Depends(require_permission(Permission.ORGANIZATION_READ))
Write = Depends(require_permission(Permission.ORGANIZATION_WRITE))
CallsRead = Depends(require_permission(Permission.CONVERSATIONS_READ))


@router.post("/webhook")
async def webhook(
    request: Request,
    db: AsyncSession = Depends(get_session),
    llm: LLMProvider = Depends(get_llm_provider),
    embedder: EmbeddingProvider = Depends(get_embedding_provider),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    """Called by the telephony vendor, not by a browser: proven by its signature, not a cookie."""
    provider = get_voice_provider()
    event = provider.parse({k.lower(): v for k, v in request.headers.items()}, await request.body())
    action = await VoiceService(db, settings, llm, embedder).handle(event)
    return provider.render(action)


MAX_SOCKET_MESSAGE = 300_000


@router.websocket("/exotel/stream")
async def exotel_stream(
    websocket: WebSocket,
    llm: LLMProvider = Depends(get_llm_provider),
    embedder: EmbeddingProvider = Depends(get_embedding_provider),
    settings: Settings = Depends(get_settings),
) -> None:
    """Exotel's Voicebot applet opens this once per call and streams the caller's audio."""
    if not exotel_authorized(websocket.headers.get("authorization")):
        await websocket.close(code=1008)
        return
    await websocket.accept()
    stt, tts = get_speech()
    session = StreamSession(websocket.send_json, settings, llm, embedder, stt, tts)
    try:
        async with asyncio.timeout(settings.voice_max_call_seconds):
            while True:
                text = await websocket.receive_text()
                if len(text) > MAX_SOCKET_MESSAGE:
                    break
                message = json.loads(text)
                if not isinstance(message, dict) or not await session.handle(message):
                    break
    except (WebSocketDisconnect, TimeoutError, ValueError, TypeError):
        pass  # the caller hung up, ran out of time, or sent nonsense: end the call either way
    finally:
        await session.finish()
        try:
            await websocket.close()
        except RuntimeError:
            pass  # already closed


async def _check_location(
    db: AsyncSession, ctx: TenantContext, location_id: uuid.UUID | None
) -> None:
    if location_id is None:
        return
    found = await db.scalar(
        select(Location.id).where(
            Location.organization_id == ctx.org_id, Location.id == location_id
        )
    )
    if found is None:
        raise AppError(404, "not_found", "Branch not found.")


async def _line(db: AsyncSession, ctx: TenantContext, line_id: uuid.UUID) -> VoiceLine:
    line = await db.scalar(
        select(VoiceLine).where(VoiceLine.organization_id == ctx.org_id, VoiceLine.id == line_id)
    )
    if line is None:
        raise AppError(404, "not_found", "Phone line not found.")
    return line


@router.get("/lines")
async def list_lines(
    ctx: TenantContext = Read, db: AsyncSession = Depends(get_session)
) -> list[LineOut]:
    rows = await db.scalars(
        select(VoiceLine)
        .where(VoiceLine.organization_id == ctx.org_id)
        .order_by(VoiceLine.created_at)
    )
    return [LineOut.model_validate(r) for r in rows]


@router.post("/lines", status_code=status.HTTP_201_CREATED)
async def add_line(
    data: LineIn, ctx: TenantContext = Write, db: AsyncSession = Depends(get_session)
) -> LineOut:
    await _check_location(db, ctx, data.location_id)
    line = VoiceLine(organization_id=ctx.org_id, **data.model_dump())
    db.add(line)
    try:
        await db.commit()
    except IntegrityError as error:
        await db.rollback()
        raise AppError(409, "number_in_use", "That number is already in use.") from error
    return LineOut.model_validate(line)


@router.patch("/lines/{line_id}")
async def update_line(
    line_id: uuid.UUID,
    data: LinePatch,
    ctx: TenantContext = Write,
    db: AsyncSession = Depends(get_session),
) -> LineOut:
    line = await _line(db, ctx, line_id)
    changes = data.model_dump(exclude_unset=True)
    await _check_location(db, ctx, changes.get("location_id"))
    for field, value in changes.items():
        setattr(line, field, value)
    await db.commit()
    return LineOut.model_validate(line)


@router.delete("/lines/{line_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_line(
    line_id: uuid.UUID, ctx: TenantContext = Write, db: AsyncSession = Depends(get_session)
) -> None:
    await db.delete(await _line(db, ctx, line_id))
    await db.commit()


def _call_out(call: VoiceCall) -> CallOut:
    return CallOut(
        id=call.id,
        conversation_id=call.conversation_id,
        caller_number=call.caller_hint,
        status=call.status,
        started_at=call.created_at,
        duration_seconds=call.duration_seconds,
    )


@router.get("/calls")
async def list_calls(
    ctx: TenantContext = CallsRead, db: AsyncSession = Depends(get_session)
) -> CallList:
    rows = await db.scalars(
        select(VoiceCall)
        .where(VoiceCall.organization_id == ctx.org_id)
        .order_by(VoiceCall.created_at.desc())
        .limit(200)
    )
    month_start = datetime.now(UTC).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    seconds = await db.scalars(
        select(VoiceCall.duration_seconds).where(
            VoiceCall.organization_id == ctx.org_id, VoiceCall.created_at >= month_start
        )
    )
    # Billed in started minutes, as phone carriers do.
    minutes = sum(-(-s // 60) for s in seconds)
    return CallList(calls=[_call_out(c) for c in rows], minutes_this_month=minutes)


@router.get("/calls/{call_id}")
async def call_detail(
    call_id: uuid.UUID, ctx: TenantContext = CallsRead, db: AsyncSession = Depends(get_session)
) -> CallDetail:
    call = await db.scalar(
        select(VoiceCall).where(VoiceCall.organization_id == ctx.org_id, VoiceCall.id == call_id)
    )
    if call is None:
        raise AppError(404, "not_found", "Call not found.")
    messages = await ConversationRepository(db).messages(ctx.org_id, call.conversation_id)
    return CallDetail(
        **_call_out(call).model_dump(), messages=[MessageOut.model_validate(m) for m in messages]
    )

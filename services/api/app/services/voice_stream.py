"""One phone call on Exotel's audio WebSocket.

Exotel sends the caller's audio and plays whatever audio we send back. This session finds the
caller's sentences (voice-activity detection), turns them into text (speech-to-text), lets the
existing `VoiceService` answer exactly as it does for any call, and speaks the answer
(text-to-speech). Everything else about a call (limits, notice, emergency, handoff, log) stays in
`VoiceService`; this file only moves audio.
"""

import asyncio
import base64
import binascii
import hmac
import time
from collections.abc import Awaitable, Callable
from typing import Any

import structlog

from app.ai.providers.base import EmbeddingProvider, LLMProvider
from app.core.config import Settings
from app.core.errors import AppError
from app.db.session import open_session
from app.integrations.speech.base import SpeechToText, TextToSpeech
from app.integrations.telephony.audio import playback_chunks
from app.integrations.telephony.provider import VoiceAction, VoiceEvent
from app.integrations.telephony.vad import make_endpointer
from app.services.voice import VoiceService

log = structlog.get_logger()

SAMPLE_RATES = (8000, 16000, 24000)
MAX_MEDIA_BYTES = 100_000  # Exotel never sends more than this in one frame
PENDING_UTTERANCES = 2  # more than this while we are still answering is dropped
PROBLEM = "Sorry, I had a problem. Please call again in a few minutes. Goodbye."

Send = Callable[[dict[str, Any]], Awaitable[None]]


def exotel_authorized(header: str | None) -> bool:
    """Exotel presents its API key and token as HTTP Basic auth when it opens the stream."""
    settings_key = _settings_pair()
    if not header or not all(settings_key) or not header.startswith("Basic "):
        return False
    try:
        decoded = base64.b64decode(header[6:], validate=True).decode()
    except (binascii.Error, UnicodeDecodeError):
        return False
    key, _, token = decoded.partition(":")
    ok_key = hmac.compare_digest(key.encode(), settings_key[0].encode())
    ok_token = hmac.compare_digest(token.encode(), settings_key[1].encode())
    return ok_key and ok_token


def _settings_pair() -> tuple[str, str]:
    from app.core.config import get_settings

    settings = get_settings()
    return settings.exotel_stream_key, settings.exotel_stream_token


class StreamSession:
    def __init__(
        self,
        send: Send,
        settings: Settings,
        llm: LLMProvider,
        embedder: EmbeddingProvider,
        stt: SpeechToText,
        tts: TextToSpeech,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.send = send
        self.settings = settings
        self.llm = llm
        self.embedder = embedder
        self.stt = stt
        self.tts = tts
        self.clock = clock
        self.stream_sid: str | None = None
        self.rate = 8000
        self.language = "en"
        self._call: tuple[str, str, str] | None = None  # call id, line number, caller number
        self._opened = False  # the clinic's call exists, so it must be ended
        self._ended = False
        self._closing = False
        self._started_at = 0.0
        self._playing_until = 0.0
        self._endpointer = make_endpointer(self.rate, self.settings)
        self._utterances: asyncio.Queue[bytes] = asyncio.Queue(maxsize=PENDING_UTTERANCES)
        self._worker: asyncio.Task[None] | None = None

    # ------------------------------------------------------------------------ incoming events
    async def handle(self, message: dict[str, Any]) -> bool:
        """Process one Exotel message. False means close the socket."""
        event = message.get("event")
        if event == "start":
            await self._start(message)
        elif event == "media":
            await self._media(message)
        elif event == "mark":
            name = (message.get("mark") or {}).get("name")
            return not (self._same_stream(message) and name == "end")
        elif event == "stop":
            if self._same_stream(message):
                await self._end()
                return False
        return True

    def _same_stream(self, message: dict[str, Any]) -> bool:
        return self.stream_sid is not None and message.get("stream_sid") == self.stream_sid

    async def _start(self, message: dict[str, Any]) -> None:
        if self.stream_sid is not None:
            return  # one call per socket
        info = message.get("start") or {}
        self.stream_sid = str(message.get("stream_sid") or info.get("stream_sid") or "")[:100]
        rate = _int((info.get("media_format") or {}).get("sample_rate"), 8000)
        self.rate = rate if rate in SAMPLE_RATES else 8000
        self._endpointer = make_endpointer(self.rate, self.settings)
        self._call = (
            str(info.get("call_sid", ""))[:100],
            str(info.get("to", ""))[:20],
            str(info.get("from", ""))[:20],
        )
        self._started_at = self.clock()
        self._worker = asyncio.create_task(self._listen())
        action = await self._ask("start")
        self._opened = action is not None and not action.hangup
        if action is not None:
            await self._speak(action)

    async def _media(self, message: dict[str, Any]) -> None:
        if not self._same_stream(message) or self._closing:
            return
        try:
            pcm = base64.b64decode((message.get("media") or {}).get("payload", ""), validate=True)
        except (binascii.Error, ValueError, TypeError):
            return
        if not pcm or len(pcm) > MAX_MEDIA_BYTES:
            return
        utterances = self._endpointer.feed(pcm)
        if self.clock() < self._playing_until and self._endpointer.in_speech:
            self._playing_until = 0.0  # the caller is talking over us: stop the queued audio
            await self.send({"event": "clear", "stream_sid": self.stream_sid})
        for utterance in utterances:
            try:
                self._utterances.put_nowait(utterance)
            except asyncio.QueueFull:
                log.warning("voice_utterance_dropped")

    # ----------------------------------------------------------------------------- answering
    async def _listen(self) -> None:
        """Answer one sentence at a time, in order."""
        while True:
            audio = await self._utterances.get()
            try:
                if not self._closing:
                    await self._answer(audio)
            except Exception:
                log.exception("voice_turn_failed")
                self._closing = True
                await self._speak(VoiceAction(PROBLEM, hangup=True, language=self.language))
            finally:
                self._utterances.task_done()

    async def _answer(self, audio: bytes) -> None:
        text = await asyncio.to_thread(self.stt.transcribe, audio, self.rate, self.language)
        action = await self._ask("speech", text)
        if action is not None:
            await self._speak(action)

    async def _ask(self, kind: str, text: str = "", seconds: int = 0) -> VoiceAction | None:
        if self._call is None:
            return None
        call_id, to, caller = self._call
        event = VoiceEvent(kind, call_id, to, caller, text, seconds)  # type: ignore[arg-type]
        try:
            async with open_session() as db:
                action = await VoiceService(db, self.settings, self.llm, self.embedder).handle(
                    event
                )
        except AppError:
            self._closing = True
            return VoiceAction("", hangup=True, listen=False)
        self.language = action.language
        return action

    async def _speak(self, action: VoiceAction) -> None:
        leaving = action.hangup or action.transfer_to is not None
        pcm = b""
        if action.say:
            try:
                pcm = await asyncio.to_thread(
                    self.tts.synthesize, action.say, action.language, self.rate
                )
            except Exception:
                log.exception("voice_speech_failed")
                leaving = True  # a caller who hears nothing cannot be helped: end the call
            for chunk in playback_chunks(pcm):
                await self.send(
                    {
                        "event": "media",
                        "stream_sid": self.stream_sid,
                        "media": {"payload": base64.b64encode(chunk).decode()},
                    }
                )
            base = max(self._playing_until, self.clock())
            self._playing_until = base + len(pcm) / (self.rate * 2)
        if leaving:
            self._closing = True
        await self.send(
            {
                "event": "mark",
                "stream_sid": self.stream_sid,
                "mark": {"name": "end" if leaving else "turn"},
            }
        )

    # ---------------------------------------------------------------------------------- end
    async def idle(self) -> None:
        """Wait until every sentence heard so far has been answered."""
        await self._utterances.join()

    async def _end(self) -> None:
        if self._ended or not self._opened:
            self._ended = True
            return
        self._ended = True
        await self._ask("end", seconds=int(self.clock() - self._started_at))

    async def finish(self) -> None:
        """The socket is gone: stop answering and close the clinic's call record."""
        if self._worker is not None:
            self._worker.cancel()
        await self._end()


def _int(value: object, default: int) -> int:
    try:
        return int(str(value))
    except ValueError:
        return default

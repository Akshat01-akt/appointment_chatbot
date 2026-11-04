"""The seam between a telephony vendor and the receptionist.

A vendor posts call events to one webhook and speaks whatever we answer. Everything vendor
specific (signature check, field names, reply format) lives in an adapter; the rest of the app
only sees `VoiceEvent` in and `VoiceAction` out. Speech-to-text and text-to-speech are the
vendor's job, so events carry text. Only the mock adapter exists until a vendor is chosen.
"""

import hashlib
import hmac
import json
from dataclasses import dataclass
from typing import Any, Literal, Protocol

from app.core.config import get_settings
from app.core.errors import AppError


@dataclass(frozen=True)
class VoiceEvent:
    kind: Literal["start", "speech", "end"]
    call_id: str
    to_number: str
    from_number: str
    text: str = ""
    duration_seconds: int = 0


@dataclass(frozen=True)
class VoiceAction:
    say: str = ""
    listen: bool = True
    hangup: bool = False
    transfer_to: str | None = None
    language: str = "en"  # what the caller speaks, from the clinic's phone line


class VoiceProvider(Protocol):
    def parse(self, headers: dict[str, str], body: bytes) -> VoiceEvent:
        """Check the vendor's signature and read the event. Raises AppError(401) if forged."""
        ...

    def render(self, action: VoiceAction) -> dict[str, Any]: ...


class MockVoiceProvider:
    """JSON events signed with HMAC-SHA256 of the body in `X-Voice-Signature`."""

    def parse(self, headers: dict[str, str], body: bytes) -> VoiceEvent:
        secret = get_settings().voice_webhook_secret
        given = headers.get("x-voice-signature", "")
        expected = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
        if not secret or not hmac.compare_digest(given, expected):
            raise AppError(401, "invalid_signature", "Invalid signature.")
        try:
            data = json.loads(body)
            kind = data["event"]
            if kind not in ("start", "speech", "end"):
                raise ValueError(kind)
            return VoiceEvent(
                kind=kind,
                call_id=str(data["call_id"])[:100],
                to_number=str(data["to"])[:20],
                from_number=str(data.get("from", ""))[:20],
                text=str(data.get("text", "")),
                duration_seconds=max(0, min(int(data.get("duration_seconds", 0)), 4 * 3600)),
            )
        except (ValueError, KeyError, TypeError) as error:
            raise AppError(422, "invalid_event", "Unreadable call event.") from error

    def render(self, action: VoiceAction) -> dict[str, Any]:
        return {
            "say": action.say,
            "listen": action.listen and not action.hangup and action.transfer_to is None,
            "hangup": action.hangup,
            "transfer_to": action.transfer_to,
        }


def get_voice_provider() -> VoiceProvider:
    return MockVoiceProvider()

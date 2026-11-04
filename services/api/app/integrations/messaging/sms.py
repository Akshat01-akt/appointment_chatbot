"""Text messages through TextBee (https://textbee.dev), where an Android phone is the gateway.

Best effort, like email: callers must never let a text problem undo a booking. The free plan
is small, so `reserve_sms` keeps a shared daily and monthly count and refuses to go past it.
"""

import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from functools import lru_cache
from typing import Protocol
from urllib.parse import quote

import httpx
from redis.asyncio import Redis

from app.core.config import Settings, get_settings


class SmsError(RuntimeError):
    pass


@dataclass
class SmsMessage:
    to: str  # E.164, e.g. +919876543210
    body: str


class SmsSender(Protocol):
    async def send(self, message: SmsMessage) -> None: ...


@dataclass
class InMemorySmsSender:
    """Records texts instead of sending them. Used by automated tests."""

    outbox: list[SmsMessage] = field(default_factory=list)

    async def send(self, message: SmsMessage) -> None:
        self.outbox.append(message)


class TextBeeSender:
    def __init__(
        self, settings: Settings | None = None, client: httpx.AsyncClient | None = None
    ) -> None:
        settings = settings or get_settings()
        if settings.textbee_api_key is None:
            raise SmsError("TextBee needs an API key.")
        self._key = settings.textbee_api_key.get_secret_value()
        base = settings.textbee_base_url.rstrip("/")
        device = settings.textbee_device_id
        self._url = (
            f"{base}/gateway/devices/{quote(device, safe='')}/send-sms"
            if device
            else f"{base}/gateway/send-sms"
        )
        self._client = client or httpx.AsyncClient(timeout=15)

    async def send(self, message: SmsMessage) -> None:
        try:
            response = await self._client.post(
                self._url,
                headers={"x-api-key": self._key},
                json={"recipients": [message.to], "message": message.body},
            )
            response.raise_for_status()
        except httpx.HTTPError as error:
            # Only the kind of failure: the request carries the API key and the patient's number.
            raise SmsError(f"TextBee failed: {type(error).__name__}") from error


@lru_cache
def get_sms_sender() -> SmsSender | None:
    settings = get_settings()
    if settings.sms_backend == "memory":
        return InMemorySmsSender()
    if settings.sms_backend == "textbee":
        return TextBeeSender(settings)
    return None


def normalize_phone(raw: str | None) -> str | None:
    """A phone number as E.164, or None when it is not one we can text.

    Bare Indian numbers (10 digits, or with a leading 0 or 91) get +91; other countries must
    already start with +.
    """
    if not raw:
        return None
    cleaned = re.sub(r"[\s\-().]", "", raw)
    indian = r"[6-9]\d{9}"
    if cleaned.startswith("+"):
        if cleaned.startswith("+91"):
            return cleaned if re.fullmatch(rf"\+91{indian}", cleaned) else None
        return cleaned if re.fullmatch(r"\+[1-9]\d{7,14}", cleaned) else None
    for pattern in (rf"({indian})", rf"0({indian})", rf"91({indian})"):
        match = re.fullmatch(pattern, cleaned)
        if match:
            return "+91" + match.group(1)
    return None


async def reserve_sms(settings: Settings | None = None) -> bool:
    """Count one text against today's and this month's allowance. False when either is used up."""
    settings = settings or get_settings()
    now = datetime.now(UTC)
    day, month = f"sms:day:{now:%Y%m%d}", f"sms:month:{now:%Y%m}"
    redis = Redis.from_url(str(settings.redis_url))
    try:
        if await redis.incr(day) > settings.sms_daily_limit:
            await redis.decr(day)
            return False
        if await redis.incr(month) > settings.sms_monthly_limit:
            await redis.decr(month)
            await redis.decr(day)
            return False
        await redis.expire(day, 2 * 86_400)
        await redis.expire(month, 35 * 86_400)
        return True
    finally:
        await redis.aclose()

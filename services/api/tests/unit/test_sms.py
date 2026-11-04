import json

import httpx
import pytest
from redis.asyncio import Redis

from app.core.config import Settings, get_settings
from app.integrations.messaging.sms import (
    SmsError,
    SmsMessage,
    TextBeeSender,
    normalize_phone,
    reserve_sms,
)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("98765 43210", "+919876543210"),
        ("+91 98765-43210", "+919876543210"),
        ("09876543210", "+919876543210"),
        ("919876543210", "+919876543210"),
        ("+1 (415) 555-2671", "+14155552671"),
        ("12345", None),
        ("5876543210", None),  # an Indian mobile starts with 6-9
        ("call me", None),
        ("", None),
        (None, None),
    ],
)
def test_phone_numbers_become_e164_or_nothing(raw: str | None, expected: str | None) -> None:
    assert normalize_phone(raw) == expected


def sender(handler: object, **settings: object) -> TextBeeSender:
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))  # type: ignore[arg-type]
    return TextBeeSender(Settings(textbee_api_key="key-123", **settings), client=client)  # type: ignore[arg-type]


async def test_a_message_is_posted_to_textbee_with_the_key() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"data": {"success": True}})

    await sender(handler).send(SmsMessage(to="+919876543210", body="Hello"))
    [request] = seen
    assert request.method == "POST"
    assert str(request.url) == "https://api.textbee.dev/api/v1/gateway/send-sms"
    assert request.headers["x-api-key"] == "key-123"
    assert json.loads(request.content) == {"recipients": ["+919876543210"], "message": "Hello"}


async def test_a_device_id_selects_that_phone() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(201, json={})

    await sender(handler, textbee_device_id="dev-9").send(SmsMessage(to="+919876543210", body="x"))
    assert seen[0].url.path == "/api/v1/gateway/devices/dev-9/send-sms"


async def test_any_failure_is_one_clear_error_that_hides_the_key() -> None:
    def down(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused")

    for handler in (lambda r: httpx.Response(401), lambda r: httpx.Response(500), down):
        with pytest.raises(SmsError) as error:
            await sender(handler).send(SmsMessage(to="+919876543210", body="x"))
        assert "key-123" not in str(error.value)


async def test_the_free_plan_limits_stop_sending(clean_state: None) -> None:
    settings = Settings(sms_daily_limit=2, sms_monthly_limit=3)
    assert [await reserve_sms(settings) for _ in range(3)] == [True, True, False]  # day is full
    redis = Redis.from_url(str(get_settings().redis_url))
    async for key in redis.scan_iter("sms:day:*"):
        await redis.delete(key)  # a new day
    await redis.aclose()
    assert [await reserve_sms(settings) for _ in range(2)] == [True, False]  # month is full

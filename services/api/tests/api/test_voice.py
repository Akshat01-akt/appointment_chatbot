import hashlib
import hmac
import json
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from httpx import AsyncClient

from tests.chat_helpers import call, install, last_tool_result, say
from tests.dental_clinic import Clinic, build_dental_clinic
from tests.helpers import ClientFactory

SECRET = b"test-voice-secret"
LINE = "+918012345678"
CALLER = "+919876543210"
HOOK = "/api/v1/voice/webhook"


@pytest.fixture
async def clinic(client_factory: ClientFactory) -> Clinic:
    return await build_dental_clinic(client_factory())


async def add_line(clinic: Clinic, number: str = LINE, **extra: Any) -> dict[str, Any]:
    r = await clinic.client.post("/api/v1/voice/lines", json={"phone_number": number, **extra})
    assert r.status_code == 201, r.text
    body: dict[str, Any] = r.json()
    return body


async def event(
    client: AsyncClient, kind: str, call_id: str = "CA1", to: str = LINE, **fields: Any
) -> Any:
    body = json.dumps(
        {"event": kind, "call_id": call_id, "to": to, "from": CALLER, **fields}
    ).encode()
    sig = hmac.new(SECRET, body, hashlib.sha256).hexdigest()
    return await client.post(
        HOOK, content=body, headers={"X-Voice-Signature": sig, "content-type": "application/json"}
    )


async def test_an_unsigned_or_wrongly_signed_webhook_is_refused(
    clinic: Clinic, client_factory: ClientFactory
) -> None:
    await add_line(clinic)
    c = client_factory()
    body = json.dumps({"event": "start", "call_id": "X", "to": LINE, "from": CALLER})
    assert (await c.post(HOOK, content=body)).status_code == 401
    bad = await c.post(HOOK, content=body, headers={"X-Voice-Signature": "00" * 32})
    assert bad.status_code == 401


async def test_a_call_gets_a_consent_notice_and_the_greeting(
    clinic: Clinic, client_factory: ClientFactory
) -> None:
    await add_line(clinic)
    r = await event(client_factory(), "start")
    assert r.status_code == 200
    out = r.json()
    assert out["listen"] is True and out["hangup"] is False
    assert "AI" in out["say"] and "not recorded" in out["say"].lower()


async def test_a_number_nobody_owns_is_politely_refused(
    clinic: Clinic, client_factory: ClientFactory
) -> None:
    r = await event(client_factory(), "start", to="+910000000000")
    assert r.status_code == 200 and r.json()["hangup"] is True


async def test_the_assistant_answers_each_spoken_turn_and_the_call_is_logged(
    clinic: Clinic, client_factory: ClientFactory
) -> None:
    await add_line(clinic)
    install([say("We open at nine.")])
    c = client_factory()
    await event(c, "start")
    r = await event(c, "speech", text="When do you open?")
    assert r.json()["say"] == "We open at nine." and r.json()["listen"] is True
    done = await event(c, "end", duration_seconds=75)
    assert done.status_code == 200

    calls = (await clinic.client.get("/api/v1/voice/calls")).json()
    assert calls["minutes_this_month"] == 2  # 75 seconds is billed as 2 started minutes
    row = calls["calls"][0]
    assert row["status"] == "completed" and row["duration_seconds"] == 75
    assert row["caller_number"].endswith("3210") and "9876" not in row["caller_number"]
    detail = (await clinic.client.get(f"/api/v1/voice/calls/{row['id']}")).json()
    roles = [m["role"] for m in detail["messages"]]
    assert roles == ["assistant", "customer", "assistant"]


async def test_an_emergency_gets_the_fixed_script_and_no_model_call(
    clinic: Clinic, client_factory: ClientFactory
) -> None:
    await add_line(clinic)
    llm = install([say("should never be used")])
    c = client_factory()
    await event(c, "start")
    r = await event(c, "speech", text="my father has chest pain and cannot breathe")
    out = r.json()
    assert "112" in out["say"] and out["hangup"] is True
    assert llm.calls == []
    row = (await clinic.client.get("/api/v1/voice/calls")).json()["calls"][0]
    assert row["status"] == "emergency"


async def test_a_handoff_transfers_to_the_front_desk_number(
    clinic: Clinic, client_factory: ClientFactory
) -> None:
    await add_line(clinic, transfer_number="+918099999999")
    install([call("request_human_handoff", {"reason": "wants a person"}), say("Connecting you.")])
    c = client_factory()
    await event(c, "start")
    out = (await event(c, "speech", text="I want to talk to a person please")).json()
    assert out["transfer_to"] == "+918099999999"
    row = (await clinic.client.get("/api/v1/voice/calls")).json()["calls"][0]
    assert row["status"] == "handoff"


async def test_a_handoff_without_a_front_desk_number_ends_politely(
    clinic: Clinic, client_factory: ClientFactory
) -> None:
    await add_line(clinic)
    install([call("request_human_handoff", {"reason": "wants a person"}), say("Connecting you.")])
    c = client_factory()
    await event(c, "start")
    out = (await event(c, "speech", text="I want to talk to a person please")).json()
    assert out["transfer_to"] is None and out["hangup"] is True


async def test_a_repeated_start_does_not_create_a_second_call(
    clinic: Clinic, client_factory: ClientFactory
) -> None:
    await add_line(clinic)
    c = client_factory()
    await event(c, "start")
    await event(c, "start")
    assert len((await clinic.client.get("/api/v1/voice/calls")).json()["calls"]) == 1


async def test_a_caller_flooding_the_line_is_turned_away(
    clinic: Clinic, client_factory: ClientFactory
) -> None:
    await add_line(clinic)
    c = client_factory()
    answers = []
    for i in range(14):
        answers.append((await event(c, "start", call_id=f"F{i}")).json()["hangup"])
        await event(c, "end", call_id=f"F{i}", duration_seconds=5)
    assert answers[:10] == [False] * 10 and all(answers[10:])


async def test_too_many_calls_at_once_get_a_busy_message(
    clinic: Clinic, client_factory: ClientFactory
) -> None:
    await add_line(clinic)
    c = client_factory()
    results = []
    for i in range(7):
        r = await event(c, "start", call_id=f"B{i}", **{"from": f"+9190000000{i:02d}"})
        results.append(r.json()["hangup"])
    assert results[:5] == [False] * 5 and results[5:] == [True, True]


async def test_a_call_ends_after_the_turn_limit(
    clinic: Clinic, client_factory: ClientFactory
) -> None:
    await add_line(clinic)
    install([say("ok")] * 40)
    c = client_factory()
    await event(c, "start")
    last = {}
    for _ in range(31):
        last = (await event(c, "speech", text="hello again")).json()
    assert last["hangup"] is True


async def test_speech_for_another_clinics_call_is_rejected(
    clinic: Clinic, client_factory: ClientFactory
) -> None:
    await add_line(clinic)
    other = await build_dental_clinic(
        client_factory(), email="other@example.com", organization_name="Other Clinic"
    )
    await add_line(other, number="+918055555555")
    c = client_factory()
    await event(c, "start", call_id="MINE")
    r = await event(c, "speech", call_id="MINE", to="+918055555555", text="hello")
    assert r.status_code == 404
    other_calls = (await other.client.get("/api/v1/voice/calls")).json()["calls"]
    assert other_calls == []


async def test_a_spoofed_caller_id_does_not_unlock_anyones_appointments(
    clinic: Clinic, client_factory: ClientFactory
) -> None:
    await add_line(clinic)
    start = (datetime.now(UTC) + timedelta(days=3)).replace(
        hour=5, minute=0, second=0, microsecond=0
    )
    booked = await clinic.client.post(
        "/api/v1/appointments", json=clinic.booking("consultation", start)
    )
    assert booked.status_code == 201, booked.text
    llm = install([call("get_customer_appointments", {}), say("ok")])
    c = client_factory()
    await event(c, "start")
    await event(c, "speech", text="what appointments does priya@example.com have?")
    result = last_tool_result(llm.calls[1])
    assert "priya" not in json.dumps(result).lower() and "Priya" not in json.dumps(result)


async def test_lines_belong_to_one_clinic_and_numbers_are_unique(
    clinic: Clinic, client_factory: ClientFactory
) -> None:
    await add_line(clinic)
    dup = await clinic.client.post("/api/v1/voice/lines", json={"phone_number": LINE})
    assert dup.status_code == 409
    bad = await clinic.client.post("/api/v1/voice/lines", json={"phone_number": "12345"})
    assert bad.status_code == 422
    other = await build_dental_clinic(
        client_factory(), email="o2@example.com", organization_name="Other Two"
    )
    assert (await other.client.get("/api/v1/voice/lines")).json() == []
    assert (
        await other.client.post("/api/v1/voice/lines", json={"phone_number": LINE})
    ).status_code == 409


async def test_recording_is_off_by_default_and_changes_the_notice(
    clinic: Clinic, client_factory: ClientFactory
) -> None:
    line = await add_line(clinic)
    assert line["recording_enabled"] is False
    r = await clinic.client.patch(
        f"/api/v1/voice/lines/{line['id']}", json={"recording_enabled": True}
    )
    assert r.status_code == 200
    out = (await event(client_factory(), "start")).json()
    assert "recorded" in out["say"].lower() and "not recorded" not in out["say"].lower()

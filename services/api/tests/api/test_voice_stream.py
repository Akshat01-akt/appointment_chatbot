import base64
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.ai.providers.factory import get_embedding_provider
from app.core.config import get_settings
from app.integrations.speech.fake import ScriptedSTT, ToneTTS
from app.integrations.telephony.audio import silence, tone
from app.main import create_app
from app.services.voice_stream import StreamSession, exotel_authorized
from tests.chat_helpers import call, install, say
from tests.dental_clinic import Clinic, build_dental_clinic
from tests.helpers import ClientFactory

LINE = "+918012345678"
RATE = 8000


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


class Wire:
    """Stands in for the WebSocket: records what the server sends to Exotel."""

    def __init__(self) -> None:
        self.sent: list[dict[str, Any]] = []

    async def __call__(self, message: dict[str, Any]) -> None:
        self.sent.append(message)

    def kinds(self) -> list[str]:
        return [m["event"] for m in self.sent]

    def audio(self) -> bytes:
        return b"".join(
            base64.b64decode(m["media"]["payload"]) for m in self.sent if m["event"] == "media"
        )


@pytest.fixture
async def clinic(client_factory: ClientFactory) -> Clinic:
    c = await build_dental_clinic(client_factory())
    r = await c.client.post("/api/v1/voice/lines", json={"phone_number": LINE})
    assert r.status_code == 201, r.text
    return c


def make(
    stt: ScriptedSTT | None = None, clock: Clock | None = None, wire: Wire | None = None
) -> tuple[StreamSession, Wire, ScriptedSTT, ToneTTS, Clock]:
    wire, stt, tts, clock = wire or Wire(), stt or ScriptedSTT([]), ToneTTS(), clock or Clock()
    from app.ai.providers.factory import get_llm_provider

    session = StreamSession(
        wire, get_settings(), get_llm_provider(), get_embedding_provider(), stt, tts, clock
    )
    return session, wire, stt, tts, clock


def start_msg(call_sid: str = "CS1", to: str = LINE, rate: str = "8000") -> dict[str, Any]:
    return {
        "event": "start",
        "stream_sid": "SS1",
        "start": {
            "stream_sid": "SS1",
            "call_sid": call_sid,
            "from": "+919876543210",
            "to": to,
            "custom_parameters": {},
            "media_format": {"encoding": "raw", "sample_rate": rate, "bit_rate": "128"},
        },
    }


def media(pcm: bytes) -> dict[str, Any]:
    return {
        "event": "media",
        "stream_sid": "SS1",
        "media": {"chunk": 1, "timestamp": "0", "payload": base64.b64encode(pcm).decode()},
    }


async def talk(session: StreamSession, ms: int = 1000) -> None:
    """The caller says something, then pauses."""
    for _ in range(ms // 100):
        await session.handle(media(tone(100, RATE)))
    for _ in range(10):
        await session.handle(media(silence(100, RATE)))
    await session.idle()


async def calls(clinic: Clinic) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = (await clinic.client.get("/api/v1/voice/calls")).json()["calls"]
    return rows


async def test_a_started_call_plays_the_notice_in_exotels_audio_format(clinic: Clinic) -> None:
    session, wire, _, tts, _ = make()
    assert await session.handle({"event": "connected"}) is True
    assert await session.handle(start_msg()) is True
    await session.idle()
    assert "AI assistant" in tts.spoken[0]
    audio = [m for m in wire.sent if m["event"] == "media"]
    assert audio and all(m["stream_sid"] == "SS1" for m in audio)
    sizes = [len(base64.b64decode(m["media"]["payload"])) for m in audio]
    assert all(s % 320 == 0 and 3200 <= s <= 100_000 for s in sizes)
    assert (await calls(clinic))[0]["status"] == "in_progress"


async def test_what_the_caller_says_is_answered_aloud_and_logged(clinic: Clinic) -> None:
    install([say("We open at nine.")])
    session, wire, stt, tts, _ = make(ScriptedSTT(["When do you open?"]))
    await session.handle(start_msg())
    await session.idle()
    await talk(session)
    assert tts.spoken[-1] == "We open at nine."
    assert stt.heard[0][1] == RATE  # the audio reached the speech-to-text at the call's rate
    detail = (
        await clinic.client.get(f"/api/v1/voice/calls/{(await calls(clinic))[0]['id']}")
    ).json()
    assert [m["role"] for m in detail["messages"]] == ["assistant", "customer", "assistant"]
    assert detail["messages"][1]["content"] == "When do you open?"


async def test_noise_that_is_not_words_asks_the_caller_to_repeat(clinic: Clinic) -> None:
    llm = install([say("should not be used")])
    session, _, _, tts, _ = make(ScriptedSTT([""]))
    await session.handle(start_msg())
    await talk(session)
    assert "say it again" in tts.spoken[-1] and llm.calls == []


async def test_the_caller_talking_over_the_assistant_clears_the_queued_audio(
    clinic: Clinic,
) -> None:
    session, wire, _, _, clock = make(ScriptedSTT(["hello"]))
    await session.handle(start_msg())
    await session.idle()
    wire.sent.clear()
    clock.now += 0.1  # the opening is still playing
    for _ in range(4):
        await session.handle(media(tone(100, RATE)))
    assert "clear" in wire.kinds() and wire.sent[0]["stream_sid"] == "SS1"


async def test_speech_after_the_audio_finished_is_not_a_barge_in(clinic: Clinic) -> None:
    session, wire, _, _, clock = make(ScriptedSTT(["hello"]))
    install([say("ok")])
    await session.handle(start_msg())
    await session.idle()
    clock.now += 600  # long after any audio ended
    wire.sent.clear()
    for _ in range(4):
        await session.handle(media(tone(100, RATE)))
    assert "clear" not in wire.kinds()


async def test_an_emergency_is_spoken_then_the_stream_is_closed(clinic: Clinic) -> None:
    llm = install([say("never")])
    session, wire, _, tts, _ = make(ScriptedSTT(["my father has chest pain"]))
    await session.handle(start_msg())
    await talk(session)
    assert "112" in tts.spoken[-1] and llm.calls == []
    ends = [m for m in wire.sent if m["event"] == "mark" and m["mark"]["name"] == "end"]
    assert len(ends) == 1
    assert (
        await session.handle({"event": "mark", "stream_sid": "SS1", "mark": {"name": "turn"}})
        is True
    )
    assert (
        await session.handle({"event": "mark", "stream_sid": "SS1", "mark": {"name": "end"}})
        is False
    )
    assert (await calls(clinic))[0]["status"] == "emergency"


async def test_a_handoff_is_spoken_then_the_stream_is_closed(clinic: Clinic) -> None:
    install([call("request_human_handoff", {"reason": "wants a person"}), say("Passing you on.")])
    session, wire, _, tts, _ = make(ScriptedSTT(["let me talk to someone"]))
    await session.handle(start_msg())
    await talk(session)
    assert "Passing you on." in tts.spoken[-1]
    assert (await calls(clinic))[0]["status"] == "handoff"
    assert any(m["event"] == "mark" and m["mark"]["name"] == "end" for m in wire.sent)


async def test_hanging_up_ends_the_call_with_its_length(clinic: Clinic) -> None:
    session, _, _, _, clock = make()
    await session.handle(start_msg())
    clock.now += 75
    assert (
        await session.handle(
            {"event": "stop", "stream_sid": "SS1", "stop": {"reason": "callended"}}
        )
        is False
    )
    row = (await calls(clinic))[0]
    assert row["status"] == "completed" and row["duration_seconds"] == 75


async def test_a_dropped_socket_still_ends_the_call(clinic: Clinic) -> None:
    session, _, _, _, clock = make()
    await session.handle(start_msg())
    clock.now += 20
    await session.finish()
    row = (await calls(clinic))[0]
    assert row["status"] == "completed" and row["duration_seconds"] == 20


async def test_a_number_nobody_owns_is_refused_aloud_and_closed(clinic: Clinic) -> None:
    session, wire, _, tts, _ = make()
    await session.handle(start_msg(to="+910000000000"))
    await session.idle()
    assert "not available" in tts.spoken[0]
    assert any(m["event"] == "mark" and m["mark"]["name"] == "end" for m in wire.sent)


async def test_audio_before_start_or_for_another_stream_is_ignored(clinic: Clinic) -> None:
    session, wire, stt, _, _ = make(ScriptedSTT(["x"]))
    assert await session.handle(media(tone(100, RATE))) is True  # no start yet
    await session.handle(start_msg())
    await session.idle()
    other = media(tone(100, RATE))
    other["stream_sid"] = "SOMEONE-ELSE"
    for _ in range(20):
        await session.handle(other)
    quiet = media(silence(100, RATE))
    quiet["stream_sid"] = "SOMEONE-ELSE"
    for _ in range(10):
        await session.handle(quiet)
    await session.idle()
    assert stt.heard == []


async def test_broken_audio_is_ignored(clinic: Clinic) -> None:
    session, _, stt, _, _ = make(ScriptedSTT(["x"]))
    await session.handle(start_msg())
    bad = media(b"")
    bad["media"]["payload"] = "!!!not base64!!!"
    assert await session.handle(bad) is True
    assert await session.handle(media(tone(6250, RATE))) is True  # 100 KB: allowed, the limit
    assert await session.handle(media(tone(12500, RATE))) is True  # 200 KB: dropped
    for _ in range(10):
        await session.handle(media(silence(100, RATE)))
    await session.idle()
    assert len(stt.heard) == 1 and stt.heard[0][0] < 150_000  # only the allowed frame was heard


async def test_the_clinics_language_is_used_for_listening_and_speaking(clinic: Clinic) -> None:
    line = (await clinic.client.get("/api/v1/voice/lines")).json()[0]
    r = await clinic.client.patch(f"/api/v1/voice/lines/{line['id']}", json={"language": "hi"})
    assert r.status_code == 200 and r.json()["language"] == "hi"
    install([say("जी हाँ")])
    session, _, stt, tts, _ = make(ScriptedSTT(["आप कब खुलते हैं"]))
    await session.handle(start_msg())
    await talk(session)
    assert tts.languages[0] == "hi" and stt.heard[0][2] == "hi"


async def test_an_unsupported_language_is_refused(clinic: Clinic) -> None:
    line = (await clinic.client.get("/api/v1/voice/lines")).json()[0]
    r = await clinic.client.patch(f"/api/v1/voice/lines/{line['id']}", json={"language": "xx"})
    assert r.status_code == 422


# ----------------------------------------------------------------------------- authentication
def basic(user: str, password: str) -> str:
    return "Basic " + base64.b64encode(f"{user}:{password}".encode()).decode()


def test_only_the_configured_exotel_key_and_token_are_accepted() -> None:
    good = basic("exotel-key", "exotel-token")
    assert exotel_authorized(good) is True
    for bad in (
        None,
        "",
        "Basic",
        basic("exotel-key", "wrong"),
        basic("wrong", "exotel-token"),
        "Bearer x",
    ):
        assert exotel_authorized(bad) is False


def test_the_stream_endpoint_refuses_callers_without_the_key() -> None:
    client = TestClient(create_app())
    from starlette.websockets import WebSocketDisconnect

    for headers in ({}, {"Authorization": basic("a", "b")}):
        with (
            pytest.raises(WebSocketDisconnect),
            client.websocket_connect("/api/v1/voice/exotel/stream", headers=headers),
        ):
            pass


class BrokenTTS:
    def synthesize(self, text: str, language: str, sample_rate: int) -> bytes:
        raise RuntimeError("tts service is down")


async def test_a_broken_voice_engine_ends_the_call_instead_of_crashing_it(clinic: Clinic) -> None:
    session, wire, _, _, _ = make()
    session.tts = BrokenTTS()
    await session.handle(start_msg())
    await session.idle()
    assert "media" not in wire.kinds()
    assert any(m["event"] == "mark" and m["mark"]["name"] == "end" for m in wire.sent)
    assert (
        await session.handle({"event": "mark", "stream_sid": "SS1", "mark": {"name": "end"}})
        is False
    )


async def hear(session: StreamSession, pcm: bytes) -> None:
    """Play audio into the call 100 ms at a time, then a pause, as the phone network would."""
    for i in range(0, len(pcm), 1600):
        await session.handle(media(pcm[i : i + 1600]))
    for _ in range(12):
        await session.handle(media(silence(100, RATE)))
    await session.idle()


async def test_with_silero_a_spoken_sentence_is_one_turn_and_a_beep_is_none(
    clinic: Clinic, monkeypatch: pytest.MonkeyPatch
) -> None:
    from pathlib import Path

    monkeypatch.setattr(get_settings(), "voice_vad", "silero")
    clip = (Path(__file__).parents[1] / "fixtures" / "voice" / "hindi_8k.pcm").read_bytes()
    install([say("We open at nine.")])
    session, _, stt, _, _ = make(ScriptedSTT(["When do you open?"]))
    await session.handle(start_msg())
    await session.idle()
    await hear(session, tone(1500, RATE))  # loud, but not a person talking
    assert stt.heard == []
    await hear(session, clip)
    assert len(stt.heard) == 1 and stt.heard[0][2] == "en"

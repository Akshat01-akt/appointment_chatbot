import io
import json
import wave
from array import array
from typing import Any

import httpx
import pytest

from app.core.config import Settings
from app.integrations.speech.factory import get_speech, set_speech_override
from app.integrations.speech.indic import IndicTTS, TTSError
from app.integrations.telephony.audio import normalize, resample, rms, tone


def wav(pcm: bytes, rate: int, channels: int = 1, width: int = 2) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(channels)
        w.setsampwidth(width)
        w.setframerate(rate)
        w.writeframes(pcm)
    return buf.getvalue()


def service(handler: Any) -> IndicTTS:
    client = httpx.Client(transport=httpx.MockTransport(handler), base_url="http://tts")
    return IndicTTS(Settings(tts_service_url="http://tts"), client=client)


def test_resampling_changes_the_length_and_keeps_the_sound() -> None:
    down = resample(tone(1000, 22050), 22050, 8000)
    assert len(down) == 16000 and rms(down) > 1000
    assert resample(tone(100, 8000), 8000, 8000) == tone(100, 8000)
    assert resample(b"", 22050, 8000) == b""


def test_text_is_sent_and_the_reply_comes_back_at_the_calls_rate() -> None:
    seen: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content))
        return httpx.Response(200, content=wav(tone(1000, 22050), 22050))

    pcm = service(handler).synthesize("नमस्ते", "hi", 8000)
    assert seen == [{"text": "नमस्ते", "language": "hi"}]
    assert len(pcm) == 16000 and rms(pcm) > 1000


def test_stereo_is_reduced_to_one_channel() -> None:
    left_right = b"".join(s + s for s in (tone(100, 8000)[i : i + 2] for i in range(0, 1600, 2)))
    pcm = service(
        lambda r: httpx.Response(200, content=wav(left_right, 8000, channels=2))
    ).synthesize("hi", "en", 8000)
    assert pcm == normalize(tone(100, 8000))


def test_a_failing_service_is_one_clear_error() -> None:
    for response in (httpx.Response(500), httpx.Response(200, content=b"not a wav file")):
        with pytest.raises(TTSError):
            service(lambda r, resp=response: resp).synthesize("hello", "en", 8000)

    def down(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused")

    with pytest.raises(TTSError):
        service(down).synthesize("hello", "en", 8000)


def test_repeated_phrases_are_only_synthesised_once() -> None:
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(1)
        return httpx.Response(200, content=wav(tone(200, 8000), 8000))

    tts = service(handler)
    for _ in range(3):
        tts.synthesize("This call is not recorded.", "en", 8000)
    tts.synthesize("This call is not recorded.", "hi", 8000)
    assert len(calls) == 2  # once per language


def test_very_long_text_is_cut_before_it_is_sent() -> None:
    seen: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(len(json.loads(request.content)["text"]))
        return httpx.Response(200, content=wav(tone(100, 8000), 8000))

    service(handler).synthesize("word " * 400, "en", 8000)
    assert seen[0] <= 600


def test_the_engine_is_chosen_from_settings() -> None:
    set_speech_override(None)
    _, tts = get_speech(Settings(voice_tts="indic"))
    assert isinstance(tts, IndicTTS)
    set_speech_override(None)


def peak(pcm: bytes) -> int:
    samples = array("h")
    samples.frombytes(pcm)
    return max(abs(s) for s in samples)


def spoken(amplitude: int) -> IndicTTS:
    reply = wav(tone(500, 22050, amplitude=amplitude), 22050)
    return service(lambda request: httpx.Response(200, content=reply))


def test_a_quiet_voice_is_brought_up_to_the_same_level_as_a_loud_one() -> None:
    quiet = spoken(4000).synthesize("hello", "en", 8000)
    loud = spoken(20000).synthesize("नमस्ते", "hi", 8000)
    assert abs(peak(quiet) - peak(loud)) < 1500
    assert 20000 < peak(quiet) < 32767


def test_a_voice_that_is_already_loud_is_not_clipped() -> None:
    assert peak(spoken(32000).synthesize("hello", "en", 8000)) <= 32767


def test_near_silence_is_not_boosted_into_noise() -> None:
    assert peak(spoken(20).synthesize("hello", "en", 8000)) < 20 * 9

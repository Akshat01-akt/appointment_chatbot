from typing import Any

import httpx
import pytest

from app.core.config import Settings
from app.integrations.speech.base import SpeechToText
from app.integrations.speech.factory import get_speech, set_speech_override
from app.integrations.speech.indic_stt import IndicSTT, STTError
from app.integrations.speech.whisper import WhisperSTT
from app.integrations.telephony.audio import tone


def service(handler: Any) -> IndicSTT:
    client = httpx.Client(transport=httpx.MockTransport(handler), base_url="http://stt")
    return IndicSTT(Settings(stt_service_url="http://stt"), client=client)


def test_audio_is_posted_as_raw_pcm_and_the_words_come_back() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"text": "  मुझे कल का अपॉइंटमेंट चाहिए "})

    audio = tone(500, 8000)
    assert service(handler).transcribe(audio, 8000, "hi") == "मुझे कल का अपॉइंटमेंट चाहिए"
    request = seen[0]
    assert request.url.path == "/transcribe"
    assert dict(request.url.params) == {"language": "hi", "sample_rate": "8000"}
    assert request.content == audio


def test_no_audio_means_no_request() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("the service should not be called")

    assert service(handler).transcribe(b"", 8000, "hi") == ""


def test_a_failing_service_is_one_clear_error() -> None:
    def down(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused")

    for handler in (
        lambda r: httpx.Response(500),
        lambda r: httpx.Response(200, content=b"not json"),
        lambda r: httpx.Response(200, json={"words": "x"}),
        down,
    ):
        with pytest.raises(STTError):
            service(handler).transcribe(tone(100, 8000), 8000, "hi")


def test_hindi_goes_to_indic_conformer_and_other_languages_to_whisper() -> None:
    set_speech_override(None)
    stt, _ = get_speech(Settings(voice_stt="indic"))
    routed: SpeechToText = stt
    assert isinstance(routed._engines["hi"], IndicSTT)  # type: ignore[attr-defined]
    assert isinstance(routed._engines["en"], WhisperSTT)  # type: ignore[attr-defined]
    set_speech_override(None)

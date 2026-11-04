from types import SimpleNamespace
from typing import Any

import pytest

from app.core.config import Settings
from app.integrations.speech.factory import get_speech, set_speech_override
from app.integrations.speech.whisper import WhisperSTT
from app.integrations.telephony.audio import tone


class FakeModel:
    def __init__(self, texts: list[str]) -> None:
        self.texts = texts
        self.calls: list[tuple[Any, dict[str, Any]]] = []

    def transcribe(self, audio: Any, **kwargs: Any) -> tuple[list[Any], Any]:
        self.calls.append((audio, kwargs))
        return [SimpleNamespace(text=t) for t in self.texts], SimpleNamespace()


def test_phone_audio_reaches_whisper_as_16khz_floats() -> None:
    model = FakeModel([" When do you open?", " "])
    text = WhisperSTT(model=model).transcribe(tone(1000, 8000), 8000, "en")
    assert text == "When do you open?"
    audio, kwargs = model.calls[0]
    assert audio.dtype.name == "float32" and len(audio) == 16000  # 1 s at 16 kHz
    assert -1.0 <= float(audio.min()) and float(audio.max()) <= 1.0 and float(audio.max()) > 0.05
    assert kwargs["language"] == "en"


def test_16khz_audio_is_passed_through_at_its_own_length() -> None:
    model = FakeModel(["ok"])
    WhisperSTT(model=model).transcribe(tone(500, 16000), 16000, "hi")
    audio, kwargs = model.calls[0]
    assert len(audio) == 8000 and kwargs["language"] == "hi"


def test_nothing_to_transcribe_means_no_model_call() -> None:
    model = FakeModel(["x"])
    assert WhisperSTT(model=model).transcribe(b"", 8000, "en") == ""
    assert model.calls == []


def test_the_configured_engine_is_chosen_without_loading_the_model() -> None:
    set_speech_override(None)
    settings = Settings(voice_stt="faster_whisper")
    stt, _ = get_speech(settings)
    assert isinstance(stt, WhisperSTT) and stt._model is None  # loaded on first use, not at start
    set_speech_override(None)  # forget the shared engine for later tests


def test_a_missing_package_is_a_clear_error(monkeypatch: pytest.MonkeyPatch) -> None:
    import builtins

    real = builtins.__import__

    def refuse(name: str, *a: Any, **k: Any) -> Any:
        if name == "faster_whisper":
            raise ImportError(name)
        return real(name, *a, **k)

    monkeypatch.setattr(builtins, "__import__", refuse)
    with pytest.raises(RuntimeError, match="faster-whisper"):
        WhisperSTT().transcribe(tone(300, 8000), 8000, "en")

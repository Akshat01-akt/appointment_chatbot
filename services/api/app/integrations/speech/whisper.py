"""Listening with faster-whisper. Optional: install with `pip install ".[speech]"`.

The model is large, so it loads on first use (not when the app starts) and only once.
"""

from typing import Any

from app.core.config import Settings, get_settings

WHISPER_RATE = 16_000


class WhisperSTT:
    def __init__(self, settings: Settings | None = None, model: Any = None) -> None:
        self._settings = settings or get_settings()
        self._model = model

    def _load(self) -> Any:
        if self._model is None:
            try:
                from faster_whisper import WhisperModel  # type: ignore[import-untyped]
            except ImportError as error:
                raise RuntimeError(
                    'faster-whisper is not installed. Run: pip install ".[speech]"'
                ) from error
            self._model = WhisperModel(
                self._settings.whisper_model,
                device=self._settings.whisper_device,
                compute_type=self._settings.whisper_compute_type,
            )
        return self._model

    def transcribe(self, pcm: bytes, sample_rate: int, language: str) -> str:
        import numpy as np

        samples = np.frombuffer(pcm[: len(pcm) // 2 * 2], dtype="<i2")
        if samples.size == 0:
            return ""
        audio = samples.astype(np.float32) / 32768.0
        if sample_rate != WHISPER_RATE:  # phone audio is 8 kHz; Whisper wants 16 kHz
            target = int(audio.size * WHISPER_RATE / sample_rate)
            audio = np.interp(
                np.linspace(0, audio.size - 1, target), np.arange(audio.size), audio
            ).astype(np.float32)
        segments, _ = self._load().transcribe(
            audio, language=language, beam_size=1, vad_filter=True, condition_on_previous_text=False
        )
        return " ".join(s.text.strip() for s in segments if s.text.strip())

"""Finding where a caller talks with Silero VAD, a small neural voice-activity detector.

Loudness cannot tell talking from a beep, a fan or a noisy street; Silero can. It runs through
onnxruntime (installed with the `speech` extra) from the model file kept in `models/`. The model
reads 32 ms windows at 8 or 16 kHz and returns the chance that the window is speech.
"""

from functools import lru_cache
from pathlib import Path
from typing import Any

import structlog

from app.core.config import Settings, get_settings
from app.integrations.telephony.audio import Endpointer

log = structlog.get_logger()

MODEL_PATH = Path(__file__).parent / "models" / "silero_vad.onnx"
WINDOW = {8000: 256, 16000: 512}  # samples per window: 32 ms
CONTEXT = {8000: 32, 16000: 64}  # samples of the previous window the model expects in front
START_PROBABILITY = 0.5  # a window this likely to be speech starts (or counts as) speech
KEEP_PROBABILITY = 0.35  # once talking, dips down to here do not count as a pause


@lru_cache
def _session() -> Any:
    """One model shared by every call; each call keeps its own state."""
    import onnxruntime  # type: ignore[import-untyped]  # late: it is an optional install

    options = onnxruntime.SessionOptions()
    options.inter_op_num_threads = 1
    options.intra_op_num_threads = 1
    return onnxruntime.InferenceSession(
        str(MODEL_PATH), sess_options=options, providers=["CPUExecutionProvider"]
    )


class SileroEndpointer(Endpointer):
    """The same job as `Endpointer`, with Silero deciding what is speech."""

    def __init__(self, sample_rate: int, **options: Any) -> None:
        if sample_rate not in WINDOW:
            raise ValueError("Silero VAD needs audio at 8000 or 16000 Hz.")
        import numpy as np

        super().__init__(sample_rate, frame_ms=32, **options)
        self._np = np
        self._rate = sample_rate
        self._model = _session()
        self._reset_model()

    def _reset_model(self) -> None:
        self._state = self._np.zeros((2, 1, 128), dtype=self._np.float32)
        self._context = self._np.zeros(CONTEXT[self._rate], dtype=self._np.float32)

    def _utterance_over(self) -> None:
        self._reset_model()  # a fresh start for the next sentence, so nothing drifts on long calls

    def _voiced(self, frame: bytes) -> bool:
        np = self._np
        samples = np.frombuffer(frame, dtype="<i2").astype(np.float32) / 32768.0
        window = np.concatenate([self._context, samples])[None, :]
        probability, self._state = self._model.run(
            None,
            {"input": window, "state": self._state, "sr": np.array(self._rate, dtype=np.int64)},
        )
        self._context = window[0, -CONTEXT[self._rate] :]
        return float(probability[0, 0]) >= (KEEP_PROBABILITY if self._active else START_PROBABILITY)


def make_endpointer(sample_rate: int, settings: Settings | None = None) -> Endpointer:
    """The endpointer the settings ask for. A call must not fail because the detector cannot load,
    so any problem falls back to the loudness one, loudly."""
    settings = settings or get_settings()
    if settings.voice_vad == "silero":
        try:
            return SileroEndpointer(sample_rate)
        except Exception as error:  # noqa: BLE001 - missing onnxruntime or model, odd sample rate
            log.warning("silero_vad_unavailable", error=type(error).__name__, rate=sample_rate)
    return Endpointer(sample_rate)

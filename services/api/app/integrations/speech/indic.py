"""Speaking with AI4Bharat Indic-TTS, which runs as its own small service (`services/tts`).

The Indic-TTS code needs an older Python and PyTorch than this API, so it cannot be imported here.
This adapter sends text over HTTP and turns the WAV that comes back into phone audio.
"""

import io
import wave
from array import array

import httpx

from app.core.config import Settings, get_settings
from app.integrations.telephony.audio import normalize, resample

MAX_TEXT_CHARS = 600
CACHE_SIZE = 64  # the notice, greeting and emergency script repeat on every call


class TTSError(RuntimeError):
    pass


class IndicTTS:
    def __init__(
        self, settings: Settings | None = None, client: httpx.Client | None = None
    ) -> None:
        settings = settings or get_settings()
        self._client = client or httpx.Client(
            base_url=settings.tts_service_url, timeout=settings.tts_timeout_seconds
        )
        self._cache: dict[tuple[str, str, int], bytes] = {}

    def synthesize(self, text: str, language: str, sample_rate: int) -> bytes:
        text = text.strip()[:MAX_TEXT_CHARS]
        key = (text, language, sample_rate)
        if key not in self._cache:
            if len(self._cache) >= CACHE_SIZE:
                self._cache.pop(next(iter(self._cache)))  # drop the oldest
            self._cache[key] = self._fetch(text, language, sample_rate)
        return self._cache[key]

    def _fetch(self, text: str, language: str, sample_rate: int) -> bytes:
        try:
            response = self._client.post("/synthesize", json={"text": text, "language": language})
            response.raise_for_status()
        except httpx.HTTPError as error:
            raise TTSError(f"The speech service failed: {type(error).__name__}") from error
        try:
            with wave.open(io.BytesIO(response.content)) as audio:
                if audio.getsampwidth() != 2:
                    raise TTSError("The speech service returned audio in an unexpected format.")
                channels, rate = audio.getnchannels(), audio.getframerate()
                frames = audio.readframes(audio.getnframes())
        except (wave.Error, EOFError) as error:
            raise TTSError("The speech service returned audio that cannot be read.") from error
        if channels > 1:  # keep the first channel only
            samples = array("h")
            samples.frombytes(frames)
            frames = samples[::channels].tobytes()
        return normalize(resample(frames, rate, sample_rate))

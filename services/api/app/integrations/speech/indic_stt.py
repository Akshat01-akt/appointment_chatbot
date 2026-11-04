"""Listening to Hindi with AI4Bharat IndicConformer, which runs as its own service (`services/stt`).

The model needs PyTorch and a pinned onnxruntime, and its loader runs code from the model repo,
so it stays out of this API process. This adapter sends the caller's raw audio over HTTP and
gets text back.
"""

import httpx

from app.core.config import Settings, get_settings


class STTError(RuntimeError):
    pass


class IndicSTT:
    def __init__(
        self, settings: Settings | None = None, client: httpx.Client | None = None
    ) -> None:
        settings = settings or get_settings()
        self._client = client or httpx.Client(
            base_url=settings.stt_service_url, timeout=settings.stt_timeout_seconds
        )

    def transcribe(self, pcm: bytes, sample_rate: int, language: str) -> str:
        if not pcm:
            return ""
        try:
            response = self._client.post(
                "/transcribe",
                params={"language": language, "sample_rate": sample_rate},
                content=pcm,
                headers={"content-type": "application/octet-stream"},
            )
            response.raise_for_status()
        except httpx.HTTPError as error:
            raise STTError(f"The listening service failed: {type(error).__name__}") from error
        try:
            text = response.json()["text"]
        except (ValueError, KeyError, TypeError) as error:
            raise STTError("The listening service returned an unreadable answer.") from error
        if not isinstance(text, str):
            raise STTError("The listening service returned an unreadable answer.")
        return text.strip()

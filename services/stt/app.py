"""IndicConformer as a small HTTP service: POST /transcribe?language=hi&sample_rate=8000, with the
raw 16-bit mono PCM as the body -> {"text": "..."}.

The model repo is gated (accept its conditions on Hugging Face, then set HF_TOKEN) and its loader
runs code from the repo, so the download is pinned to one exact revision: a later change to the
repo cannot reach this service until the pin is changed here on purpose. The model downloads and
loads in the background as the service starts, and requests take turns because the model
is not thread-safe.
"""

import os
import sys
import threading
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import numpy as np
from fastapi import FastAPI, HTTPException, Request
from huggingface_hub import snapshot_download

REPO = "ai4bharat/indic-conformer-600m-multilingual"
REVISION = os.environ.get("STT_MODEL_REVISION", "2a77d305038dfc502fd9464e7d028b90381976cb")
DECODING = os.environ.get("STT_DECODING", "rnnt")  # "rnnt" was more accurate on test speech, "ctc" is faster
MODEL_RATE = 16_000
MAX_BODY_BYTES = 4_000_000  # about two minutes of 16 kHz audio; one caller turn is far shorter

_model: object | None = None
_lock = threading.Lock()


def _preload() -> None:
    """Load the model as the service starts, so the first caller does not wait for it."""
    with _lock:
        try:
            _load()
        except Exception as error:  # noqa: BLE001 - the first request reports it again
            print(f"Model preload failed: {type(error).__name__}", flush=True)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    threading.Thread(target=_preload, daemon=True).start()
    yield


app = FastAPI(title="IndicConformer", lifespan=lifespan)


def _load() -> object:
    global _model
    if _model is None:
        # Imported late: they pull in PyTorch.
        from transformers.dynamic_module_utils import get_class_from_dynamic_module

        path = snapshot_download(REPO, revision=REVISION, token=os.environ.get("HF_TOKEN") or None)
        # The model's own from_pretrained downloads the repo's newest files by name, which would
        # skip the pin. So take its class from the pinned folder and point its download at that
        # same folder.
        model_class = get_class_from_dynamic_module("model_onnx.IndicASRModel", path)
        sys.modules[model_class.__module__].snapshot_download = lambda *args, **kwargs: path
        _model = model_class.from_pretrained(path)
    return _model


@app.get("/health")
def health() -> dict[str, object]:
    return {"status": "ok", "model_loaded": _model is not None, "revision": REVISION}


@app.post("/transcribe")
async def transcribe(request: Request, language: str, sample_rate: int) -> dict[str, str]:
    if not (len(language) in (2, 3) and language.isalpha() and language.islower()):
        raise HTTPException(422, "language must be a code like 'hi'.")
    if not 8_000 <= sample_rate <= 48_000:
        raise HTTPException(422, "sample_rate must be between 8000 and 48000.")
    body = await request.body()
    if len(body) > MAX_BODY_BYTES:
        raise HTTPException(413, "Audio is too long.")
    samples = np.frombuffer(body[: len(body) // 2 * 2], dtype="<i2")
    if samples.size == 0:
        return {"text": ""}
    audio = samples.astype(np.float32) / 32768.0
    if sample_rate != MODEL_RATE:  # phone audio is 8 kHz
        target = int(audio.size * MODEL_RATE / sample_rate)
        audio = np.interp(
            np.linspace(0, audio.size - 1, target), np.arange(audio.size), audio
        ).astype(np.float32)
    import torch

    with _lock:
        try:
            model = _load()
        except Exception as error:  # noqa: BLE001 - e.g. no token, terms not accepted, no network
            raise HTTPException(503, f"The model could not be loaded: {type(error).__name__}")
        text = model(torch.from_numpy(audio).unsqueeze(0), language, DECODING)  # type: ignore[operator]
    return {"text": str(text).strip()}

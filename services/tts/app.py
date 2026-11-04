"""Indic-TTS as a small HTTP service: POST /synthesize {text, language} -> audio/wav.

Models live in $TTS_MODELS_DIR/<language>/{fastpitch,hifigan}; a language is available when its
folder exists. Each model loads on first use. The model is not thread-safe, so requests take turns.
"""

import io
import os
import threading
import wave
from array import array
from pathlib import Path

from fastapi import FastAPI, HTTPException, Response
from pydantic import BaseModel, Field

MODELS = Path(os.environ.get("TTS_MODELS_DIR", "/models"))
SPEAKER = os.environ.get("TTS_SPEAKER", "female")  # the Hindi checkpoints have "male" and "female"

app = FastAPI(title="Indic-TTS")
_engines: dict[str, object] = {}
_lock = threading.Lock()


class Request(BaseModel):
    text: str = Field(min_length=1, max_length=600)
    language: str = Field(pattern=r"^[a-z]{2,3}$")


def _engine(language: str):  # type: ignore[no-untyped-def]
    root = MODELS / language
    if not (root / "fastpitch" / "best_model.pth").is_file():
        raise HTTPException(422, f"No voice installed for language '{language}'.")
    if language not in _engines:
        from TTS.utils.synthesizer import Synthesizer  # imported late: it pulls in PyTorch

        _engines[language] = Synthesizer(
            str(root / "fastpitch" / "best_model.pth"),
            str(root / "fastpitch" / "config.json"),
            str(root / "fastpitch" / "speakers.pth"),
            None,
            str(root / "hifigan" / "best_model.pth"),
            str(root / "hifigan" / "config.json"),
            None,
            None,
            False,
        )
    return _engines[language]


@app.get("/health")
def health() -> dict[str, object]:
    return {"status": "ok", "languages": sorted(p.name for p in MODELS.glob("*") if p.is_dir())}


@app.post("/synthesize")
def synthesize(request: Request) -> Response:
    with _lock:
        engine = _engine(request.language)
        samples = engine.tts(request.text, speaker_name=SPEAKER)  # type: ignore[attr-defined]
        rate = int(engine.output_sample_rate)  # type: ignore[attr-defined]
    pcm = array("h", (max(-32768, min(32767, int(s * 32767))) for s in samples))
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(rate)
        out.writeframes(pcm.tobytes())
    return Response(buffer.getvalue(), media_type="audio/wav")

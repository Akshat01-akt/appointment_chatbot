"""Speech engines behind two small interfaces, so the engine can change without touching calls.

Both are plain blocking functions: a real engine (Whisper, IndicConformer, Indic-TTS) is CPU or GPU
heavy, so the call code runs them in a worker thread.
"""

from typing import Protocol


class SpeechToText(Protocol):
    def transcribe(self, pcm: bytes, sample_rate: int, language: str) -> str:
        """Words in 16-bit mono PCM. An empty string means nothing intelligible."""
        ...


class TextToSpeech(Protocol):
    def synthesize(self, text: str, language: str, sample_rate: int) -> bytes:
        """16-bit mono PCM of the text, at exactly `sample_rate`."""
        ...

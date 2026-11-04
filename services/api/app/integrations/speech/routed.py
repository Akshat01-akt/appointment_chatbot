from app.integrations.speech.base import SpeechToText


class LanguageSTT:
    """Sends each call to the engine for its language; any other language goes to `default`."""

    def __init__(self, engines: dict[str, SpeechToText], default: str) -> None:
        self._engines = engines
        self._default = default

    def transcribe(self, pcm: bytes, sample_rate: int, language: str) -> str:
        engine = self._engines.get(language, self._engines[self._default])
        return engine.transcribe(pcm, sample_rate, language)

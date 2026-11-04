"""Speech engines for tests and for running without models: they record what they were given."""

from app.integrations.telephony.audio import tone


class ScriptedSTT:
    """Answers each call with the next scripted text, whatever the audio was."""

    def __init__(self, script: list[str]) -> None:
        self.script = list(script)
        self.heard: list[tuple[int, int, str]] = []  # (audio bytes, sample rate, language)

    def transcribe(self, pcm: bytes, sample_rate: int, language: str) -> str:
        self.heard.append((len(pcm), sample_rate, language))
        return self.script.pop(0) if self.script else ""


class ToneTTS:
    """Speaks as a tone, 60 ms per word, and remembers the text."""

    def __init__(self) -> None:
        self.spoken: list[str] = []
        self.languages: list[str] = []

    def synthesize(self, text: str, language: str, sample_rate: int) -> bytes:
        self.spoken.append(text)
        self.languages.append(language)
        return tone(max(100, 60 * len(text.split())), sample_rate)

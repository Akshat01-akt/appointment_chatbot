from app.core.config import Settings, get_settings
from app.integrations.speech.base import SpeechToText, TextToSpeech
from app.integrations.speech.fake import ScriptedSTT, ToneTTS

_override: tuple[SpeechToText, TextToSpeech] | None = None
_stt: SpeechToText | None = None
_tts: TextToSpeech | None = None


def set_speech_override(engines: tuple[SpeechToText, TextToSpeech] | None) -> None:
    global _override, _stt, _tts
    _override = engines
    _stt = _tts = None


def get_speech(settings: Settings | None = None) -> tuple[SpeechToText, TextToSpeech]:
    """The configured engines. One listening and one speaking engine are shared by every call."""
    global _stt, _tts
    if _override is not None:
        return _override
    settings = settings or get_settings()
    if _stt is None:
        if settings.voice_stt in ("faster_whisper", "indic"):
            from app.integrations.speech.whisper import WhisperSTT

            _stt = WhisperSTT(settings)
            if settings.voice_stt == "indic":
                from app.integrations.speech.indic_stt import IndicSTT
                from app.integrations.speech.routed import LanguageSTT

                _stt = LanguageSTT({"hi": IndicSTT(settings), "en": _stt}, default="en")
        else:
            _stt = ScriptedSTT([])
    if _tts is None:
        if settings.voice_tts == "indic":
            from app.integrations.speech.indic import IndicTTS

            _tts = IndicTTS(settings)
        else:
            _tts = ToneTTS()
    return _stt, _tts

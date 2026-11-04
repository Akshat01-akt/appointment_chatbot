import random
from array import array
from pathlib import Path

import pytest

from app.core.config import Settings
from app.integrations.telephony import vad
from app.integrations.telephony.audio import Endpointer, resample, silence, tone
from app.integrations.telephony.vad import SileroEndpointer, make_endpointer

RATE = 8000
CLIPS = Path(__file__).resolve().parents[1] / "fixtures" / "voice"
HINDI = (CLIPS / "hindi_8k.pcm").read_bytes()
ENGLISH = (CLIPS / "english_8k.pcm").read_bytes()


def hiss(ms: int, amplitude: int = 3000, seed: int = 3) -> bytes:
    """Steady noise, as loud as a speaker: a loudness detector cannot tell it from talking."""
    rng = random.Random(seed)  # noqa: S311 - test noise, not security
    return array(
        "h", (rng.randint(-amplitude, amplitude) for _ in range(RATE * ms // 1000))
    ).tobytes()


def mix(a: bytes, b: bytes) -> bytes:
    x, y = array("h"), array("h")
    x.frombytes(a)
    y.frombytes(b)
    return array(
        "h", (max(-32768, min(32767, p + q)) for p, q in zip(x, y, strict=False))
    ).tobytes()


def feed_all(ep: Endpointer, pcm: bytes, step: int = 3200) -> list[bytes]:
    found: list[bytes] = []
    for i in range(0, len(pcm), step):
        found += ep.feed(pcm[i : i + step])
    return found


@pytest.mark.parametrize("clip", [HINDI, ENGLISH], ids=["hindi", "english"])
def test_a_sentence_followed_by_a_pause_is_one_utterance(clip: bytes) -> None:
    found = feed_all(SileroEndpointer(RATE), silence(400, RATE) + clip + silence(1200, RATE))
    assert len(found) == 1
    seconds = len(found[0]) / (RATE * 2)
    assert len(clip) / (RATE * 2) <= seconds <= len(clip) / (RATE * 2) + 1.5  # speech plus edges


def test_a_beep_and_steady_noise_are_not_speech_though_they_are_loud() -> None:
    noise = silence(300, RATE) + tone(1500, RATE) + hiss(1500) + silence(1200, RATE)
    assert len(feed_all(Endpointer(RATE), noise)) >= 1  # the loudness detector is fooled
    assert feed_all(SileroEndpointer(RATE), noise) == []


def test_speech_over_background_noise_is_still_found() -> None:
    noisy = mix(HINDI, hiss(len(HINDI) * 1000 // (RATE * 2), amplitude=800))
    found = feed_all(SileroEndpointer(RATE), silence(300, RATE) + noisy + silence(1200, RATE))
    assert len(found) == 1


def test_a_short_pause_inside_a_sentence_does_not_split_it() -> None:
    middle = len(HINDI) // 2 // 2 * 2  # the clip's own ends are silent, so cut inside the speech
    pcm = HINDI[:middle] + silence(400, RATE) + HINDI[middle:] + silence(1200, RATE)
    found = feed_all(SileroEndpointer(RATE), pcm)
    assert len(found) == 1 and len(found[0]) > len(HINDI)


def test_two_sentences_with_a_long_pause_are_two_utterances() -> None:
    pcm = ENGLISH + silence(1500, RATE) + HINDI + silence(1500, RATE)
    assert len(feed_all(SileroEndpointer(RATE), pcm)) == 2


def test_a_click_is_not_an_utterance() -> None:
    assert feed_all(SileroEndpointer(RATE), tone(60, RATE) + silence(1500, RATE)) == []


def test_chunks_of_any_size_give_the_same_answer() -> None:
    pcm = silence(300, RATE) + ENGLISH + silence(1200, RATE)
    whole = feed_all(SileroEndpointer(RATE), pcm, step=len(pcm))
    odd = feed_all(SileroEndpointer(RATE), pcm, step=1234)  # not whole windows, not whole samples
    assert len(whole) == len(odd) == 1 and whole == odd


def test_the_caller_talking_is_reported_for_barge_in_and_noise_is_not() -> None:
    talking, noisy = SileroEndpointer(RATE), SileroEndpointer(RATE)
    talking.feed(HINDI[: RATE * 2])  # the first second
    noisy.feed(hiss(1000))
    assert talking.in_speech is True and noisy.in_speech is False


def test_a_speaker_who_never_pauses_is_cut_off() -> None:
    ep = SileroEndpointer(RATE, max_utterance_ms=2000)
    found = feed_all(ep, (ENGLISH + HINDI) * 2)
    assert len(found) >= 2 and all(len(u) <= RATE * 2 * 2 + 3200 for u in found)


def test_calls_do_not_share_state() -> None:
    a, b = SileroEndpointer(RATE), SileroEndpointer(RATE)
    pcm = ENGLISH + silence(1200, RATE)
    got_a: list[bytes] = []
    got_b: list[bytes] = []
    for i in range(0, len(pcm), 1600):  # interleaved, one call hears speech, the other hiss
        got_a += a.feed(pcm[i : i + 1600])
        got_b += b.feed(hiss(100))
    assert len(got_a) == 1 and got_b == []


def test_16khz_calls_work_too() -> None:
    wide = resample(ENGLISH, RATE, 16000)
    found = feed_all(SileroEndpointer(16000), silence(300, 16000) + wide + silence(1200, 16000))
    assert len(found) == 1


def test_a_rate_the_model_cannot_take_is_refused() -> None:
    with pytest.raises(ValueError, match="8000 or 16000"):
        SileroEndpointer(24000)


def test_the_factory_follows_the_setting_and_falls_back_safely(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert type(make_endpointer(RATE, Settings(voice_vad="energy"))) is Endpointer
    assert isinstance(make_endpointer(RATE, Settings(voice_vad="silero")), SileroEndpointer)
    # 24 kHz is not something Silero accepts: the call still gets an endpointer
    assert type(make_endpointer(24000, Settings(voice_vad="silero"))) is Endpointer

    def broken() -> object:
        raise RuntimeError("no onnxruntime")

    monkeypatch.setattr(vad, "_session", broken)
    assert type(make_endpointer(RATE, Settings(voice_vad="silero"))) is Endpointer

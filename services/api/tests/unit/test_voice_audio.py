import struct

from app.integrations.telephony.audio import Endpointer, playback_chunks, rms, silence, tone

RATE = 8000


def test_a_tone_is_loud_and_silence_is_not() -> None:
    assert rms(tone(100, RATE)) > 1000
    assert rms(silence(100, RATE)) == 0
    assert len(tone(100, RATE)) == 1600  # 100 ms of 16-bit mono at 8 kHz


def test_playback_chunks_follow_exotels_size_rules() -> None:
    chunks = playback_chunks(tone(1234, RATE))
    assert all(len(c) % 320 == 0 and len(c) >= 3200 for c in chunks)
    assert b"".join(chunks).startswith(tone(1234, RATE)[:3200])
    assert playback_chunks(b"") == []


def feed_all(ep: Endpointer, pcm: bytes, step_ms: int = 100) -> list[bytes]:
    size = RATE * 2 * step_ms // 1000
    found: list[bytes] = []
    for i in range(0, len(pcm), size):
        found += ep.feed(pcm[i : i + size])
    return found


def test_one_sentence_followed_by_a_pause_is_one_utterance() -> None:
    ep = Endpointer(RATE)
    found = feed_all(ep, silence(300, RATE) + tone(1000, RATE) + silence(1000, RATE))
    assert len(found) == 1
    assert 1000 <= len(found[0]) * 1000 // (RATE * 2) <= 1900  # speech plus a little around it


def test_a_short_pause_inside_a_sentence_does_not_split_it() -> None:
    ep = Endpointer(RATE)
    pcm = tone(600, RATE) + silence(300, RATE) + tone(600, RATE) + silence(1000, RATE)
    assert len(feed_all(ep, pcm)) == 1


def test_a_click_is_not_an_utterance() -> None:
    ep = Endpointer(RATE)
    assert feed_all(ep, tone(60, RATE) + silence(1500, RATE)) == []


def test_frames_may_arrive_in_odd_sizes() -> None:
    ep = Endpointer(RATE)
    pcm = tone(800, RATE) + silence(1000, RATE)
    found: list[bytes] = []
    for i in range(0, len(pcm), 1234):  # not a whole number of frames, not even whole samples
        found += ep.feed(pcm[i : i + 1234])
    assert len(found) == 1


def test_a_speaker_who_never_pauses_is_cut_off() -> None:
    ep = Endpointer(RATE, max_utterance_ms=2000)
    found = feed_all(ep, tone(5000, RATE))
    assert len(found) >= 2 and all(len(u) <= RATE * 2 * 2 + 3200 for u in found)


def test_speech_in_progress_is_reported_for_barge_in() -> None:
    ep = Endpointer(RATE)
    assert not ep.in_speech
    feed_all(ep, tone(300, RATE))
    assert ep.in_speech
    feed_all(ep, silence(1000, RATE))
    assert not ep.in_speech


def test_odd_byte_counts_do_not_crash() -> None:
    ep = Endpointer(RATE)
    assert ep.feed(b"\x01") == []
    assert struct.calcsize("<h") == 2

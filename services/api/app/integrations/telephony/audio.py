"""Raw phone audio: 16-bit little-endian mono PCM, as Exotel's streaming applet sends it.

Pure Python on purpose (no numpy, no audioop): a call is 8 kHz, so a 20 ms frame is 160 samples.
"""

import math
import struct
from array import array
from collections import deque

FRAME_MS = 20
CHUNK_MIN = 3200  # Exotel: at least 3.2 KB per outbound chunk, and a multiple of 320 bytes
CHUNK_UNIT = 320
BARGE_IN_MS = 100  # speech this long counts as the caller talking over the assistant


def rms(pcm: bytes) -> float:
    count = len(pcm) // 2
    if count == 0:
        return 0.0
    samples = struct.unpack(f"<{count}h", pcm[: count * 2])
    return math.sqrt(sum(s * s for s in samples) / count)


def tone(ms: int, rate: int, amplitude: int = 6000, hz: int = 300) -> bytes:
    count = rate * ms // 1000
    return struct.pack(
        f"<{count}h",
        *(int(amplitude * math.sin(2 * math.pi * hz * i / rate)) for i in range(count)),
    )


def silence(ms: int, rate: int) -> bytes:
    return bytes(rate * ms // 1000 * 2)


def playback_chunks(pcm: bytes) -> list[bytes]:
    """Split audio into chunks Exotel accepts; the last is padded with silence."""
    chunks = []
    for start in range(0, len(pcm), CHUNK_MIN):
        chunk = pcm[start : start + CHUNK_MIN]
        chunks.append(chunk + bytes(CHUNK_MIN - len(chunk)))
    return chunks


class Endpointer:
    """Finds where the caller starts and stops talking, using loudness.

    The simple choice, used when Silero is not set up (`telephony/vad.py`). A subclass changes
    `_voiced` (is this frame speech?) and `frame_ms`; the utterance logic stays the same.
    """

    def __init__(
        self,
        sample_rate: int,
        threshold: float = 500.0,
        silence_ms: int = 700,
        min_speech_ms: int = 200,
        max_utterance_ms: int = 20_000,
        preroll_ms: int = 200,
        frame_ms: int = FRAME_MS,
    ) -> None:
        self.frame_ms = frame_ms
        self.frame_bytes = sample_rate * 2 * frame_ms // 1000
        self.threshold = threshold
        self.silence_frames = silence_ms // frame_ms
        self.min_speech_frames = min_speech_ms // frame_ms
        self.max_frames = max_utterance_ms // frame_ms
        self._preroll: deque[bytes] = deque(maxlen=max(1, preroll_ms // frame_ms))
        self._pending = b""
        self._frames: list[bytes] = []
        self._loud = 0
        self._quiet = 0
        self._active = False

    @property
    def in_speech(self) -> bool:
        return self._active and self._loud * self.frame_ms >= BARGE_IN_MS

    def feed(self, pcm: bytes) -> list[bytes]:
        data = self._pending + pcm
        usable = len(data) - len(data) % self.frame_bytes
        self._pending = data[usable:]
        finished: list[bytes] = []
        for i in range(0, usable, self.frame_bytes):
            utterance = self._frame(data[i : i + self.frame_bytes])
            if utterance is not None:
                finished.append(utterance)
        return finished

    def _voiced(self, frame: bytes) -> bool:
        return rms(frame) >= self.threshold

    def _utterance_over(self) -> None:
        """Called when an utterance has just ended (a subclass may reset its detector)."""

    def _frame(self, frame: bytes) -> bytes | None:
        loud = self._voiced(frame)
        if not self._active:
            if not loud:
                self._preroll.append(frame)
                return None
            self._active = True
            self._frames = [*self._preroll, frame]
            self._preroll.clear()
            self._loud, self._quiet = 1, 0
            return None
        self._frames.append(frame)
        if loud:
            self._loud += 1
            self._quiet = 0
        else:
            self._quiet += 1
        if self._quiet >= self.silence_frames or len(self._frames) >= self.max_frames:
            heard = self._loud >= self.min_speech_frames
            audio = b"".join(self._frames)
            self._active = False
            self._frames, self._loud, self._quiet = [], 0, 0
            self._utterance_over()
            return audio if heard else None
        return None


def resample(pcm: bytes, source_rate: int, target_rate: int) -> bytes:
    """Change 16-bit mono audio to another sample rate (straight-line interpolation)."""
    samples = array("h")
    samples.frombytes(pcm[: len(pcm) // 2 * 2])
    if source_rate == target_rate or len(samples) < 2:
        return samples.tobytes() if source_rate == target_rate else b""
    count = len(samples) * target_rate // source_rate
    step = (len(samples) - 1) / max(count - 1, 1)
    out = array("h")
    for i in range(count):
        position = i * step
        left = int(position)
        right = min(left + 1, len(samples) - 1)
        fraction = position - left
        out.append(int(samples[left] + (samples[right] - samples[left]) * fraction))
    return out.tobytes()


def normalize(pcm: bytes, target_peak: int = 24_000, max_gain: float = 8.0) -> bytes:
    """Scale 16-bit audio so its loudest sample sits at `target_peak` (every voice equally loud).

    The gain is capped so a near-silent reply is not boosted into hiss.
    """
    samples = array("h")
    samples.frombytes(pcm[: len(pcm) // 2 * 2])
    loudest = max((abs(s) for s in samples), default=0)
    if loudest == 0:
        return samples.tobytes()
    gain = min(target_peak / loudest, max_gain)
    return array("h", (int(s * gain) for s in samples)).tobytes()

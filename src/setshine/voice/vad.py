"""Voice activity detection, utterance endpointing and barge-in detection.

Frames are 512 samples at 16 kHz (32 ms). :class:`SileroVAD` is used when its
model file and onnxruntime are present; :class:`EnergyVAD` is the dependency-
free fallback. Both return a speech probability per frame.
"""

from __future__ import annotations

import logging
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

import numpy as np
import numpy.typing as npt

from setshine.voice.audio_utils import rms

log = logging.getLogger(__name__)

SAMPLE_RATE = 16_000
FRAME_SAMPLES = 512
FRAME_S = FRAME_SAMPLES / SAMPLE_RATE

Frame = npt.NDArray[np.float32]


class VAD(Protocol):
    name: str

    def probability(self, frame: Frame) -> float: ...

    def reset(self) -> None: ...


class EnergyVAD:
    """Adaptive-threshold energy detector. Robust enough in a quiet room."""

    name = "energy"

    def __init__(self, ratio: float = 3.0, floor: float = 0.004) -> None:
        self._ratio = ratio
        self._min_floor = floor
        self._noise = floor

    def reset(self) -> None:
        self._noise = self._min_floor

    def probability(self, frame: Frame) -> float:
        level = rms(frame)
        threshold = max(self._noise * self._ratio, self._min_floor * 2)
        prob = float(np.clip((level - self._noise) / max(threshold - self._noise, 1e-6), 0.0, 1.0))
        if prob < 0.5:
            # Track the noise floor only from non-speech frames; rise slowly, fall fast.
            alpha = 0.05 if level > self._noise else 0.3
            self._noise = max(self._min_floor, (1 - alpha) * self._noise + alpha * level)
        return prob


class SileroVAD:
    """Silero VAD v5 via onnxruntime (MIT licensed, ~2 MB)."""

    name = "silero"
    _CONTEXT = 64

    def __init__(self, model_path: Path) -> None:
        import onnxruntime as ort

        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 1
        opts.inter_op_num_threads = 1
        self._session: Any = ort.InferenceSession(
            str(model_path), sess_options=opts, providers=["CPUExecutionProvider"]
        )
        self._sr = np.array(SAMPLE_RATE, dtype=np.int64)
        self.reset()

    @staticmethod
    def available(model_path: Path) -> bool:
        if not model_path.exists():
            return False
        try:
            import onnxruntime  # noqa: F401
        except ImportError:
            return False
        return True

    def reset(self) -> None:
        self._state = np.zeros((2, 1, 128), dtype=np.float32)
        self._context = np.zeros((1, self._CONTEXT), dtype=np.float32)

    def probability(self, frame: Frame) -> float:
        if len(frame) != FRAME_SAMPLES:
            frame = np.resize(frame, FRAME_SAMPLES).astype(np.float32)
        x = np.concatenate([self._context, frame.reshape(1, -1).astype(np.float32)], axis=1)
        out, state = self._session.run(None, {"input": x, "state": self._state, "sr": self._sr})
        self._state = state
        self._context = x[:, -self._CONTEXT :]
        return float(out[0][0])


def make_vad(model_path: Path) -> VAD:
    if SileroVAD.available(model_path):
        try:
            return SileroVAD(model_path)
        except Exception as exc:
            log.warning("silero vad unavailable, using energy vad: %s", type(exc).__name__)
    return EnergyVAD()


# ------------------------------------------------------------- endpointing


@dataclass(frozen=True)
class SpeechStarted:
    pass


@dataclass(frozen=True)
class SpeechEnded:
    audio: Frame
    speech_s: float


@dataclass(frozen=True)
class SpeechDiscarded:
    reason: str


EndpointEvent = SpeechStarted | SpeechEnded | SpeechDiscarded


class Endpointer:
    """Turns per-frame speech probabilities into utterances (hands-free mode)."""

    def __init__(
        self,
        *,
        start_threshold: float = 0.5,
        end_threshold: float = 0.35,
        start_frames: int = 3,
        min_speech_s: float = 0.25,
        end_silence_s: float = 0.75,
        max_utterance_s: float = 45.0,
        preroll_s: float = 0.32,
    ) -> None:
        self.start_threshold = start_threshold
        self.end_threshold = end_threshold
        self.start_frames = start_frames
        self.min_speech_frames = max(1, round(min_speech_s / FRAME_S))
        self.end_silence_frames = max(1, round(end_silence_s / FRAME_S))
        self.max_frames = round(max_utterance_s / FRAME_S)
        self._preroll: deque[Frame] = deque(maxlen=max(1, round(preroll_s / FRAME_S)))
        self.reset()

    def reset(self) -> None:
        self._preroll.clear()
        self._frames: list[Frame] = []
        self._in_speech = False
        self._run = 0
        self._silence = 0
        self._speech_frames = 0

    @property
    def in_speech(self) -> bool:
        return self._in_speech

    @property
    def trailing_silence_s(self) -> float:
        return self._silence * FRAME_S if self._in_speech else 0.0

    @property
    def frames(self) -> list[Frame]:
        """Frames of the utterance in progress (for partial transcripts)."""
        return self._frames

    def begin_with(self, frames: list[Frame]) -> None:
        """Start an utterance from frames already captured (e.g. during barge-in)."""
        self.reset()
        self._frames = list(frames)
        self._in_speech = True
        self._speech_frames = len(frames)

    def process(self, frame: Frame, prob: float) -> EndpointEvent | None:
        if not self._in_speech:
            self._preroll.append(frame)
            self._run = self._run + 1 if prob >= self.start_threshold else 0
            if self._run >= self.start_frames:
                self._in_speech = True
                self._frames = list(self._preroll)
                self._preroll.clear()
                self._speech_frames = self._run
                self._silence = 0
                return SpeechStarted()
            return None

        self._frames.append(frame)
        if prob >= self.end_threshold:
            self._speech_frames += 1
            self._silence = 0
        else:
            self._silence += 1
        if self._silence >= self.end_silence_frames or len(self._frames) >= self.max_frames:
            return self._finish()
        return None

    def _finish(self) -> EndpointEvent:
        frames, speech = self._frames, self._speech_frames
        # Keep a short tail of silence; drop the rest.
        tail = max(0, self._silence - round(0.2 / FRAME_S))
        if tail:
            frames = frames[:-tail]
        self.reset()
        if speech < self.min_speech_frames:
            return SpeechDiscarded("too_short")
        audio = np.concatenate(frames).astype(np.float32) if frames else np.zeros(0, np.float32)
        return SpeechEnded(audio, speech * FRAME_S)


class BargeInDetector:
    """Decides when the user is talking over Setshine.

    Through loudspeakers the microphone also hears Setshine's own voice, which
    a VAD happily reports as speech. The detector models that echo as
    ``gain × recent playback peak`` (the peak covers acoustic and buffering
    delay) plus the room's noise floor, and counts a frame only when it is
    speech *and* clearly louder than the echo explains.

    The gain is learned as the 90th percentile of mic/playback ratios during
    the first moments of playback, which never trigger, and then adapts slowly
    from frames that aren't interruptions. With headphones it stays near zero,
    so detection is quick.
    """

    WARM_UP_S = 0.4
    MAX_GAIN = 3.0
    PEAK_HOLD_S = 0.25

    def __init__(self, *, min_speech_s: float = 0.35, sensitivity: float = 0.5) -> None:
        self.min_frames = max(1, round(min_speech_s / FRAME_S))
        # sensitivity 0 → strict, 1 → eager
        self.prob_threshold = 0.85 - 0.25 * sensitivity
        self.echo_ratio = 2.6 - 1.2 * sensitivity
        self.reset()

    def reset(self) -> None:
        self._noise = 0.004
        self._gain = 0.0
        self._run = 0
        self._warm: list[float] = []
        self._warm_frames = 0
        self._playback: deque[float] = deque(maxlen=max(1, round(self.PEAK_HOLD_S / FRAME_S)))
        self._recent: deque[Frame] = deque(maxlen=round(1.0 / FRAME_S))

    @property
    def captured(self) -> list[Frame]:
        """Recent frames, so the interrupting words aren't lost."""
        return list(self._recent)

    @property
    def warming_up(self) -> bool:
        return self._warm_frames * FRAME_S < self.WARM_UP_S

    def _learn(self, level: float, peak: float | None) -> None:
        if peak is not None and peak > 0.01:
            ratio = min(level / peak, self.MAX_GAIN)
            if self.warming_up:
                self._warm.append(ratio)
                self._warm_frames += 1
                if not self.warming_up:
                    self._gain = float(np.percentile(self._warm, 90))
            else:
                alpha = 0.02 if ratio > self._gain else 0.005
                self._gain += alpha * (ratio - self._gain)
        else:
            # Speaker silent (or unknown): the mic hears only the room.
            alpha = 0.3 if level < self._noise else 0.03
            self._noise = max(0.002, self._noise + alpha * (min(level, 0.05) - self._noise))
            if peak is None:
                self._warm_frames += 1

    def process(self, frame: Frame, prob: float, playback: float | None = None) -> bool:
        """``playback`` is the speaker's current output RMS, when known."""
        self._recent.append(frame)
        level = rms(frame)
        peak: float | None = None
        if playback is not None:
            self._playback.append(playback)
            peak = max(self._playback)
        if self.warming_up:
            self._learn(level, peak)
            return False
        echo = self._gain * peak if peak is not None else 0.0
        threshold = max(max(self._noise, echo) * self.echo_ratio, 0.012)
        if prob >= self.prob_threshold and level >= threshold:
            self._run += 1
        else:
            self._run = max(0, self._run - 1) if self._run > 2 else 0
            self._learn(level, peak)
        return self._run >= self.min_frames

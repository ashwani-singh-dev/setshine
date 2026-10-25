"""Microphone capture and speaker playback through PortAudio (sounddevice).

Audio callbacks run on PortAudio's real-time thread. They only copy samples
and hand them off; all decisions happen on the core event loop.
"""

from __future__ import annotations

import logging
import threading
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import numpy as np
import numpy.typing as npt

from setshine.core.errors import MicrophoneUnavailable, PlaybackError
from setshine.core.types import AudioClip
from setshine.voice.audio_utils import resample, rms

log = logging.getLogger(__name__)

Frame = npt.NDArray[np.float32]


def _sd() -> Any:
    import sounddevice

    return sounddevice


def list_devices() -> dict[str, Any]:
    """Audio devices by name. Indexes change when devices connect, names don't."""
    try:
        sd = _sd()
        devices = sd.query_devices()
        default_in, default_out = sd.default.device
    except Exception as exc:
        log.warning("audio device query failed: %s", type(exc).__name__)
        return {"inputs": [], "outputs": [], "error": "Audio devices couldn't be listed."}
    inputs, outputs = [], []
    for index, dev in enumerate(devices):
        entry = {
            "name": dev["name"],
            "sampleRate": int(dev["default_samplerate"]),
            "bluetooth": "buds" in dev["name"].lower() or "airpods" in dev["name"].lower(),
        }
        if dev["max_input_channels"] > 0:
            inputs.append({**entry, "default": index == default_in})
        if dev["max_output_channels"] > 0:
            outputs.append({**entry, "default": index == default_out})
    return {"inputs": inputs, "outputs": outputs}


def _device_index(name: str | None, kind: str) -> int | None:
    if not name:
        return None
    sd = _sd()
    key = "max_input_channels" if kind == "input" else "max_output_channels"
    for index, dev in enumerate(sd.query_devices()):
        if dev["name"] == name and dev[key] > 0:
            return index
    return None  # fall back to the system default if the device is gone


class MicrophoneInput:
    """Delivers 512-sample mono float32 frames at 16 kHz."""

    sample_rate = 16_000
    frame_samples = 512

    def __init__(self) -> None:
        self._stream: Any = None
        self._lock = threading.Lock()
        self._on_frame: Callable[[Frame], None] | None = None
        self._pending = np.zeros(0, dtype=np.float32)
        self._native_rate = self.sample_rate
        self.overflows = 0
        self.device_name: str | None = None

    @property
    def active(self) -> bool:
        with self._lock:
            return self._stream is not None and bool(self._stream.active)

    def start(self, on_frame: Callable[[Frame], None], device: str | None = None) -> None:
        with self._lock:
            if self._stream is not None:
                self._on_frame = on_frame
                return
            sd = _sd()
            index = _device_index(device, "input")
            self._on_frame = on_frame
            self._pending = np.zeros(0, dtype=np.float32)
            stream = None
            for rate in (self.sample_rate, None):
                try:
                    native = rate or int(sd.query_devices(index, "input")["default_samplerate"])
                    stream = sd.InputStream(
                        samplerate=native,
                        channels=1,
                        dtype="float32",
                        blocksize=self.frame_samples if rate else 0,
                        device=index,
                        callback=self._callback,
                        latency="low",
                    )
                    self._native_rate = native
                    break
                except Exception as exc:
                    log.info("input stream at %s Hz failed: %s", rate, type(exc).__name__)
                    stream = None
            if stream is None:
                raise MicrophoneUnavailable(
                    "Setshine can't use the microphone.",
                    reason="macOS didn't open the input device.",
                    action="Check the microphone in Settings › Voice.",
                    action_id="open_voice",
                )
            try:
                stream.start()
            except Exception as exc:
                stream.close()
                raise MicrophoneUnavailable(
                    "Setshine can't use the microphone.",
                    reason="The input device refused to start.",
                    action="Choose another microphone in Settings › Voice.",
                    action_id="open_voice",
                ) from exc
            self._stream = stream
            info = sd.query_devices(stream.device, "input")
            self.device_name = info["name"]
            log.info("microphone open: rate=%s", self._native_rate)

    def stop(self) -> None:
        with self._lock:
            stream, self._stream = self._stream, None
            self._on_frame = None
        if stream is not None:
            try:
                stream.stop()
                stream.close()
            except Exception:
                log.info("microphone close raised", exc_info=True)
            log.info("microphone closed")

    def _callback(self, indata: Any, frames: int, time_info: Any, status: Any) -> None:
        if status and status.input_overflow:
            self.overflows += 1
        handler = self._on_frame
        if handler is None:
            return
        data = np.asarray(indata[:, 0], dtype=np.float32).copy()
        if self._native_rate != self.sample_rate:
            data = resample(data, self._native_rate, self.sample_rate)
        if len(data) == self.frame_samples and len(self._pending) == 0:
            handler(data)
            return
        self._pending = np.concatenate([self._pending, data])
        while len(self._pending) >= self.frame_samples:
            frame, self._pending = (
                self._pending[: self.frame_samples],
                self._pending[self.frame_samples :],
            )
            handler(frame)


@dataclass
class _Segment:
    tag: str
    index: int
    samples: Frame
    pos: int = 0


PlaybackEvent = tuple[str, str, int]  # ("started" | "finished", tag, index)


class SpeakerOutput:
    """Queued playback with instant flush and stale-audio suppression.

    Every segment carries the turn tag it belongs to. Only segments whose tag
    matches the current tag are played; anything else is dropped unheard, so
    a cancelled reply can never leak sound after an interruption.
    """

    sample_rate = 24_000
    block = 480  # 20 ms

    def __init__(self) -> None:
        self._stream: Any = None
        self._queue: deque[_Segment] = deque()
        self._current: _Segment | None = None
        self._tag: str | None = None
        self._lock = threading.Lock()
        self._level = 0.0
        self._volume = 1.0
        self.device: str | None = None
        self.on_event: Callable[[PlaybackEvent], None] | None = None

    @property
    def busy(self) -> bool:
        with self._lock:
            return self._current is not None or bool(self._queue)

    @property
    def level(self) -> float:
        return self._level

    def set_tag(self, tag: str | None) -> None:
        with self._lock:
            self._tag = tag
            self._queue = deque(s for s in self._queue if s.tag == tag)
            if self._current is not None and self._current.tag != tag:
                self._current = None

    def play(self, clip: AudioClip, *, tag: str, index: int = 0) -> None:
        samples = clip.samples
        if clip.sample_rate != self.sample_rate:
            samples = resample(samples, clip.sample_rate, self.sample_rate)
        with self._lock:
            if tag != self._tag:
                return
            self._queue.append(_Segment(tag, index, samples.astype(np.float32)))
        self._ensure_stream()

    def flush(self) -> None:
        with self._lock:
            self._queue.clear()
            self._current = None
            self._level = 0.0

    def _ensure_stream(self) -> None:
        with self._lock:
            if self._stream is not None and self._stream.active:
                return
            old, self._stream = self._stream, None
        if old is not None:
            try:
                old.close()
            except Exception:
                log.debug("closing stale output stream failed", exc_info=True)
        sd = _sd()
        try:
            stream = sd.OutputStream(
                samplerate=self.sample_rate,
                channels=1,
                dtype="float32",
                blocksize=self.block,
                device=_device_index(self.device, "output"),
                callback=self._callback,
                latency="low",
            )
            stream.start()
        except Exception as exc:
            self.flush()
            raise PlaybackError(
                "Setshine can't play audio.",
                reason="The output device didn't open.",
                action="Choose another speaker in Settings › Voice.",
                action_id="open_voice",
            ) from exc
        with self._lock:
            self._stream = stream

    def close(self) -> None:
        with self._lock:
            stream, self._stream = self._stream, None
        if stream is not None:
            try:
                stream.stop()
                stream.close()
            except Exception:
                log.debug("output close raised", exc_info=True)

    def close_if_idle(self) -> None:
        if not self.busy:
            self.close()

    def _callback(self, outdata: Any, frames: int, time_info: Any, status: Any) -> None:
        out = np.zeros(frames, dtype=np.float32)
        events: list[PlaybackEvent] = []
        filled = 0
        with self._lock:
            while filled < frames:
                if self._current is None:
                    if not self._queue:
                        break
                    self._current = self._queue.popleft()
                    events.append(("started", self._current.tag, self._current.index))
                seg = self._current
                take = min(frames - filled, len(seg.samples) - seg.pos)
                out[filled : filled + take] = seg.samples[seg.pos : seg.pos + take]
                seg.pos += take
                filled += take
                if seg.pos >= len(seg.samples):
                    events.append(("finished", seg.tag, seg.index))
                    self._current = None
            self._level = rms(out[:filled]) if filled else 0.0
        outdata[:, 0] = out * self._volume
        handler = self.on_event
        if handler is not None:
            for event in events:
                handler(event)

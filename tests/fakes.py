"""Labelled test doubles. None of these are used by the application itself.

Every fake identifies itself with ``id`` starting with ``fake`` so a test can
never be mistaken for a real provider.
"""

from __future__ import annotations

import asyncio
import threading
import time
from collections.abc import AsyncIterator, Callable, Sequence
from typing import Any, cast

import numpy as np

from setshine.core.errors import ProviderError
from setshine.core.events import LLMEvent, ResponseCompleted, TextDelta, ToolCallRequested
from setshine.core.types import (
    AudioClip,
    Capability,
    GenerationRequest,
    Location,
    ModelInfo,
    ProviderHealth,
    ToolCall,
    Transcript,
    VoiceInfo,
)

Script = Sequence[LLMEvent | Exception | float]


class FakeLLM:
    """Plays back scripted events. A float in the script means "sleep this long"."""

    id = "fake-llm"
    display_name = "Fake LLM"

    def __init__(
        self, scripts: list[Script] | None = None, *, location: Location = "local"
    ) -> None:
        self.scripts = list(scripts or [])
        self.requests: list[GenerationRequest] = []
        self.location: Location = location
        self.cancelled = 0
        self.capabilities = frozenset({Capability.STREAMING, Capability.TOOLS})

    def capabilities_for(self, model: str) -> frozenset[Capability]:
        return self.capabilities

    async def health(self) -> ProviderHealth:
        return ProviderHealth("available", "fake")

    async def list_models(self) -> list[ModelInfo]:
        return [ModelInfo("fake-llm", "fake-model", "Fake model", "local", self.capabilities)]

    async def stream(self, request: GenerationRequest) -> AsyncIterator[LLMEvent]:
        self.requests.append(request)
        script = self.scripts.pop(0) if self.scripts else [TextDelta("ok"), ResponseCompleted()]
        try:
            for item in script:
                if isinstance(item, float):
                    await asyncio.sleep(item)
                elif isinstance(item, Exception):
                    raise item
                else:
                    yield cast(LLMEvent, item)
        except asyncio.CancelledError:
            self.cancelled += 1
            raise

    async def aclose(self) -> None:
        pass


def text_script(*parts: str, delay: float = 0.0) -> list[LLMEvent | float]:
    out: list[LLMEvent | float] = []
    for p in parts:
        if delay:
            out.append(delay)
        out.append(TextDelta(p))
    out.append(ResponseCompleted())
    return out


def tool_script(name: str, args: dict[str, Any], call_id: str = "call_1") -> list[LLMEvent]:
    return [ToolCallRequested(ToolCall(call_id, name, args)), ResponseCompleted("tool_calls")]


class FakeSTT:
    id = "fake-stt"
    display_name = "Fake STT"
    location: Location = "local"

    def __init__(
        self, texts: list[str] | None = None, *, delay: float = 0.0, error: Exception | None = None
    ) -> None:
        self.texts = list(texts or [])
        self.delay = delay
        self.error = error
        self.clips: list[AudioClip] = []

    async def health(self) -> ProviderHealth:
        return ProviderHealth("available")

    async def transcribe(
        self, clip: AudioClip, *, language: str | None = None, prompt: str | None = None
    ) -> Transcript:
        self.clips.append(clip)
        if self.delay:
            await asyncio.sleep(self.delay)
        if self.error:
            raise self.error
        text = self.texts.pop(0) if self.texts else ""
        return Transcript(text, "en", clip.duration_s, self.delay)


class FakeTTS:
    """Returns a tone whose length is proportional to the text."""

    id = "fake-tts"
    display_name = "Fake TTS"
    location: Location = "local"
    sample_rate = 24_000

    def __init__(
        self, *, seconds_per_char: float = 0.01, delay: float = 0.0, fail_on: str | None = None
    ) -> None:
        self.spc = seconds_per_char
        self.delay = delay
        self.fail_on = fail_on
        self.spoken: list[str] = []
        self.tones: list[str | None] = []
        self.speeds: list[float] = []

    async def health(self) -> ProviderHealth:
        return ProviderHealth("available")

    async def list_voices(self) -> list[VoiceInfo]:
        return [VoiceInfo("fake_voice", "Fake", "en-US", provider=self.id)]

    async def synthesize(
        self, text: str, *, voice: str, speed: float = 1.0, tone: str | None = None
    ) -> AudioClip:
        from setshine.core.errors import SpeechSynthesisError

        self.tones.append(tone)
        self.speeds.append(speed)

        if self.delay:
            await asyncio.sleep(self.delay)
        if self.fail_on and self.fail_on in text:
            raise SpeechSynthesisError("fake synthesis failure")
        self.spoken.append(text)
        n = max(1, int(len(text) * self.spc * self.sample_rate))
        t = np.arange(n) / self.sample_rate
        return AudioClip((0.2 * np.sin(2 * np.pi * 220 * t)).astype(np.float32), self.sample_rate)


class FakeMic:
    """Pushes frames to the assistant on demand (``feed``) from a worker thread."""

    sample_rate = 16_000
    frame_samples = 512

    def __init__(self) -> None:
        self._on_frame: Callable[[np.ndarray], None] | None = None
        self.starts = 0
        self.stops = 0
        self.device_name = "Fake microphone"

    @property
    def active(self) -> bool:
        return self._on_frame is not None

    def start(self, on_frame: Callable[[np.ndarray], None], device: str | None = None) -> None:
        self.starts += 1
        self._on_frame = on_frame

    def stop(self) -> None:
        if self._on_frame is not None:
            self.stops += 1
        self._on_frame = None

    def feed(self, samples: np.ndarray, *, realtime: bool = False) -> None:
        for i in range(0, len(samples) - self.frame_samples + 1, self.frame_samples):
            handler = self._on_frame
            if handler is None:
                return
            handler(samples[i : i + self.frame_samples].astype(np.float32))
            if realtime:
                time.sleep(self.frame_samples / self.sample_rate)


def speech_like(seconds: float, amplitude: float = 0.3, rate: int = 16_000) -> np.ndarray:
    """A voiced, amplitude-modulated signal that energy VADs treat as speech."""
    t = np.arange(int(seconds * rate)) / rate
    carrier = np.sin(2 * np.pi * 180 * t) + 0.5 * np.sin(2 * np.pi * 360 * t)
    envelope = 0.6 + 0.4 * np.sin(2 * np.pi * 4 * t)
    return (amplitude * carrier * envelope / 1.5).astype(np.float32)


def silence(seconds: float, rate: int = 16_000) -> np.ndarray:
    rng = np.random.default_rng(0)
    return (rng.standard_normal(int(seconds * rate)) * 0.0005).astype(np.float32)


class FakeSpeaker:
    """Consumes queued audio in (scaled) real time on a thread, like PortAudio."""

    sample_rate = 24_000

    def __init__(self, *, speed: float = 20.0) -> None:
        self.speed = speed  # >1 plays faster than real time to keep tests quick
        self.on_event: Callable[[tuple[str, str, int]], None] | None = None
        self._queue: list[tuple[str, int, int]] = []  # (tag, index, samples)
        self._tag: str | None = None
        self._lock = threading.Lock()
        self._current: tuple[str, int, int] | None = None
        self._remaining = 0
        self.played: list[tuple[str, int]] = []
        self.dropped = 0
        self.flushes = 0
        self.device: str | None = None
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    @property
    def busy(self) -> bool:
        with self._lock:
            return self._current is not None or bool(self._queue)

    @property
    def level(self) -> float:
        return 0.1 if self.busy else 0.0

    def set_tag(self, tag: str | None) -> None:
        with self._lock:
            self._tag = tag
            before = len(self._queue)
            self._queue = [s for s in self._queue if s[0] == tag]
            self.dropped += before - len(self._queue)
            if self._current and self._current[0] != tag:
                self._current = None

    def play(self, clip: AudioClip, *, tag: str, index: int = 0) -> None:
        with self._lock:
            if tag != self._tag:
                self.dropped += 1
                return
            self._queue.append((tag, index, len(clip.samples)))

    def flush(self) -> None:
        with self._lock:
            self.flushes += 1
            self._queue.clear()
            self._current = None

    def close(self) -> None:
        self.closes = getattr(self, "closes", 0) + 1

    def close_if_idle(self) -> None:
        if not self.busy:
            self.close()

    def shutdown(self) -> None:
        self._stop.set()

    def _run(self) -> None:
        block = 480
        while not self._stop.is_set():
            events = []
            with self._lock:
                if self._current is None and self._queue:
                    self._current = self._queue.pop(0)
                    self._remaining = self._current[2]
                    events.append(("started", self._current[0], self._current[1]))
                    self.played.append((self._current[0], self._current[1]))
                if self._current is not None:
                    self._remaining -= block
                    if self._remaining <= 0:
                        events.append(("finished", self._current[0], self._current[1]))
                        self._current = None
            for e in events:
                if self.on_event:
                    self.on_event(e)
            time.sleep(block / self.sample_rate / self.speed)


class FailingLLM(FakeLLM):
    def __init__(self, error: ProviderError) -> None:
        super().__init__([[error]])

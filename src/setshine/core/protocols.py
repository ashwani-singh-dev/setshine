"""Stable interfaces between Setshine's core and its replaceable parts.

A new provider implements one of these protocols, registers its capabilities
and configuration, and needs no change to the conversation engine or voice
pipeline. Implementations contain no UI logic.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable, Sequence
from typing import Any, Protocol, runtime_checkable

import numpy as np
import numpy.typing as npt

from setshine.core.events import LLMEvent
from setshine.core.types import (
    AudioClip,
    GenerationRequest,
    Location,
    ModelInfo,
    ProviderHealth,
    Transcript,
    VoiceInfo,
)


@runtime_checkable
class LLMProvider(Protocol):
    """A language-model backend.

    ``stream`` yields :data:`LLMEvent` values and must end with exactly one
    ``ResponseCompleted`` unless it raises a :class:`ProviderError`. Cancelling
    the consuming task must stop the underlying request.
    """

    @property
    def id(self) -> str: ...

    @property
    def display_name(self) -> str: ...

    @property
    def location(self) -> Location: ...

    async def health(self) -> ProviderHealth: ...

    async def list_models(self) -> list[ModelInfo]: ...

    def stream(self, request: GenerationRequest) -> AsyncIterator[LLMEvent]: ...

    async def aclose(self) -> None: ...


@runtime_checkable
class SpeechToTextProvider(Protocol):
    @property
    def id(self) -> str: ...

    @property
    def display_name(self) -> str: ...

    @property
    def location(self) -> Location: ...

    async def health(self) -> ProviderHealth: ...

    async def transcribe(
        self, clip: AudioClip, *, language: str | None = None, prompt: str | None = None
    ) -> Transcript: ...


@runtime_checkable
class TextToSpeechProvider(Protocol):
    """Synthesises one short chunk (about a sentence) at a time.

    Chunking keeps time-to-first-audio short and lets the player drop
    everything not yet spoken when the user interrupts.
    """

    @property
    def id(self) -> str: ...

    @property
    def display_name(self) -> str: ...

    @property
    def location(self) -> Location: ...

    async def health(self) -> ProviderHealth: ...

    async def list_voices(self) -> list[VoiceInfo]: ...

    async def synthesize(
        self, text: str, *, voice: str, speed: float = 1.0, tone: str | None = None
    ) -> AudioClip: ...


FrameCallback = Callable[[npt.NDArray[np.float32]], None]


class AudioInputProvider(Protocol):
    """Microphone capture. Delivers mono float32 frames at ``sample_rate``."""

    sample_rate: int
    frame_samples: int

    @property
    def active(self) -> bool: ...

    def start(self, on_frame: FrameCallback, device: str | None = None) -> None: ...

    def stop(self) -> None: ...


class AudioOutputProvider(Protocol):
    """Speaker playback with immediate, sample-accurate flushing."""

    def play(self, clip: AudioClip, *, tag: str) -> None: ...

    def flush(self) -> None: ...

    def set_tag(self, tag: str | None) -> None: ...

    @property
    def busy(self) -> bool: ...

    @property
    def level(self) -> float: ...


class SecretStore(Protocol):
    def get(self, name: str) -> str | None: ...

    def set(self, name: str, value: str) -> None: ...

    def delete(self, name: str) -> None: ...

    def has(self, name: str) -> bool: ...


class MemoryRepository(Protocol):
    def add(self, text: str, kind: str, source: str | None) -> dict[str, Any]: ...

    def update(self, memory_id: str, text: str) -> dict[str, Any]: ...

    def delete(self, memory_id: str) -> None: ...

    def delete_all(self) -> int: ...

    def search(self, query: str, limit: int) -> list[dict[str, Any]]: ...

    def list(self, query: str | None = None) -> list[dict[str, Any]]: ...

    def count(self) -> int: ...


class ToolExecutor(Protocol):
    def specs(self) -> Sequence[Any]: ...

    async def execute(self, call: Any, *, turn_id: str) -> Any: ...

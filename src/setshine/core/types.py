"""Data shapes that cross module boundaries.

Providers translate their own formats into these, so the conversation engine,
voice pipeline and UI never see provider-specific payloads.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any, Literal

import numpy as np
import numpy.typing as npt

Role = Literal["system", "user", "assistant", "tool"]
Location = Literal["local", "cloud"]


@dataclass(frozen=True)
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]
    # Opaque provider token that must be sent back with the call (Gemini thought signatures).
    signature: str | None = None


@dataclass(frozen=True)
class ChatMessage:
    role: Role
    content: str
    tool_calls: tuple[ToolCall, ...] = ()
    tool_call_id: str | None = None
    name: str | None = None


@dataclass(frozen=True)
class ToolSpec:
    """A tool as offered to a model: name, description and JSON Schema parameters."""

    name: str
    description: str
    parameters: dict[str, Any]


@dataclass(frozen=True)
class GenerationRequest:
    model: str
    messages: tuple[ChatMessage, ...]
    tools: tuple[ToolSpec, ...] = ()
    max_output_tokens: int = 1024
    temperature: float | None = None
    reasoning: bool = False
    context_tokens: int | None = None
    timeout_s: float = 120.0


class Capability(StrEnum):
    STREAMING = "streaming"
    TOOLS = "tools"
    REASONING = "reasoning"
    VISION = "vision"
    USAGE = "usage"
    CANCELLATION = "cancellation"


@dataclass(frozen=True)
class ModelInfo:
    """A model a provider can run, with capabilities that were actually reported or verified."""

    provider: str
    id: str
    name: str
    location: Location
    capabilities: frozenset[Capability] = frozenset()
    context_tokens: int | None = None
    size_bytes: int | None = None
    parameter_size: str | None = None
    quantization: str | None = None
    installed: bool = True
    note: str | None = None


ProviderStatus = Literal[
    "available", "connecting", "loading", "not-installed", "not-configured", "unavailable", "error"
]


@dataclass(frozen=True)
class ProviderHealth:
    status: ProviderStatus
    detail: str | None = None


@dataclass(frozen=True)
class AudioClip:
    """Mono float32 PCM in the range [-1, 1]."""

    samples: npt.NDArray[np.float32]
    sample_rate: int

    @property
    def duration_s(self) -> float:
        return len(self.samples) / float(self.sample_rate) if self.sample_rate else 0.0

    def rms(self) -> float:
        if len(self.samples) == 0:
            return 0.0
        return float(np.sqrt(np.mean(np.square(self.samples, dtype=np.float64))))


@dataclass(frozen=True)
class Transcript:
    text: str
    language: str | None = None
    duration_s: float = 0.0
    latency_s: float = 0.0


@dataclass(frozen=True)
class VoiceInfo:
    id: str
    name: str
    language: str  # BCP-47-ish: "en-US", "en-GB", "hi-IN"
    gender: str | None = None
    provider: str = ""
    quality: str | None = None
    tags: tuple[str, ...] = field(default_factory=tuple)

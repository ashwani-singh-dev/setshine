"""Internal event model.

``LLMEvent`` is what every language-model adapter yields; provider-specific
stream formats never leave the adapter. ``AppEvent`` is what services publish
for the UI through the :class:`EventBus`.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Literal

from setshine.core.types import ToolCall

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class TextDelta:
    text: str


@dataclass(frozen=True)
class ToolCallRequested:
    call: ToolCall


@dataclass(frozen=True)
class UsageReported:
    input_tokens: int | None = None
    output_tokens: int | None = None
    tokens_per_second: float | None = None
    load_seconds: float | None = None


FinishReason = Literal["stop", "length", "tool_calls", "cancelled", "other"]


@dataclass(frozen=True)
class ResponseCompleted:
    finish_reason: FinishReason = "stop"


LLMEvent = TextDelta | ToolCallRequested | UsageReported | ResponseCompleted


@dataclass(frozen=True)
class GenerationCancelled:
    turn_id: str
    reason: Literal["user_stop", "interrupted", "superseded", "shutdown"]


@dataclass(frozen=True)
class AppEvent:
    """An event for the UI. ``payload`` must be JSON-serialisable and free of secrets."""

    type: str
    payload: dict[str, Any] = field(default_factory=dict)


Subscriber = Callable[[AppEvent], None]


class EventBus:
    """Thread-safe fan-out of :class:`AppEvent` to subscribers.

    Subscribers must be quick and must not raise; the UI subscriber only
    enqueues. A failing subscriber is logged and skipped so it cannot break the
    voice pipeline.
    """

    def __init__(self) -> None:
        self._subscribers: list[Subscriber] = []
        self._lock = threading.Lock()

    def subscribe(self, fn: Subscriber) -> Callable[[], None]:
        with self._lock:
            self._subscribers.append(fn)

        def unsubscribe() -> None:
            with self._lock:
                if fn in self._subscribers:
                    self._subscribers.remove(fn)

        return unsubscribe

    def publish(self, type_: str, **payload: Any) -> None:
        event = AppEvent(type_, payload)
        with self._lock:
            subscribers = list(self._subscribers)
        for fn in subscribers:
            try:
                fn(event)
            except Exception:
                log.exception("event subscriber failed for %s", type_)

"""The conversation state machine.

All voice and text turns move through these states. Transitions happen on the
core event loop only, and illegal ones raise instead of silently corrupting the
pipeline. See docs/voice-pipeline.md for the diagram.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from enum import StrEnum

from setshine.core.errors import StateTransitionError

log = logging.getLogger(__name__)


class State(StrEnum):
    IDLE = "idle"
    LISTENING = "listening"
    TRANSCRIBING = "transcribing"
    THINKING = "thinking"
    AWAITING_APPROVAL = "awaiting_approval"
    SPEAKING = "speaking"
    INTERRUPTED = "interrupted"
    ERROR = "error"


S = State

TRANSITIONS: dict[State, frozenset[State]] = {
    S.IDLE: frozenset({S.LISTENING, S.THINKING, S.ERROR}),
    S.LISTENING: frozenset({S.TRANSCRIBING, S.IDLE, S.ERROR}),
    # A new push-to-talk press abandons a transcription in progress.
    S.TRANSCRIBING: frozenset({S.THINKING, S.IDLE, S.LISTENING, S.ERROR}),
    S.THINKING: frozenset({S.SPEAKING, S.AWAITING_APPROVAL, S.IDLE, S.INTERRUPTED, S.ERROR}),
    S.AWAITING_APPROVAL: frozenset({S.THINKING, S.IDLE, S.INTERRUPTED, S.ERROR}),
    # SPEAKING → THINKING: a sentence finished playing while the model is still
    # generating (for example after a tool call).
    S.SPEAKING: frozenset({S.IDLE, S.INTERRUPTED, S.THINKING, S.AWAITING_APPROVAL, S.ERROR}),
    S.INTERRUPTED: frozenset({S.LISTENING, S.IDLE, S.THINKING, S.ERROR}),
    S.ERROR: frozenset({S.IDLE, S.LISTENING, S.THINKING}),
}

Listener = Callable[[State, State, str | None], None]


class StateMachine:
    def __init__(self) -> None:
        self._state = State.IDLE
        self._listeners: list[Listener] = []

    @property
    def state(self) -> State:
        return self._state

    def on_change(self, fn: Listener) -> None:
        self._listeners.append(fn)

    def can(self, target: State) -> bool:
        return target == self._state or target in TRANSITIONS[self._state]

    def to(self, target: State, detail: str | None = None) -> None:
        if target == self._state:
            # Re-entering a state only refreshes its detail line.
            self._notify(self._state, target, detail)
            return
        if target not in TRANSITIONS[self._state]:
            raise StateTransitionError(
                "Setshine got out of step.",
                reason=f"{self._state} → {target} isn't a valid transition.",
            )
        previous, self._state = self._state, target
        log.debug("state %s -> %s", previous, target)
        self._notify(previous, target, detail)

    def force_idle(self, detail: str | None = None) -> None:
        """Recover from any state; used after errors and on shutdown."""
        previous, self._state = self._state, State.IDLE
        self._notify(previous, State.IDLE, detail)

    def _notify(self, previous: State, current: State, detail: str | None) -> None:
        for fn in list(self._listeners):
            try:
                fn(previous, current, detail)
            except Exception:
                log.exception("state listener failed")

"""Latency metrics for the critical paths.

Values are durations in milliseconds measured with a monotonic clock. Only
numbers and names are recorded — never content.
"""

from __future__ import annotations

import statistics
import threading
import time
from collections import deque
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

# Metric names used across the app, so the diagnostics screen can label them.
METRIC_LABELS = {
    "startup": "App startup (launch → window ready)",
    "engine_init": "Engine initialisation",
    "llm_first_token": "Time to first token",
    "llm_tokens_per_s": "Generation speed (tokens/s)",
    "llm_load": "Model load",
    "stt_latency": "Speech recognition",
    "tts_latency": "Speech synthesis (first chunk)",
    "first_audio": "Time to first audio (end of speech → sound)",
    "interrupt_latency": "Interruption response",
    "tool_duration": "Tool execution",
}


class Metrics:
    def __init__(self, window: int = 50) -> None:
        self._series: dict[str, deque[float]] = {}
        self._counters: dict[str, int] = {}
        self._window = window
        self._lock = threading.Lock()

    def record(self, name: str, value: float) -> None:
        with self._lock:
            self._series.setdefault(name, deque(maxlen=self._window)).append(float(value))

    def increment(self, name: str, by: int = 1) -> None:
        with self._lock:
            self._counters[name] = self._counters.get(name, 0) + by

    @contextmanager
    def timer(self, name: str) -> Iterator[None]:
        start = time.monotonic()
        try:
            yield
        finally:
            self.record(name, (time.monotonic() - start) * 1000.0)

    def summary(self) -> dict[str, Any]:
        with self._lock:
            series = {k: list(v) for k, v in self._series.items()}
            counters = dict(self._counters)
        out: dict[str, Any] = {"series": {}, "counters": counters}
        for name, values in series.items():
            if not values:
                continue
            ordered = sorted(values)
            out["series"][name] = {
                "label": METRIC_LABELS.get(name, name),
                "last": round(values[-1], 1),
                "p50": round(statistics.median(ordered), 1),
                "p90": round(ordered[min(len(ordered) - 1, int(len(ordered) * 0.9))], 1),
                "count": len(values),
            }
        return out

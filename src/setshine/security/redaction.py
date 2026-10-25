"""Remove credentials from text before it is logged or shown in diagnostics."""

from __future__ import annotations

import re
import threading

_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"sk-ant-[A-Za-z0-9_\-]{10,}"),  # Anthropic
    re.compile(r"sk-(?:proj-|svcacct-)?[A-Za-z0-9_\-]{16,}"),  # OpenAI
    re.compile(r"AIza[0-9A-Za-z_\-]{30,}"),  # Google
    re.compile(r"xi-[A-Za-z0-9]{16,}|sk_[A-Za-z0-9]{32,}"),  # ElevenLabs
    re.compile(r"(?i)\b(bearer)\s+[A-Za-z0-9._\-]{12,}"),
    re.compile(
        r"(?i)(api[_-]?key|x-api-key|authorization|token|secret)(\"?\s*[:=]\s*\"?)[^\s\"',}]{8,}"
    ),
)

REDACTED = "[redacted]"


class _KnownSecrets:
    """Exact secret values registered at runtime (e.g. loaded API keys)."""

    def __init__(self) -> None:
        self._values: set[str] = set()
        self._lock = threading.Lock()

    def add(self, value: str) -> None:
        if value and len(value) >= 8:
            with self._lock:
                self._values.add(value)

    def discard(self, value: str) -> None:
        with self._lock:
            self._values.discard(value)

    def snapshot(self) -> tuple[str, ...]:
        with self._lock:
            return tuple(self._values)


known_secrets = _KnownSecrets()


def redact(text: str) -> str:
    if not text:
        return text
    for value in known_secrets.snapshot():
        text = text.replace(value, REDACTED)
    for pattern in _PATTERNS:
        if pattern.groups >= 2:
            text = pattern.sub(lambda m: f"{m.group(1)}{m.group(2)}{REDACTED}", text)
        elif pattern.groups == 1:
            text = pattern.sub(lambda m: f"{m.group(1)} {REDACTED}", text)
        else:
            text = pattern.sub(REDACTED, text)
    return text

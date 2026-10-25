"""Emotional tone of a reply.

The model opens each reply with a tag such as ``[[tone:empathetic]]``. The
tag is removed from the text before anything is shown, stored or spoken, and
the tone shapes delivery: speaking pace and pitch for local voices, a tone
instruction for cloud voices, and a small label in the UI. If a model leaves
the tag out, nothing breaks; the reply simply has no tone.
"""

from __future__ import annotations

import re

TONES = (
    "calm", "warm", "cheerful", "excited", "empathetic", "serious", "playful", "curious", "reassuring",
)  # fmt: skip
TAG = re.compile(r"\[\[\s*tone\s*:\s*([a-zA-Z]+)\s*\]\]")

# Gentle changes only: a voice that lurches between speeds sounds broken, not emotional.
PACE = {
    "excited": 1.07, "cheerful": 1.05, "playful": 1.05, "curious": 1.02, "warm": 1.0,
    "calm": 0.95, "reassuring": 0.95, "empathetic": 0.93, "serious": 0.96,
}  # fmt: skip


class ToneFilter:
    """Strips a leading tone tag from streamed text and reports the tone."""

    def __init__(self) -> None:
        self._buffer = ""
        self._decided = False
        self.tone: str | None = None

    def feed(self, delta: str) -> str:
        if self._decided:
            return TAG.sub("", delta)
        self._buffer += delta
        head = self._buffer.lstrip()
        if not head:
            return ""
        if head.startswith("[[") or "[[".startswith(head):
            match = TAG.match(head)
            if match:
                name = match.group(1).lower()
                self.tone = name if name in TONES else None
                self._decided = True
                rest, self._buffer = head[match.end() :].lstrip(), ""
                return rest
            if "]]" in head or len(head) > 40:  # not a tone tag after all
                return self._release()
            return ""  # wait for the rest of the tag
        return self._release()

    def flush(self) -> str:
        return "" if self._decided else self._release()

    def _release(self) -> str:
        self._decided = True
        out, self._buffer = TAG.sub("", self._buffer), ""
        return out

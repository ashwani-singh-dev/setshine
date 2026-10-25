"""Turn streamed model text into speakable chunks.

The segmenter receives text deltas as they stream and releases a chunk as soon
as a sentence (or, for the very first chunk, a clause) is complete, so speech
can start long before the reply is finished. Markdown is removed and code
blocks are never read aloud.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

_ABBREVIATIONS = {
    "mr",
    "mrs",
    "ms",
    "dr",
    "prof",
    "sr",
    "jr",
    "st",
    "vs",
    "etc",
    "e.g",
    "i.e",
    "approx",
    "no",
    "fig",
    "inc",
    "ltd",
    "co",
    "u.s",
    "u.k",
    "a.m",
    "p.m",
}
_SENTENCE_END = re.compile(r"([.!?।]+[\"')\]]*)(\s+|$)")
_CLAUSE_END = re.compile(r"([,;:—–])\s+")
# Words a spoken phrase can naturally break before (English and Hindi).
_PHRASE_BREAK = re.compile(
    r"\s(?=(?:and|but|or|so|because|which|who|that|when|while|if|although|though|since|where|"
    r"then|और|लेकिन|क्योंकि|जो|कि|तो|पर|जब|अगर)\s)",
    re.IGNORECASE,
)
_DEVANAGARI = re.compile(r"[ऀ-ॿ]")
_LETTER = re.compile(r"[^\W\d_]", re.UNICODE)

FIRST_CHUNK_MIN_CHARS = 24
# The first chunk is kept short so speech starts quickly; synthesis time grows
# with text length (measured ~0.6 s for a clause, ~1.3 s for a long sentence).
FIRST_CHUNK_TARGET_CHARS = 48
MIN_CHARS = 12
SOFT_MAX_CHARS = 150
MAX_CHARS = 220


@dataclass(frozen=True)
class SpeechChunk:
    text: str
    language: str  # "hi" when the chunk is mostly Devanagari, else "en"


def detect_language(text: str) -> str:
    """ "hi" when Devanagari is a real part of the text (an English voice can't read it)."""
    deva = len(_DEVANAGARI.findall(text))
    latin = sum(1 for ch in text if ch.isascii() and ch.isalpha())
    if deva == 0:
        return "en"
    return "hi" if deva / (deva + latin) >= 0.2 else "en"


def clean_for_speech(text: str) -> str:
    """Strip markdown syntax so the voice reads words, not symbols."""
    text = re.sub(r"`([^`]+)`", r"\1", text)  # inline code → its content
    text = re.sub(r"!\[([^\]]*)\]\([^)]*\)", r"\1", text)  # images
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)  # links → link text
    text = re.sub(r"https?://\S+", "the link on screen", text)
    text = re.sub(r"(?m)^\s{0,3}#{1,6}\s*", "", text)  # headings
    text = re.sub(r"(?m)^\s*(?:[-*+•]|\d+[.)])\s+", "", text)  # list markers
    text = re.sub(r"(?m)^\s*>\s?", "", text)  # quotes
    text = re.sub(r"(\*\*|__|\*|_|~~)(?=\S)(.+?)(?<=\S)\1", r"\2", text)  # emphasis
    text = re.sub(r"(?m)^\s*\|?(\s*:?-{3,}:?\s*\|)+\s*$", "", text)  # table rules
    text = text.replace("|", ", ")
    text = re.sub(r"[ \t]+", " ", text)
    return text.strip()


class SpeechSegmenter:
    def __init__(self) -> None:
        self._buffer = ""
        self._in_code = False
        self._announced_code = False
        self._emitted_any = False
        self._pending_line = ""

    def feed(self, delta: str) -> list[SpeechChunk]:
        """Add streamed text; return chunks that are ready to speak."""
        self._pending_line += delta
        out: list[SpeechChunk] = []
        # Process complete lines so fences are detected reliably.
        while "\n" in self._pending_line:
            line, self._pending_line = self._pending_line.split("\n", 1)
            out.extend(self._consume_line(line + "\n"))
        # Text on an unfinished line can still be spoken if we're not in code
        # and it doesn't look like the start of a fence.
        if (
            self._pending_line
            and not self._in_code
            and not self._pending_line.lstrip().startswith("`")
        ):
            self._buffer += self._pending_line
            self._pending_line = ""
        out.extend(self._drain(final=False))
        return out

    def flush(self) -> list[SpeechChunk]:
        """Speak whatever remains once the reply is complete."""
        out: list[SpeechChunk] = []
        if self._pending_line:
            out.extend(self._consume_line(self._pending_line))
            self._pending_line = ""
        out.extend(self._drain(final=True))
        return out

    def _consume_line(self, line: str) -> list[SpeechChunk]:
        if line.lstrip().startswith("```"):
            self._in_code = not self._in_code
            if self._in_code and not self._announced_code:
                self._announced_code = True
                ready = self._drain(final=True)
                return [*ready, SpeechChunk("I've put the code on screen.", "en")]
            return []
        if self._in_code:
            return []
        if not line.strip():
            # Paragraph break: release what we have as a chunk.
            self._buffer += " "
            return self._drain(final=True)
        self._buffer += line.replace("\n", " ")
        return []

    def _drain(self, *, final: bool) -> list[SpeechChunk]:
        out: list[SpeechChunk] = []
        while True:
            cut = self._find_cut()
            if cut is None:
                break
            piece, self._buffer = self._buffer[:cut], self._buffer[cut:]
            out.extend(self._emit(piece))
        if final and self._buffer.strip():
            out.extend(self._emit(self._buffer))
            self._buffer = ""
        return out

    def _find_cut(self) -> int | None:
        buf = self._buffer
        min_chars = MIN_CHARS if self._emitted_any else FIRST_CHUNK_MIN_CHARS
        for match in _SENTENCE_END.finditer(buf):
            end = match.end(1)
            if not match.group(2) and end == len(buf):
                return None  # might be "3." of "3.5" or an unfinished abbreviation
            if self._is_false_boundary(buf, match.start(1)):
                continue
            if len(buf[:end].strip()) >= MIN_CHARS or self._emitted_any:
                return match.end()
        if not self._emitted_any:
            # First chunk: a clause or phrase is enough, so the voice starts sooner.
            for match in _CLAUSE_END.finditer(buf):
                if match.end() >= min_chars:
                    return match.end()
            if len(buf) >= FIRST_CHUNK_TARGET_CHARS:
                for match in _PHRASE_BREAK.finditer(buf):
                    if match.start() >= min_chars:
                        return match.start() + 1
            if len(buf) >= FIRST_CHUNK_TARGET_CHARS + 24:
                # No natural break yet: start speaking at a word boundary.
                split = buf.rfind(" ", min_chars, FIRST_CHUNK_TARGET_CHARS + 12)
                if split > 0:
                    return split + 1
        if len(buf) > SOFT_MAX_CHARS:
            # A long sentence: break at a clause or phrase so synthesis keeps ahead of playback.
            cuts = [
                m.end() for m in _CLAUSE_END.finditer(buf) if MIN_CHARS * 3 <= m.end() <= MAX_CHARS
            ]
            cuts += [
                m.start() + 1
                for m in _PHRASE_BREAK.finditer(buf)
                if MIN_CHARS * 3 <= m.start() <= MAX_CHARS
            ]
            if cuts:
                return max(cuts)
        if len(buf) > MAX_CHARS:
            split = buf.rfind(" ", 0, MAX_CHARS)
            return split if split > MIN_CHARS else MAX_CHARS
        return None

    @staticmethod
    def _is_false_boundary(buf: str, dot_index: int) -> bool:
        if buf[dot_index] != ".":
            return False
        before = buf[:dot_index]
        word = re.split(r"\s", before)[-1].lower().strip("(\"'")
        if word in _ABBREVIATIONS or (len(word) == 1 and word.isalpha()):
            return True
        after = buf[dot_index + 1 : dot_index + 2]
        return bool(before[-1:].isdigit() and after.isdigit())

    def _emit(self, piece: str) -> list[SpeechChunk]:
        text = clean_for_speech(piece)
        if not _LETTER.search(text):
            return []
        self._emitted_any = True
        return [SpeechChunk(text, detect_language(text))]

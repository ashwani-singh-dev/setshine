"""macOS system speech via ``/usr/bin/say`` — the zero-download fallback voice.

Text is passed through a private temp file (``-f``), never as a command-line
argument, so nothing in a reply can be read as an option. Audio is rendered to
a WAV file and played by Setshine's own player, which keeps interruption and
level metering identical across voices.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import os
import re
import shutil
import tempfile
import wave
from pathlib import Path

import numpy as np

from setshine.core.errors import SpeechSynthesisError
from setshine.core.types import AudioClip, Location, ProviderHealth, VoiceInfo

log = logging.getLogger(__name__)

SAY = "/usr/bin/say"
_VOICE_LINE = re.compile(r"^(?P<name>.+?)\s{2,}(?P<locale>[a-z]{2,3}_[A-Z0-9]{2,3})\s+#")
_VOICE_NAME = re.compile(r"^[\w .()'\-]{1,64}$")
# say's rate is words per minute; 1.0x maps to a natural conversational pace.
BASE_WPM = 185
# say's embedded pitch commands (pbas = baseline, pmod = expressiveness), per tone.
PITCH = {
    "excited": "[[pbas +6]][[pmod +25]]", "cheerful": "[[pbas +4]][[pmod +15]]",
    "playful": "[[pbas +4]][[pmod +20]]", "curious": "[[pbas +2]][[pmod +10]]",
    "empathetic": "[[pbas -3]][[pmod -10]]", "calm": "[[pbas -2]][[pmod -10]]",
    "reassuring": "[[pbas -2]]", "serious": "[[pbas -3]][[pmod -15]]",
}  # fmt: skip


def speakable(text: str) -> str:
    """Neutralise say's [[embedded commands]] so reply text can't change the voice."""
    return text.replace("[[", "[ [").replace("]]", "] ]")


class SystemSpeechProvider:
    id = "system"
    display_name = "macOS voice"
    location: Location = "local"
    sample_rate = 24_000

    def __init__(self, tmp_dir: Path, *, timeout_s: float = 30.0) -> None:
        self._tmp_dir = tmp_dir
        self._timeout_s = timeout_s
        self._voices: list[VoiceInfo] | None = None

    async def health(self) -> ProviderHealth:
        if not Path(SAY).exists():  # noqa: ASYNC240 - a single stat call
            return ProviderHealth("unavailable", "/usr/bin/say is missing")
        return ProviderHealth("available", "Built into macOS")

    async def list_voices(self) -> list[VoiceInfo]:
        if self._voices is not None:
            return self._voices
        proc = await asyncio.create_subprocess_exec(
            SAY, "-v", "?", stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL
        )
        out, _ = await asyncio.wait_for(proc.communicate(), 10)
        voices: list[VoiceInfo] = []
        for line in out.decode("utf-8", "replace").splitlines():
            match = _VOICE_LINE.match(line)
            if not match:
                continue
            name = match["name"].strip()
            locale = match["locale"].replace("_", "-")
            voices.append(VoiceInfo(id=name, name=name, language=locale, provider=self.id))
        self._voices = voices
        return voices

    async def synthesize(
        self, text: str, *, voice: str, speed: float = 1.0, tone: str | None = None
    ) -> AudioClip:
        if voice and not _VOICE_NAME.match(voice):
            raise SpeechSynthesisError("That voice name isn't valid.")
        self._tmp_dir.mkdir(parents=True, exist_ok=True)
        work = Path(tempfile.mkdtemp(prefix="tts-", dir=self._tmp_dir))
        try:
            text_file = work / "text.txt"
            fd = os.open(text_file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(PITCH.get(tone or "", "") + speakable(text))
            out = work / "speech.wav"
            args = [
                SAY,
                "-r",
                str(round(BASE_WPM * speed)),
                "-o",
                str(out),
                "--file-format=WAVE",
                f"--data-format=LEI16@{self.sample_rate}",
                "-f",
                str(text_file),
            ]
            if voice:
                args[1:1] = ["-v", voice]
            proc = await asyncio.create_subprocess_exec(
                *args, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE
            )
            try:
                _, err = await asyncio.wait_for(proc.communicate(), self._timeout_s)
            except (TimeoutError, asyncio.CancelledError):
                with contextlib.suppress(ProcessLookupError):
                    proc.kill()
                await proc.wait()
                raise
            if proc.returncode != 0 or not out.exists():
                log.warning("say failed: %s", (err or b"")[-200:].decode("utf-8", "replace"))
                raise SpeechSynthesisError(
                    "The macOS voice couldn't speak.",
                    reason=f"The voice “{voice}” may not be installed." if voice else None,
                    action="Choose another voice in Settings › Voice.",
                    action_id="open_voice",
                )
            with wave.open(str(out), "rb") as w:
                frames = w.readframes(w.getnframes())
                rate = w.getframerate()
            samples = np.frombuffer(frames, dtype="<i2").astype(np.float32) / 32768.0
            return AudioClip(samples, rate)
        finally:
            shutil.rmtree(work, ignore_errors=True)

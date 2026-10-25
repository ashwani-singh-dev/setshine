"""whisper.cpp speech recognition (local, Metal-accelerated).

Runs the ``whisper-cli`` binary once per utterance with an argument array —
no shell — and reads its JSON output. Audio is written to a private temp file
that is deleted as soon as the run ends. The model file stays in the OS page
cache between runs, so loading costs ~150 ms rather than seconds.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import os
import re
import shutil
import tempfile
import time
import wave
from pathlib import Path

import numpy as np

from setshine.core.errors import SpeechRecognitionError
from setshine.core.types import AudioClip, Location, ProviderHealth, Transcript
from setshine.voice.audio_utils import resample

log = logging.getLogger(__name__)

SAMPLE_RATE = 16_000
_BINARY_CANDIDATES = ("/opt/homebrew/bin/whisper-cli", "/usr/local/bin/whisper-cli")
# Phrases Whisper is known to invent on silence or noise.
_HALLUCINATIONS = re.compile(
    r"^\s*[\[(]?(thank you( for watching)?|thanks for watching|you|bye|subtitles by.*|"
    r"music|applause|silence|blank_audio|no speech|धन्यवाद)[\])]?[.!]?\s*$",
    re.IGNORECASE,
)


def find_binary() -> str | None:
    for candidate in _BINARY_CANDIDATES:
        if Path(candidate).is_file() and os.access(candidate, os.X_OK):
            return candidate
    return shutil.which("whisper-cli")


class WhisperCppProvider:
    id = "whisper_cpp"
    display_name = "whisper.cpp"
    location: Location = "local"

    def __init__(
        self,
        model_path: Path,
        tmp_dir: Path,
        *,
        binary: str | None = None,
        threads: int = 4,
        timeout_s: float = 45.0,
    ) -> None:
        self.model_path = model_path
        self._tmp_dir = tmp_dir
        self._binary = binary or find_binary()
        self._threads = threads
        self._timeout_s = timeout_s
        # One recognition at a time: they share the GPU and the result order matters.
        self._lock = asyncio.Lock()

    async def health(self) -> ProviderHealth:
        if not self._binary:
            return ProviderHealth(
                "not-installed", "whisper-cli not found (brew install whisper-cpp)"
            )
        if not self.model_path.exists():
            return ProviderHealth("not-installed", f"Model {self.model_path.name} isn't downloaded")
        return ProviderHealth("available", self.model_path.name)

    async def transcribe(
        self, clip: AudioClip, *, language: str | None = None, prompt: str | None = None
    ) -> Transcript:
        if not self._binary:
            raise SpeechRecognitionError(
                "Speech recognition isn't installed.",
                reason="whisper.cpp wasn't found on this Mac.",
                action="Install it with Homebrew: brew install whisper-cpp",
            )
        if not self.model_path.exists():
            raise SpeechRecognitionError(
                "The speech model isn't downloaded.",
                action="Download it from Settings › Voice.",
                action_id="open_voice",
            )
        if clip.duration_s < 0.2:
            return Transcript("", None, clip.duration_s, 0.0)
        samples = clip.samples
        if clip.sample_rate != SAMPLE_RATE:
            samples = resample(samples, clip.sample_rate, SAMPLE_RATE)
        lang = language if language in ("en", "hi") else "auto"

        async with self._lock:
            started = time.monotonic()
            self._tmp_dir.mkdir(parents=True, exist_ok=True)
            work = Path(tempfile.mkdtemp(prefix="stt-", dir=self._tmp_dir))
            try:
                wav = work / "utterance.wav"
                _write_wav(wav, samples)
                out_base = work / "result"
                args = [
                    self._binary,
                    "-m",
                    str(self.model_path),
                    "-f",
                    str(wav),
                    "-l",
                    lang,
                    "-t",
                    str(self._threads),
                    "-bs",
                    "1",
                    "-bo",
                    "1",  # greedy decoding: much faster, nearly as accurate
                    "-sns",  # suppress non-speech tokens such as [Music]
                    "-nt",
                    "-np",
                    "-oj",
                    "-of",
                    str(out_base),
                ]
                if prompt:
                    args += ["--prompt", prompt[:200]]
                await self._run(args)
                result_path = out_base.with_suffix(".json")
                text, detected = _parse_result(result_path)
            finally:
                shutil.rmtree(work, ignore_errors=True)
            latency = time.monotonic() - started
        if _HALLUCINATIONS.match(text) and clip.rms() < 0.02:
            text = ""
        return Transcript(
            text, detected or (lang if lang != "auto" else None), clip.duration_s, latency
        )

    async def _run(self, args: list[str]) -> None:
        env = {"PATH": "/usr/bin:/bin:/opt/homebrew/bin:/usr/local/bin", "HOME": str(Path.home())}
        proc = await asyncio.create_subprocess_exec(
            *args,
            stdin=asyncio.subprocess.DEVNULL,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.PIPE,
            env=env,
        )
        try:
            _, stderr = await asyncio.wait_for(proc.communicate(), self._timeout_s)
        except (TimeoutError, asyncio.CancelledError):
            with contextlib.suppress(ProcessLookupError):
                proc.kill()
            await proc.wait()
            raise
        if proc.returncode != 0:
            tail = (stderr or b"")[-300:].decode("utf-8", "replace")
            log.warning(
                "whisper-cli exited %s: %s", proc.returncode, tail.strip().splitlines()[-1:]
            )
            raise SpeechRecognitionError(
                "Setshine couldn't transcribe that.",
                reason="The speech engine stopped with an error.",
                action="Try again. If it keeps happening, check Settings › Diagnostics.",
                retryable=True,
            )


def _write_wav(path: Path, samples: np.ndarray) -> None:
    pcm = (np.clip(samples, -1.0, 1.0) * 32767.0).astype("<i2")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as fh, wave.open(fh, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SAMPLE_RATE)
        w.writeframes(pcm.tobytes())


def _parse_result(path: Path) -> tuple[str, str | None]:
    try:
        data = json.loads(path.read_text(encoding="utf-8", errors="replace"))
    except (OSError, ValueError) as exc:
        raise SpeechRecognitionError(
            "Setshine couldn't read the transcription.", retryable=True
        ) from exc
    segments = data.get("transcription") or []
    text = "".join(str(s.get("text", "")) for s in segments if isinstance(s, dict))
    text = re.sub(r"\s+", " ", text).strip()
    language = (data.get("result") or {}).get("language")
    return text, language if isinstance(language, str) else None

"""Kokoro neural TTS via kokoro-onnx (local, CPU).

The model loads lazily on first use and stays loaded; synthesis runs on one
worker thread so it never blocks the event loop and chunks come out in order.
CPU is used deliberately: on an M4 it measured faster than the CoreML
execution provider for this model.
"""

from __future__ import annotations

import asyncio
import logging
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import numpy as np

from setshine.core.errors import SpeechSynthesisError
from setshine.core.types import AudioClip, Location, ProviderHealth, VoiceInfo

log = logging.getLogger(__name__)

# Voice id prefix → (language tag for display, espeak language for kokoro-onnx).
_LANGS = {
    "a": ("en-US", "en-us"),
    "b": ("en-GB", "en-gb"),
    "h": ("hi-IN", "hi"),
    "e": ("es-ES", "es"),
    "f": ("fr-FR", "fr-fr"),
    "i": ("it-IT", "it"),
    "p": ("pt-BR", "pt-br"),
    "j": ("ja-JP", "ja"),
    "z": ("zh-CN", "cmn"),
}
# Grades from the Kokoro model card, where published; others are unrated.
_QUALITY = {
    "af_heart": "A",
    "af_bella": "A-",
    "af_nicole": "B-",
    "af_aoede": "C+",
    "af_kore": "C+",
    "af_sarah": "C+",
    "bf_emma": "B-",
    "am_fenrir": "C+",
    "am_michael": "C+",
    "am_puck": "C+",
    "bm_george": "C",
    "bm_fable": "C",
    "hf_alpha": "C",
    "hf_beta": "C",
    "hm_omega": "C",
    "hm_psi": "C",
    "bf_isabella": "C",
    "af_alloy": "C",
    "af_nova": "C",
}
# Languages whose pronunciation through espeak alone is known to be weak.
_EXPERIMENTAL = {"j", "z"}


def voice_language(voice_id: str) -> str:
    return _LANGS.get(voice_id[:1], ("en-US", "en-us"))[1]


class KokoroProvider:
    id = "kokoro"
    display_name = "Kokoro"
    location: Location = "local"
    sample_rate = 24_000

    def __init__(self, model_path: Path, voices_path: Path, *, threads: int = 4) -> None:
        self._model_path = model_path
        self._voices_path = voices_path
        self._threads = threads
        self._engine: Any = None
        self._load_lock = threading.Lock()
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="kokoro")

    @staticmethod
    def importable() -> bool:
        try:
            import kokoro_onnx  # noqa: F401
        except ImportError:
            return False
        return True

    async def health(self) -> ProviderHealth:
        if not self.importable():
            return ProviderHealth("not-installed", "Install with: uv sync --extra kokoro")
        if not (self._model_path.exists() and self._voices_path.exists()):
            return ProviderHealth("not-installed", "Kokoro model files aren't downloaded")
        if self._engine is None:
            return ProviderHealth("available", "Loads on first use")
        return ProviderHealth("available", "Loaded")

    def _load(self) -> Any:
        with self._load_lock:
            if self._engine is None:
                import onnxruntime as ort
                from kokoro_onnx import Kokoro

                opts = ort.SessionOptions()
                opts.intra_op_num_threads = self._threads
                session = ort.InferenceSession(
                    str(self._model_path), sess_options=opts, providers=["CPUExecutionProvider"]
                )
                self._engine = Kokoro.from_session(session, str(self._voices_path))
            return self._engine

    async def warm_up(self) -> None:
        loop = asyncio.get_running_loop()
        await loop.run_in_executor(self._executor, self._warm)

    def _warm(self) -> None:
        engine = self._load()
        engine.create("Ready.", voice="af_heart", speed=1.0, lang="en-us")

    async def list_voices(self) -> list[VoiceInfo]:
        if not self.importable() or not self._voices_path.exists():
            return []
        loop = asyncio.get_running_loop()
        engine = await loop.run_in_executor(self._executor, self._load)
        voices: list[VoiceInfo] = []
        for vid in sorted(engine.get_voices()):
            lang = _LANGS.get(vid[:1])
            if lang is None:
                continue
            gender = {"f": "female", "m": "male"}.get(vid[1:2])
            tags: tuple[str, ...] = ("experimental",) if vid[:1] in _EXPERIMENTAL else ()
            voices.append(
                VoiceInfo(
                    id=vid,
                    name=vid.split("_", 1)[-1].replace("_", " ").title(),
                    language=lang[0],
                    gender=gender,
                    provider=self.id,
                    quality=_QUALITY.get(vid),
                    tags=tags,
                )
            )
        return voices

    async def synthesize(
        self, text: str, *, voice: str, speed: float = 1.0, tone: str | None = None
    ) -> AudioClip:
        # Kokoro has no emotion control; the caller expresses tone through pace.
        if not (self._model_path.exists() and self._voices_path.exists()):
            raise SpeechSynthesisError(
                "Kokoro's voice files aren't downloaded.",
                action="Download them in Settings › Voice, or switch to the macOS voice.",
                action_id="open_voice",
            )
        loop = asyncio.get_running_loop()
        try:
            samples, rate = await loop.run_in_executor(
                self._executor, self._create, text, voice, speed
            )
        except SpeechSynthesisError:
            raise
        except Exception as exc:
            log.warning("kokoro synthesis failed: %s", type(exc).__name__)
            raise SpeechSynthesisError(
                "Setshine couldn't speak that sentence.",
                reason="The Kokoro voice engine failed.",
                retryable=True,
            ) from exc
        return AudioClip(np.asarray(samples, dtype=np.float32), int(rate))

    def _create(self, text: str, voice: str, speed: float) -> tuple[Any, int]:
        engine = self._load()
        if voice not in engine.get_voices():
            raise SpeechSynthesisError(
                f"The voice “{voice}” isn't available.",
                action="Choose another voice in Settings › Voice.",
                action_id="open_voice",
            )
        return engine.create(text, voice=voice, speed=speed, lang=voice_language(voice))

    def close(self) -> None:
        self._executor.shutdown(wait=False, cancel_futures=True)

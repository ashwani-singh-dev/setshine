"""End-to-end voice loop with the real local models.

Real: whisper.cpp STT, the configured Ollama model, Kokoro TTS, Silero VAD.
Fake (labelled): microphone input (fed with synthesised speech) and the
speaker (consumes audio in real time without making sound).

Run with:  uv run pytest -m hardware tests/integration -s
"""

from __future__ import annotations

import asyncio
import threading
import time
from pathlib import Path

import numpy as np
import pytest

from setshine.bootstrap import Overrides, build
from setshine.config.settings import Settings
from setshine.paths import AppPaths
from setshine.voice.audio_utils import resample
from tests.fakes import FakeMic, FakeSpeaker, silence

pytestmark = [pytest.mark.hardware, pytest.mark.slow]

REAL_MODELS = AppPaths.default().models_dir


def _speech(text: str, voice: str = "af_heart", lang: str = "en-us") -> np.ndarray:
    from kokoro_onnx import Kokoro

    k = Kokoro(
        str(REAL_MODELS / "kokoro/kokoro-v1.0.onnx"), str(REAL_MODELS / "kokoro/voices-v1.0.bin")
    )
    samples, rate = k.create(text, voice=voice, speed=1.0, lang=lang)
    return resample(np.asarray(samples, dtype=np.float32), rate, 16_000)


@pytest.fixture
def home(tmp_path: Path) -> AppPaths:
    paths = AppPaths(tmp_path / "home")
    paths.ensure()
    (paths.root / "models").rmdir()
    (paths.root / "models").symlink_to(REAL_MODELS)
    return paths


async def test_hands_free_turn_and_barge_in(home: AppPaths) -> None:
    if not (REAL_MODELS / "whisper/ggml-large-v3-turbo-q5_0.bin").exists():
        pytest.skip("real models not installed")
    question = _speech("Tell me three good habits for learning programming, one sentence each.")
    interruption = _speech(
        "Wait, actually, just tell me the most important one.", voice="am_michael"
    )

    settings = Settings()
    settings = settings.model_copy(
        update={
            "voice": settings.voice.model_copy(update={"talk_mode": "hands_free", "language": "en"})
        }
    )
    mic, speaker = FakeMic(), FakeSpeaker(speed=1.0)
    c = build(home, Overrides(settings=settings, mic=mic, speaker=speaker, persist_settings=False))
    events: list[tuple[float, str, dict]] = []
    t0 = time.monotonic()
    c.bus.subscribe(lambda e: events.append((time.monotonic() - t0, e.type, e.payload)))
    await c.start()
    # Warm the TTS so first-chunk latency reflects steady state.
    await c.speech.kokoro().warm_up()

    def states() -> list[str]:
        return [p["state"] for _, t, p in events if t == "state"]

    async def wait_for(pred, timeout: float) -> None:
        deadline = time.monotonic() + timeout
        while not pred():
            if time.monotonic() > deadline:
                raise AssertionError(f"timeout; states so far: {states()}")
            await asyncio.sleep(0.02)

    # A live microphone never stops delivering frames; between utterances it hears the room.
    script: list[np.ndarray] = [np.concatenate([silence(0.5), question, silence(1.2)])]
    stop = threading.Event()

    def live_mic() -> None:
        while not stop.is_set():
            mic.feed(script.pop(0) if script else silence(0.32), realtime=True)

    feeder = threading.Thread(target=live_mic, daemon=True)
    feeder.start()
    await wait_for(lambda: "speaking" in states(), 90)
    await asyncio.sleep(1.0)  # let it talk for a moment
    barge_at = time.monotonic() - t0
    script.append(np.concatenate([interruption, silence(1.5)]))
    await wait_for(lambda: "interrupted" in states(), 10)
    interrupted_at = next(ts for ts, t, p in events if t == "state" and p["state"] == "interrupted")
    await wait_for(lambda: states().count("speaking") >= 2, 90)
    await wait_for(lambda: states()[-1] == "idle" and not speaker.busy, 120)
    stop.set()
    feeder.join()

    transcripts = [p["text"] for _, t, p in events if t == "transcript" and p.get("final")]
    done = [p for _, t, p in events if t == "turn_done"]
    print("\nstates:", " → ".join(states()))
    print("transcripts:", transcripts)
    for d in done:
        print(f"turn {d['status']}: {d['text'][:160]!r}")
    print(
        f"barge-in speech started at {barge_at:.2f}s, interrupted at {interrupted_at:.2f}s "
        f"(detection {interrupted_at - barge_at:.2f}s incl. {c.settings.get().voice.vad.barge_in_s}s "
        f"min speech)"
    )
    print("metrics:", {k: v["last"] for k, v in c.metrics.summary()["series"].items()})
    # Stale audio: nothing from the first turn may play after the interruption.
    first_turn = done[0]
    assert first_turn["status"] == "interrupted"
    assert len(transcripts) >= 2 and "important" in transcripts[-1].lower()
    assert done[-1]["status"] == "done"
    await c.shutdown()
    speaker.shutdown()

"""Measure the local models on this Mac. Everything printed is measured, not estimated.

    uv run python scripts/benchmark_models.py [--runs 3] [--markdown]

Measures, per installed Ollama chat model: cold load time, time to first
token, generation speed and resident memory. Also measures whisper.cpp
recognition (fixed language and auto-detect) and Kokoro synthesis using
speech generated on the fly — no recordings are read or kept.
"""

from __future__ import annotations

import argparse
import asyncio
import statistics
import time

import numpy as np

from setshine.core.events import TextDelta, UsageReported
from setshine.core.types import AudioClip, ChatMessage, GenerationRequest
from setshine.paths import AppPaths
from setshine.providers.llm.ollama import OllamaProvider
from setshine.providers.model_files import BY_ID, ModelFiles
from setshine.providers.stt.whisper_cpp import WhisperCppProvider
from setshine.providers.tts.kokoro import KokoroProvider
from setshine.voice.audio_utils import resample

PROMPTS = (
    "In two sentences, why is the sky blue?",
    "Give me three tips for learning to code, one line each.",
    "मुझे दो वाक्यों में बताओ कि AI क्या है।",
)


async def bench_llm(runs: int) -> list[dict]:
    ollama = OllamaProvider()
    out = []
    try:
        if await ollama.version() is None:
            print("Ollama isn't running; skipping language models.")
            return out
        for model in await ollama.list_models():
            await ollama.unload(model.id)
            await asyncio.sleep(1.0)
            ttft, tps, load = [], [], None
            for i in range(runs * len(PROMPTS)):
                req = GenerationRequest(
                    model=model.id,
                    messages=(ChatMessage("user", PROMPTS[i % len(PROMPTS)]),),
                    max_output_tokens=200,
                    context_tokens=8192,
                    timeout_s=300,
                )
                start, first = time.monotonic(), None
                async for event in ollama.stream(req):
                    if isinstance(event, TextDelta) and first is None:
                        first = time.monotonic() - start
                    if isinstance(event, UsageReported):
                        if event.tokens_per_second:
                            tps.append(event.tokens_per_second)
                        if load is None and event.load_seconds:
                            load = event.load_seconds
                if i > 0 and first is not None:  # the first run includes loading
                    ttft.append(first)
            loaded = await ollama.loaded_models()
            mem = next((m["size"] for m in loaded if m["name"] == model.id), None)
            out.append(
                {
                    "model": model.id,
                    "size_gb": round((model.size_bytes or 0) / 1e9, 1),
                    "cold_load_s": round(load or 0, 2),
                    "ttft_ms_median": round(statistics.median(ttft) * 1000) if ttft else None,
                    "tokens_per_s_median": round(statistics.median(tps), 1) if tps else None,
                    "resident_gb": round(mem / 1e9, 1) if mem else None,
                    "context": 8192,
                }
            )
    finally:
        await ollama.aclose()
    return out


async def bench_speech(runs: int) -> dict:
    paths = AppPaths.default()
    files = ModelFiles(paths.models_dir)
    result: dict = {}
    kokoro = KokoroProvider(
        files.path(BY_ID["kokoro-v1.0"]), files.path(BY_ID["kokoro-voices-v1.0"])
    )
    if (await kokoro.health()).status != "available":
        print("Kokoro isn't installed; skipping speech benchmarks.")
        return result
    await kokoro.warm_up()
    sentences = {
        "en_clause": ("Sure, I can help with that,", "af_heart"),
        "en_sentence": (
            "The sky looks blue because air scatters shorter wavelengths of sunlight more than longer ones.",
            "af_heart",
        ),
        "hi_sentence": ("नमस्ते, आज आप कैसा महसूस कर रहे हैं?", "hf_alpha"),
    }
    clips: dict[str, AudioClip] = {}
    for name, (text, voice) in sentences.items():
        times = []
        for _ in range(runs):
            t = time.monotonic()
            clips[name] = await kokoro.synthesize(text, voice=voice)
            times.append(time.monotonic() - t)
        result[f"kokoro_{name}_ms"] = round(statistics.median(times) * 1000)
        result[f"kokoro_{name}_audio_s"] = round(clips[name].duration_s, 2)
    kokoro.close()

    stt_path = files.path_for("whisper", "ggml-large-v3-turbo-q5_0.bin")
    if stt_path.exists():
        paths.ensure()
        stt = WhisperCppProvider(stt_path, paths.tmp_dir)
        for name in ("en_sentence", "hi_sentence"):
            clip = clips[name]
            audio = AudioClip(resample(clip.samples, clip.sample_rate, 16_000), 16_000)
            lang = "en" if name.startswith("en") else "hi"
            for mode in (lang, None):
                times = []
                for _ in range(runs):
                    t = await stt.transcribe(audio, language=mode)
                    times.append(t.latency_s)
                key = f"whisper_{name}_{mode or 'auto'}_ms"
                result[key] = round(statistics.median(times) * 1000)
        result["whisper_model"] = stt_path.name
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--markdown", action="store_true")
    parser.add_argument("--skip-llm", action="store_true")
    args = parser.parse_args()
    np.random.seed(0)
    llm = [] if args.skip_llm else asyncio.run(bench_llm(args.runs))
    speech = asyncio.run(bench_speech(args.runs))
    if args.markdown:
        print(
            "| Model | Download | Cold load | First token (median) | Speed (median) | Memory in use |"
        )
        print("|---|---|---|---|---|---|")
        for r in llm:
            print(
                f"| {r['model']} | {r['size_gb']} GB | {r['cold_load_s']} s | {r['ttft_ms_median']} ms "
                f"| {r['tokens_per_s_median']} tok/s | {r['resident_gb']} GB |"
            )
        print()
        for k, v in speech.items():
            print(f"- {k}: {v}")
    else:
        for r in llm:
            print(r)
        print(speech)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

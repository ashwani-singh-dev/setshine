"""Download the recommended local voice models after showing their sizes.

    uv run python scripts/setup_models.py            # asks before downloading
    uv run python scripts/setup_models.py --yes      # for scripted setups

Fetches the multilingual Whisper model, Kokoro voices and the Silero voice
activity detector from their published locations and verifies each SHA-256.
The language model is installed separately with Ollama (see docs/setup.md),
because Ollama manages its own model store.
"""

from __future__ import annotations

import argparse
import asyncio
import sys

from setshine.paths import AppPaths
from setshine.providers.model_files import BY_ID, ModelFile, ModelFiles

RECOMMENDED = ("whisper-large-v3-turbo-q5_0", "kokoro-v1.0", "kokoro-voices-v1.0", "silero-vad-v5")


async def download(files: ModelFiles, pending: list[ModelFile]) -> int:
    for m in pending:
        print(f"Downloading {m.label}…", flush=True)
        async for done in files.download(m, approved_size=m.size_bytes):
            sys.stdout.write(f"\r  {done / m.size_bytes:5.0%}")
            sys.stdout.flush()
        print("\r  verified ✓")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--yes", action="store_true", help="download without asking")
    args = parser.parse_args()
    paths = AppPaths.default()
    paths.ensure()
    files = ModelFiles(paths.models_dir)
    pending = [BY_ID[i] for i in RECOMMENDED if not files.installed(BY_ID[i])]
    if not pending:
        print("All recommended voice models are installed.")
        return 0
    total = sum(m.size_bytes for m in pending)
    for m in pending:
        print(f"  {m.label}: {m.size_bytes / 1e6:.0f} MB ({m.license})")
    print(f"Total download: {total / 1e6:.0f} MB into {paths.models_dir}")
    if not args.yes and input("Download now? [y/N] ").strip().lower() != "y":
        print("Nothing was downloaded.")
        return 1
    return asyncio.run(download(files, pending))


if __name__ == "__main__":
    raise SystemExit(main())

"""Environment checks for ``setshine doctor`` and the Diagnostics screen.

Reports facts only: what is installed, reachable and permitted, plus recent
latency numbers. No API keys, transcripts or message text.
"""

from __future__ import annotations

import json
import platform
import shutil
import sys
from typing import TYPE_CHECKING, Any

from setshine import __version__
from setshine.macos import permissions
from setshine.paths import AppPaths
from setshine.providers.audio.sounddevice_io import list_devices
from setshine.providers.llm.ollama import OllamaProvider
from setshine.providers.model_files import ModelFiles
from setshine.providers.stt.whisper_cpp import find_binary
from setshine.providers.tts.kokoro import KokoroProvider
from setshine.security.redaction import redact

if TYPE_CHECKING:
    from setshine.bootstrap import Container


def _memory_gb() -> float | None:
    try:
        import subprocess

        out = subprocess.run(
            ["/usr/sbin/sysctl", "-n", "hw.memsize"],
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
        return int(out.stdout.strip()) / 1024**3
    except (OSError, ValueError):
        return None


async def environment(
    paths: AppPaths, ollama_url: str = "http://127.0.0.1:11434"
) -> dict[str, Any]:
    files = ModelFiles(paths.models_dir)
    ollama = OllamaProvider(ollama_url)
    try:
        version = await ollama.version()
        models = []
        if version:
            models = [
                {
                    "name": m.name,
                    "sizeGB": round((m.size_bytes or 0) / 1e9, 1),
                    "capabilities": sorted(c.value for c in m.capabilities),
                }
                for m in await ollama.list_models()
            ]
        loaded = await ollama.loaded_models() if version else []
    finally:
        await ollama.aclose()
    disk = shutil.disk_usage(paths.root)
    return {
        "setshine": __version__,
        "python": sys.version.split()[0],
        "macos": platform.mac_ver()[0],
        "machine": platform.machine(),
        "memoryGB": round(_memory_gb() or 0, 1),
        "diskFreeGB": round(disk.free / 1e9, 1),
        "ollama": {
            "running": version is not None,
            "version": version,
            "models": models,
            "loaded": loaded,
        },
        "whisperCli": find_binary(),
        "kokoroInstalled": KokoroProvider.importable(),
        "modelFiles": files.status(),
        "audio": list_devices(),
        "permissions": {
            "microphone": permissions.microphone_status(),
            "accessibility": permissions.accessibility_trusted(),
        },
    }


async def collect(container: Container) -> dict[str, Any]:
    s = container.settings.get()
    env = await environment(container.paths, s.llm.ollama.base_url)
    speech = await container.speech.status()
    return {
        **env,
        "selected": {
            "provider": s.llm.provider,
            "model": s.llm.model,
            "stt": s.voice.stt_model,
            "tts": speech["tts"]["provider"],
            "voice": s.voice.voice,
            "localOnly": s.privacy.local_only,
        },
        "speech": speech,
        "metrics": container.metrics.summary(),
        "settingsProblem": container.settings.load_problem,
        "recentErrors": [redact(e) for e in recent_log_errors(container.paths)],
        "dataDir": str(container.paths.root),
    }


def recent_log_errors(paths: AppPaths, limit: int = 8) -> list[str]:
    log_file = paths.logs_dir / "setshine.log"
    if not log_file.exists():
        return []
    lines = log_file.read_text(encoding="utf-8", errors="replace").splitlines()[-2000:]
    errors = [ln for ln in lines if "level=ERROR" in ln or "level=WARNING" in ln]
    return [ln[:240] for ln in errors[-limit:]]


async def run_doctor(*, as_json: bool) -> int:
    paths = AppPaths.default()
    paths.ensure()
    env = await environment(paths)
    if as_json:
        print(json.dumps(env, indent=2))
        return 0
    ok, warn, bad = "\033[32m✓\033[0m", "\033[33m!\033[0m", "\033[31m✗\033[0m"
    print(
        f"Setshine {env['setshine']} · Python {env['python']} · macOS {env['macos']} "
        f"({env['machine']}) · {env['memoryGB']} GB RAM · {env['diskFreeGB']} GB free\n"
    )
    o = env["ollama"]
    print(
        f"{ok if o['running'] else bad} Ollama: "
        + (f"{o['version']}, {len(o['models'])} chat model(s)" if o["running"] else "not running")
    )
    for m in o["models"]:
        print(f"    {m['name']} ({m['sizeGB']} GB) {', '.join(m['capabilities'])}")
    print(
        f"{ok if env['whisperCli'] else bad} whisper.cpp: {env['whisperCli'] or 'brew install whisper-cpp'}"
    )
    print(
        f"{ok if env['kokoroInstalled'] else warn} Kokoro package: "
        + ("installed" if env["kokoroInstalled"] else "uv sync --extra kokoro")
    )
    for f in env["modelFiles"]:
        mark = ok if f["installed"] else warn
        print(
            f"{mark} {f['label']}: {'installed' if f['installed'] else 'not downloaded'} "
            f"({f['sizeBytes'] / 1e6:.0f} MB)"
        )
    mic = env["permissions"]["microphone"]
    print(f"{ok if mic == 'granted' else warn} Microphone permission: {mic}")
    audio = env["audio"]
    for d in audio.get("inputs", []):
        print(f"    in : {d['name']}{' (default)' if d['default'] else ''}")
    for d in audio.get("outputs", []):
        print(f"    out: {d['name']}{' (default)' if d['default'] else ''}")
    return 0

"""Operations the UI can ask for, independent of any UI toolkit.

The pywebview bridge is a thin adapter over this class, and tests drive it
directly. Every method validates its inputs; nothing here trusts the caller.
"""

from __future__ import annotations

import asyncio
import logging
import subprocess
import time
from typing import Any

from setshine import APP_IDENTIFIER, __version__
from setshine.bootstrap import Container
from setshine.config.settings import CLOUD_LLM_PROVIDERS
from setshine.core.errors import NotFound, ProviderError, SetshineError
from setshine.core.events import TextDelta
from setshine.core.types import ChatMessage, GenerationRequest
from setshine.macos import permissions
from setshine.observability import diagnostics
from setshine.persistence.repositories import MEMORY_KINDS
from setshine.providers.audio.sounddevice_io import list_devices
from setshine.providers.llm.ollama import OllamaProvider
from setshine.providers.model_files import BY_ID
from setshine.providers.registry import DISPLAY
from setshine.security.secrets import SECRET_ENV, KeychainSecretStore
from setshine.tools.executor import policy_name
from setshine.tools.runner import run_command

# Settings rows that cover several tools.
GROUPS: dict[str, dict[str, str]] = {
    "browser": {
        "label": "Browser control",
        "description": "Read the page open in your browser and click, type, choose and scroll on it "
        "to finish a task. It never types passwords or card numbers, and asks before buying, "
        "sending, deleting or signing in.",
        "permission": "Automation",
    },
}

log = logging.getLogger(__name__)

# Ollama models Setshine suggests for a 16 GB Apple Silicon Mac. Sizes are the
# downloads observed or listed on ollama.com; Ollama may pick an MLX build.
OLLAMA_CATALOG = (
    {
        "name": "qwen3.5:9b",
        "label": "Qwen 3.5 9B",
        "approxGB": 7.6,
        "note": "Best quality that fits comfortably in 16 GB. Tools, reasoning, Hindi.",
    },
    {
        "name": "qwen3.5:4b",
        "label": "Qwen 3.5 4B",
        "approxGB": 4.0,
        "note": "Faster replies with less depth. Tools and reasoning.",
    },
    {
        "name": "gemma4:e4b",
        "label": "Gemma 4 E4B",
        "approxGB": 6.6,
        "note": "Google’s efficient model. Size varies by build.",
    },
    {
        "name": "llama3.2:3b",
        "label": "Llama 3.2 3B",
        "approxGB": 2.0,
        "note": "Small and quick. Weaker reasoning; tools supported.",
    },
)

_VOICE_SECRET = {"openai_tts": "openai", "elevenlabs": "elevenlabs"}

PREVIEW_TEXT = {
    "hi": "नमस्ते, मैं Setshine हूँ। आज आपके मन में क्या है?",
    "en": "Hi, I'm Setshine. What's on your mind today?",
}


class AppService:
    def __init__(self, c: Container) -> None:
        self.c = c

    # ------------------------------------------------------------- startup

    async def bootstrap(self) -> dict[str, Any]:
        return {
            "version": __version__,
            "appIdentifier": APP_IDENTIFIER,
            "settings": self.settings_json(),
            "assistant": self.c.assistant.snapshot(),
            "models": await self.list_models(),
            "recents": self.c.conversations.list(limit=20),
        }

    def settings_json(self) -> dict[str, Any]:
        return self.c.settings.get().model_dump(mode="json")

    async def update_settings(self, patch: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(patch, dict):
            raise SetshineError("That setting wasn't saved.", code="invalid_patch")
        await self.c.settings.update(patch)
        return self.settings_json()

    # ------------------------------------------------------------- models

    async def list_models(self) -> list[dict[str, Any]]:
        return await self.c.llms.model_entries()

    async def select_model(self, entry_id: str) -> dict[str, Any]:
        provider, _, model = str(entry_id).partition(":")
        entries = {e["id"]: e for e in await self.list_models()}
        entry = entries.get(entry_id)
        if entry is None or not model:
            raise NotFound("That model isn't available.")
        if entry["status"] != "available":
            raise SetshineError(
                f"{entry['name']} can't be used yet.",
                reason=entry.get("note"),
                action_id="open_models",
                code="model_unavailable",
            )
        patch: dict[str, Any] = {"llm": {"provider": provider, "model": model}}
        if provider in CLOUD_LLM_PROVIDERS:
            patch["llm"][provider] = {"model": model}
        return await self.update_settings(patch)

    async def model_catalog(self) -> list[dict[str, Any]]:
        installed: set[str] = set()
        try:
            ollama = self.c.llms.get("ollama")
            installed = {m.id for m in await ollama.list_models()}
        except ProviderError:
            pass
        return [{**m, "installed": m["name"] in installed} for m in OLLAMA_CATALOG]

    async def pull_model(self, name: str, approved_gb: float) -> bool:
        entry = next((m for m in OLLAMA_CATALOG if m["name"] == name), None)
        if entry is None or abs(float(approved_gb) - entry["approxGB"]) > 0.01:
            raise SetshineError(
                "Setshine didn't download that model.",
                reason="Only listed models can be installed, after you approve their size.",
                code="download_not_approved",
            )
        ollama = self.c.llms.get("ollama")
        assert isinstance(ollama, OllamaProvider)
        last = 0.0
        async for progress in ollama.pull(name):
            now = time.monotonic()
            if now - last > 0.25 or progress["status"] == "success":
                last = now
                self.c.bus.publish("model_pull", model=name, **progress)
        self.c.bus.publish("models", models=await self.list_models())
        return True

    async def secret_status(self, name: str) -> dict[str, Any]:
        """Whether a key is configured and where from. Never the key itself."""
        if name not in SECRET_ENV:
            raise SetshineError("Setshine doesn't store that kind of key.", code="unknown_secret")
        source = (
            self.c.secrets.source(name)
            if isinstance(self.c.secrets, KeychainSecretStore)
            else ("keychain" if self.c.secrets.has(name) else None)
        )
        return {"name": name, "configured": source is not None, "source": source}

    async def cloud_providers(self) -> list[dict[str, Any]]:
        s = self.c.settings.get()
        out = []
        for pid in CLOUD_LLM_PROVIDERS:
            source = (
                self.c.secrets.source(pid)
                if isinstance(self.c.secrets, KeychainSecretStore)
                else ("keychain" if self.c.secrets.has(pid) else None)
            )
            out.append(
                {
                    "provider": pid,
                    "name": DISPLAY[pid],
                    "configured": source is not None,
                    "source": source,
                    "model": getattr(s.llm, pid).model,
                    "consent": bool(s.privacy.cloud_consent.get(pid)),
                }
            )
        return out

    async def set_api_key(self, provider: str, key: str) -> bool:
        if provider not in SECRET_ENV:
            raise SetshineError("Setshine doesn't store that kind of key.", code="unknown_secret")
        await asyncio.to_thread(self.c.secrets.set, provider, str(key))
        self.c.bus.publish("models", models=await self.list_models())
        return True

    async def delete_api_key(self, provider: str) -> bool:
        if provider not in SECRET_ENV:
            raise SetshineError("Setshine doesn't store that kind of key.", code="unknown_secret")
        await asyncio.to_thread(self.c.secrets.delete, provider)
        self.c.bus.publish("models", models=await self.list_models())
        return True

    async def test_provider(self, provider: str) -> dict[str, Any]:
        """Send one tiny request. Respects privacy policy like any other request."""
        if provider not in CLOUD_LLM_PROVIDERS and provider != "ollama":
            raise NotFound("That provider isn't known.")
        resolved = await self.c.llms.resolve(provider)
        started = time.monotonic()
        parts: list[str] = []
        request = GenerationRequest(
            model=resolved.model,
            messages=(ChatMessage("user", "Reply with exactly one word: ready"),),
            max_output_tokens=16,
            timeout_s=30.0,
        )
        async for event in resolved.provider.stream(request):
            if isinstance(event, TextDelta):
                parts.append(event.text)
        return {
            "text": "".join(parts).strip()[:40],
            "latencyMs": (time.monotonic() - started) * 1000,
        }

    # ------------------------------------------------------------- voice

    async def list_voices(self) -> list[dict[str, Any]]:
        voices = []
        if self.c.speech.kokoro_ready():
            voices += await self.c.speech.kokoro().list_voices()
        voices += await self.c.speech.system.list_voices()
        for provider_id in ("openai_tts", "elevenlabs"):
            if self.c.guard.cloud_allowed(provider_id) and self.c.secrets.has(
                _VOICE_SECRET[provider_id]
            ):
                voices += await self.c.speech.cloud(provider_id).list_voices()
        return [v.__dict__ | {"tags": list(v.tags)} for v in voices]

    async def voice_providers(self) -> list[dict[str, Any]]:
        """Speech engines with their real availability, for Settings › Voice."""
        out: list[dict[str, Any]] = [
            {"id": "kokoro", "name": "Kokoro", "location": "local",
             "available": self.c.speech.kokoro_ready(),
             "note": None if self.c.speech.kokoro_ready() else "Voice files aren't downloaded."},
            {"id": "system", "name": "macOS voice", "location": "local", "available": True, "note": None},
        ]  # fmt: skip
        for provider_id, name in (("openai_tts", "OpenAI voice"), ("elevenlabs", "ElevenLabs")):
            configured = self.c.secrets.has(_VOICE_SECRET[provider_id])
            allowed = self.c.guard.cloud_allowed(provider_id)
            note = None
            if not configured:
                note = "Add an API key first."
            elif not allowed:
                note = "Allow it in Settings › Privacy first."
            out.append({"id": provider_id, "name": name, "location": "cloud",
                        "available": configured and allowed, "configured": configured,
                        "note": note})  # fmt: skip
        return out

    async def get_hotkey_status(self) -> str:
        return self.c.hotkey_status

    async def preview_voice(self, voice: str) -> bool:
        s = self.c.settings.get()
        provider = self.c.speech.tts()
        is_hindi = voice.startswith(("hf_", "hm_")) or voice in ("Lekha",)
        text = PREVIEW_TEXT["hi" if is_hindi else "en"]
        clip = await provider.synthesize(text, voice=voice, speed=s.voice.speech_rate)
        await self.c.assistant.play_preview(clip)
        return True

    async def list_audio_devices(self) -> dict[str, Any]:
        return await asyncio.to_thread(list_devices)

    async def mic_test(self, on: bool) -> bool:
        if on:
            return await self.c.assistant.start_mic_test()
        await self.c.assistant.stop_mic_test()
        return False

    async def speech_files(self) -> list[dict[str, Any]]:
        selected = self.c.settings.get().voice.stt_model
        return [
            {**f, "selected": BY_ID[str(f["id"])].filename == selected}
            for f in self.c.model_files.status()
        ]

    async def download_model_file(self, file_id: str, approved_size: int) -> bool:
        entry = BY_ID.get(file_id)
        if entry is None:
            raise NotFound("That model file isn't known.")
        last = 0.0
        async for done in self.c.model_files.download(entry, approved_size=int(approved_size)):
            now = time.monotonic()
            if now - last > 0.25:
                last = now
                self.c.bus.publish("download", id=file_id, done=done, total=entry.size_bytes)
        return True

    async def select_stt_model(self, file_id: str) -> dict[str, Any]:
        entry = BY_ID.get(file_id)
        if entry is None or entry.kind != "whisper":
            raise NotFound("That speech model isn't known.")
        if not self.c.model_files.installed(entry):
            raise SetshineError(f"{entry.label} isn't downloaded yet.", code="model_not_installed")
        return await self.update_settings({"voice": {"stt_model": entry.filename}})

    # ------------------------------------------------------------- tools

    async def get_tools(self) -> list[dict[str, Any]]:
        """One row per setting: related tools (the browser's eight actions) share a row."""
        s = self.c.settings.get()
        ctx = self.c.tools.context()
        out: dict[str, dict[str, Any]] = {}
        for tool in self.c.tools.tools.values():
            name = policy_name(tool)
            if name in out:
                continue
            group = GROUPS.get(name, {})
            try:
                available = await asyncio.to_thread(tool.available, ctx)
            except Exception:
                available = False
            out[name] = {
                "name": name,
                "label": group.get("label", tool.label),
                "description": group.get("description", tool.description),
                "enabled": bool(s.tools.enabled.get(name)),
                "available": available,
                "confirmation": s.tools.confirmation.get(name)
                if name in s.tools.confirmation
                else None,
                "alwaysConfirm": tool.always_confirm,
                "permission": group.get("permission", tool.system_permission),
            }
        return list(out.values())

    async def list_browsers(self) -> dict[str, Any]:
        """Browsers Setshine can control, and which one it would use now."""
        from setshine.tools.browser.bridge import BROWSERS, default_browser_bundle, installed

        s = self.c.settings.get()
        default = await asyncio.to_thread(default_browser_bundle)
        browsers = [
            {"bundleId": b.bundle_id, "name": b.app, "setting": b.js_setting}
            for b in BROWSERS.values()
            if await asyncio.to_thread(installed, b.bundle_id)
        ]
        names = {b["bundleId"]: b["name"] for b in browsers}
        return {
            "browsers": browsers,
            "default": names.get(default or "") or None,
            "selected": s.tools.browser if s.tools.browser in names else None,
        }

    async def list_apps(self) -> list[dict[str, Any]]:
        s = self.c.settings.get()
        await asyncio.to_thread(self.c.apps.refresh)
        allowed = {a.bundle_id for a in self.c.apps.allowed(s.tools.allowed_apps)}
        return sorted(
            (
                {"bundleId": a.bundle_id, "name": a.name, "allowed": a.bundle_id in allowed}
                for a in self.c.apps.apps.values()
            ),
            key=lambda a: (not a["allowed"], a["name"].lower()),
        )

    async def list_shortcuts(self) -> list[str]:
        result = await run_command(["/usr/bin/shortcuts", "list"], timeout_s=10)
        if result.returncode != 0:
            raise SetshineError("Setshine couldn't read your Shortcuts.", code="shortcuts_failed")
        return [line.strip() for line in result.stdout.splitlines() if line.strip()][:200]

    async def list_tool_activity(self) -> list[dict[str, Any]]:
        out = []
        for row in self.c.audit.recent(50):
            tool = self.c.tools.tools.get(row["tool"])
            out.append(
                {
                    "id": row["id"],
                    "action": tool.label if tool else row["tool"],
                    "target": row["target"],
                    "status": row["status"],
                    "time": row["started_at"][11:16] if row["started_at"] else None,
                    "detail": row["error_code"].replace("_", " ") if row["error_code"] else None,
                }
            )
        return out

    # ------------------------------------------------------------- memory

    async def list_memories(self, query: str) -> list[dict[str, Any]]:
        return self.c.memory.list(query or None)

    async def add_memory(self, text: str, kind: str) -> dict[str, Any]:
        if kind not in MEMORY_KINDS:
            kind = "other"
        if not str(text).strip():
            raise SetshineError("There's nothing to remember.", code="memory_empty")
        return self.c.memory.add(str(text), kind, source_title="Added on the Memory screen")

    async def update_memory(self, memory_id: str, text: str, kind: str | None) -> dict[str, Any]:
        if not str(text).strip():
            raise SetshineError("A memory can't be empty.", code="memory_empty")
        return self.c.memory.update(str(memory_id), str(text), kind)

    async def delete_memory(self, memory_id: str) -> bool:
        self.c.memory.delete(str(memory_id))
        return True

    async def delete_all_memories(self) -> int:
        return self.c.memory.delete_all()

    # ------------------------------------------------------------- history

    async def list_conversations(self, query: str) -> list[dict[str, Any]]:
        return self.c.conversations.list(query or None)

    async def delete_conversation(self, conversation_id: str) -> bool:
        self.c.conversations.delete(str(conversation_id))
        if self.c.assistant.session.id == conversation_id:
            await self.c.assistant.new_conversation()
        return True

    async def delete_all_conversations(self) -> int:
        count = self.c.conversations.delete_all()
        await self.c.assistant.new_conversation()
        return count

    async def delete_all_data(self) -> dict[str, int]:
        conversations = self.c.conversations.delete_all()
        memories = self.c.memory.delete_all()
        self.c.audit.delete_all()
        await self.c.assistant.new_conversation()
        return {"conversations": conversations, "memories": memories}

    # ------------------------------------------------------------- system

    async def get_diagnostics(self) -> dict[str, Any]:
        data = await diagnostics.collect(self.c)
        data["keepAlive"] = self.c.settings.get().llm.ollama.keep_alive
        data["hotkey"] = self.c.hotkey_status
        return data

    async def get_metrics(self) -> dict[str, Any]:
        return self.c.metrics.summary()

    async def get_permissions(self) -> dict[str, Any]:
        return {
            "microphone": permissions.microphone_status(),
            "accessibility": permissions.accessibility_trusted(),
        }

    async def open_settings_pane(self, pane: str) -> bool:
        return await asyncio.to_thread(permissions.open_settings_pane, str(pane))

    async def open_data_folder(self) -> bool:
        await asyncio.to_thread(
            subprocess.run, ["/usr/bin/open", str(self.c.paths.root)], check=False, timeout=10
        )
        return True

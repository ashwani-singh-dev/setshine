"""Validated user settings.

One Pydantic model is the single source of truth. It is stored as JSON in the
app directory with owner-only permissions and written atomically. Unknown keys
are ignored so older builds can read newer files; ``schema_version`` drives
forward migrations in :func:`migrate`.

Secrets never live here — API keys go to the Keychain (see ``security.secrets``).
"""

from __future__ import annotations

import json
import logging
import os
import re
import tempfile
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from setshine.core.errors import ConfigError

log = logging.getLogger(__name__)

SCHEMA_VERSION = 2

LOCAL_LLM_PROVIDERS = ("ollama",)
CLOUD_LLM_PROVIDERS = ("openai", "anthropic", "gemini")
CLOUD_TTS_PROVIDERS = ("openai_tts", "elevenlabs")


class _Model(BaseModel):
    model_config = ConfigDict(extra="ignore", validate_assignment=True)


class GeneralSettings(_Model):
    theme: Literal["system", "dark", "light"] = "system"
    onboarding_complete: bool = False
    # Glow around the screen and a "Setshine is …" pill while it acts on your Mac.
    show_control_overlay: bool = True


class OllamaSettings(_Model):
    base_url: str = "http://127.0.0.1:11434"
    keep_alive: str = Field(default="10m", pattern=r"^-?\d+(ms|s|m|h)?$")

    @field_validator("base_url")
    @classmethod
    def _loopback_only(cls, value: str) -> str:
        # Ollama is a local provider; pointing it elsewhere would silently send
        # conversations off the Mac while the UI says "On this Mac".
        from urllib.parse import urlparse

        parsed = urlparse(value)
        if parsed.scheme not in ("http", "https") or parsed.hostname not in (
            "127.0.0.1",
            "localhost",
            "::1",
        ):
            raise ValueError("Ollama must run on this Mac (127.0.0.1 or localhost)")
        return value.rstrip("/")


class CloudModelSettings(_Model):
    model: str
    base_url: str | None = None


class LLMSettings(_Model):
    provider: str = "ollama"
    model: str = "qwen3.5:9b"
    max_output_tokens: int = Field(default=1024, ge=64, le=16384)
    context_tokens: int = Field(default=8192, ge=2048, le=262144)
    reasoning: Literal["off", "deep_only", "always"] = "deep_only"
    request_timeout_s: float = Field(default=120.0, ge=5.0, le=900.0)
    first_token_timeout_s: float = Field(default=60.0, ge=5.0, le=600.0)
    ollama: OllamaSettings = OllamaSettings()
    openai: CloudModelSettings = CloudModelSettings(model="gpt-5.5")
    anthropic: CloudModelSettings = CloudModelSettings(model="claude-sonnet-5-5")
    gemini: CloudModelSettings = CloudModelSettings(model="gemini-flash-latest")
    fallback_enabled: bool = False
    fallback_order: list[str] = Field(default_factory=list)


class PrivacySettings(_Model):
    local_only: bool = True
    # Explicit, per-provider consent recorded when the user enables a cloud provider.
    cloud_consent: dict[str, bool] = Field(default_factory=dict)
    history_enabled: bool = True
    history_retention_days: int = Field(default=30, ge=0, le=3650)  # 0 = keep forever

    def cloud_allowed(self, provider: str) -> bool:
        return not self.local_only and self.cloud_consent.get(provider, False)


class MemorySettings(_Model):
    enabled: bool = True
    max_in_prompt: int = Field(default=6, ge=0, le=30)


class VADSettings(_Model):
    # Seconds of silence that end a hands-free utterance.
    end_silence_s: float = Field(default=0.75, ge=0.2, le=3.0)
    min_speech_s: float = Field(default=0.25, ge=0.05, le=2.0)
    max_utterance_s: float = Field(default=45.0, ge=3.0, le=300.0)
    # Speech must last this long while Setshine talks before it counts as an interruption.
    barge_in_s: float = Field(default=0.35, ge=0.1, le=2.0)
    sensitivity: float = Field(default=0.5, ge=0.0, le=1.0)


class VoiceSettings(_Model):
    talk_mode: Literal["push_to_talk", "hands_free"] = "push_to_talk"
    # Hold ⌥Space in any app to talk (registered only while Setshine is running).
    global_shortcut: bool = True
    interruption: Literal["speech", "key_only"] = "speech"
    input_device: str | None = None
    output_device: str | None = None
    stt_provider: str = "whisper_cpp"
    stt_model: str = "ggml-large-v3-turbo-q5_0.bin"
    language: Literal["auto", "en", "hi"] = "auto"
    partial_transcripts: bool = True
    tts_provider: str = "kokoro"
    voice: str = "af_heart"
    # Voice for sentences written in Devanagari, so Hindi replies sound right.
    hindi_voice: str = "hf_alpha"
    speech_rate: float = Field(default=1.0, ge=0.5, le=2.0)
    spoken_replies: bool = True
    vad: VADSettings = VADSettings()


class ConversationSettings(_Model):
    mode: Literal["companion", "deep", "tutor", "brainstorm", "technical"] = "companion"
    # How much emotion Setshine shows in its words and voice.
    expressiveness: Literal["reserved", "warm", "expressive"] = "warm"
    response_length: Literal["short", "medium", "long"] = "medium"
    max_history_messages: int = Field(default=40, ge=4, le=400)
    summarize_old_turns: bool = True


ConfirmationRule = Literal["always", "sensitive"]


_ALLOW_ENTRY = re.compile(r"^(app|web):[A-Za-z0-9.\-_]{1,253}$")


DEFAULT_ENABLED: dict[str, bool] = {
    "get_current_time": True,
    "open_application": True,
    "application_status": True,
    "open_url": True,
    "set_volume": True,
    "run_shortcut": False,
    "remember": True,
    "system_status": True,
    "set_display_brightness": True,
    "set_keyboard_backlight": True,
    "set_wifi": True,
    "set_bluetooth": True,
    "bluetooth_device": True,
    "browser": True,
}
# "always": ask unless you chose Always allow for that app or site.
# "sensitive": ask only for actions that are hard to undo.
DEFAULT_CONFIRMATION: dict[str, ConfirmationRule] = {
    "open_application": "always",
    "open_url": "always",
    "browser": "always",
    "set_volume": "sensitive",
    "set_display_brightness": "sensitive",
    "set_keyboard_backlight": "sensitive",
    "set_wifi": "sensitive",
    "set_bluetooth": "sensitive",
    "bluetooth_device": "sensitive",
    "run_shortcut": "always",
}


class ToolSettings(_Model):
    enabled: dict[str, bool] = Field(default_factory=lambda: dict(DEFAULT_ENABLED))
    confirmation: dict[str, ConfirmationRule] = Field(
        default_factory=lambda: dict(DEFAULT_CONFIRMATION)
    )
    # Choices made with "Always allow": "app:<bundle id>" or "web:<domain>".
    always_allow: list[str] = Field(default_factory=list)
    # Browser to control; empty means your default browser.
    browser: str | None = None
    # Bundle identifiers the model may open. Empty means "use the built-in safe list".
    allowed_apps: list[str] = Field(default_factory=list)
    allowed_url_domains: list[str] = Field(default_factory=list)
    allowed_shortcuts: list[str] = Field(default_factory=list)
    timeout_s: float = Field(default=10.0, ge=1.0, le=120.0)

    @field_validator("enabled")
    @classmethod
    def _new_tools_get_defaults(cls, value: dict[str, bool]) -> dict[str, bool]:
        # A settings file written before a tool existed doesn't mention it.
        return {**DEFAULT_ENABLED, **value}

    @field_validator("confirmation")
    @classmethod
    def _new_rules_get_defaults(
        cls, value: dict[str, ConfirmationRule]
    ) -> dict[str, ConfirmationRule]:
        return {**DEFAULT_CONFIRMATION, **value}

    @field_validator("always_allow")
    @classmethod
    def _valid_entries(cls, value: list[str]) -> list[str]:
        bad = [v for v in value if not _ALLOW_ENTRY.match(v)]
        if bad:
            raise ValueError(f"not an app or website: {bad[0][:40]}")
        return sorted(set(value))


class LoggingSettings(_Model):
    level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"


class Settings(_Model):
    schema_version: int = SCHEMA_VERSION
    general: GeneralSettings = GeneralSettings()
    llm: LLMSettings = LLMSettings()
    privacy: PrivacySettings = PrivacySettings()
    memory: MemorySettings = MemorySettings()
    voice: VoiceSettings = VoiceSettings()
    conversation: ConversationSettings = ConversationSettings()
    tools: ToolSettings = ToolSettings()
    logging: LoggingSettings = LoggingSettings()


def migrate(data: dict[str, Any]) -> dict[str, Any]:
    """Upgrade an older settings document in place. Add a step per schema bump."""
    version = int(data.get("schema_version", 1))
    if version < 2:
        # Version 2 added "Always allow". Links are no longer sensitive in themselves,
        # so "sensitive" would mean "never ask"; opening apps now asks first too.
        rules = data.get("tools", {}).get("confirmation", {})
        for name in ("open_url", "open_application"):
            if rules.get(name) == "sensitive":
                rules[name] = "always"
    if version > SCHEMA_VERSION:
        log.warning("settings file is from a newer Setshine (v%s); unknown keys ignored", version)
    data["schema_version"] = SCHEMA_VERSION
    return data


def apply_patch(settings: Settings, patch: dict[str, Any]) -> Settings:
    """Deep-merge ``patch`` into ``settings`` and re-validate the whole document."""

    def merge(base: dict[str, Any], change: dict[str, Any]) -> dict[str, Any]:
        out = dict(base)
        for key, value in change.items():
            if isinstance(value, dict) and isinstance(out.get(key), dict):
                out[key] = merge(out[key], value)
            else:
                out[key] = value
        return out

    merged = merge(settings.model_dump(mode="json"), patch)
    try:
        return Settings.model_validate(merged)
    except ValidationError as exc:
        first = exc.errors()[0]
        where = ".".join(str(p) for p in first["loc"])
        raise ConfigError(
            "That setting wasn't saved.",
            reason=f"{where}: {first['msg']}",
            action="Choose a different value.",
        ) from exc


class SettingsStore:
    """Loads and saves :class:`Settings` as JSON with owner-only permissions."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.load_problem: str | None = None

    def load(self) -> Settings:
        if not self.path.exists():
            return Settings()
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(raw, dict):
                raise ValueError("settings root must be an object")
            return Settings.model_validate(migrate(raw))
        except (ValueError, ValidationError) as exc:
            # Keep the broken file for inspection and start from defaults rather
            # than refusing to launch.
            backup = self.path.with_suffix(".invalid.json")
            self.path.replace(backup)
            self.load_problem = (
                f"Settings could not be read and were reset. The old file is at {backup.name}."
            )
            log.warning("invalid settings file moved to %s: %s", backup, type(exc).__name__)
            return Settings()

    def save(self, settings: Settings) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(settings.model_dump(mode="json"), indent=2, sort_keys=True)
        fd, tmp = tempfile.mkstemp(dir=self.path.parent, prefix=".settings-", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(payload)
                fh.flush()
                os.fsync(fh.fileno())
            Path(tmp).chmod(0o600)
            Path(tmp).replace(self.path)
        except BaseException:
            Path(tmp).unlink(missing_ok=True)
            raise

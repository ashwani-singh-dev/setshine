"""Resolves the speech providers selected in settings.

Providers are created once and reused; a cloud voice is only returned when
privacy policy allows it at that moment.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from setshine.config.settings import CLOUD_TTS_PROVIDERS, Settings
from setshine.core.protocols import SecretStore, SpeechToTextProvider, TextToSpeechProvider
from setshine.paths import AppPaths
from setshine.providers.model_files import BY_ID, ModelFiles
from setshine.providers.stt.whisper_cpp import WhisperCppProvider
from setshine.providers.tts.kokoro import KokoroProvider
from setshine.providers.tts.system_speech import SystemSpeechProvider
from setshine.security.policies import PrivacyGuard

log = logging.getLogger(__name__)

# macOS voices that pair well with each reply language when Kokoro isn't available.
SYSTEM_VOICE_FOR_LANGUAGE = {"hi": "Lekha", "en": ""}


class SpeechServices:
    def __init__(
        self,
        settings: Callable[[], Settings],
        paths: AppPaths,
        guard: PrivacyGuard,
        secrets: SecretStore,
        *,
        stt_override: SpeechToTextProvider | None = None,
        tts_override: TextToSpeechProvider | None = None,
    ) -> None:
        self._settings = settings
        self._paths = paths
        self._guard = guard
        self._secrets = secrets
        self._files = ModelFiles(paths.models_dir)
        self._stt_override = stt_override
        self._tts_override = tts_override
        self._stt: dict[str, SpeechToTextProvider] = {}
        self._tts: dict[str, TextToSpeechProvider] = {}
        self.system = SystemSpeechProvider(paths.tmp_dir)

    # -------------------------------------------------------------- STT

    def stt(self) -> SpeechToTextProvider:
        if self._stt_override is not None:
            return self._stt_override
        model = self._settings().voice.stt_model
        if model not in self._stt:
            path = self._files.path_for("whisper", model)
            self._stt[model] = WhisperCppProvider(path, self._paths.tmp_dir)
        return self._stt[model]

    # -------------------------------------------------------------- TTS

    def kokoro(self) -> KokoroProvider:
        if "kokoro" not in self._tts:
            self._tts["kokoro"] = KokoroProvider(
                self._files.path(BY_ID["kokoro-v1.0"]),
                self._files.path(BY_ID["kokoro-voices-v1.0"]),
            )
        provider = self._tts["kokoro"]
        assert isinstance(provider, KokoroProvider)
        return provider

    def kokoro_ready(self) -> bool:
        return (
            KokoroProvider.importable()
            and self._files.installed(BY_ID["kokoro-v1.0"])
            and self._files.installed(BY_ID["kokoro-voices-v1.0"])
        )

    def tts(self) -> TextToSpeechProvider:
        if self._tts_override is not None:
            return self._tts_override
        choice = self._settings().voice.tts_provider
        if choice == "kokoro" and self.kokoro_ready():
            return self.kokoro()
        if choice in CLOUD_TTS_PROVIDERS and self._guard.cloud_allowed(choice):
            return self._cloud_tts(choice)
        return self.system

    def cloud(self, provider_id: str) -> TextToSpeechProvider:
        return self._cloud_tts(provider_id)

    def _cloud_tts(self, provider_id: str) -> TextToSpeechProvider:
        if provider_id not in self._tts:
            from setshine.providers.tts.commercial import build_cloud_tts

            self._tts[provider_id] = build_cloud_tts(provider_id, self._secrets, self._guard)
        return self._tts[provider_id]

    def voice_for(self, provider: TextToSpeechProvider, language: str) -> str:
        v = self._settings().voice
        if provider.id == "kokoro":
            return v.hindi_voice if language == "hi" else v.voice
        if provider.id == "system":
            if language == "hi":
                return SYSTEM_VOICE_FOR_LANGUAGE["hi"]
            # Kokoro voice ids contain "_"; macOS voice names don't. Empty = system default.
            return "" if "_" in v.voice else v.voice
        return v.voice

    async def status(self) -> dict[str, Any]:
        stt = self.stt()
        tts = self.tts()
        return {
            "stt": {"provider": stt.id, "name": stt.display_name, **_health(await stt.health())},
            "tts": {"provider": tts.id, "name": tts.display_name, **_health(await tts.health())},
            "kokoroReady": self.kokoro_ready(),
            "files": self._files.status(),
        }

    def close(self) -> None:
        for provider in self._tts.values():
            close = getattr(provider, "close", None)
            if close:
                close()


def _health(h: Any) -> dict[str, Any]:
    return {"status": h.status, "detail": h.detail}

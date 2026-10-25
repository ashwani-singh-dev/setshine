"""Privacy policy enforcement.

These checks run in the service layer, right before data would leave the Mac,
so a UI bug or a model's request cannot bypass them.
"""

from __future__ import annotations

from collections.abc import Callable

from setshine.config.settings import Settings
from setshine.core.errors import MemoryDisabled, PolicyViolation
from setshine.core.types import Location

PROVIDER_NAMES = {
    "openai": "OpenAI",
    "anthropic": "Anthropic",
    "gemini": "Google Gemini",
    "openai_tts": "OpenAI",
    "elevenlabs": "ElevenLabs",
}


class PrivacyGuard:
    def __init__(self, settings: Callable[[], Settings]) -> None:
        self._settings = settings

    def check_provider(self, provider_id: str, location: Location) -> None:
        """Raise unless sending data to ``provider_id`` is allowed right now."""
        if location == "local":
            return
        privacy = self._settings().privacy
        name = PROVIDER_NAMES.get(provider_id, provider_id)
        if privacy.local_only:
            raise PolicyViolation(
                f"Setshine didn't contact {name}.",
                reason="Local-only mode is on, so nothing leaves this Mac.",
                action="Turn off local-only mode in Settings › Privacy to use cloud models.",
                action_id="open_privacy",
            )
        consent_key = "openai" if provider_id == "openai_tts" else provider_id
        if not privacy.cloud_consent.get(consent_key, False):
            raise PolicyViolation(
                f"Setshine didn't contact {name}.",
                reason=f"You haven't allowed {name} in Settings › Privacy.",
                action=f"Allow {name} to receive your messages, then try again.",
                action_id="open_privacy",
            )

    def cloud_allowed(self, provider_id: str) -> bool:
        try:
            self.check_provider(provider_id, "cloud")
        except PolicyViolation:
            return False
        return True

    @property
    def memory_enabled(self) -> bool:
        return self._settings().memory.enabled

    def require_memory(self) -> None:
        if not self.memory_enabled:
            raise MemoryDisabled(
                "Long-term memory is off.",
                action="Turn on memory in Memory or Settings › Privacy.",
                action_id="open_memory",
            )

    @property
    def history_enabled(self) -> bool:
        return self._settings().privacy.history_enabled

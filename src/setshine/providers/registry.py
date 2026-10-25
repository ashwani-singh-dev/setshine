"""Language-model provider registry.

Knows every adapter, creates them lazily (cloud SDKs are optional installs),
reports real status for the model picker, and resolves the active model.
Privacy policy is checked here *and* again inside :class:`GuardedProvider`
at request time, so a cloud adapter can't be reached in local-only mode even
if something holds a stale reference.
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from typing import Any

from setshine.config.settings import CLOUD_LLM_PROVIDERS, Settings
from setshine.core.errors import (
    CapabilityNotSupported,
    ModelNotFound,
    ProviderError,
    ProviderUnavailable,
    SetshineError,
)
from setshine.core.events import LLMEvent
from setshine.core.protocols import LLMProvider, SecretStore
from setshine.core.types import (
    Capability,
    GenerationRequest,
    Location,
    ModelInfo,
    ProviderHealth,
)
from setshine.providers.llm.ollama import OllamaProvider
from setshine.security.policies import PROVIDER_NAMES, PrivacyGuard

log = logging.getLogger(__name__)

PROVIDER_LOCATION: dict[str, Location] = {
    "ollama": "local",
    "openai": "cloud",
    "anthropic": "cloud",
    "gemini": "cloud",
}
DISPLAY = {"ollama": "Ollama", **PROVIDER_NAMES}
SDK_EXTRA = {"openai": "openai", "anthropic": "anthropic", "gemini": "gemini"}


@dataclass(frozen=True)
class ResolvedModel:
    provider: LLMProvider
    provider_id: str
    model: str
    capabilities: frozenset[Capability]
    location: Location


class GuardedProvider:
    """Wraps a cloud adapter and re-checks privacy policy on every request."""

    def __init__(self, inner: LLMProvider, guard: PrivacyGuard) -> None:
        self._inner = inner
        self._guard = guard
        self.id: str = inner.id
        self.display_name: str = inner.display_name
        self.location: Location = inner.location

    async def health(self) -> ProviderHealth:
        return await self._inner.health()

    async def list_models(self) -> list[ModelInfo]:
        return await self._inner.list_models()

    async def stream(self, request: GenerationRequest) -> AsyncIterator[LLMEvent]:
        self._guard.check_provider(self.id, self.location)
        async for event in self._inner.stream(request):
            yield event

    async def aclose(self) -> None:
        await self._inner.aclose()

    def capabilities_for(self, model: str) -> frozenset[Capability]:
        fn = getattr(self._inner, "capabilities_for", None)
        return fn(model) if fn else frozenset({Capability.STREAMING})


ProviderFactory = Callable[[Settings, SecretStore], LLMProvider]


def _cloud_factory(provider_id: str) -> ProviderFactory:
    def build(settings: Settings, secrets: SecretStore) -> LLMProvider:
        key = secrets.get(provider_id)
        if not key:
            raise ProviderUnavailable(
                f"{DISPLAY[provider_id]} isn't set up.",
                provider=provider_id,
                reason="There's no API key saved for it.",
                action="Add a key in Settings › AI Models.",
                action_id="open_models",
            )
        cfg = getattr(settings.llm, provider_id)
        try:
            if provider_id == "openai":
                from setshine.providers.llm.openai import OpenAIProvider

                return OpenAIProvider(api_key=key, base_url=cfg.base_url)
            if provider_id == "anthropic":
                from setshine.providers.llm.anthropic import AnthropicProvider

                return AnthropicProvider(api_key=key)
            from setshine.providers.llm.gemini import GeminiProvider

            return GeminiProvider(api_key=key)
        except ImportError as exc:
            raise ProviderUnavailable(
                f"{DISPLAY[provider_id]} support isn't installed.",
                provider=provider_id,
                action=f"Install it with: uv sync --extra {SDK_EXTRA[provider_id]}",
            ) from exc

    return build


class LLMRegistry:
    def __init__(
        self,
        settings: Callable[[], Settings],
        secrets: SecretStore,
        guard: PrivacyGuard,
        *,
        factories: dict[str, ProviderFactory] | None = None,
    ) -> None:
        self._settings = settings
        self._secrets = secrets
        self._guard = guard
        self._factories: dict[str, ProviderFactory] = {
            "ollama": lambda s, _: OllamaProvider(
                s.llm.ollama.base_url,
                keep_alive=s.llm.ollama.keep_alive,
                first_token_timeout_s=s.llm.first_token_timeout_s,
            ),
            **{p: _cloud_factory(p) for p in CLOUD_LLM_PROVIDERS},
            **(factories or {}),
        }
        self._instances: dict[str, tuple[Any, LLMProvider]] = {}

    def known(self) -> list[str]:
        return list(self._factories)

    def _config_fingerprint(self, provider_id: str) -> Any:
        s = self._settings()
        if provider_id == "ollama":
            return (s.llm.ollama.base_url, s.llm.ollama.keep_alive, s.llm.first_token_timeout_s)
        if provider_id in CLOUD_LLM_PROVIDERS:
            return (self._secrets.get(provider_id), getattr(s.llm, provider_id).base_url)
        return None

    def get(self, provider_id: str) -> LLMProvider:
        if provider_id not in self._factories:
            raise ProviderUnavailable(f"Setshine doesn't know the provider “{provider_id}”.")
        location = PROVIDER_LOCATION.get(provider_id, "cloud")
        self._guard.check_provider(provider_id, location)
        fingerprint = self._config_fingerprint(provider_id)
        cached = self._instances.get(provider_id)
        if cached and cached[0] == fingerprint:
            return cached[1]
        provider = self._factories[provider_id](self._settings(), self._secrets)
        if provider.location == "cloud":
            provider = GuardedProvider(provider, self._guard)
        self._instances[provider_id] = (fingerprint, provider)
        return provider

    async def capabilities(self, provider: LLMProvider, model: str) -> frozenset[Capability]:
        if isinstance(provider, OllamaProvider):
            return await provider.capabilities(model)
        fn = getattr(provider, "capabilities_for", None)
        return fn(model) if fn else frozenset({Capability.STREAMING})

    async def resolve(
        self, provider_id: str | None = None, model: str | None = None
    ) -> ResolvedModel:
        s = self._settings()
        provider_id = provider_id or s.llm.provider
        if model is None:
            model = s.llm.model if provider_id == s.llm.provider else None
        if model is None and provider_id in CLOUD_LLM_PROVIDERS:
            model = getattr(s.llm, provider_id).model
        if not model:
            raise ModelNotFound(
                "No model is selected.", action="Choose a model.", action_id="open_models"
            )
        provider = self.get(provider_id)
        caps = await self.capabilities(provider, model)
        return ResolvedModel(provider, provider_id, model, caps, provider.location)

    def fallbacks(self) -> list[str]:
        s = self._settings()
        if not s.llm.fallback_enabled:
            return []
        out = []
        for pid in s.llm.fallback_order:
            if pid == s.llm.provider or pid not in self._factories:
                continue
            # Cloud fallback only with explicit consent; never silently.
            if PROVIDER_LOCATION.get(pid) == "cloud" and not self._guard.cloud_allowed(pid):
                continue
            out.append(pid)
        return out

    async def model_entries(self) -> list[dict[str, Any]]:
        """Real model list for the picker: installed local models and cloud providers."""
        s = self._settings()
        entries: list[dict[str, Any]] = []
        ollama = self.get("ollama")
        health = await ollama.health()
        if health.status == "available":
            try:
                for m in await ollama.list_models():
                    entries.append(_entry(m, "available"))
            except ProviderError as exc:
                entries.append(_placeholder("ollama", "Ollama", "error", exc.title))
        else:
            entries.append(
                _placeholder(
                    "ollama", "Ollama", "unavailable", "Open the Ollama app to use local models."
                )
            )
        for pid in CLOUD_LLM_PROVIDERS:
            cfg = getattr(s.llm, pid)
            if not self._secrets.has(pid):
                status, note = "not-configured", "Add an API key in Settings › AI Models."
            elif s.privacy.local_only:
                status, note = "unavailable", "Local-only mode is on."
            elif not s.privacy.cloud_consent.get(pid):
                status, note = "not-configured", f"Allow {DISPLAY[pid]} in Settings › Privacy."
            else:
                status, note = "available", None
            caps = _declared_caps(pid)
            entries.append(
                {
                    "id": f"{pid}:{cfg.model}",
                    "provider": pid,
                    "name": cfg.model,
                    "status": status,
                    "capabilities": sorted(
                        c.value
                        for c in caps
                        if c in (Capability.TOOLS, Capability.VISION, Capability.REASONING)
                    ),
                    "note": note,
                    "location": "cloud",
                }
            )
        return entries

    async def aclose(self) -> None:
        for _, provider in self._instances.values():
            try:
                await provider.aclose()
            except Exception:
                log.debug("provider close failed", exc_info=True)
        self._instances.clear()


def _declared_caps(provider_id: str) -> frozenset[Capability]:
    if provider_id == "ollama":
        return frozenset()
    return frozenset(
        {Capability.STREAMING, Capability.TOOLS, Capability.USAGE, Capability.CANCELLATION}
    )


def _entry(m: ModelInfo, status: str) -> dict[str, Any]:
    resources = []
    if m.size_bytes:
        resources.append(f"{m.size_bytes / 1e9:.1f} GB")
    if m.parameter_size:
        resources.append(m.parameter_size)
    return {
        "id": f"{m.provider}:{m.id}",
        "provider": m.provider,
        "name": m.name,
        "status": status,
        "capabilities": sorted(
            c.value
            for c in m.capabilities
            if c in (Capability.TOOLS, Capability.VISION, Capability.REASONING)
        ),
        "resources": " · ".join(resources) or None,
        "contextTokens": m.context_tokens,
        "location": m.location,
    }


def _placeholder(provider: str, name: str, status: str, note: str) -> dict[str, Any]:
    return {
        "id": f"{provider}:",
        "provider": provider,
        "name": name,
        "status": status,
        "note": note,
        "location": PROVIDER_LOCATION.get(provider, "local"),
    }


def require_tools(resolved: ResolvedModel) -> None:
    if Capability.TOOLS not in resolved.capabilities:
        raise CapabilityNotSupported(
            f"{resolved.model} can't use tools.", provider=resolved.provider_id
        )


__all__ = ["GuardedProvider", "LLMRegistry", "ResolvedModel", "SetshineError", "require_tools"]

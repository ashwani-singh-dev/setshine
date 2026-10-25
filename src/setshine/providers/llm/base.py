"""Shared helpers for language-model adapters."""

from __future__ import annotations

import json
from typing import Any

from setshine.core.errors import (
    AuthenticationFailed,
    CapabilityNotSupported,
    ModelNotFound,
    ProviderError,
    ProviderTimeout,
    ProviderUnavailable,
    RateLimited,
)
from setshine.core.types import Capability
from setshine.security.redaction import redact

# What the cloud adapters implement. Per-model support still varies by
# provider; the Settings › AI Models "Test" button checks a model for real.
CLOUD_CAPABILITIES = frozenset(
    {Capability.STREAMING, Capability.TOOLS, Capability.USAGE, Capability.CANCELLATION}
)


def detail_text(raw: Any, limit: int = 200) -> str:
    """A short, redacted reason from a provider error body."""
    text = raw if isinstance(raw, str) else json.dumps(raw, default=str)
    try:
        data = json.loads(text)
        if isinstance(data, dict):
            err = data.get("error", data)
            if isinstance(err, dict):
                text = str(err.get("message") or err.get("type") or text)
            elif isinstance(err, str):
                text = err
    except (ValueError, TypeError):
        pass
    return redact(" ".join(text.split()))[:limit]


def error_for_status(
    status: int | None, *, provider: str, name: str, model: str, detail: str = ""
) -> ProviderError:
    """Map an HTTP status from a cloud API to Setshine's error types."""
    if status in (401, 403):
        return AuthenticationFailed(
            f"{name} didn't accept the API key.",
            provider=provider,
            reason=detail or "The key is wrong, revoked or lacks access to this model.",
            action=f"Check the key in Settings › AI Models, or create a new one in your {name} account.",
            action_id="open_models",
        )
    if status == 404:
        return ModelNotFound(
            f"{name} doesn't offer “{model}” to this key.",
            provider=provider,
            reason=detail or None,
            action="Check the model ID in Settings › AI Models.",
            action_id="open_models",
        )
    if status == 429:
        quota = (
            "quota" in detail.lower() or "credit" in detail.lower() or "billing" in detail.lower()
        )
        return RateLimited(
            f"{name} is limiting requests."
            if not quota
            else f"Your {name} account is out of credit.",
            provider=provider,
            reason=detail or None,
            action="Wait a moment and try again."
            if not quota
            else f"Check billing in your {name} account.",
            retryable=not quota,
        )
    if status == 408:
        return ProviderTimeout(
            f"{name} took too long to answer.", provider=provider, retryable=True
        )
    if status is not None and status >= 500:
        return ProviderUnavailable(
            f"{name} is having trouble right now.",
            provider=provider,
            reason=detail or None,
            action="Try again in a moment.",
            retryable=True,
        )
    if status == 400 and ("tool" in detail.lower() or "function" in detail.lower()):
        return CapabilityNotSupported(
            f"“{model}” couldn't use Setshine's tools.", provider=provider, reason=detail or None
        )
    return ProviderError(f"{name} couldn't answer.", provider=provider, reason=detail or None)


def tool_result_payload(content: str) -> dict[str, Any]:
    """Tool results are JSON strings; some APIs want an object."""
    try:
        data = json.loads(content)
        return data if isinstance(data, dict) else {"result": data}
    except ValueError:
        return {"result": content}

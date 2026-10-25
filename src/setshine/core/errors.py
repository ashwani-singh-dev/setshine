"""Error types shared across Setshine.

Every error carries copy that is safe to show the user, written the way the
design system asks: what happened, why (when known), and what to do. Internal
details stay in ``__cause__`` and never reach the UI.
"""

from __future__ import annotations

from typing import Any


class SetshineError(Exception):
    """Base class. ``code`` is stable and used by the UI and tests."""

    code = "error"

    def __init__(
        self,
        title: str,
        *,
        reason: str | None = None,
        action: str | None = None,
        action_id: str | None = None,
        retryable: bool = False,
        code: str | None = None,
    ) -> None:
        super().__init__(title)
        self.title = title
        self.reason = reason
        self.action = action
        self.action_id = action_id
        self.retryable = retryable
        if code:
            self.code = code

    def to_payload(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "title": self.title,
            "reason": self.reason,
            "action": self.action,
            "actionId": self.action_id,
            "retryable": self.retryable,
        }


class ConfigError(SetshineError):
    code = "config_invalid"


class PolicyViolation(SetshineError):
    """A privacy or security policy blocked the operation. Never retried."""

    code = "policy_blocked"


class StateTransitionError(SetshineError):
    code = "invalid_state_transition"


# ---------------------------------------------------------------- providers


class ProviderError(SetshineError):
    code = "provider_error"

    def __init__(self, title: str, *, provider: str = "", **kwargs: Any) -> None:
        super().__init__(title, **kwargs)
        self.provider = provider


class ProviderUnavailable(ProviderError):
    code = "provider_unavailable"


class ModelNotFound(ProviderError):
    code = "model_not_found"


class AuthenticationFailed(ProviderError):
    code = "authentication_failed"


class RateLimited(ProviderError):
    code = "rate_limited"


class ProviderTimeout(ProviderError):
    code = "provider_timeout"


class CapabilityNotSupported(ProviderError):
    code = "capability_not_supported"


class MalformedResponse(ProviderError):
    code = "malformed_response"


# -------------------------------------------------------------------- voice


class AudioError(SetshineError):
    code = "audio_error"


class MicrophoneUnavailable(AudioError):
    code = "microphone_unavailable"


class MicrophonePermissionDenied(AudioError):
    code = "microphone_permission_denied"


class PlaybackError(AudioError):
    code = "playback_error"


class SpeechRecognitionError(SetshineError):
    code = "speech_recognition_failed"


class SpeechSynthesisError(SetshineError):
    code = "speech_synthesis_failed"


# -------------------------------------------------------------------- tools


class ToolError(SetshineError):
    code = "tool_error"


class ToolValidationError(ToolError):
    code = "tool_invalid_arguments"


class ToolDenied(ToolError):
    code = "tool_denied"


class ToolTimeout(ToolError):
    code = "tool_timeout"


class ToolExecutionFailed(ToolError):
    code = "tool_failed"


# ------------------------------------------------------------------- memory


class MemoryDisabled(SetshineError):
    code = "memory_disabled"


class NotFound(SetshineError):
    code = "not_found"

"""API key storage.

Keys are saved in the macOS Keychain under the app identifier. Environment
variables (``OPENAI_API_KEY`` and friends) are read first so development and
CI work without touching the Keychain; they are never written back.
Loaded values are registered with the log redactor.
"""

from __future__ import annotations

import contextlib
import logging
import os
import threading

from setshine import APP_IDENTIFIER
from setshine.core.errors import SetshineError
from setshine.security.redaction import known_secrets

log = logging.getLogger(__name__)

# Secret names Setshine knows about, mapped to the environment variables that may supply them.
SECRET_ENV: dict[str, tuple[str, ...]] = {
    "openai": ("OPENAI_API_KEY",),
    "anthropic": ("ANTHROPIC_API_KEY",),
    "gemini": ("GEMINI_API_KEY", "GOOGLE_API_KEY"),
    "elevenlabs": ("ELEVENLABS_API_KEY",),
}

MAX_SECRET_LENGTH = 512


def validate_secret(name: str, value: str) -> str:
    if name not in SECRET_ENV:
        raise SetshineError("Setshine doesn't store that kind of key.", code="unknown_secret")
    value = value.strip()
    if not value or len(value) > MAX_SECRET_LENGTH or any(c.isspace() for c in value):
        raise SetshineError(
            "That key doesn't look right.",
            reason="Keys are a single line without spaces.",
            action="Paste the key again from the provider's dashboard.",
            code="invalid_secret",
        )
    return value


class MemorySecretStore:
    """In-process store for tests."""

    def __init__(self, initial: dict[str, str] | None = None) -> None:
        self._values = dict(initial or {})

    def get(self, name: str) -> str | None:
        return self._values.get(name)

    def set(self, name: str, value: str) -> None:
        self._values[name] = validate_secret(name, value)

    def delete(self, name: str) -> None:
        self._values.pop(name, None)

    def has(self, name: str) -> bool:
        return name in self._values


class KeychainSecretStore:
    """macOS Keychain via ``keyring``, with read-only environment overrides."""

    def __init__(self, service: str = APP_IDENTIFIER, *, use_env: bool = True) -> None:
        self._service = service
        self._use_env = use_env
        self._cache: dict[str, str | None] = {}
        self._lock = threading.Lock()

    def _from_env(self, name: str) -> str | None:
        if not self._use_env:
            return None
        for var in SECRET_ENV.get(name, ()):
            value = os.environ.get(var)
            if value:
                return value.strip()
        return None

    def get(self, name: str) -> str | None:
        env = self._from_env(name)
        if env:
            known_secrets.add(env)
            return env
        with self._lock:
            if name in self._cache:
                return self._cache[name]
        try:
            import keyring

            value = keyring.get_password(self._service, name)
        except Exception as exc:
            log.warning("keychain read failed for %s: %s", name, type(exc).__name__)
            value = None
        if value:
            known_secrets.add(value)
        with self._lock:
            self._cache[name] = value
        return value

    def set(self, name: str, value: str) -> None:
        value = validate_secret(name, value)
        try:
            import keyring

            keyring.set_password(self._service, name, value)
        except Exception as exc:
            raise SetshineError(
                "The key wasn't saved.",
                reason="macOS Keychain refused the write.",
                action="Unlock your login keychain and try again.",
                code="keychain_write_failed",
            ) from exc
        known_secrets.add(value)
        with self._lock:
            self._cache[name] = value

    def delete(self, name: str) -> None:
        try:
            import keyring
            from keyring.errors import PasswordDeleteError

            with contextlib.suppress(PasswordDeleteError):
                keyring.delete_password(self._service, name)
        except Exception as exc:
            raise SetshineError(
                "The key wasn't removed.",
                reason="macOS Keychain refused the change.",
                code="keychain_delete_failed",
            ) from exc
        with self._lock:
            old = self._cache.pop(name, None)
        if old:
            known_secrets.discard(old)

    def has(self, name: str) -> bool:
        return bool(self.get(name))

    def source(self, name: str) -> str | None:
        """Where a key comes from: "environment", "keychain" or None. Never the value."""
        if self._from_env(name):
            return "environment"
        return "keychain" if self.get(name) else None

import logging
import sys
import types

import pytest

from setshine.core.errors import SetshineError
from setshine.observability.logging import RedactingFormatter
from setshine.security.redaction import REDACTED, known_secrets, redact
from setshine.security.secrets import KeychainSecretStore, MemorySecretStore, validate_secret


@pytest.mark.parametrize(
    "secret",
    [
        "sk-proj-abcdefghijklmnopqrstuvwxyz123456",
        "sk-ant-api03-abcdefghijklmnopqrstuvwx",
        "AIzaSyA1234567890abcdefghijklmnopqrstuv",
    ],
)
def test_provider_keys_are_redacted(secret: str) -> None:
    out = redact(f"request failed with key {secret} attached")
    assert secret not in out
    assert REDACTED in out


def test_key_value_and_bearer_forms_are_redacted() -> None:
    assert "supersecretvalue" not in redact('{"api_key": "supersecretvalue"}')
    assert "abcdefghijklmnop" not in redact("Authorization: Bearer abcdefghijklmnop")


def test_registered_secret_values_are_redacted_anywhere() -> None:
    known_secrets.add("custom-credential-123")
    try:
        assert "custom-credential-123" not in redact("x=custom-credential-123;")
    finally:
        known_secrets.discard("custom-credential-123")


def test_log_formatter_redacts() -> None:
    record = logging.LogRecord(
        "t", logging.INFO, "f", 1, "key sk-proj-zzzzzzzzzzzzzzzzzzzzzz", None, None
    )
    assert "zzzzzzzzzzzz" not in RedactingFormatter("%(message)s").format(record)


@pytest.mark.parametrize("value", ["", "   ", "has space inside", "x" * 600])
def test_invalid_secrets_are_rejected(value: str) -> None:
    with pytest.raises(SetshineError):
        validate_secret("openai", value)


def test_unknown_secret_names_are_rejected() -> None:
    with pytest.raises(SetshineError):
        MemorySecretStore().set("bank", "abcdefgh12345")


def test_environment_overrides_keychain_and_is_never_written(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple] = []
    fake = types.SimpleNamespace(
        get_password=lambda svc, name: calls.append(("get", name)) or "from-keychain-123",
        set_password=lambda *a: calls.append(("set", *a)),
        delete_password=lambda *a: calls.append(("delete", *a)),
    )
    monkeypatch.setitem(sys.modules, "keyring", fake)
    monkeypatch.setenv("OPENAI_API_KEY", "sk-env-abcdefghijklmnopqrst")
    store = KeychainSecretStore(service="test.service")
    assert store.get("openai") == "sk-env-abcdefghijklmnopqrst"
    assert store.source("openai") == "environment"
    assert not calls  # env wins without touching the Keychain
    monkeypatch.delenv("OPENAI_API_KEY")
    assert store.get("openai") == "from-keychain-123"
    assert store.source("openai") == "keychain"

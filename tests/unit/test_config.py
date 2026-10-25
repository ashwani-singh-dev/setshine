import json
import stat
from pathlib import Path

import pytest

from setshine.config.settings import SCHEMA_VERSION, Settings, SettingsStore, apply_patch, migrate
from setshine.core.errors import ConfigError


def test_defaults_are_private_and_local() -> None:
    s = Settings()
    assert s.privacy.local_only is True
    assert s.privacy.cloud_consent == {}
    assert s.llm.provider == "ollama"
    assert s.voice.talk_mode == "push_to_talk"
    assert s.tools.enabled["run_shortcut"] is False
    assert s.llm.fallback_enabled is False


def test_patch_merges_nested_values() -> None:
    s = apply_patch(
        Settings(), {"voice": {"vad": {"end_silence_s": 0.9}}, "memory": {"enabled": False}}
    )
    assert s.voice.vad.end_silence_s == 0.9
    assert s.voice.vad.barge_in_s == Settings().voice.vad.barge_in_s  # untouched sibling
    assert s.memory.enabled is False


@pytest.mark.parametrize(
    "patch",
    [
        {"voice": {"speech_rate": 9}},
        {"voice": {"talk_mode": "always_on"}},
        {"llm": {"context_tokens": 10}},
        {"privacy": {"history_retention_days": -1}},
    ],
)
def test_invalid_patch_is_rejected_with_user_copy(patch: dict) -> None:
    with pytest.raises(ConfigError) as err:
        apply_patch(Settings(), patch)
    assert err.value.title == "That setting wasn't saved."


@pytest.mark.parametrize(
    "url", ["http://example.com:11434", "http://10.0.0.5:11434", "file:///etc"]
)
def test_ollama_must_stay_on_this_mac(url: str) -> None:
    with pytest.raises(ConfigError):
        apply_patch(Settings(), {"llm": {"ollama": {"base_url": url}}})


def test_save_and_load_round_trip_with_owner_only_permissions(tmp_path: Path) -> None:
    store = SettingsStore(tmp_path / "settings.json")
    store.save(apply_patch(Settings(), {"conversation": {"mode": "tutor"}}))
    mode = stat.S_IMODE((tmp_path / "settings.json").stat().st_mode)
    assert mode == 0o600
    assert store.load().conversation.mode == "tutor"


def test_corrupt_file_is_moved_aside_and_defaults_used(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    path.write_text("{not json")
    store = SettingsStore(path)
    assert store.load() == Settings()
    assert store.load_problem and "reset" in store.load_problem
    assert (tmp_path / "settings.invalid.json").exists()


def test_unknown_keys_are_ignored_for_forward_compatibility(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    path.write_text(
        json.dumps({"schema_version": 99, "future": {"x": 1}, "voice": {"speech_rate": 1.2}})
    )
    s = SettingsStore(path).load()
    assert s.voice.speech_rate == 1.2
    assert migrate({"schema_version": 99})["schema_version"] == SCHEMA_VERSION


def test_a_version_1_file_gets_the_new_tools_and_safe_rules(tmp_path: Path) -> None:
    """A file written before browser control and Always allow existed."""
    path = tmp_path / "settings.json"
    old_enabled = {
        "get_current_time": True, "open_application": True, "application_status": True,
        "open_url": True, "set_volume": True, "run_shortcut": True, "remember": True,
    }  # fmt: skip
    old_rules = {
        "open_application": "sensitive", "open_url": "sensitive",
        "run_shortcut": "always", "set_volume": "always",
    }  # fmt: skip
    path.write_text(json.dumps({"tools": {"enabled": old_enabled, "confirmation": old_rules}}))
    t = SettingsStore(path).load().tools
    assert t.enabled["browser"] and t.enabled["set_wifi"] and t.enabled["system_status"]
    assert t.enabled["run_shortcut"]  # the user's own choice survives
    # Links aren't sensitive in themselves any more: "sensitive" would have meant "never ask".
    assert t.confirmation["open_url"] == "always"
    assert t.confirmation["open_application"] == "always"
    assert t.confirmation["set_volume"] == "always"  # a stricter choice is kept
    assert t.confirmation["browser"] == "always" and t.confirmation["set_wifi"] == "sensitive"


def test_choices_made_after_the_upgrade_are_kept(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    path.write_text(
        json.dumps({"schema_version": 2, "tools": {"confirmation": {"open_url": "sensitive"}}})
    )
    assert SettingsStore(path).load().tools.confirmation["open_url"] == "sensitive"

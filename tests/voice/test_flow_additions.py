"""Behaviour added while finalising the full flow."""

from __future__ import annotations

import asyncio

import pytest

from setshine.app_service import AppService
from setshine.config.settings import Settings, apply_patch
from setshine.macos.hotkey import K_EVENT_HOTKEY_PRESSED, K_EVENT_HOTKEY_RELEASED, GlobalHotkey
from tests.conftest import HarnessFactory
from tests.fakes import FakeTTS, text_script

LONG = [
    "One long sentence that keeps going for a while. ",
    "Another sentence follows it. ",
    "And one more.",
]


def hands_free(**voice: object) -> Settings:
    return apply_patch(Settings(), {"voice": {"talk_mode": "hands_free", **voice}})


async def test_option_space_interrupts_in_hands_free_mode(harness: HarnessFactory) -> None:
    h = await harness(
        settings=hands_free(interruption="key_only"),
        tts=FakeTTS(seconds_per_char=0.03),
        scripts=[text_script(*LONG, delay=0.05)],
    )
    h.speaker.speed = 2.0
    # A spoken reply, then ⌥Space while it talks.
    await h.assistant._start_turn("tell me something", "voice")
    await h.wait(lambda: h.assistant.sm.state == "speaking")
    await h.assistant.ptt_press()
    assert h.assistant.sm.state == "interrupted"
    assert h.of("turn_done")[-1]["status"] == "interrupted"
    await h.assistant.ptt_release()  # no-op in hands-free mode
    assert h.mic.active  # the hands-free microphone stays open


async def test_speaking_status_only_promises_what_works(harness: HarnessFactory) -> None:
    h = await harness(tts=FakeTTS(seconds_per_char=0.02), scripts=[text_script(*LONG)])
    h.speaker.speed = 2.0
    await h.assistant._start_turn("hi", "voice")
    await h.wait(lambda: h.assistant.sm.state == "speaking")
    detail = next(p["detail"] for p in reversed(h.of("state")) if p["state"] == "speaking")
    assert "⌥Space" in detail and "talk any time" not in detail  # push-to-talk: mic is closed
    await h.assistant.stop()


async def test_memories_used_are_reported_to_the_ui(harness: HarnessFactory) -> None:
    h = await harness(scripts=[text_script("ok")])
    m = h.c.memory.add("Works on a Rust compiler", "project")
    await h.assistant.submit_text("how is my rust compiler")
    await h.idle()
    used = h.of("memories_used")[-1]["memories"]
    assert used == [{"id": m["id"], "text": "Works on a Rust compiler"}]


async def test_settings_changes_are_published_to_every_window(harness: HarnessFactory) -> None:
    h = await harness()
    await h.c.settings.update({"general": {"theme": "light"}})
    assert h.of("settings")[-1]["settings"]["general"]["theme"] == "light"


async def test_speaker_stream_closes_when_idle(
    harness: HarnessFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("setshine.conversation.orchestrator.SPEAKER_IDLE_CLOSE_S", 0.1)
    h = await harness()
    await asyncio.sleep(0.4)
    assert getattr(h.speaker, "closes", 0) >= 1


async def test_voice_providers_report_real_availability(harness: HarnessFactory) -> None:
    h = await harness(secrets={"elevenlabs": "abcdefghijklmnopqrstuv"})
    svc = AppService(h.c)
    engines = {e["id"]: e for e in await svc.voice_providers()}
    assert engines["system"]["available"]
    assert (
        not engines["openai_tts"]["available"]
        and engines["openai_tts"]["note"] == "Add an API key first."
    )
    assert not engines["elevenlabs"]["available"]  # key present, but local-only mode is on
    assert engines["elevenlabs"]["note"] == "Allow it in Settings › Privacy first."
    status = await svc.secret_status("elevenlabs")
    assert status == {"name": "elevenlabs", "configured": True, "source": "keychain"}


def test_hotkey_handler_maps_press_and_release_once() -> None:
    calls: list[str] = []
    hotkey = GlobalHotkey(lambda: calls.append("press"), lambda: calls.append("release"))

    class FakeCarbon:
        kind = 0

        def GetEventKind(self, event: object) -> int:  # noqa: N802 - Carbon's name
            return self.kind

    fake = FakeCarbon()
    hotkey._lib = fake  # type: ignore[assignment]
    for kind in (
        K_EVENT_HOTKEY_PRESSED,
        K_EVENT_HOTKEY_PRESSED,
        K_EVENT_HOTKEY_RELEASED,
        K_EVENT_HOTKEY_RELEASED,
    ):
        fake.kind = kind
        assert hotkey._handle(None, 1, None) == 0
    assert calls == ["press", "release"]  # auto-repeat and stray releases are ignored

"""Emotional tone of replies, and the on-screen indicator while Setshine acts."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any

import pytest

from setshine.conversation.modes import system_prompt
from setshine.conversation.tone import PACE, ToneFilter
from setshine.providers.tts.system_speech import speakable
from setshine.ui import overlay
from setshine.ui.overlay import OverlayController, message_for
from tests.conftest import HarnessFactory
from tests.fakes import FakeTTS, text_script, tool_script

# ───────── tone tags


def feed_all(parts: list[str]) -> tuple[str, str | None]:
    f = ToneFilter()
    text = "".join(f.feed(p) for p in parts) + f.flush()
    return text, f.tone


@pytest.mark.parametrize(
    ("parts", "text", "tone"),
    [
        (["[[tone:warm]] Hello there."], "Hello there.", "warm"),
        (list("[[tone:empathetic]]That sounds hard."), "That sounds hard.", "empathetic"),
        (["  [[ tone : Cheerful ]]", "Great!"], "Great!", "cheerful"),
        (["Hello [[tone:calm]] there."], "Hello  there.", None),  # late tags are just removed
        (["[[tone:furious]] Fine."], "Fine.", None),  # unknown tones don't pass through
        (["[[not a tag]] and more"], "[[not a tag]] and more", None),
        (["No tag at all."], "No tag at all.", None),
        (["[[to"], "[[to", None),
    ],
)
def test_tone_tags_are_stripped_from_streamed_text(
    parts: list[str], text: str, tone: str | None
) -> None:
    assert feed_all(parts) == (text, tone)


def test_say_commands_in_reply_text_are_neutralised() -> None:
    assert "[[" not in speakable("Sure [[rate 600]] [[volm 0]]")


def test_prompt_asks_for_a_tone_and_stays_honest_about_feelings() -> None:
    def build(expressiveness: str) -> str:
        return system_prompt(
            mode_id="companion", response_length="medium", voice=True, has_tools=False,
            summary=None, expressiveness=expressiveness,
        )  # fmt: skip

    prompt = build("expressive")
    assert "[[tone:" in prompt and "feel" in prompt.lower()
    assert build("reserved") != prompt


async def test_a_reply_tone_shapes_its_voice_and_never_appears_in_text(
    harness: HarnessFactory,
) -> None:
    tts = FakeTTS()
    h = await harness(
        tts=tts, scripts=[text_script("[[tone:", "empathetic]] I'm sorry. ", "Rest up.")]
    )
    await h.assistant._start_turn("I've had a rough day", "voice")
    await h.idle()
    reply = h.assistant.session.messages[-1]
    assert reply.role == "assistant" and "[[" not in reply.content
    assert reply.content.startswith("I'm sorry.")
    assert h.of("tone")[-1]["tone"] == "empathetic"
    assert h.of("turn_done")[-1]["tone"] == "empathetic"
    assert set(tts.tones) == {"empathetic"}
    assert tts.speeds and all(s == pytest.approx(PACE["empathetic"]) for s in tts.speeds)
    assert all("[[" not in t for t in tts.spoken)


# ───────── overlay


@dataclass
class Event:
    type: str
    payload: dict[str, Any]


class FakeOverlay:
    def __init__(self) -> None:
        self.calls: list[str] = []

    def show(self, message: str) -> None:
        self.calls.append(message)

    def hide(self) -> None:
        self.calls.append("hide")


@pytest.fixture
def ui_thread(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(overlay, "_main", lambda fn: fn())
    monkeypatch.setattr(OverlayController, "HIDE_DELAY_S", 0.01)


def test_message_names_what_setshine_controls() -> None:
    assert message_for({"controls": "using your browser", "target": "python.org"}) == (
        "Setshine is using your browser · python.org"
    )
    assert message_for({"controls": "changing Wi-Fi"}) == "Setshine is changing Wi-Fi"
    assert message_for({"tool": "get_current_time"}) is None  # reading the clock controls nothing


async def test_overlay_follows_tool_activity_and_hides_after_the_reply(ui_thread: None) -> None:
    fake = FakeOverlay()
    c = OverlayController(fake, enabled=lambda: True)  # type: ignore[arg-type]
    c.on_event(Event("tool_activity", {"status": "running", "tool": "get_current_time"}))
    assert fake.calls == []
    activity = {"controls": "opening an app", "target": "Safari", "turnId": "t"}
    c.on_event(Event("tool_activity", {**activity, "status": "awaiting"}))
    c.on_event(Event("tool_activity", {**activity, "status": "running"}))
    assert fake.calls == [
        "Setshine is waiting for your approval",
        "Setshine is opening an app · Safari",
    ]
    c.on_event(Event("turn_done", {"status": "completed"}))
    await asyncio.sleep(0.1)
    assert fake.calls[-1] == "hide"


async def test_overlay_stays_off_when_turned_off(ui_thread: None) -> None:
    fake = FakeOverlay()
    c = OverlayController(fake, enabled=lambda: False)  # type: ignore[arg-type]
    c.on_event(Event("tool_activity", {"status": "running", "controls": "changing Wi-Fi"}))
    c.on_event(Event("turn_done", {}))
    await asyncio.sleep(0.05)
    assert fake.calls == []


async def test_real_tool_runs_drive_the_overlay(
    harness: HarnessFactory, ui_thread: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def fake_run(argv: list[str], *, timeout_s: float):
        from setshine.tools.runner import CommandResult

        return CommandResult(0, "", "")

    monkeypatch.setattr("setshine.tools.macos.system.run_command", fake_run)
    h = await harness(scripts=[tool_script("set_volume", {"level": 30}), text_script("Done.")])
    fake = FakeOverlay()
    h.c.bus.subscribe(OverlayController(fake, enabled=lambda: True).on_event)  # type: ignore[arg-type]
    await h.assistant.submit_text("volume to 30")
    await h.idle()
    await asyncio.sleep(0.1)
    assert fake.calls[0].startswith("Setshine is ") and fake.calls[-1] == "hide"

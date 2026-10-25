"""Mac controls, against the fake hardware from conftest: nothing here touches the real Mac."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import pytest

from setshine.config.settings import Settings, apply_patch
from setshine.core.errors import ToolExecutionFailed
from setshine.core.events import EventBus
from setshine.core.types import ToolCall
from setshine.observability.metrics import Metrics
from setshine.tools.base import ConfirmationDecision, ConfirmationRequest
from setshine.tools.executor import ToolExecutor
from setshine.tools.macos import controls
from setshine.tools.macos.applications import AppCatalog
from tests.conftest import FakeHardware


@pytest.fixture(autouse=True)
def quick(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(controls, "BLUETOOTH_SETTLE_S", 0.0)


class approve:  # noqa: N801 - reads as a verb at call sites
    def __init__(self, approved: bool = True) -> None:
        self.approved = approved
        self.asked: list[ConfirmationRequest] = []

    async def __call__(self, req: ConfirmationRequest) -> ConfirmationDecision:
        self.asked.append(req)
        return ConfirmationDecision(self.approved)


def executor(apps_dir: Path, settings: Settings | None = None) -> ToolExecutor:
    return ToolExecutor(
        settings=lambda: settings or Settings(),
        apps=AppCatalog(search_dirs=(apps_dir,)),
        memory=None,
        audit=None,
        bus=EventBus(),
        metrics=Metrics(),
        tools=controls.control_tools(),
    )


async def run(ex: ToolExecutor, name: str, args: dict, confirm: Any, turn: str = "t1") -> dict:
    outcome = await ex.execute(
        ToolCall(name + str(args), name, args), turn_id=turn, confirm=confirm
    )
    return {"status": outcome.status, **json.loads(outcome.content)}


async def test_status_reads_every_control(apps_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    async def wifi() -> dict[str, Any]:
        return {"device": "en0", "on": True, "connected": True}

    monkeypatch.setattr(controls, "get_wifi", wifi)
    result = await run(executor(apps_dir), "system_status", {}, approve())
    assert result["status"] == "succeeded"
    assert result["result"] == {
        "display_brightness_percent": 50,
        "wifi_on": True,
        "wifi_connected": True,
        "bluetooth_on": True,
        "bluetooth_connected": ["AirPods Pro"],
    }


async def test_brightness_changes_without_asking_unless_nearly_black(
    apps_dir: Path, hardware: FakeHardware
) -> None:
    ex, confirm = executor(apps_dir), approve()
    assert (await run(ex, "set_display_brightness", {"level": 70}, confirm))[
        "status"
    ] == "succeeded"
    assert hardware.brightness == pytest.approx(0.7) and confirm.asked == []
    no = approve(False)
    assert (await run(ex, "set_display_brightness", {"level": 3}, no))["status"] == "declined"
    assert no.asked[0].sensitive and hardware.brightness == pytest.approx(0.7)


async def test_keyboard_light_level_and_automatic(apps_dir: Path, hardware: FakeHardware) -> None:
    calls: list[tuple[str, Any]] = []

    class Client:
        def enableAutoBrightness_forKeyboard_(self, on: bool, kid: int) -> None:  # noqa: N802
            calls.append(("auto", on))

        def setBrightness_forKeyboard_(self, level: float, kid: int) -> None:  # noqa: N802
            calls.append(("level", round(level, 2)))

    hardware.keyboard = (Client(), 1)
    ex = executor(apps_dir)
    await run(ex, "set_keyboard_backlight", {"level": 30}, approve())
    await run(ex, "set_keyboard_backlight", {"automatic": True}, approve(), turn="t2")
    assert calls == [("auto", False), ("level", 0.3), ("auto", True)]
    assert (await run(ex, "set_keyboard_backlight", {}, approve(), turn="t3"))["status"] == "failed"


async def test_keyboard_tool_is_hidden_when_the_mac_has_no_backlight(apps_dir: Path) -> None:
    names = {s.name for s in executor(apps_dir).specs()}
    assert "set_keyboard_backlight" not in names and "set_display_brightness" in names


async def test_bluetooth_off_asks_and_names_what_disconnects(
    apps_dir: Path, hardware: FakeHardware
) -> None:
    ex, no = executor(apps_dir), approve(False)
    assert (await run(ex, "set_bluetooth", {"on": False}, no))["status"] == "declined"
    assert no.asked[0].sensitive and "AirPods Pro" in (no.asked[0].warning or "")
    assert hardware.power_changes == []
    assert (await run(ex, "set_bluetooth", {"on": False}, approve(), turn="t2"))[
        "status"
    ] == "succeeded"
    assert hardware.power_changes == [0]
    on = approve()
    assert (await run(ex, "set_bluetooth", {"on": True}, on, turn="t3"))["status"] == "succeeded"
    assert hardware.power_changes == [0, 1] and on.asked == []


async def test_bluetooth_devices_connect_freely_and_disconnect_with_approval(
    apps_dir: Path, hardware: FakeHardware
) -> None:
    ex, confirm = executor(apps_dir), approve()
    await run(ex, "bluetooth_device", {"device": "airpods pro", "action": "connect"}, confirm)
    assert confirm.asked == [] and hardware.connections == [("AirPods Pro", True)]
    await run(ex, "bluetooth_device", {"device": "AirPods Pro", "action": "disconnect"}, confirm)
    assert confirm.asked[0].sensitive and hardware.connections[-1] == ("AirPods Pro", False)
    missing = await run(
        ex, "bluetooth_device", {"device": "Magic Mouse", "action": "connect"}, confirm
    )
    assert missing["status"] == "failed" and len(hardware.connections) == 2


async def test_building_the_tool_list_never_touches_bluetooth(
    apps_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def boom() -> list[dict[str, Any]]:
        raise AssertionError("Bluetooth was queried while building the tool list")

    monkeypatch.setattr(controls, "_paired", boom)
    ex = executor(apps_dir)
    spec = next(s for s in ex.specs() if s.name == "bluetooth_device")
    assert "enum" not in spec.parameters["properties"]["device"]
    monkeypatch.setattr(controls, "known_devices", ["AirPods Pro"])  # after a lookup
    spec = next(s for s in ex.specs() if s.name == "bluetooth_device")
    assert spec.parameters["properties"]["device"]["enum"] == ["AirPods Pro"]


async def test_a_stuck_bluetooth_call_fails_with_a_reason(monkeypatch: pytest.MonkeyPatch) -> None:
    def stuck() -> list[dict[str, Any]]:
        time.sleep(0.3)  # macOS showing its Bluetooth prompt, say
        return []

    monkeypatch.setattr(controls, "_paired", stuck)
    started = time.monotonic()
    with pytest.raises(ToolExecutionFailed) as info:
        await controls.on_bluetooth(controls._paired, timeout_s=0.05)
    assert time.monotonic() - started < 0.25
    assert "prompt" in (info.value.action or "")


async def test_wifi_off_warns_when_a_cloud_model_needs_it(
    apps_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def wifi_device() -> str:
        return "en0"

    async def fake_run(argv: list[str], *, timeout_s: float) -> Any:
        from setshine.tools.runner import CommandResult

        return CommandResult(0, "", "")

    monkeypatch.setattr(controls, "_wifi_device", wifi_device)
    monkeypatch.setattr(controls, "run_command", fake_run)
    cloud = apply_patch(Settings(), {"llm": {"provider": "openai"}})
    no = approve(False)
    await run(executor(apps_dir, cloud), "set_wifi", {"on": False}, no)
    assert "cloud model" in (no.asked[0].warning or "")

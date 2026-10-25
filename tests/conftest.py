"""Shared fixtures. Every external dependency is replaced by a labelled fake."""

from __future__ import annotations

import asyncio
import plistlib
import time
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

import pytest

from setshine.bootstrap import Container, Overrides, build
from setshine.config.settings import Settings
from setshine.paths import AppPaths
from setshine.security.secrets import MemorySecretStore
from setshine.tools.macos.applications import AppCatalog
from setshine.voice.vad import EnergyVAD
from tests.fakes import FakeLLM, FakeMic, FakeSpeaker, FakeSTT, FakeTTS


def make_app_bundle(root: Path, name: str, bundle_id: str) -> Path:
    bundle = root / f"{name}.app" / "Contents"
    bundle.mkdir(parents=True)
    with (bundle / "Info.plist").open("wb") as fh:
        plistlib.dump({"CFBundleIdentifier": bundle_id, "CFBundleName": name}, fh)
    return bundle.parent


@pytest.fixture
def apps_dir(tmp_path: Path) -> Path:
    root = tmp_path / "Applications"
    root.mkdir()
    make_app_bundle(root, "Visual Studio Code", "com.microsoft.VSCode")
    make_app_bundle(root, "Safari", "com.apple.Safari")
    make_app_bundle(root, "Secret Tool", "com.example.secret")  # installed, not allowed
    return root


class FakeHardware:
    """Stands in for the display, keyboard light and Bluetooth in every test."""

    def __init__(self) -> None:
        self.brightness: float | None = 0.5
        self.keyboard: Any = None
        self.bluetooth_on: bool | None = True
        self.devices = [{"name": "AirPods Pro", "connected": True}]
        self.connections: list[tuple[str, bool]] = []
        self.power_changes: list[int] = []

    def set_brightness(self, level: float) -> bool:
        self.brightness = level
        return True

    def set_connection(self, name: str, connect: bool) -> int | None:
        self.connections.append((name, connect))
        return 0

    def set_power(self, state: int) -> None:
        self.power_changes.append(state)
        self.bluetooth_on = bool(state)


@pytest.fixture(autouse=True)
def hardware(monkeypatch: pytest.MonkeyPatch) -> FakeHardware:
    fake = FakeHardware()
    controls = "setshine.tools.macos.controls"
    monkeypatch.setattr(f"{controls}.get_display_brightness", lambda: fake.brightness)
    monkeypatch.setattr(f"{controls}.set_display_brightness", fake.set_brightness)
    monkeypatch.setattr(f"{controls}._keyboard", lambda: fake.keyboard)
    monkeypatch.setattr(f"{controls}.get_bluetooth_power", lambda: fake.bluetooth_on)
    monkeypatch.setattr(f"{controls}._paired", lambda: [dict(d) for d in fake.devices])
    monkeypatch.setattr(f"{controls}._set_connection", fake.set_connection)
    monkeypatch.setattr(
        f"{controls}._bluetooth_power",
        lambda: type("Lib", (), {"IOBluetoothPreferenceSetControllerPowerState": fake.set_power})(),
    )
    monkeypatch.setattr(f"{controls}.known_devices", [])
    monkeypatch.setattr("setshine.tools.browser.bridge.default_browser_bundle", lambda: None)
    return fake


@pytest.fixture
def paths(tmp_path: Path) -> AppPaths:
    p = AppPaths(tmp_path / "home")
    p.ensure()
    return p


class Harness:
    """A container wired to fakes, plus helpers to drive and observe it."""

    def __init__(
        self,
        container: Container,
        llm: FakeLLM,
        stt: FakeSTT,
        tts: FakeTTS,
        mic: FakeMic,
        speaker: FakeSpeaker,
    ) -> None:
        self.c = container
        self.llm, self.stt, self.tts, self.mic, self.speaker = llm, stt, tts, mic, speaker
        self.events: list[tuple[str, dict[str, Any]]] = []
        container.bus.subscribe(lambda e: self.events.append((e.type, e.payload)))

    @property
    def assistant(self) -> Any:
        return self.c.assistant

    def states(self) -> list[str]:
        return [p["state"] for t, p in self.events if t == "state"]

    def of(self, kind: str) -> list[dict[str, Any]]:
        return [p for t, p in self.events if t == kind]

    async def wait(self, predicate: Callable[[], bool], timeout: float = 5.0) -> None:
        deadline = time.monotonic() + timeout
        while not predicate():
            if time.monotonic() > deadline:
                raise AssertionError(f"timed out; states={self.states()}")
            await asyncio.sleep(0.01)

    async def idle(self, timeout: float = 5.0) -> None:
        await self.wait(
            lambda: (
                self.assistant.sm.state == "idle"
                and not (self.assistant._turn_task and not self.assistant._turn_task.done())
            ),
            timeout,
        )


HarnessFactory = Callable[..., Awaitable[Harness]]


@pytest.fixture
async def harness(paths: AppPaths, apps_dir: Path, monkeypatch: pytest.MonkeyPatch):
    created: list[Harness] = []
    monkeypatch.setattr("setshine.macos.permissions.microphone_status", lambda: "granted")

    async def factory(
        *,
        scripts: list[Any] | None = None,
        transcripts: list[str] | None = None,
        settings: Settings | None = None,
        llm: FakeLLM | None = None,
        tts: FakeTTS | None = None,
        stt: FakeSTT | None = None,
        secrets: dict[str, str] | None = None,
    ) -> Harness:
        llm = llm or FakeLLM(scripts)
        stt = stt or FakeSTT(transcripts)
        tts = tts or FakeTTS()
        mic, speaker = FakeMic(), FakeSpeaker(speed=50.0)
        overrides = Overrides(
            settings=settings or Settings(),
            secrets=MemorySecretStore(secrets),
            llm_factories={"ollama": lambda s, k: llm},
            stt=stt,
            tts=tts,
            mic=mic,
            speaker=speaker,
            vad_factory=EnergyVAD,
            apps=AppCatalog(search_dirs=(apps_dir,)),
            persist_settings=False,
        )
        container = build(paths, overrides)
        await container.start()
        h = Harness(container, llm, stt, tts, mic, speaker)
        created.append(h)
        return h

    yield factory
    for h in created:
        await h.c.shutdown()
        h.speaker.shutdown()

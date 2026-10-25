# pyright: reportAttributeAccessIssue=false, reportMissingImports=false
"""Mac controls: display brightness, keyboard backlight, Wi-Fi and Bluetooth.

Each control uses the narrowest interface that works without extra permission
where possible:
- display brightness: DisplayServices (the framework macOS itself uses)
- keyboard backlight: CoreBrightness' KeyboardBrightnessClient
- Wi-Fi: ``/usr/sbin/networksetup`` through the tool runner
- Bluetooth: IOBluetooth (macOS asks for Bluetooth permission the first time)

Bluetooth calls run on one dedicated thread with a timeout: the first one can
wait on macOS's permission prompt, and that must never stall a reply. Building
the tool list never touches hardware; it uses the device names from the last
lookup.

Turning Wi-Fi or Bluetooth off, disconnecting a device, or dimming the screen
almost to black are treated as sensitive and always confirmed.
"""

from __future__ import annotations

import asyncio
import contextlib
import ctypes
import functools
import logging
import re
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Literal

from pydantic import Field

from setshine.core.errors import ToolExecutionFailed, ToolValidationError
from setshine.tools.base import ActionDescription, Tool, ToolArgs, ToolContext, ToolResult
from setshine.tools.runner import run_command

log = logging.getLogger(__name__)

# ───────────────────────────── low-level access (each cached, each optional)


@functools.cache
def _display_services() -> tuple[Any, Any]:
    cg = ctypes.cdll.LoadLibrary("/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics")
    cg.CGMainDisplayID.restype = ctypes.c_uint32
    ds = ctypes.cdll.LoadLibrary(
        "/System/Library/PrivateFrameworks/DisplayServices.framework/DisplayServices"
    )
    ds.DisplayServicesGetBrightness.argtypes = [ctypes.c_uint32, ctypes.POINTER(ctypes.c_float)]
    ds.DisplayServicesGetBrightness.restype = ctypes.c_int
    ds.DisplayServicesSetBrightness.argtypes = [ctypes.c_uint32, ctypes.c_float]
    ds.DisplayServicesSetBrightness.restype = ctypes.c_int
    return cg, ds


def get_display_brightness() -> float | None:
    try:
        cg, ds = _display_services()
        value = ctypes.c_float()
        if ds.DisplayServicesGetBrightness(cg.CGMainDisplayID(), ctypes.byref(value)) != 0:
            return None
        return float(value.value)
    except OSError:
        return None


def set_display_brightness(level: float) -> bool:
    cg, ds = _display_services()
    return ds.DisplayServicesSetBrightness(cg.CGMainDisplayID(), ctypes.c_float(level)) == 0


@functools.cache
def _keyboard() -> tuple[Any, int] | None:
    try:
        import objc

        objc.loadBundle(
            "CoreBrightness",
            {},
            bundle_path="/System/Library/PrivateFrameworks/CoreBrightness.framework",
        )
        client = objc.lookUpClass("KeyboardBrightnessClient").alloc().init()
        ids = client.copyKeyboardBacklightIDs()
        if not ids:
            return None
        return client, int(next(iter(ids)))
    except Exception:
        log.info("keyboard backlight control unavailable", exc_info=True)
        return None


def get_keyboard_backlight() -> tuple[float, bool] | None:
    kb = _keyboard()
    if kb is None:
        return None
    client, kid = kb
    return float(client.brightnessForKeyboard_(kid)), bool(
        client.isAutoBrightnessEnabledForKeyboard_(kid)
    )


async def _wifi_device() -> str | None:
    result = await run_command(["/usr/sbin/networksetup", "-listallhardwareports"], timeout_s=5)
    match = re.search(r"Hardware Port: (?:Wi-Fi|AirPort)\s*\nDevice: (\w+)", result.stdout)
    return match.group(1) if match else None


async def get_wifi() -> dict[str, Any] | None:
    device = await _wifi_device()
    if device is None:
        return None
    power = await run_command(["/usr/sbin/networksetup", "-getairportpower", device], timeout_s=5)
    on = power.stdout.strip().endswith("On")
    address = await run_command(["/usr/sbin/ipconfig", "getifaddr", device], timeout_s=5)
    return {"device": device, "on": on, "connected": on and bool(address.stdout.strip())}


@functools.cache
def _bluetooth_power() -> Any:
    lib = ctypes.cdll.LoadLibrary("/System/Library/Frameworks/IOBluetooth.framework/IOBluetooth")
    lib.IOBluetoothPreferenceGetControllerPowerState.restype = ctypes.c_int
    lib.IOBluetoothPreferenceSetControllerPowerState.argtypes = [ctypes.c_int]
    return lib


def get_bluetooth_power() -> bool | None:
    try:
        return bool(_bluetooth_power().IOBluetoothPreferenceGetControllerPowerState())
    except OSError:
        return None


_BLUETOOTH = ThreadPoolExecutor(max_workers=1, thread_name_prefix="setshine-bluetooth")
known_devices: list[str] = []  # names from the last successful lookup
BLUETOOTH_SETTLE_S = 1.0  # the radio takes a moment to change state


async def on_bluetooth[T](fn: Callable[..., T], *args: Any, timeout_s: float = 4.0) -> T:
    """Run an IOBluetooth call on the Bluetooth thread, or fail with a clear reason."""
    loop = asyncio.get_running_loop()
    try:
        return await asyncio.wait_for(loop.run_in_executor(_BLUETOOTH, fn, *args), timeout_s)
    except TimeoutError as exc:
        raise ToolExecutionFailed(
            "Bluetooth didn't answer.",
            reason="macOS may be asking whether Setshine can use Bluetooth.",
            action="Answer that prompt, or allow Setshine in System Settings › Privacy & "
            "Security › Bluetooth, then ask again.",
            action_id="open_bluetooth_settings",
        ) from exc


def _norm(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower())


def _paired() -> list[dict[str, Any]]:
    """Paired devices as plain data (Bluetooth thread only)."""
    try:
        from IOBluetooth import IOBluetoothDevice
    except ImportError:
        return []
    out = [
        {"name": str(d.name()), "connected": bool(d.isConnected())}
        for d in IOBluetoothDevice.pairedDevices() or []
        if d.name()
    ]
    known_devices[:] = [d["name"] for d in out]
    return out


def _set_connection(name: str, connect: bool) -> int | None:
    """Open or close a paired device's connection (Bluetooth thread only); None if not paired."""
    from IOBluetooth import IOBluetoothDevice

    for d in IOBluetoothDevice.pairedDevices() or []:
        if d.name() and _norm(str(d.name())) == _norm(name):
            return int(d.openConnection() if connect else d.closeConnection())
    return None


async def paired_devices() -> list[dict[str, Any]]:
    return await on_bluetooth(_paired)


# ───────────────────────────────────────────────────────────────── tools


class NoArgs(ToolArgs):
    pass


class SystemStatus(Tool):
    name = "system_status"
    label = "Mac status"
    description = (
        "Read the Mac's display brightness, keyboard backlight, Wi-Fi and Bluetooth state, "
        "and connected Bluetooth devices."
    )
    args_model = NoArgs
    timeout_s = 8.0
    repeatable = True

    def describe(self, args: NoArgs, ctx: ToolContext) -> ActionDescription:
        return ActionDescription(
            "Read Mac status", "Brightness, Wi-Fi, Bluetooth", "Reads settings."
        )

    async def run(self, args: NoArgs, ctx: ToolContext) -> ToolResult:
        data: dict[str, Any] = {}
        brightness = await asyncio.to_thread(get_display_brightness)
        if brightness is not None:
            data["display_brightness_percent"] = round(brightness * 100)
        keyboard = await asyncio.to_thread(get_keyboard_backlight)
        if keyboard is not None:
            data["keyboard_backlight_percent"] = round(keyboard[0] * 100)
            data["keyboard_backlight_automatic"] = keyboard[1]
        wifi = await get_wifi()
        if wifi is not None:
            data["wifi_on"], data["wifi_connected"] = wifi["on"], wifi["connected"]
        try:
            bt = await on_bluetooth(get_bluetooth_power)
            if bt is not None:
                data["bluetooth_on"] = bt
                devices = await paired_devices()
                data["bluetooth_connected"] = [d["name"] for d in devices if d["connected"]]
        except ToolExecutionFailed as exc:
            data["bluetooth"] = f"{exc.title} {exc.reason or ''}".strip()
        return ToolResult("Read the Mac's status", data)


class BrightnessArgs(ToolArgs):
    level: int = Field(ge=0, le=100, description="Display brightness from 0 to 100 percent.")


class SetDisplayBrightness(Tool):
    name = "set_display_brightness"
    label = "Display brightness"
    controls = "changing the screen brightness"
    description = "Set the built-in display's brightness."
    args_model = BrightnessArgs
    timeout_s = 3.0

    def available(self, ctx: ToolContext) -> bool:
        return get_display_brightness() is not None

    def is_sensitive(self, args: BrightnessArgs, ctx: ToolContext) -> bool:
        return args.level < 10  # an almost black screen is hard to undo without seeing

    def target(self, args: BrightnessArgs) -> str | None:
        return f"{args.level}%"

    def describe(self, args: BrightnessArgs, ctx: ToolContext) -> ActionDescription:
        return ActionDescription(
            "Set display brightness", f"{args.level}%", "Changes how bright the screen is.",
            sensitive=args.level < 10,
            warning="The screen will be very dark." if args.level < 10 else None,
        )  # fmt: skip

    async def run(self, args: BrightnessArgs, ctx: ToolContext) -> ToolResult:
        if not await asyncio.to_thread(set_display_brightness, args.level / 100):
            raise ToolExecutionFailed("The brightness didn't change.")
        return ToolResult(
            f"Brightness set to {args.level}%", {"display_brightness_percent": args.level}
        )


class KeyboardArgs(ToolArgs):
    level: int | None = Field(
        default=None, ge=0, le=100, description="Backlight from 0 to 100 percent."
    )
    automatic: bool = Field(default=False, description="Let macOS adjust it to the room light.")


class SetKeyboardBacklight(Tool):
    name = "set_keyboard_backlight"
    label = "Keyboard light"
    controls = "changing the keyboard light"
    description = "Set the keyboard backlight level, or switch it to automatic."
    args_model = KeyboardArgs
    timeout_s = 3.0

    def available(self, ctx: ToolContext) -> bool:
        return _keyboard() is not None

    def check(self, args: KeyboardArgs, ctx: ToolContext) -> None:
        if args.level is None and not args.automatic:
            raise ToolValidationError("Say a level from 0 to 100, or automatic.")

    def target(self, args: KeyboardArgs) -> str | None:
        return "automatic" if args.automatic else f"{args.level}%"

    def describe(self, args: KeyboardArgs, ctx: ToolContext) -> ActionDescription:
        what = "automatic" if args.automatic else f"{args.level}%"
        return ActionDescription("Set keyboard light", what, "Changes the keyboard backlight.")

    async def run(self, args: KeyboardArgs, ctx: ToolContext) -> ToolResult:
        kb = _keyboard()
        if kb is None:
            raise ToolExecutionFailed("This Mac's keyboard light can't be controlled.")
        client, kid = kb

        def apply() -> None:
            if args.automatic:
                client.enableAutoBrightness_forKeyboard_(True, kid)
            else:
                client.enableAutoBrightness_forKeyboard_(False, kid)
                client.setBrightness_forKeyboard_((args.level or 0) / 100, kid)

        await asyncio.to_thread(apply)
        what = "automatic" if args.automatic else f"{args.level}%"
        return ToolResult(f"Keyboard light set to {what}", {"keyboard_backlight": what})


class PowerArgs(ToolArgs):
    on: bool = Field(description="True to turn it on, false to turn it off.")


class SetWifi(Tool):
    name = "set_wifi"
    label = "Wi-Fi"
    controls = "changing Wi-Fi"
    description = "Turn Wi-Fi on or off."
    args_model = PowerArgs
    timeout_s = 10.0

    def is_sensitive(self, args: PowerArgs, ctx: ToolContext) -> bool:
        return not args.on

    def target(self, args: PowerArgs) -> str | None:
        return "on" if args.on else "off"

    def describe(self, args: PowerArgs, ctx: ToolContext) -> ActionDescription:
        if args.on:
            return ActionDescription("Turn Wi-Fi on", "Wi-Fi", "Reconnects to known networks.")
        cloud = ctx.settings.llm.provider in ("openai", "anthropic", "gemini")
        return ActionDescription(
            "Turn Wi-Fi off", "Wi-Fi", "Your Mac will go offline.", sensitive=True,
            warning="Setshine is using a cloud model and will stop working until Wi-Fi is back."
            if cloud else None,
        )  # fmt: skip

    async def run(self, args: PowerArgs, ctx: ToolContext) -> ToolResult:
        device = await _wifi_device()
        if device is None:
            raise ToolExecutionFailed("This Mac has no Wi-Fi.")
        state = "on" if args.on else "off"
        result = await run_command(
            ["/usr/sbin/networksetup", "-setairportpower", device, state], timeout_s=self.timeout_s
        )
        if result.returncode != 0 or "rror" in result.stdout:
            raise ToolExecutionFailed(
                f"Wi-Fi didn't turn {state}.", reason="macOS refused the change."
            )
        return ToolResult(f"Wi-Fi turned {state}", {"wifi_on": args.on})


class SetBluetooth(Tool):
    name = "set_bluetooth"
    label = "Bluetooth"
    controls = "changing Bluetooth"
    description = "Turn Bluetooth on or off."
    args_model = PowerArgs
    timeout_s = 8.0
    system_permission = "Bluetooth"

    def __init__(self) -> None:
        self._connected: list[str] = []

    async def prepare(self, args: PowerArgs, ctx: ToolContext) -> None:
        self._connected = []
        if not args.on:  # the warning is a courtesy; turning off still asks first
            with contextlib.suppress(ToolExecutionFailed):
                self._connected = [d["name"] for d in await paired_devices() if d["connected"]]

    def is_sensitive(self, args: PowerArgs, ctx: ToolContext) -> bool:
        return not args.on

    def target(self, args: PowerArgs) -> str | None:
        return "on" if args.on else "off"

    def describe(self, args: PowerArgs, ctx: ToolContext) -> ActionDescription:
        if args.on:
            return ActionDescription("Turn Bluetooth on", "Bluetooth", "Reconnects paired devices.")
        connected = self._connected
        return ActionDescription(
            "Turn Bluetooth off", "Bluetooth",
            "Disconnects every Bluetooth device.", sensitive=True,
            warning=f"This disconnects {', '.join(connected)}." if connected else None,
        )  # fmt: skip

    async def run(self, args: PowerArgs, ctx: ToolContext) -> ToolResult:
        try:
            lib = _bluetooth_power()
        except OSError as exc:
            raise ToolExecutionFailed("Bluetooth can't be controlled on this Mac.") from exc
        await on_bluetooth(lib.IOBluetoothPreferenceSetControllerPowerState, 1 if args.on else 0)
        await asyncio.sleep(BLUETOOTH_SETTLE_S)
        now = await on_bluetooth(get_bluetooth_power)
        if now is not args.on:
            raise ToolExecutionFailed(
                f"Bluetooth didn't turn {'on' if args.on else 'off'}.",
                reason="macOS may need you to allow Bluetooth access for Setshine.",
                action="Check System Settings › Privacy & Security › Bluetooth.",
                action_id="open_bluetooth_settings",
            )
        return ToolResult(
            f"Bluetooth turned {'on' if args.on else 'off'}", {"bluetooth_on": args.on}
        )


class DeviceArgs(ToolArgs):
    device: str = Field(min_length=1, max_length=80, description="A paired device's name.")
    action: Literal["connect", "disconnect"]


class BluetoothDevice(Tool):
    name = "bluetooth_device"
    label = "Bluetooth devices"
    controls = "connecting a Bluetooth device"
    description = "Connect or disconnect one of the Mac's paired Bluetooth devices."
    args_model = DeviceArgs
    timeout_s = 15.0
    system_permission = "Bluetooth"

    def __init__(self) -> None:
        self._devices: list[dict[str, Any]] = []

    def parameters(self, ctx: ToolContext) -> dict[str, Any]:
        schema = super().parameters(ctx)
        if known_devices:
            schema["properties"]["device"]["enum"] = list(known_devices)
        return schema

    async def prepare(self, args: DeviceArgs, ctx: ToolContext) -> None:
        self._devices = await paired_devices()

    def _find(self, name: str) -> dict[str, Any]:
        for d in self._devices:
            if _norm(d["name"]) == _norm(name):
                return d
        raise ToolValidationError(f"There's no paired device called “{name[:40]}”.")

    def check(self, args: DeviceArgs, ctx: ToolContext) -> None:
        self._find(args.device)

    def is_sensitive(self, args: DeviceArgs, ctx: ToolContext) -> bool:
        return args.action == "disconnect"

    def target(self, args: DeviceArgs) -> str | None:
        return args.device

    def describe(self, args: DeviceArgs, ctx: ToolContext) -> ActionDescription:
        verb = "Connect" if args.action == "connect" else "Disconnect"
        return ActionDescription(
            f"{verb} Bluetooth device", args.device, f"{verb}s a paired device.",
            sensitive=args.action == "disconnect",
        )  # fmt: skip

    async def run(self, args: DeviceArgs, ctx: ToolContext) -> ToolResult:
        name = self._find(args.device)["name"]
        status = await on_bluetooth(
            _set_connection, name, args.action == "connect", timeout_s=self.timeout_s - 1
        )
        if status is None:
            raise ToolValidationError(f"There's no paired device called “{name[:40]}”.")
        if status != 0:
            raise ToolExecutionFailed(
                f"{args.device} didn't {args.action}.", reason="Is it nearby and on?"
            )
        return ToolResult(
            f"{args.action.title()}ed {args.device}", {"device": args.device, args.action: True}
        )


def control_tools() -> list[Tool]:
    return [
        SystemStatus(), SetDisplayBrightness(), SetKeyboardBacklight(), SetWifi(), SetBluetooth(),
        BluetoothDevice(),
    ]  # fmt: skip

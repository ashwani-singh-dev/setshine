# pyright: reportAttributeAccessIssue=false, reportMissingImports=false
"""macOS permission status (read-only) and System Settings deep links.

Setshine never grants permissions. It reads their state, asks macOS to show
its own prompt when a permission is undetermined and actually needed, and
links to the right System Settings pane otherwise.
"""

from __future__ import annotations

import asyncio
import logging
import subprocess
from typing import Literal

log = logging.getLogger(__name__)

Grant = Literal["granted", "denied", "not-determined", "unknown"]

SETTINGS_PANES = {
    "microphone": "x-apple.systempreferences:com.apple.preference.security?Privacy_Microphone",
    "accessibility": "x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility",
    "automation": "x-apple.systempreferences:com.apple.preference.security?Privacy_Automation",
    "bluetooth": "x-apple.systempreferences:com.apple.preference.security?Privacy_Bluetooth",
    "sound": "x-apple.systempreferences:com.apple.Sound-Settings.extension",
}


def microphone_status() -> Grant:
    try:
        from AVFoundation import (  # pyright: ignore[reportMissingImports]
            AVCaptureDevice,
            AVMediaTypeAudio,
        )
    except ImportError:
        return "unknown"
    status = int(AVCaptureDevice.authorizationStatusForMediaType_(AVMediaTypeAudio))
    grants: dict[int, Grant] = {0: "not-determined", 1: "denied", 2: "denied", 3: "granted"}
    return grants.get(status, "unknown")


async def request_microphone(timeout_s: float = 60.0) -> Grant:
    """Show macOS's own microphone prompt if the user hasn't decided yet."""
    if microphone_status() != "not-determined":
        return microphone_status()
    try:
        from AVFoundation import (  # pyright: ignore[reportMissingImports]
            AVCaptureDevice,
            AVMediaTypeAudio,
        )
    except ImportError:
        return "unknown"
    loop = asyncio.get_running_loop()
    done: asyncio.Future[bool] = loop.create_future()

    def handler(granted: bool) -> None:
        loop.call_soon_threadsafe(lambda: done.done() or done.set_result(bool(granted)))

    AVCaptureDevice.requestAccessForMediaType_completionHandler_(AVMediaTypeAudio, handler)
    try:
        granted = await asyncio.wait_for(done, timeout_s)
    except TimeoutError:
        return microphone_status()
    return "granted" if granted else "denied"


def accessibility_trusted() -> Grant:
    try:
        from ApplicationServices import AXIsProcessTrusted  # pyright: ignore[reportMissingImports]
    except ImportError:
        return "unknown"
    return "granted" if AXIsProcessTrusted() else "denied"


def open_settings_pane(pane: str) -> bool:
    url = SETTINGS_PANES.get(pane)
    if url is None:
        return False
    subprocess.run(["/usr/bin/open", url], check=False, timeout=10)
    return True

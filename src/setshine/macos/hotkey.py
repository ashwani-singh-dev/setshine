"""A system-wide hold-to-talk shortcut (⌥Space by default).

Uses Carbon's ``RegisterEventHotKey``, which reports both press and release
and needs no Accessibility permission (unlike global key monitors). The
shortcut only ever opens the microphone while it is held — the same as the
in-window shortcut — and macOS shows its microphone indicator meanwhile.

Must be installed on the main thread once the Cocoa app is running; the
handler runs on the main thread and only hands off to the core loop.
"""

from __future__ import annotations

import ctypes
import logging
from collections.abc import Callable

log = logging.getLogger(__name__)

_CARBON = "/System/Library/Frameworks/Carbon.framework/Carbon"
K_EVENT_CLASS_KEYBOARD = int.from_bytes(b"keyb", "big")
K_EVENT_HOTKEY_PRESSED = 5
K_EVENT_HOTKEY_RELEASED = 6
OPTION_KEY = 1 << 11
K_VK_SPACE = 0x31
_SIGNATURE = int.from_bytes(b"SSHN", "big")


class EventTypeSpec(ctypes.Structure):
    _fields_ = [("eventClass", ctypes.c_uint32), ("eventKind", ctypes.c_uint32)]


class EventHotKeyID(ctypes.Structure):
    _fields_ = [("signature", ctypes.c_uint32), ("id", ctypes.c_uint32)]


HandlerProc = ctypes.CFUNCTYPE(ctypes.c_int32, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)


def _carbon() -> ctypes.CDLL:
    lib = ctypes.cdll.LoadLibrary(_CARBON)
    lib.GetApplicationEventTarget.restype = ctypes.c_void_p
    lib.InstallEventHandler.argtypes = [
        ctypes.c_void_p, HandlerProc, ctypes.c_size_t, ctypes.POINTER(EventTypeSpec),
        ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p),
    ]  # fmt: skip
    lib.InstallEventHandler.restype = ctypes.c_int32
    lib.RegisterEventHotKey.argtypes = [
        ctypes.c_uint32, ctypes.c_uint32, EventHotKeyID, ctypes.c_void_p, ctypes.c_uint32,
        ctypes.POINTER(ctypes.c_void_p),
    ]  # fmt: skip
    lib.RegisterEventHotKey.restype = ctypes.c_int32
    lib.UnregisterEventHotKey.argtypes = [ctypes.c_void_p]
    lib.UnregisterEventHotKey.restype = ctypes.c_int32
    lib.RemoveEventHandler.argtypes = [ctypes.c_void_p]
    lib.RemoveEventHandler.restype = ctypes.c_int32
    lib.GetEventKind.argtypes = [ctypes.c_void_p]
    lib.GetEventKind.restype = ctypes.c_uint32
    return lib


class GlobalHotkey:
    """Hold-to-talk across apps. ``status`` reports what actually happened."""

    def __init__(
        self,
        on_press: Callable[[], None],
        on_release: Callable[[], None],
        *,
        key_code: int = K_VK_SPACE,
        modifiers: int = OPTION_KEY,
    ) -> None:
        self._on_press = on_press
        self._on_release = on_release
        self._key_code = key_code
        self._modifiers = modifiers
        self._lib: ctypes.CDLL | None = None
        self._handler_ref = ctypes.c_void_p()
        self._hotkey_ref = ctypes.c_void_p()
        self._proc = HandlerProc(self._handle)  # keep a reference so it isn't collected
        self._held = False
        self.status = "off"

    def _handle(self, _call_ref: int | None, event: int | None, _user: int | None) -> int:
        try:
            assert self._lib is not None
            kind = self._lib.GetEventKind(event)
            if kind == K_EVENT_HOTKEY_PRESSED and not self._held:
                self._held = True
                self._on_press()
            elif kind == K_EVENT_HOTKEY_RELEASED and self._held:
                self._held = False
                self._on_release()
        except Exception:
            log.exception("hotkey handler failed")
        return 0  # noErr

    def install(self) -> bool:
        """Register the shortcut. Call on the main thread."""
        if self.status == "on":
            return True
        try:
            lib = self._lib = _carbon()
        except OSError:
            self.status = "unavailable"
            return False
        specs = (EventTypeSpec * 2)(
            EventTypeSpec(K_EVENT_CLASS_KEYBOARD, K_EVENT_HOTKEY_PRESSED),
            EventTypeSpec(K_EVENT_CLASS_KEYBOARD, K_EVENT_HOTKEY_RELEASED),
        )
        target = lib.GetApplicationEventTarget()
        err = lib.InstallEventHandler(
            target, self._proc, 2, specs, None, ctypes.byref(self._handler_ref)
        )
        if err != 0:
            log.warning("hotkey handler install failed: %s", err)
            self.status = "failed"
            return False
        err = lib.RegisterEventHotKey(
            self._key_code, self._modifiers, EventHotKeyID(_SIGNATURE, 1), target, 0,
            ctypes.byref(self._hotkey_ref),
        )  # fmt: skip
        if err != 0:
            # Most often another app already owns the same shortcut.
            log.warning("hotkey registration failed: %s", err)
            lib.RemoveEventHandler(self._handler_ref)
            self.status = "taken"
            return False
        self.status = "on"
        log.info("global push-to-talk shortcut registered")
        return True

    def uninstall(self) -> None:
        """Unregister. Call on the main thread."""
        if self._lib is None or self.status != "on":
            return
        self._lib.UnregisterEventHotKey(self._hotkey_ref)
        self._lib.RemoveEventHandler(self._handler_ref)
        if self._held:
            self._held = False
            self._on_release()
        self.status = "off"

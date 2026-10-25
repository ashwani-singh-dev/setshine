# pyright: reportAttributeAccessIssue=false, reportMissingImports=false
"""On-screen indicator while Setshine acts on your Mac.

A soft accent glow around every screen edge (click-through, so it never gets
in the way) and a small pill — "Setshine is using your browser · python.org" —
with a Stop button. It appears when a tool that controls the Mac starts
running and disappears when the reply ends or is interrupted. It follows the
real tool activity events; it never shows on its own.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from typing import Any

log = logging.getLogger(__name__)

ACCENT = (244 / 255, 162 / 255, 97 / 255)
_TARGET_CLASS: Any = None


def _main(fn: Callable[[], None]) -> None:
    from PyObjCTools import AppHelper

    AppHelper.callAfter(fn)


def _stop_target_class() -> Any:
    """An Objective-C object whose stop: action calls back into Python (defined once per process)."""
    global _TARGET_CLASS
    if _TARGET_CLASS is None:
        import objc
        from Foundation import NSObject

        class SetshineOverlayStopTarget(NSObject):
            def initWithCallback_(self, callback: Callable[[], None]) -> Any:  # noqa: N802 (ObjC selector)
                self = objc.super(SetshineOverlayStopTarget, self).init()
                if self is None:
                    return None
                self.callback = callback
                return self

            def stop_(self, sender: Any) -> None:
                self.callback()

        _TARGET_CLASS = SetshineOverlayStopTarget
    return _TARGET_CLASS


def message_for(event: dict[str, Any]) -> str | None:
    """The pill's text for a tool activity event, or None if it doesn't act on the Mac."""
    controls = event.get("controls")
    if not controls:
        return None
    target = event.get("target")
    return f"Setshine is {controls}" + (f" · {target}" if target else "")


class ControlOverlay:
    """Native windows; every method must run on the main thread."""

    def __init__(self, on_stop: Callable[[], None]) -> None:
        self._on_stop = on_stop
        self._glows: list[Any] = []
        self._pill: Any = None
        self._label: Any = None
        self._target: Any = None
        self.visible = False

    def _build(self) -> None:
        import AppKit
        import Quartz

        reduce_motion = (
            AppKit.NSWorkspace.sharedWorkspace().accessibilityDisplayShouldReduceMotion()
        )
        accent = Quartz.CGColorCreateGenericRGB(*ACCENT, 1.0)
        level = AppKit.NSScreenSaverWindowLevel
        behaviour = (
            AppKit.NSWindowCollectionBehaviorCanJoinAllSpaces
            | AppKit.NSWindowCollectionBehaviorFullScreenAuxiliary
            | AppKit.NSWindowCollectionBehaviorStationary
            | AppKit.NSWindowCollectionBehaviorIgnoresCycle
        )
        for screen in AppKit.NSScreen.screens():
            win = AppKit.NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
                screen.frame(),
                AppKit.NSWindowStyleMaskBorderless,
                AppKit.NSBackingStoreBuffered,
                False,
            )
            win.setOpaque_(False)
            win.setBackgroundColor_(AppKit.NSColor.clearColor())
            win.setIgnoresMouseEvents_(True)
            win.setHasShadow_(False)
            win.setLevel_(level)
            win.setCollectionBehavior_(behaviour)
            win.setReleasedWhenClosed_(False)
            view = win.contentView()
            view.setWantsLayer_(True)
            bounds = view.bounds()
            glow = Quartz.CALayer.layer()  # pulses as one
            glow.setFrame_(bounds)
            border = Quartz.CALayer.layer()
            border.setFrame_(bounds)
            border.setBorderWidth_(5.0)
            border.setBorderColor_(accent)
            border.setCornerRadius_(12.0)
            border.setShadowColor_(accent)
            border.setShadowOpacity_(1.0)
            border.setShadowRadius_(14.0)
            border.setShadowOffset_(Quartz.CGSizeMake(0, 0))
            glow.addSublayer_(border)
            # A soft light fading in from each edge, so it's noticeable on any wallpaper.
            w, h, depth = bounds.size.width, bounds.size.height, 70.0
            edges = (
                ((0, h - depth, w, depth), (0.5, 1.0), (0.5, 0.0)),  # top
                ((0, 0, w, depth), (0.5, 0.0), (0.5, 1.0)),  # bottom
                ((0, 0, depth, h), (0.0, 0.5), (1.0, 0.5)),  # left
                ((w - depth, 0, depth, h), (1.0, 0.5), (0.0, 0.5)),  # right
            )
            for (x, y, ew, eh), start, end in edges:
                edge = Quartz.CAGradientLayer.layer()
                edge.setFrame_(Quartz.CGRectMake(x, y, ew, eh))
                edge.setColors_(
                    [
                        Quartz.CGColorCreateGenericRGB(*ACCENT, 0.42),
                        Quartz.CGColorCreateGenericRGB(*ACCENT, 0.0),
                    ]
                )
                edge.setStartPoint_(start)
                edge.setEndPoint_(end)
                glow.addSublayer_(edge)
            if not reduce_motion:
                pulse = Quartz.CABasicAnimation.animationWithKeyPath_("opacity")
                pulse.setFromValue_(1.0)
                pulse.setToValue_(0.65)
                pulse.setDuration_(1.4)
                pulse.setAutoreverses_(True)
                pulse.setRepeatCount_(1e9)
                pulse.setTimingFunction_(
                    Quartz.CAMediaTimingFunction.functionWithName_(
                        Quartz.kCAMediaTimingFunctionEaseInEaseOut
                    )
                )
                glow.addAnimation_forKey_(pulse, "pulse")
            view.layer().addSublayer_(glow)
            self._glows.append(win)

        screen = AppKit.NSScreen.mainScreen()
        width, height = 460.0, 40.0
        top = screen.visibleFrame()
        frame = AppKit.NSMakeRect(
            top.origin.x + (top.size.width - width) / 2,
            top.origin.y + top.size.height - height - 14,
            width,
            height,
        )
        pill = AppKit.NSPanel.alloc().initWithContentRect_styleMask_backing_defer_(
            frame,
            AppKit.NSWindowStyleMaskBorderless | AppKit.NSWindowStyleMaskNonactivatingPanel,
            AppKit.NSBackingStoreBuffered,
            False,
        )
        pill.setOpaque_(False)
        pill.setBackgroundColor_(AppKit.NSColor.clearColor())
        pill.setLevel_(level + 1)
        pill.setCollectionBehavior_(behaviour)
        pill.setHasShadow_(True)
        pill.setBecomesKeyOnlyIfNeeded_(True)
        pill.setReleasedWhenClosed_(False)
        bg = AppKit.NSVisualEffectView.alloc().initWithFrame_(
            AppKit.NSMakeRect(0, 0, width, height)
        )
        bg.setMaterial_(AppKit.NSVisualEffectMaterialHUDWindow)
        bg.setBlendingMode_(AppKit.NSVisualEffectBlendingModeBehindWindow)
        bg.setState_(AppKit.NSVisualEffectStateActive)
        bg.setAppearance_(AppKit.NSAppearance.appearanceNamed_(AppKit.NSAppearanceNameVibrantDark))
        bg.setWantsLayer_(True)
        bg.layer().setCornerRadius_(height / 2)
        bg.layer().setMasksToBounds_(True)
        bg.layer().setBorderWidth_(1.0)
        bg.layer().setBorderColor_(Quartz.CGColorCreateGenericRGB(*ACCENT, 0.7))
        dot = AppKit.NSView.alloc().initWithFrame_(AppKit.NSMakeRect(16, height / 2 - 4, 8, 8))
        dot.setWantsLayer_(True)
        dot.layer().setBackgroundColor_(accent)
        dot.layer().setCornerRadius_(4)
        bg.addSubview_(dot)
        label = AppKit.NSTextField.labelWithString_("")
        label.setFrame_(AppKit.NSMakeRect(32, (height - 18) / 2, width - 32 - 84, 18))
        label.setFont_(AppKit.NSFont.systemFontOfSize_weight_(13, AppKit.NSFontWeightMedium))
        label.setTextColor_(AppKit.NSColor.whiteColor())
        label.setLineBreakMode_(AppKit.NSLineBreakByTruncatingTail)
        bg.addSubview_(label)
        self._target = _stop_target_class().alloc().initWithCallback_(self._on_stop)
        button = AppKit.NSButton.buttonWithTitle_target_action_("Stop", self._target, "stop:")
        button.setBezelStyle_(AppKit.NSBezelStyleRounded)
        button.setControlSize_(AppKit.NSControlSizeSmall)
        button.setFrame_(AppKit.NSMakeRect(width - 74, (height - 24) / 2, 62, 24))
        bg.addSubview_(button)
        pill.setContentView_(bg)
        self._pill, self._label = pill, label

    def show(self, message: str) -> None:
        if not self._pill:
            self._build()
        self._label.setStringValue_(message)
        if not self.visible:
            for win in self._glows:
                win.orderFrontRegardless()
            self._pill.orderFrontRegardless()
            self.visible = True

    def hide(self) -> None:
        if not self.visible:
            return
        for win in self._glows:
            win.orderOut_(None)
        self._pill.orderOut_(None)
        self.visible = False


class OverlayController:
    """Turns backend events into show/hide calls on the main thread."""

    HIDE_DELAY_S = 0.8

    def __init__(self, overlay: ControlOverlay, enabled: Callable[[], bool]) -> None:
        self._overlay = overlay
        self._enabled = enabled
        self._timer: threading.Timer | None = None
        self._active_turn: str | None = None

    def on_event(self, event: Any) -> None:
        p = event.payload
        if event.type == "tool_activity":
            message = message_for(p)
            if message and p.get("status") in ("running", "awaiting") and self._enabled():
                self._active_turn = p.get("turnId")
                if p.get("status") == "awaiting":
                    message = "Setshine is waiting for your approval"
                self._cancel_timer()
                _main(lambda: self._overlay.show(message))
        elif event.type in ("turn_done", "error") or (
            event.type == "state" and p.get("state") == "idle"
        ):
            if self._active_turn is not None:
                self._active_turn = None
                self._schedule_hide()

    def _cancel_timer(self) -> None:
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None

    def _schedule_hide(self) -> None:
        self._cancel_timer()
        self._timer = threading.Timer(self.HIDE_DELAY_S, lambda: _main(self._overlay.hide))
        self._timer.daemon = True
        self._timer.start()

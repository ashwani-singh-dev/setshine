# pyright: reportAttributeAccessIssue=false, reportMissingImports=false
"""AppKit adjustments pywebview doesn't expose: titlebar style and window dragging.

All calls hop to the main thread, as AppKit requires.
"""

from __future__ import annotations

import logging
from typing import Any

log = logging.getLogger(__name__)


def _main(fn: Any) -> None:
    from PyObjCTools import AppHelper  # pyright: ignore[reportMissingImports]

    AppHelper.callAfter(fn)


def style_window(window: Any) -> None:
    """Full-height content under a transparent titlebar, keeping the traffic lights.

    The design reserves a 52 px titlebar and 76 px for the window controls;
    the page draws that bar itself.
    """

    def apply() -> None:
        import AppKit  # pyright: ignore[reportMissingImports]

        w = window.native
        if w is None:
            return
        w.setStyleMask_(w.styleMask() | AppKit.NSWindowStyleMaskFullSizeContentView)
        w.setTitlebarAppearsTransparent_(True)
        w.setTitleVisibility_(AppKit.NSWindowTitleHidden)
        w.setMovableByWindowBackground_(False)
        # pywebview paints the titlebar container; let the page show through it.
        try:
            container = w.contentView().superview().subviews().lastObject()
            container.setBackgroundColor_(AppKit.NSColor.clearColor())
        except Exception:
            log.debug("titlebar container not adjusted", exc_info=True)

    _main(apply)


def begin_drag(window: Any) -> None:
    def drag() -> None:
        import AppKit  # pyright: ignore[reportMissingImports]

        w = window.native if window is not None else None
        event = AppKit.NSApp.currentEvent()
        if w is not None and event is not None:
            w.performWindowDragWithEvent_(event)

    _main(drag)


def zoom(window: Any) -> None:
    def go() -> None:
        w = window.native if window is not None else None
        if w is not None:
            w.zoom_(None)

    _main(go)


def snapshot(window: Any, path: str, timeout_s: float = 10.0) -> bool:
    """Save a PNG of the page (development tooling; needs no screen-recording permission)."""
    import threading

    done = threading.Event()
    ok = {"value": False}

    def find_webview(view: Any) -> Any:
        import WebKit  # pyright: ignore[reportMissingImports]

        if view is None:
            return None
        if view.isKindOfClass_(WebKit.WKWebView):
            return view
        for sub in view.subviews():
            found = find_webview(sub)
            if found is not None:
                return found
        return None

    def take() -> None:
        import AppKit  # pyright: ignore[reportMissingImports]

        webview = find_webview(window.native.contentView())
        if webview is None:
            done.set()
            return

        def handler(image: Any, error: Any) -> None:
            if image is not None:
                rep = AppKit.NSBitmapImageRep.imageRepWithData_(image.TIFFRepresentation())
                data = rep.representationUsingType_properties_(AppKit.NSBitmapImageFileTypePNG, {})
                ok["value"] = bool(data.writeToFile_atomically_(path, True))
            done.set()

        webview.takeSnapshotWithConfiguration_completionHandler_(None, handler)

    _main(take)
    done.wait(timeout_s)
    return ok["value"]


def set_app_identity(name: str = "Setshine") -> None:
    """Show "Setshine" in the menu bar and Dock instead of "Python".

    Must run on the main thread before the Cocoa app finishes launching.
    pywebview reads the same info dictionary for its menu titles.
    """
    import AppKit

    bundle = AppKit.NSBundle.mainBundle()
    info = bundle.localizedInfoDictionary() or bundle.infoDictionary()
    if info is not None:
        info["CFBundleName"] = name
        info["CFBundleDisplayName"] = name
    AppKit.NSProcessInfo.processInfo().setProcessName_(name)

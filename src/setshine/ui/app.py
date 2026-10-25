"""The Setshine window.

The UI is one self-contained HTML document (built from ``ui/`` with Vite) that
pywebview loads into a native WKWebView with ``html=``, so no local HTTP
server is started. Python and the page talk only through pywebview's
in-process bridge.
"""

from __future__ import annotations

import logging
import os
import sys
import time
from importlib import resources
from typing import Any

from setshine import APP_NAME
from setshine.app_service import AppService
from setshine.ui.bridge import Bridge, EventPump, Runtime

log = logging.getLogger(__name__)


def _load_html() -> str | None:
    try:
        return (resources.files("setshine.ui") / "static" / "index.html").read_text(
            encoding="utf-8"
        )
    except (FileNotFoundError, OSError):
        return None


MISSING_UI = """<!doctype html><html><body style="background:#0C0D10;color:#ECEDF0;font:15px/24px -apple-system;
padding:64px"><h2>Setshine's interface hasn't been built yet.</h2><p>Run <code>make ui</code> (or
<code>cd ui &amp;&amp; npm install &amp;&amp; npm run build</code>), then start Setshine again.</p>
<p>The terminal commands <code>setshine chat</code> and <code>setshine voice</code> work without it.</p></body></html>"""


def _make_hotkey(runtime: Runtime, container: Any) -> Any:
    """⌥Space anywhere → the same push-to-talk path as the in-window shortcut."""
    import asyncio

    from setshine.macos.hotkey import GlobalHotkey

    loop = runtime.loop

    def press() -> None:
        asyncio.run_coroutine_threadsafe(container.assistant.ptt_press(), loop)

    def release() -> None:
        asyncio.run_coroutine_threadsafe(container.assistant.ptt_release(), loop)

    return GlobalHotkey(press, release)


def _install_overlay(runtime: Runtime, container: Any) -> None:
    """The on-screen glow and Stop pill shown while Setshine acts on the Mac."""
    import asyncio

    from setshine.ui.overlay import ControlOverlay, OverlayController

    def stop() -> None:
        asyncio.run_coroutine_threadsafe(container.assistant.stop(), runtime.loop)

    controller = OverlayController(
        ControlOverlay(stop), lambda: container.settings.get().general.show_control_overlay
    )
    container.bus.subscribe(controller.on_event)


def exit_after_window_closed(code: int) -> None:
    """End the process once the window is gone and Setshine has shut down.

    If the window closes while a page→Python call is in flight, pywebview leaves
    a non-daemon thread waiting forever to deliver the result to the destroyed
    page, which would block interpreter shutdown. Everything Setshine owns has
    been saved and closed by now, so exiting directly is safe.
    """
    import os

    logging.shutdown()
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(code)


def run_app(*, debug: bool = False, on_ready: Any = None) -> int:
    """Open the window. ``on_ready(window)`` runs on a thread once the page loads (dev tooling)."""
    import webview

    from setshine.bootstrap import build

    html = _load_html()
    runtime = Runtime()
    runtime.start()

    async def make() -> Any:
        c = build(console_log=debug)
        await c.start()
        return c

    try:
        container = runtime.call(make(), 60)
    except Exception:
        logging.getLogger(__name__).exception("startup failed")
        print(
            "Setshine couldn't start. See the log in ~/Library/Application Support/Setshine/logs.",
            file=sys.stderr,
        )
        runtime.stop()
        return 1

    holder: dict[str, Any] = {}
    pump = EventPump(lambda script: holder["window"].run_js(script))
    container.bus.subscribe(pump.push)
    bridge = Bridge(runtime, AppService(container), lambda: holder.get("window"))
    window = webview.create_window(
        APP_NAME,
        html=html or MISSING_UI,
        js_api=bridge,
        width=1200,
        height=800,
        min_size=(760, 560),
        background_color="#0C0D10",
        text_select=True,
    )
    assert window is not None
    holder["window"] = window

    def on_loaded() -> None:
        pump.page_ready()
        from setshine.cli import PROCESS_START

        container.metrics.record("startup", (time.monotonic() - PROCESS_START) * 1000)
        if on_ready is not None:
            import threading

            threading.Thread(target=on_ready, args=(window,), daemon=True).start()

    hotkey = _make_hotkey(runtime, container)
    _install_overlay(runtime, container)

    def sync_hotkey(enabled: bool) -> None:
        from PyObjCTools import AppHelper  # pyright: ignore[reportMissingImports]

        def apply() -> None:
            if enabled:
                hotkey.install()
            else:
                hotkey.uninstall()
            container.hotkey_status = hotkey.status

        AppHelper.callAfter(apply)

    async def on_settings(old: Any, new: Any) -> None:
        if old.voice.global_shortcut != new.voice.global_shortcut:
            sync_hotkey(new.voice.global_shortcut)

    container.settings.on_change(on_settings)

    def on_shown() -> None:
        from setshine.ui.native import style_window

        style_window(window)
        sync_hotkey(container.settings.get().voice.global_shortcut)

    window.events.loaded += on_loaded
    window.events.shown += on_shown
    pump.start()
    from setshine.macos import permissions
    from setshine.ui.native import set_app_identity

    set_app_identity()
    log.info(
        "window starting: bundle=%s microphone=%s",
        "Setshine.app" if os.environ.get("SETSHINE_APP_BUNDLE") else "terminal",
        permissions.microphone_status(),
    )
    icon = resources.files("setshine.ui") / "assets" / "icon.png"
    try:
        webview.start(debug=debug, private_mode=True, icon=str(icon))
    finally:
        pump.stop()
        try:
            runtime.call(container.shutdown(), 10)
        except Exception:
            log.exception("shutdown failed")
        runtime.stop()
    return 0

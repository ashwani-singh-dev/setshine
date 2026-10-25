"""End-to-end acceptance check: drives the real Setshine app like a user.

    uv run python scripts/ui_flow_check.py

Starts the app with a scratch data folder (your real data is never touched),
uses the real local model, and clicks and types through the interface:
onboarding, a conversation, a tool needing approval, saving a memory through
its approval dialog, using that memory, history, settings, stopping a reply,
retrying, and the global ⌥Space shortcut. Prints PASS or FAIL per step and
exits non-zero on any failure. Needs Ollama running with the configured model.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

RESULTS: list[tuple[str, bool, str]] = []


def record(name: str, ok: bool, detail: str = "") -> None:
    RESULTS.append((name, ok, detail))
    print(f"{'PASS' if ok else 'FAIL'}  {name}{('  — ' + detail) if detail else ''}", flush=True)


def main() -> int:
    home = Path(tempfile.mkdtemp(prefix="setshine-flow-"))
    real_models = Path.home() / "Library/Application Support/Setshine/models"
    if real_models.exists():
        (home / "models").symlink_to(real_models)
    # The built-in microphone avoids switching Bluetooth headsets into call mode.
    (home / "settings.json").write_text(
        json.dumps({"voice": {"input_device": "MacBook Air Microphone"}})
    )
    os.environ["SETSHINE_HOME"] = str(home)

    import setshine.cli  # noqa: F401  (starts the launch clock like a real start)
    from setshine.ui import app

    def js(w: Any, code: str) -> Any:
        return w.evaluate_js(code)

    def click_text(w: Any, selector: str, pattern: str) -> bool:
        return bool(
            js(
                w,
                f"""(() => {{ const el = [...document.querySelectorAll({json.dumps(selector)})]
            .find(b => new RegExp({json.dumps(pattern)}).test(b.textContent || b.getAttribute('aria-label') || ''));
            if (el) {{ el.click(); return true; }} return false; }})()""",
            )
        )

    def wait(w: Any, condition: str, timeout: float = 60.0) -> bool:
        deadline = time.time() + timeout
        while time.time() < deadline:
            if js(w, f"!!({condition})"):
                return True
            time.sleep(0.25)
        return False

    def type_and_send(w: Any, text: str) -> None:
        js(
            w,
            f"""(() => {{ const ta = document.querySelector('.ss-composer textarea');
            const set = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value').set;
            set.call(ta, {json.dumps(text)}); ta.dispatchEvent(new Event('input', {{ bubbles: true }})); }})()""",
        )
        # A window behind another app renders lazily: wait for Send to be enabled.
        wait(
            w,
            "[...document.querySelectorAll('.ss-composer-actions button')].some(b => b.getAttribute('aria-label') === 'Send' && !b.disabled)",
            5,
        )
        click_text(w, ".ss-composer-actions button", "^Send$")

    idle = "document.querySelector('.voice-status-dot.is-idle') && !document.querySelector('.ss-stream.is-streaming')"

    def last_reply(w: Any) -> str:
        return (
            js(
                w,
                "([...document.querySelectorAll('.ss-msg-assistant .ss-msg-text')].pop() || {}).textContent || ''",
            )
            or ""
        )

    def drive(w: Any) -> None:
        try:
            run(w)
        except Exception as exc:  # report, never hang the window
            record("flow crashed", False, repr(exc))
        finally:
            w.destroy()

    def run(w: Any) -> None:
        w.resize(1200, 820)
        time.sleep(2)
        # 1. Onboarding
        ok = wait(w, "document.querySelector('.onb')", 15)
        for _ in range(5):
            click_text(w, ".onb-foot button", "^(Continue|Skip)$")
            time.sleep(0.6)
        click_text(w, ".onb-foot button", "^Skip$")
        record(
            "onboarding completes and opens Voice",
            ok and wait(w, "document.querySelector('.voice')", 10),
        )

        # 2. Conversation with streaming
        type_and_send(w, "Reply with one short sentence: what is the capital of France?")
        streamed = wait(w, "document.querySelector('.ss-stream')", 30)
        done = wait(w, idle + " && document.querySelector('.ss-msg-assistant')", 120)
        record(
            "text turn streams and completes",
            streamed and done and "Paris" in last_reply(w),
            last_reply(w)[:80],
        )

        leaked = js(
            w,
            "[...document.querySelectorAll('.ss-msg')].some(m => /\\[\\[\\s*tone/i.test(m.textContent))",
        )
        tone = js(w, "document.querySelector('.msg-tone')?.textContent ?? ''")
        record(
            "replies carry a tone and never show the tag", leaked is False and bool(tone), str(tone)
        )

        # 3. Tool without approval (time)
        type_and_send(w, "What time is it right now? Use your tool.")
        done = wait(w, idle + " && document.querySelectorAll('.ss-msg-assistant').length >= 2", 120)
        timeline = (
            js(
                w,
                "[...document.querySelectorAll('.ss-tl-action')].map(e => e.textContent).join('|')",
            )
            or ""
        )
        record(
            "time tool runs and shows in the timeline",
            done and "Time and date" in timeline,
            timeline,
        )

        # 4. Sensitive tool → approval dialog → decline
        type_and_send(w, "Open https://www.python.org in my browser.")
        asked = wait(
            w,
            "document.querySelector('.ss-dialog') && /act on your Mac/.test(document.querySelector('.ss-dialog').textContent)",
            120,
        )
        click_text(w, ".ss-dialog button", "Don.t allow")
        declined = wait(
            w,
            idle
            + " && [...document.querySelectorAll('.ss-tl-word')].some(e => /declined/i.test(e.textContent))",
            120,
        )
        record("open URL asks first and honours Don't allow", asked and declined)

        # 4b. "Always allow" for an app: asked once, then never again; shown and removable in Automation
        notes_was_running = app_running("com.apple.Notes")
        type_and_send(w, "Open the Notes app.")
        asked = wait(
            w,
            "document.querySelector('.ss-dialog') && /Always allow/.test(document.querySelector('.ss-dialog').textContent)",
            120,
        )
        three = js(
            w,
            "[...document.querySelectorAll('.ss-dialog .ss-dialog-foot button')].map(b => b.textContent.trim()).join('|')",
        )
        click_text(w, ".ss-dialog button", "^Always allow$")
        wait(w, idle, 120)
        js(
            w,
            """window.__sawDialog = false; new MutationObserver(() => {
            if (document.querySelector('.ss-dialog')) window.__sawDialog = true;
            }).observe(document.body, { childList: true, subtree: true });""",
        )
        type_and_send(w, "Open Notes again, please.")
        wait(w, idle, 120)
        opened_again = wait(
            w,
            "[...document.querySelectorAll('.ss-tl-item.is-succeeded')].filter(e => /Notes/.test(e.textContent)).length >= 2",
            10,
        )
        record(
            "Always allow: asked once, not asked again",
            asked and opened_again and js(w, "window.__sawDialog") is False,
            str(three),
        )
        record(
            "on-screen overlay shows while Setshine acts",
            any(m.startswith("Setshine is opening an app") for m in OVERLAY_SHOWN),
            "; ".join(sorted(set(OVERLAY_SHOWN)))[:120],
        )
        click_text(w, ".ss-nav-list .ss-nav", "Automation")
        listed = wait(
            w,
            "[...document.querySelectorAll('.ss-srow')].some(r => r.textContent.includes('Notes') && r.textContent.includes('App ·'))",
            10,
        )
        js(
            w,
            "[...document.querySelectorAll('.ss-srow')].find(r => r.textContent.includes('Notes') && r.textContent.includes('App ·')).querySelector('button').click()",
        )
        removed = wait(
            w,
            "![...document.querySelectorAll('.ss-srow')].some(r => r.textContent.includes('App ·'))",
            10,
        )
        browser_group = wait(
            w,
            "[...document.querySelectorAll('.ss-srow')].some(r => r.textContent.includes('Browser to control'))",
            10,
        )
        record("Automation lists Always-allowed apps and removes them", listed and removed)
        record("Automation shows browser control setup", browser_group)
        if not notes_was_running:
            quit_app("com.apple.Notes")
        bring_to_front()
        click_text(w, ".ss-nav-list .ss-nav", "Voice")
        wait(w, "document.querySelector('.ss-composer textarea')", 10)

        # 5. Memory saved only through its approval dialog
        type_and_send(w, "Please remember this about me: I prefer metric units.")
        asked = wait(
            w,
            "document.querySelector('.ss-dialog') && /Remember this/.test(document.querySelector('.ss-dialog').textContent)",
            120,
        )
        seen = (
            ""
            if asked
            else str(
                js(
                    w,
                    "JSON.stringify({ta: document.querySelector('.ss-composer textarea')?.value, buttons: [...document.querySelectorAll('.ss-composer-actions button')].map(b => b.getAttribute('aria-label') + (b.disabled ? ':disabled' : '')), dot: document.querySelector('.voice-status-dot')?.className, toasts: [...document.querySelectorAll('.ss-toast')].map(t => t.textContent.slice(0, 60))})",
                )
            )
        )
        click_text(w, ".ss-dialog button", "^Save memory$")
        wait(w, idle, 120)
        click_text(w, ".ss-nav-list .ss-nav", "Memory")
        saved = wait(
            w,
            "[...document.querySelectorAll('.list-title')].some(e => /metric/i.test(e.textContent))",
            10,
        )
        record("remember tool saves only after approval", asked and saved, seen)

        # 6. The memory is used in a later turn (and shown in the context panel)
        click_text(w, ".ss-nav-list .ss-nav", "Voice")
        before = js(w, "document.querySelectorAll('.ss-msg-assistant').length")
        type_and_send(w, "In one sentence: which units do I prefer?")
        wait(w, idle + f" && document.querySelectorAll('.ss-msg-assistant').length > {before}", 120)
        js(w, "document.querySelectorAll('.ss-shell-bar .ss-iconbtn')[0]?.click()")
        used = wait(
            w,
            "[...document.querySelectorAll('.ctx .list-title')].some(e => /metric/i.test(e.textContent))",
            5,
        )
        record(
            "memory is used and listed under Memories used",
            used and "metric" in last_reply(w).lower(),
            last_reply(w)[:80],
        )
        js(w, "document.querySelectorAll('.ss-shell-bar .ss-iconbtn')[0]?.click()")

        # 7. Stop a reply mid-stream
        type_and_send(
            w, "Write a long, detailed essay about the history of mathematics, at least 600 words."
        )
        wait(
            w,
            "document.querySelector('.ss-stream.is-streaming') && document.querySelector('.ss-stream .ss-msg-text').textContent.length > 40",
            120,
        )
        click_text(w, ".ss-stream button", "^Stop")
        stopped = wait(
            w,
            "[...document.querySelectorAll('.ss-stream-cut')].some(e => /Stopped/.test(e.textContent))",
            15,
        )
        record("Stop ends the reply and marks it stopped", stopped and bool(js(w, idle)))

        # 8. Retry regenerates without duplicating the question
        users_before = js(w, "document.querySelectorAll('.ss-msg-user').length")
        js(w, "window.pywebview.api.retry()")
        wait(w, "document.querySelector('.ss-stream.is-streaming')", 30)
        time.sleep(2)
        js(w, "window.pywebview.api.stop()")
        wait(w, idle, 30)
        users_after = js(w, "document.querySelectorAll('.ss-msg-user').length")
        record(
            "Retry doesn't duplicate the user message",
            users_before == users_after,
            f"{users_before}→{users_after}",
        )

        # 9. History: new conversation, find the old one, open it, delete it
        js(w, "document.querySelector('.ss-sidebar-new')?.click()")
        cleared = wait(w, "document.querySelector('.voice-greeting')", 10)
        click_text(w, ".ss-nav-list .ss-nav", "History")
        listed = wait(w, "document.querySelectorAll('.list-row.is-button').length >= 1", 10)
        js(w, "document.querySelector('.list-row.is-button')?.click()")
        reopened = wait(w, "document.querySelectorAll('.ss-msg-user').length >= 5", 10)
        record("history lists, reopens a conversation", cleared and listed and reopened)
        click_text(w, ".ss-nav-list .ss-nav", "History")
        wait(w, "document.querySelector('.list-row.is-button')", 10)
        js(w, "document.querySelector('.list-row.is-button .list-actions button')?.click()")
        undo = wait(
            w,
            "[...document.querySelectorAll('.ss-toast')].some(e => /deleted/i.test(e.textContent))",
            5,
        )
        gone = wait(w, "document.querySelector('.ss-empty')", 10)
        record("deleting a conversation offers Undo, then removes it", undo and gone)

        # 10. Settings apply immediately
        click_text(w, ".ss-sidebar-foot .ss-nav", "Settings")
        wait(w, "document.querySelector('.settings')", 5)
        theme = js(
            w, "window.pywebview.api.update_settings({general: {theme: 'light'}}).then(() => 1)"
        )
        light = wait(w, "document.documentElement.getAttribute('data-theme') === 'light'", 5)
        js(w, "window.pywebview.api.update_settings({general: {theme: 'dark'}})")
        record("settings change the app immediately (theme)", bool(light), str(theme))
        click_text(w, ".settings-nav .ss-nav", "General")
        expressive = wait(
            w,
            "[...document.querySelectorAll('.ss-srow')].some(r => r.textContent.includes('Emotional expression'))",
            5,
        )
        record("emotional expression setting is shown", expressive)

        # 11. Global ⌥Space: registered, then a press/release through the registered handler
        click_text(w, ".settings-nav .ss-nav", "Diagnostics")
        registered = wait(
            w,
            "[...document.querySelectorAll('.ss-srow')].some(r => r.textContent.includes('Global ⌥Space') && r.textContent.includes('On'))",
            15,
        )
        record("global ⌥Space shortcut is registered", registered)
        from setshine.macos.hotkey import K_EVENT_HOTKEY_PRESSED, K_EVENT_HOTKEY_RELEASED

        click_text(w, ".ss-nav-list .ss-nav", "Voice")
        wait(w, "document.querySelector('.voice')", 5)
        send_hotkey_event(K_EVENT_HOTKEY_PRESSED)
        listening = wait(w, "document.querySelector('.voice-status-dot.is-listening')", 10)
        time.sleep(1.0)
        send_hotkey_event(K_EVENT_HOTKEY_RELEASED)
        back = wait(w, "!document.querySelector('.voice-status-dot.is-listening')", 20)
        wait(w, idle, 120)
        record("holding ⌥Space listens; releasing sends", listening and back)

    record_overlay()
    app.exit_after_window_closed(app.run_app(on_ready=drive) or summary())
    return 0


OVERLAY_SHOWN: list[str] = []


def record_overlay() -> None:
    """Record what the real on-screen overlay is asked to show (it still shows)."""
    from setshine.ui import overlay

    original = overlay.ControlOverlay.show

    def show(self: Any, message: str) -> None:
        OVERLAY_SHOWN.append(message)
        original(self, message)

    overlay.ControlOverlay.show = show  # type: ignore[method-assign]


def bring_to_front() -> None:
    from AppKit import NSApplication  # pyright: ignore[reportMissingImports, reportAttributeAccessIssue]
    from PyObjCTools import AppHelper  # pyright: ignore[reportMissingImports]

    AppHelper.callAfter(lambda: NSApplication.sharedApplication().activateIgnoringOtherApps_(True))


def app_running(bundle_id: str) -> bool:
    from AppKit import NSRunningApplication  # pyright: ignore[reportMissingImports, reportAttributeAccessIssue]

    return bool(NSRunningApplication.runningApplicationsWithBundleIdentifier_(bundle_id))


def quit_app(bundle_id: str) -> None:
    from AppKit import NSRunningApplication  # pyright: ignore[reportMissingImports, reportAttributeAccessIssue]

    for running in NSRunningApplication.runningApplicationsWithBundleIdentifier_(bundle_id):
        running.terminate()


def send_hotkey_event(kind: int) -> None:
    """Deliver a hot-key event to the app's Carbon target on the main thread."""
    import ctypes
    import threading

    from PyObjCTools import AppHelper  # pyright: ignore[reportMissingImports]

    from setshine.macos.hotkey import K_EVENT_CLASS_KEYBOARD

    done = threading.Event()

    def fire() -> None:
        carbon = ctypes.cdll.LoadLibrary("/System/Library/Frameworks/Carbon.framework/Carbon")
        carbon.GetApplicationEventTarget.restype = ctypes.c_void_p
        carbon.CreateEvent.argtypes = [
            ctypes.c_void_p,
            ctypes.c_uint32,
            ctypes.c_uint32,
            ctypes.c_double,
            ctypes.c_uint32,
            ctypes.POINTER(ctypes.c_void_p),
        ]
        carbon.SendEventToEventTarget.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        carbon.ReleaseEvent.argtypes = [ctypes.c_void_p]
        event = ctypes.c_void_p()
        carbon.CreateEvent(None, K_EVENT_CLASS_KEYBOARD, kind, 0.0, 0, ctypes.byref(event))
        carbon.SendEventToEventTarget(event, carbon.GetApplicationEventTarget())
        carbon.ReleaseEvent(event)
        done.set()

    AppHelper.callAfter(fire)
    done.wait(5)


def summary() -> int:
    failed = [name for name, ok, _ in RESULTS if not ok]
    print(f"\n{len(RESULTS) - len(failed)}/{len(RESULTS)} steps passed")
    return 1 if failed or not RESULTS else 0


if __name__ == "__main__":
    sys.exit(main())

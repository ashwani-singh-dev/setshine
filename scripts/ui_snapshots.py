"""Launch Setshine against a scratch data folder and save PNGs of each screen.

Development tool for checking the UI against the design system without
screen-recording permission. Real providers are used; nothing is faked.

    uv run python scripts/ui_snapshots.py OUT_DIR [--onboarding] [--light] [--permissions]

--permissions shows sample approval dialogs (delivered to the page the way
backend events are; nothing runs) and the Automation permission settings.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import time
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    parser.add_argument("--onboarding", action="store_true")
    parser.add_argument("--light", action="store_true")
    parser.add_argument("--conversation", action="store_true", help="run real local turns too")
    parser.add_argument("--permissions", action="store_true", help="approval dialogs, Automation")
    parser.add_argument("--size", default="1200x800")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    home = Path(tempfile.mkdtemp(prefix="setshine-ui-"))
    real_models = Path.home() / "Library/Application Support/Setshine/models"
    if real_models.exists():
        (home / "models").symlink_to(real_models)
    settings = {
        "general": {
            "onboarding_complete": not args.onboarding,
            "theme": "light" if args.light else "dark",
        }
    }
    if args.permissions:
        settings["tools"] = {
            "always_allow": ["app:com.apple.Notes", "web:github.com"],
            "allowed_url_domains": ["python.org"],
        }
    (home / "settings.json").write_text(json.dumps(settings))
    os.environ["SETSHINE_HOME"] = str(home)

    import setshine.cli  # noqa: F401  (starts the launch clock like a real start)
    from setshine.ui import app
    from setshine.ui.native import snapshot

    width, height = (int(v) for v in args.size.split("x"))
    suffix = "-light" if args.light else ""

    def click(window, selector: str, index: int = 0) -> None:
        window.run_js(f"document.querySelectorAll({json.dumps(selector)})[{index}]?.click()")

    def shoot(window, name: str, wait: float = 1.2) -> None:
        time.sleep(wait)
        path = args.out / f"{name}{suffix}.png"
        print(("saved " if snapshot(window, str(path)) else "FAILED ") + str(path), flush=True)

    def drive(window) -> None:
        window.resize(width, height)
        # WebKit freezes CSS animations at their first frame when the window is covered or
        # the display sleeps, which would capture fading overlays as invisible. Snapshots
        # show end states instead.
        window.run_js(
            "const st=document.createElement('style');st.textContent='*,*::before,*::after{animation:none!important;transition:none!important}';document.head.appendChild(st)"
        )
        time.sleep(2.0)
        if args.conversation:

            def send(text: str) -> None:
                window.run_js(f"window.pywebview.api.send_text({json.dumps(text)})")

            def wait_idle(limit: float = 90.0) -> None:
                deadline = time.time() + limit
                time.sleep(1.0)
                while time.time() < deadline:
                    busy = window.evaluate_js(
                        "!!document.querySelector('.ss-stream.is-streaming') || !!document.querySelector('.voice-status-dot.is-thinking')"
                    )
                    if not busy:
                        return
                    time.sleep(0.5)

            send(
                "In two short sentences: what is a Python list? Then show a one-line code example."
            )
            time.sleep(2.5)
            shoot(window, "c1-streaming", 0)
            wait_idle()
            shoot(window, "c2-conversation", 0.5)
            send("Please open https://www.python.org in my browser.")
            deadline = time.time() + 90
            while time.time() < deadline and not window.evaluate_js(
                "!!document.querySelector('.ss-dialog')"
            ):
                time.sleep(0.5)
            shoot(window, "c3-approval", 0.6)
            window.run_js(
                "[...document.querySelectorAll('.ss-dialog button')].find(b => /Don.t allow/.test(b.textContent))?.click()"
            )
            wait_idle()
            shoot(window, "c4-declined", 0.8)
        elif args.permissions:

            def event(kind: str, payload: dict) -> None:
                window.run_js(
                    f"window.__setshine.receive([{json.dumps({'type': kind, 'payload': payload})}])"
                )

            def scroll_to(heading: str) -> None:
                window.run_js(
                    f"[...document.querySelectorAll('*')].find(e => e.childElementCount === 0 && e.textContent.trim() === {json.dumps(heading)})?.scrollIntoView({{block: 'start'}})"
                )

            samples = [
                ("p1-approve-app", {
                    "id": "s1", "tool": "open_application", "action": "Open application",
                    "target": "Notes", "explanation": "This opens Notes.", "sensitive": False,
                    "canRemember": True, "rememberLabel": "Notes",
                }),
                ("p2-approve-site", {
                    "id": "s2", "tool": "browser_read", "action": "Use website",
                    "target": "github.com",
                    "explanation": "Setshine will read this page in Brave Browser and can click, type and scroll on it to finish your request. It never types passwords or card numbers, and asks before buying, sending or deleting anything.",
                    "sensitive": False, "canRemember": True, "rememberLabel": "github.com",
                }),
                ("p3-approve-sensitive", {
                    "id": "s3", "tool": "set_bluetooth", "action": "Turn Bluetooth off",
                    "target": "Bluetooth", "explanation": "Disconnects every Bluetooth device.",
                    "sensitive": True, "warning": "This disconnects AirPods Pro, Magic Keyboard.",
                    "systemPermission": "Bluetooth", "canRemember": False,
                }),
            ]  # fmt: skip
            for name, payload in samples:
                event("approval_request", payload)
                shoot(window, name, 0.8)
                event("approval_closed", {"id": payload["id"]})
            click(window, ".ss-nav-list .ss-nav", 4)
            time.sleep(1.5)
            for name, heading in (
                ("p4-automation-overlay-browser", "While Setshine works"),
                ("p5-automation-always-allowed", "Always allowed"),
            ):
                scroll_to(heading)
                shoot(window, name, 0.8)
        elif args.onboarding:
            for name in (
                "onb-1-welcome",
                "onb-2-where",
                "onb-3-model",
                "onb-4-audio",
                "onb-5-privacy",
                "onb-6-try",
            ):
                shoot(window, name)
                window.run_js(
                    "[...document.querySelectorAll('.onb-foot button')].find(b => /Continue|Skip/.test(b.textContent))?.click()"
                )
        else:
            shoot(window, "1-voice", 2.0)
            for i, name in enumerate(("2-history", "3-explore", "4-memory", "5-automation")):
                click(window, ".ss-nav-list .ss-nav", i + 1)
                shoot(window, name)
            click(window, ".ss-sidebar-foot .ss-nav")
            for i, name in enumerate(
                (
                    "6-settings-general",
                    "7-settings-models",
                    "8-settings-voice",
                    "9-settings-privacy",
                    "10-settings-automation",
                    "11-settings-diagnostics",
                )
            ):
                click(window, ".settings-nav .ss-nav", i)
                shoot(window, name, 2.5 if "diagnostics" in name or "voice" in name else 1.2)
            click(window, ".ss-nav-list .ss-nav", 0)
            window.run_js("document.querySelectorAll('.ss-shell-bar .ss-iconbtn')[0]?.click()")
            shoot(window, "12-context-panel")
        window.destroy()

    app.exit_after_window_closed(app.run_app(on_ready=drive))
    return 0


if __name__ == "__main__":
    sys.exit(main())

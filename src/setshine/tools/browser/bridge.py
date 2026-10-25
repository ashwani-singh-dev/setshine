# pyright: reportAttributeAccessIssue=false, reportMissingImports=false
"""Talks to your browser through its own AppleScript support.

The AppleScript is fixed text per browser (the browser's name comes from the
table below, never from the model). The page script and its JSON command are
passed as a script *argument*, so nothing the model says is compiled as
AppleScript. Two macOS settings are needed, and errors say exactly which:

- Privacy & Security › Automation: allow Setshine to control the browser
  (macOS asks the first time).
- In the browser: "Allow JavaScript from Apple Events"
  (Chromium browsers: View › Developer; Safari: Develop menu).
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import Any, Literal

from setshine.core.errors import ToolDenied, ToolExecutionFailed, ToolValidationError
from setshine.tools.browser.page_script import PAGE_JS
from setshine.tools.runner import run_command

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Browser:
    bundle_id: str
    app: str
    kind: Literal["chromium", "safari"]

    @property
    def js_setting(self) -> str:
        if self.kind == "safari":
            return "In Safari, turn on Develop › Allow JavaScript from Apple Events (show the Develop menu in Safari › Settings › Advanced)."
        return f"In {self.app}, turn on View › Developer › Allow JavaScript from Apple Events."


BROWSERS = {
    b.bundle_id: b
    for b in (
        Browser("com.brave.Browser", "Brave Browser", "chromium"),
        Browser("com.google.Chrome", "Google Chrome", "chromium"),
        Browser("com.microsoft.edgemac", "Microsoft Edge", "chromium"),
        Browser("company.thebrowser.Browser", "Arc", "chromium"),
        Browser("com.vivaldi.Vivaldi", "Vivaldi", "chromium"),
        Browser("com.apple.Safari", "Safari", "safari"),
    )
}

_RUN_JS = {
    "chromium": [
        "on run argv",
        'tell application "{app}"',
        'if (count of windows) is 0 then error "no window" number 4001',
        "return execute active tab of front window javascript (item 1 of argv)",
        "end tell",
        "end run",
    ],
    "safari": [
        "on run argv",
        'tell application "{app}"',
        'if (count of windows) is 0 then error "no window" number 4001',
        "return do JavaScript (item 1 of argv) in current tab of front window",
        "end tell",
        "end run",
    ],
}
_NAVIGATE = {
    "chromium": [
        "on run argv",
        'tell application "{app}"',
        "activate",
        "if (count of windows) is 0 then make new window",
        "set URL of active tab of front window to (item 1 of argv)",
        "end tell",
        "end run",
    ],
    "safari": [
        "on run argv",
        'tell application "{app}"',
        "activate",
        "if (count of windows) is 0 then make new document",
        "set URL of current tab of front window to (item 1 of argv)",
        "end tell",
        "end run",
    ],
}

_PAGE_ERRORS = {
    "stale_ref": ToolValidationError(
        "That element isn't on the page any more.",
        action="Read the page again and use a current number.",
    ),
    "sensitive_field": ToolDenied(
        "Setshine doesn't type passwords, codes or card details.",
        action="Ask the user to type it themselves, then continue.",
    ),
    "not_select": ToolValidationError("That element isn't a dropdown list."),
    "no_option": ToolValidationError("That dropdown has no such option."),
}


def default_browser_bundle() -> str | None:
    try:
        from AppKit import NSWorkspace
        from Foundation import NSURL, NSBundle

        url = NSWorkspace.sharedWorkspace().URLForApplicationToOpenURL_(
            NSURL.URLWithString_("https://example.com")
        )
        return NSBundle.bundleWithURL_(url).bundleIdentifier() if url else None
    except Exception:
        return None


def installed(bundle_id: str) -> bool:
    try:
        from AppKit import NSWorkspace

        return (
            NSWorkspace.sharedWorkspace().URLForApplicationWithBundleIdentifier_(bundle_id)
            is not None
        )
    except Exception:
        return False


def pick_browser(preferred: str | None) -> Browser:
    """The configured browser, else your default browser, else Safari."""
    for candidate in (preferred, default_browser_bundle()):
        if candidate and candidate in BROWSERS and installed(candidate):
            return BROWSERS[candidate]
    return BROWSERS["com.apple.Safari"]


def _script(lines: list[str], browser: Browser) -> list[str]:
    argv = ["/usr/bin/osascript"]
    for line in lines:
        argv += ["-e", line.replace("{app}", browser.app)]
    return argv


def _apple_event_error(stderr: str, browser: Browser) -> Exception:
    text = stderr.strip()
    if "-1743" in text or "Not authorized" in text:
        return ToolDenied(
            f"Setshine isn't allowed to control {browser.app}.",
            reason="macOS needs your permission for this.",
            action="Allow it in System Settings › Privacy & Security › Automation, then ask again.",
            action_id="open_automation_settings",
        )
    if "JavaScript" in text and (
        "turned off" in text or "Allow JavaScript" in text or "enable" in text
    ):
        return ToolDenied(
            f"{browser.app} doesn't let Setshine run page actions yet.",
            action=browser.js_setting + " Then ask again.",
        )
    if "4001" in text:
        return ToolExecutionFailed(
            f"{browser.app} has no open window.", action="Open a page first."
        )
    log.info("browser script failed: %s", text[-200:])
    return ToolExecutionFailed(f"{browser.app} didn't respond to Setshine.")


class BrowserBridge:
    def __init__(self, preferred: str | None = None) -> None:
        self.preferred = preferred

    @property
    def browser(self) -> Browser:
        return pick_browser(self.preferred)

    async def page(self, command: dict[str, Any], *, timeout_s: float = 15.0) -> Any:
        """Run one page-script command in the active tab and return its data."""
        browser = self.browser
        code = PAGE_JS + "(" + json.dumps(command, ensure_ascii=True) + ")"
        result = await run_command(
            [*_script(_RUN_JS[browser.kind], browser), code], timeout_s=timeout_s
        )
        if result.returncode != 0:
            raise _apple_event_error(result.stderr, browser)
        raw = result.stdout.strip()
        try:
            reply = json.loads(raw)
        except json.JSONDecodeError as exc:
            if raw in ("missing value", ""):
                raise ToolDenied(
                    f"{browser.app} didn't run Setshine's page action.", action=browser.js_setting
                ) from exc
            raise ToolExecutionFailed(f"{browser.app} returned something unexpected.") from exc
        if not isinstance(reply, dict) or not reply.get("ok"):
            error = str((reply or {}).get("error", ""))
            known = _PAGE_ERRORS.get(error)
            if known is not None:
                raise type(known)(known.title, action=known.action)
            raise ToolExecutionFailed("The page action didn't work.", reason=error[:120] or None)
        return reply.get("data")

    async def navigate(self, url: str, *, timeout_s: float = 15.0) -> None:
        browser = self.browser
        result = await run_command(
            [*_script(_NAVIGATE[browser.kind], browser), url], timeout_s=timeout_s
        )
        if result.returncode != 0:
            raise _apple_event_error(result.stderr, browser)

# pyright: reportAttributeAccessIssue=false, reportMissingImports=false
"""Installed applications and the tools that open or inspect them.

The catalog reads each app bundle's Info.plist (``plistlib``, no code runs)
from the standard Applications folders. The model can only name apps that are
installed *and* on the allow-list; the bundle identifier — never the model's
text — is what reaches ``open -b``.
"""

from __future__ import annotations

import logging
import plistlib
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pydantic import Field

from setshine.core.errors import ToolDenied, ToolExecutionFailed, ToolValidationError
from setshine.tools.base import ActionDescription, Tool, ToolArgs, ToolContext, ToolResult
from setshine.tools.runner import run_command

log = logging.getLogger(__name__)

SEARCH_DIRS = (
    Path("/Applications"),
    Path("/Applications/Utilities"),
    Path("/System/Applications"),
    Path("/System/Applications/Utilities"),
    Path.home() / "Applications",
)

# Everyday apps that are safe to open on request. Users can replace this list.
DEFAULT_ALLOWED = frozenset(
    {
        "com.microsoft.VSCode",
        "com.todesktop.230313mzl4w4u92",
        "dev.zed.Zed",
        "com.apple.dt.Xcode",
        "com.apple.Safari",
        "com.google.Chrome",
        "org.mozilla.firefox",
        "company.thebrowser.Browser",
        "com.brave.Browser",
        "com.microsoft.edgemac",
        "com.apple.Notes",
        "com.apple.iCal",
        "com.apple.reminders",
        "com.apple.Music",
        "com.spotify.client",
        "com.apple.mail",
        "com.apple.finder",
        "com.apple.Terminal",
        "com.googlecode.iterm2",
        "com.mitchellh.ghostty",
        "com.apple.systempreferences",
        "com.apple.Preview",
        "com.apple.TextEdit",
        "com.apple.calculator",
        "com.apple.Photos",
        "com.apple.FaceTime",
        "com.apple.MobileSMS",
        "com.apple.Maps",
        "com.apple.weather",
        "com.apple.clock",
        "com.apple.AppStore",
        "com.apple.ActivityMonitor",
        "com.apple.iWork.Pages",
        "com.apple.iWork.Numbers",
        "com.apple.iWork.Keynote",
        "com.tinyspeck.slackmacgap",
        "com.hnc.Discord",
        "us.zoom.xos",
        "com.microsoft.teams2",
        "notion.id",
        "com.figma.Desktop",
        "md.obsidian",
        "com.openai.chat",
        "com.anthropic.claudefordesktop",
        "com.apple.podcasts",
        "com.apple.Stocks",
        "com.apple.VoiceMemos",
        "com.apple.shortcuts",
        "com.postmanlabs.mac",
        "com.docker.docker",
        "com.apple.TV",
        "com.apple.news",
        "com.apple.freeform",
    }
)

ALIASES = {
    "com.microsoft.VSCode": ("vs code", "vscode", "code", "visual studio code"),
    "com.todesktop.230313mzl4w4u92": ("cursor",),
    "com.apple.iCal": ("calendar",),
    "com.apple.systempreferences": ("system settings", "settings", "system preferences"),
    "com.apple.MobileSMS": ("messages", "imessage"),
    "com.google.Chrome": ("chrome", "google chrome"),
    "com.apple.Terminal": ("terminal",),
    "com.googlecode.iterm2": ("iterm", "iterm2"),
    "com.apple.mail": ("mail", "apple mail"),
    "com.tinyspeck.slackmacgap": ("slack",),
    "us.zoom.xos": ("zoom",),
    "com.anthropic.claudefordesktop": ("claude",),
    "com.openai.chat": ("chatgpt",),
}

_BUNDLE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9.\-]{2,154}$")


def _norm(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower())


@dataclass(frozen=True)
class AppEntry:
    bundle_id: str
    name: str
    path: str


class AppCatalog:
    def __init__(self, search_dirs: tuple[Path, ...] = SEARCH_DIRS) -> None:
        self._dirs = search_dirs
        self._apps: dict[str, AppEntry] | None = None

    def refresh(self) -> None:
        apps: dict[str, AppEntry] = {}
        for directory in self._dirs:
            if not directory.is_dir():
                continue
            for bundle in sorted(directory.glob("*.app")):
                entry = _read_bundle(bundle)
                if entry and entry.bundle_id not in apps:
                    apps[entry.bundle_id] = entry
        self._apps = apps

    @property
    def apps(self) -> dict[str, AppEntry]:
        if self._apps is None:
            self.refresh()
        assert self._apps is not None
        return self._apps

    def allowed(self, configured: list[str]) -> list[AppEntry]:
        allow = set(configured) if configured else DEFAULT_ALLOWED
        return sorted((a for a in self.apps.values() if a.bundle_id in allow), key=lambda a: a.name)

    def resolve(self, name: str, configured: list[str]) -> AppEntry | None:
        """Match a requested name to an allowed app, or None."""
        wanted = _norm(name)
        if not wanted:
            return None
        for app in self.allowed(configured):
            if wanted == _norm(app.name) or wanted == _norm(app.bundle_id):
                return app
            if any(wanted == _norm(alias) for alias in ALIASES.get(app.bundle_id, ())):
                return app
        return None

    def find_installed(self, name: str) -> AppEntry | None:
        wanted = _norm(name)
        for app in self.apps.values():
            if wanted == _norm(app.name):
                return app
        return None


def _read_bundle(bundle: Path) -> AppEntry | None:
    plist_path = bundle / "Contents" / "Info.plist"
    try:
        with plist_path.open("rb") as fh:
            info = plistlib.load(fh)
    except (OSError, plistlib.InvalidFileException, ValueError):
        return None
    bundle_id = info.get("CFBundleIdentifier")
    if not isinstance(bundle_id, str) or not _BUNDLE_ID.match(bundle_id):
        return None
    name = info.get("CFBundleDisplayName") or info.get("CFBundleName") or bundle.stem
    if not isinstance(name, str):
        name = bundle.stem
    # The folder name is what people see in Finder and say aloud.
    name = bundle.stem if len(bundle.stem) >= len(name) else name
    return AppEntry(bundle_id, name.strip()[:80], str(bundle))


class AppArgs(ToolArgs):
    app: str = Field(min_length=1, max_length=80, description="The application's name.")


def _app_parameters(tool: Tool, ctx: ToolContext) -> dict[str, Any]:
    names = [a.name for a in ctx.apps.allowed(ctx.settings.tools.allowed_apps)]
    schema = tool.args_model.model_json_schema()
    schema.pop("title", None)
    prop = schema["properties"]["app"]
    prop.pop("title", None)
    prop["enum"] = names
    prop["description"] = "One of the user's allowed applications."
    return schema


def _resolve(args: AppArgs, ctx: ToolContext) -> Any:
    app = ctx.apps.resolve(args.app, ctx.settings.tools.allowed_apps)
    if app is not None:
        return app
    installed = ctx.apps.find_installed(args.app)
    if installed is not None:
        raise ToolDenied(
            f"{installed.name} isn't on your allowed apps list.",
            action="Add it in Automation › Allowed apps.",
            action_id="open_automation",
        )
    raise ToolValidationError(f"Setshine couldn't find an app called “{args.app[:40]}”.")


class OpenApplication(Tool):
    name = "open_application"
    label = "Open apps"
    controls = "opening an app"
    description = "Open or bring to the front one of the user's allowed applications on this Mac."
    args_model = AppArgs
    timeout_s = 10.0

    def parameters(self, ctx: ToolContext) -> dict[str, Any]:
        return _app_parameters(self, ctx)

    def available(self, ctx: ToolContext) -> bool:
        return bool(ctx.apps.allowed(ctx.settings.tools.allowed_apps))

    def check(self, args: AppArgs, ctx: ToolContext) -> None:
        _resolve(args, ctx)

    def target(self, args: AppArgs) -> str | None:
        return args.app

    def remember_key(self, args: AppArgs, ctx: ToolContext) -> str | None:
        return f"app:{_resolve(args, ctx).bundle_id}"

    def remember_label(self, args: AppArgs, ctx: ToolContext) -> str | None:
        return _resolve(args, ctx).name

    def describe(self, args: AppArgs, ctx: ToolContext) -> ActionDescription:
        app = _resolve(args, ctx)
        return ActionDescription(
            "Open application", app.name, f"You asked Setshine to open {app.name}."
        )

    async def run(self, args: AppArgs, ctx: ToolContext) -> ToolResult:
        app = _resolve(args, ctx)
        result = await run_command(["/usr/bin/open", "-b", app.bundle_id], timeout_s=self.timeout_s)
        if result.returncode != 0:
            raise ToolExecutionFailed(f"{app.name} didn't open.", reason="macOS reported an error.")
        return ToolResult(f"Opened {app.name}", {"opened": app.name})


class ApplicationStatus(Tool):
    name = "application_status"
    label = "App status"
    description = "Check whether one of the user's allowed applications is running or in front."
    args_model = AppArgs
    timeout_s = 5.0

    def parameters(self, ctx: ToolContext) -> dict[str, Any]:
        return _app_parameters(self, ctx)

    def check(self, args: AppArgs, ctx: ToolContext) -> None:
        _resolve(args, ctx)

    def target(self, args: AppArgs) -> str | None:
        return args.app

    def describe(self, args: AppArgs, ctx: ToolContext) -> ActionDescription:
        app = _resolve(args, ctx)
        return ActionDescription("Check application", app.name, f"See whether {app.name} is open.")

    async def run(self, args: AppArgs, ctx: ToolContext) -> ToolResult:
        app = _resolve(args, ctx)
        running, frontmost = _running_state(app.bundle_id)
        state = "in front" if frontmost else "running" if running else "not running"
        return ToolResult(
            f"{app.name} is {state}", {"app": app.name, "running": running, "frontmost": frontmost}
        )


def _running_state(bundle_id: str) -> tuple[bool, bool]:
    try:
        from AppKit import NSWorkspace  # pyright: ignore[reportMissingImports]
    except ImportError as exc:
        raise ToolExecutionFailed("App status isn't available on this system.") from exc
    workspace = NSWorkspace.sharedWorkspace()
    running = any(a.bundleIdentifier() == bundle_id for a in workspace.runningApplications())
    front = workspace.frontmostApplication()
    return running, bool(front and front.bundleIdentifier() == bundle_id)

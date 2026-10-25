"""System actions: open a web link, set the output volume, run a Shortcut."""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlsplit

from pydantic import Field, field_validator

from setshine.core.errors import ToolDenied, ToolExecutionFailed
from setshine.tools.base import (
    ActionDescription,
    Tool,
    ToolArgs,
    ToolContext,
    ToolResult,
    site_of,
    web_allowed,
)
from setshine.tools.runner import run_command

_HOST = re.compile(r"^(?=.{1,253}$)([a-z0-9](?:[a-z0-9\-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$")


class UrlArgs(ToolArgs):
    url: str = Field(
        min_length=8, max_length=2048, description="An https:// or http:// web address."
    )

    @field_validator("url")
    @classmethod
    def _web_only(cls, value: str) -> str:
        if any(ord(c) < 33 or ord(c) == 127 for c in value):
            raise ValueError("URL contains spaces or control characters")
        parts = urlsplit(value)
        if parts.scheme not in ("https", "http"):
            raise ValueError("only http and https links can be opened")
        if parts.username or parts.password:
            raise ValueError("links with embedded credentials aren't allowed")
        host = (parts.hostname or "").lower()
        if not _HOST.match(host):
            raise ValueError("the link must use a public domain name")
        return value


def domain(url: str) -> str:
    return (urlsplit(url).hostname or "").lower()


class OpenUrl(Tool):
    name = "open_url"
    label = "Open web links"
    controls = "opening a web page"
    description = "Open a web page in the user's default browser."
    args_model = UrlArgs
    timeout_s = 10.0

    def target(self, args: UrlArgs) -> str | None:
        return domain(args.url)  # never the path or query, which can hold private text

    def remember_key(self, args: UrlArgs, ctx: ToolContext) -> str | None:
        return f"web:{site_of(domain(args.url))}"

    def remember_label(self, args: UrlArgs, ctx: ToolContext) -> str | None:
        return site_of(domain(args.url))

    def always_allowed(self, args: UrlArgs, ctx: ToolContext) -> bool:
        return web_allowed(domain(args.url), ctx)

    def describe(self, args: UrlArgs, ctx: ToolContext) -> ActionDescription:
        url = args.url if len(args.url) <= 160 else args.url[:157] + "…"
        return ActionDescription(
            "Open web page", site_of(domain(args.url)), f"This opens {url} in your browser."
        )

    async def run(self, args: UrlArgs, ctx: ToolContext) -> ToolResult:
        result = await run_command(["/usr/bin/open", args.url], timeout_s=self.timeout_s)
        if result.returncode != 0:
            raise ToolExecutionFailed("The page didn't open.")
        return ToolResult(f"Opened a page on {domain(args.url)}", {"opened": domain(args.url)})


class VolumeArgs(ToolArgs):
    level: int = Field(ge=0, le=100, description="Output volume from 0 (silent) to 100.")


# The level is passed as a script argument, never spliced into the script text.
_VOLUME_SCRIPT = [
    "-e",
    "on run argv",
    "-e",
    "set volume output volume (item 1 of argv as integer)",
    "-e",
    "end run",
]


class SetVolume(Tool):
    name = "set_volume"
    label = "Volume"
    controls = "changing the volume"
    description = "Set the Mac's output volume."
    args_model = VolumeArgs
    timeout_s = 5.0

    def is_sensitive(self, args: VolumeArgs, ctx: ToolContext) -> bool:
        return args.level >= 90

    def target(self, args: VolumeArgs) -> str | None:
        return f"{args.level}%"

    def describe(self, args: VolumeArgs, ctx: ToolContext) -> ActionDescription:
        return ActionDescription(
            "Set volume",
            f"{args.level}%",
            "Changes the output volume.",
            sensitive=args.level >= 90,
        )

    async def run(self, args: VolumeArgs, ctx: ToolContext) -> ToolResult:
        result = await run_command(
            ["/usr/bin/osascript", *_VOLUME_SCRIPT, str(args.level)], timeout_s=self.timeout_s
        )
        if result.returncode != 0:
            raise ToolExecutionFailed("The volume didn't change.")
        return ToolResult(f"Volume set to {args.level}%", {"level": args.level})


class ShortcutArgs(ToolArgs):
    name: str = Field(min_length=1, max_length=120, description="The Shortcut's exact name.")


class RunShortcut(Tool):
    name = "run_shortcut"
    label = "Run Shortcuts"
    controls = "running a Shortcut"
    description = "Run one of the user's approved macOS Shortcuts by name."
    args_model = ShortcutArgs
    timeout_s = 30.0

    def available(self, ctx: ToolContext) -> bool:
        return bool(ctx.settings.tools.allowed_shortcuts)

    def parameters(self, ctx: ToolContext) -> dict[str, Any]:
        schema = super().parameters(ctx)
        schema["properties"]["name"]["enum"] = list(ctx.settings.tools.allowed_shortcuts)
        return schema

    def check(self, args: ShortcutArgs, ctx: ToolContext) -> None:
        if args.name not in ctx.settings.tools.allowed_shortcuts:
            raise ToolDenied(
                f"The Shortcut “{args.name[:40]}” isn't approved.",
                action="Approve it in Automation › Shortcuts.",
                action_id="open_automation",
            )

    def is_sensitive(self, args: ShortcutArgs, ctx: ToolContext) -> bool:
        return True  # a Shortcut can do anything it was built to do

    def target(self, args: ShortcutArgs) -> str | None:
        return args.name

    def describe(self, args: ShortcutArgs, ctx: ToolContext) -> ActionDescription:
        return ActionDescription(
            "Run Shortcut",
            args.name,
            "Shortcuts can change files, send messages or use apps, depending on how they were built.",
            sensitive=True,
        )

    async def run(self, args: ShortcutArgs, ctx: ToolContext) -> ToolResult:
        result = await run_command(
            ["/usr/bin/shortcuts", "run", args.name], timeout_s=self.timeout_s
        )
        if result.returncode != 0:
            raise ToolExecutionFailed(f"The Shortcut “{args.name}” didn't finish.")
        return ToolResult(f"Ran Shortcut {args.name}", {"ran": args.name})

"""Tools that don't touch macOS: the current time, and saving a memory."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import Field

from setshine.core.errors import MemoryDisabled, ToolDenied
from setshine.memory.service import sensitivity
from setshine.tools.base import ActionDescription, Tool, ToolArgs, ToolContext, ToolResult


class NoArgs(ToolArgs):
    pass


class GetCurrentTime(Tool):
    name = "get_current_time"
    label = "Time and date"
    description = "Get the current local date, time and time zone."
    args_model = NoArgs
    timeout_s = 2.0

    def describe(self, args: NoArgs, ctx: ToolContext) -> ActionDescription:
        return ActionDescription("Read the clock", "Date and time", "Reads the Mac's clock.")

    async def run(self, args: NoArgs, ctx: ToolContext) -> ToolResult:
        now = datetime.now().astimezone()
        hour = now.strftime("%I").lstrip("0") or "12"
        return ToolResult(
            "Read the date and time",
            {
                "iso": now.isoformat(timespec="minutes"),
                "date": now.strftime("%A, %d %B %Y"),
                "time": f"{hour}:{now.strftime('%M %p')}",
                "timezone": now.tzname() or "",
            },
        )


class RememberArgs(ToolArgs):
    fact: str = Field(
        min_length=3,
        max_length=300,
        description="One short fact or preference, written about the user in third person.",
    )
    kind: Literal["about", "preference", "person", "project", "other"] = "other"


class Remember(Tool):
    name = "remember"
    label = "Save memories"
    description = (
        "Ask the user to save one long-term memory. Use only when the user explicitly asks you "
        "to remember something. The user must approve every memory."
    )
    args_model = RememberArgs
    always_confirm = True
    timeout_s = 3.0

    def available(self, ctx: ToolContext) -> bool:
        return ctx.memory is not None and ctx.memory.enabled

    def check(self, args: RememberArgs, ctx: ToolContext) -> None:
        if ctx.memory is None or not ctx.memory.enabled:
            raise ToolDenied("Long-term memory is off.", action="Turn it on in Memory.")

    def is_sensitive(self, args: RememberArgs, ctx: ToolContext) -> bool:
        return sensitivity(args.fact) is not None

    def target(self, args: RememberArgs) -> str | None:
        return args.kind  # not the fact itself

    def describe(self, args: RememberArgs, ctx: ToolContext) -> ActionDescription:
        return ActionDescription(
            "Remember",
            args.fact,
            "Saved on this Mac. Setshine uses memories to personalise replies, and you can "
            "edit or delete them in Memory.",
            sensitive=sensitivity(args.fact) is not None,
            warning=sensitivity(args.fact),
        )

    async def run(self, args: RememberArgs, ctx: ToolContext) -> ToolResult:
        if ctx.memory is None:
            raise MemoryDisabled("Long-term memory is off.")
        ctx.memory.add(
            args.fact, args.kind, source=ctx.conversation_id, source_title=ctx.conversation_title
        )
        return ToolResult("Saved a memory", {"saved": True})

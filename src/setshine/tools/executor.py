"""Tool registry and execution lifecycle.

MODEL_REQUEST → VALIDATION → PREPARE → POLICY_CHECK → OPTIONAL_CONFIRMATION
→ EXECUTION → RESULT_VALIDATION → USER_FEEDBACK

Every step is enforced here, in code, regardless of what the model says. Tool
results go back to the model as JSON data, never as instructions. Each call
is recorded in the audit log by tool, target and status only.

Confirmation:
- "always" rule: ask, unless you chose *Always allow* for that app or website
  (stored in settings, revocable in Automation) or already approved the same
  website earlier in this reply.
- sensitive actions (hard to undo) always ask and can't be always-allowed.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import time
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

from pydantic import ValidationError

from setshine.config.settings import Settings
from setshine.core.errors import (
    SetshineError,
    ToolDenied,
    ToolExecutionFailed,
    ToolTimeout,
    ToolValidationError,
)
from setshine.core.events import EventBus
from setshine.core.types import ToolCall, ToolSpec
from setshine.memory.service import MemoryService
from setshine.observability.metrics import Metrics
from setshine.persistence.database import utcnow
from setshine.persistence.repositories import ToolAuditRepository
from setshine.tools.base import (
    ActivityStatus,
    ConfirmationDecision,
    ConfirmationRequest,
    ConfirmFn,
    Tool,
    ToolContext,
    ToolOutcome,
    ToolResult,
)
from setshine.tools.builtin import GetCurrentTime, Remember
from setshine.tools.macos.applications import AppCatalog, ApplicationStatus, OpenApplication
from setshine.tools.macos.system import OpenUrl, RunShortcut, SetVolume

log = logging.getLogger(__name__)

MAX_RESULT_CHARS = 4000
# Browser tasks take many small steps (read, click, type, read again…).
MAX_CALLS_PER_TURN = 24

AllowAlways = Callable[[str], Awaitable[None]]


def default_tools() -> list[Tool]:
    from setshine.tools.browser.tools import browser_tools
    from setshine.tools.macos.controls import control_tools

    return [
        GetCurrentTime(),
        OpenApplication(),
        ApplicationStatus(),
        OpenUrl(),
        SetVolume(),
        RunShortcut(),
        Remember(),
        *control_tools(),
        *browser_tools(),
    ]


def policy_name(tool: Tool) -> str:
    """The settings key for a tool; related tools (the browser) share one."""
    return getattr(tool, "policy_group", None) or tool.name


@dataclass
class _TurnLedger:
    executed: dict[str, ToolOutcome] = field(default_factory=dict)
    grants: set[str] = field(default_factory=set)
    calls: int = 0


class ToolExecutor:
    def __init__(
        self,
        *,
        settings: Callable[[], Settings],
        apps: AppCatalog,
        memory: MemoryService | None,
        audit: ToolAuditRepository | None,
        bus: EventBus,
        metrics: Metrics,
        tools: list[Tool] | None = None,
        confirmation_timeout_s: float = 120.0,
        allow_always: AllowAlways | None = None,
    ) -> None:
        self._settings = settings
        self._apps = apps
        self._memory = memory
        self._audit = audit
        self._bus = bus
        self._metrics = metrics
        self._tools = {t.name: t for t in (tools if tools is not None else default_tools())}
        self._confirm_timeout = confirmation_timeout_s
        self._allow_always = allow_always
        self._ledgers: dict[str, _TurnLedger] = {}
        self._activity_turns: dict[str, str] = {}
        self._activity_tools: dict[str, Tool | None] = {}

    @property
    def tools(self) -> dict[str, Tool]:
        return self._tools

    def context(self, conversation_id: str | None = None, title: str | None = None) -> ToolContext:
        return ToolContext(self._settings(), self._apps, self._memory, conversation_id, title)

    def enabled(self, tool: Tool | str) -> bool:
        name = tool if isinstance(tool, str) else policy_name(tool)
        return bool(self._settings().tools.enabled.get(name, False))

    def specs(self, ctx: ToolContext | None = None) -> list[ToolSpec]:
        ctx = ctx or self.context()
        out = []
        for tool in self._tools.values():
            if self.enabled(tool) and tool.available(ctx):
                out.append(ToolSpec(tool.name, tool.description, tool.parameters(ctx)))
        return out

    def end_turn(self, turn_id: str) -> None:
        self._ledgers.pop(turn_id, None)
        ended = [k for k, v in self._activity_turns.items() if v == turn_id]
        for k in ended:
            self._activity_turns.pop(k, None)
            self._activity_tools.pop(k, None)

    async def execute(
        self, call: ToolCall, *, turn_id: str, confirm: ConfirmFn, ctx: ToolContext | None = None
    ) -> ToolOutcome:
        ctx = ctx or self.context()
        ledger = self._ledgers.setdefault(turn_id, _TurnLedger())
        activity_id = f"act_{uuid.uuid4().hex[:12]}"
        tool = self._tools.get(call.name)
        self._activity_tools[activity_id] = tool
        label = tool.label if tool else call.name
        self._activity(activity_id, label, None, "proposed", turn_id=turn_id)

        # A retried or repeated call with identical arguments in the same turn
        # returns the earlier outcome instead of acting twice.
        key = _call_key(call)
        if key in ledger.executed and not (tool and tool.repeatable):
            previous = ledger.executed[key]
            self._activity(activity_id, label, None, previous.status, "Already done in this reply")
            return ToolOutcome(call.id, call.name, previous.status, previous.content)
        ledger.calls += 1
        if ledger.calls > MAX_CALLS_PER_TURN:
            return self._refuse(
                call,
                activity_id,
                label,
                "too_many_calls",
                "Too many actions in one reply.",
                turn_id,
            )

        # VALIDATION
        if tool is None:
            return self._refuse(
                call, activity_id, label, "unknown_tool", "That action doesn't exist.", turn_id
            )
        try:
            args = tool.args_model.model_validate(call.arguments)
        except ValidationError as exc:
            first = exc.errors()[0]
            detail = f"{'.'.join(str(p) for p in first['loc']) or 'arguments'}: {first['msg']}"
            return self._refuse(call, activity_id, label, "invalid_arguments", detail, turn_id)

        if not self.enabled(tool):
            return self._refuse(
                call, activity_id, label, "tool_disabled",
                f"{tool.label} is turned off in Automation.", turn_id,
            )  # fmt: skip

        # PREPARE + POLICY_CHECK
        try:
            await asyncio.wait_for(tool.prepare(args, ctx), tool.timeout_s + 1.0)
            target = tool.target(args)
            tool.check(args, ctx)
            description = tool.describe(args, ctx)
        except (ToolDenied, ToolValidationError, ToolExecutionFailed) as exc:
            return self._refuse(
                call, activity_id, label, exc.code, _say(exc), turn_id, target=tool.target(args)
            )
        except TimeoutError:
            return self._refuse(
                call, activity_id, label, "tool_timeout", "The app didn't respond in time.", turn_id
            )

        # OPTIONAL_CONFIRMATION
        s = self._settings()
        sensitive = tool.is_sensitive(args, ctx) or description.sensitive
        rule = s.tools.confirmation.get(policy_name(tool), "sensitive")
        always_key = tool.remember_key(args, ctx)
        grant_key = tool.turn_grant_key(args, ctx)
        allowed_always = tool.always_allowed(args, ctx)
        granted = grant_key is not None and grant_key in ledger.grants
        needs_confirmation = (
            tool.always_confirm
            or sensitive
            or (rule == "always" and not allowed_always and not granted)
        )
        if needs_confirmation:
            self._activity(activity_id, label, target, "awaiting")
            can_remember = always_key is not None and not sensitive and not tool.always_confirm
            request = ConfirmationRequest(
                id=activity_id,
                tool=tool.name,
                action=description.action,
                target=description.target,
                explanation=description.explanation,
                sensitive=sensitive,
                warning=description.warning,
                system_permission=tool.system_permission,
                can_remember=can_remember,
                remember_label=tool.remember_label(args, ctx) if can_remember else None,
            )
            try:
                decision = await asyncio.wait_for(confirm(request), self._confirm_timeout)
            except TimeoutError:
                decision = ConfirmationDecision(False)
            if not decision.approved:
                outcome = self._finish(
                    call, activity_id, label, target, "declined",
                    {"status": "declined", "message": "The user declined this action."},
                    turn_id, None, 0.0,
                )  # fmt: skip
                ledger.executed[key] = outcome
                return outcome
            if grant_key is not None and not sensitive:
                ledger.grants.add(grant_key)
            if decision.remember and can_remember and always_key and self._allow_always:
                await self._allow_always(always_key)

        # EXECUTION
        self._activity(activity_id, label, target, "running")
        started = time.monotonic()
        try:
            result = await asyncio.wait_for(tool.run(args, ctx), tool.timeout_s + 1.0)
        except TimeoutError:
            exc_t = ToolTimeout("The action took too long and was stopped.")
            return self._failed(
                call, activity_id, label, target, exc_t, turn_id, started, ledger, key
            )
        except SetshineError as exc:
            return self._failed(
                call, activity_id, label, target, exc, turn_id, started, ledger, key
            )
        except asyncio.CancelledError:
            self._activity(activity_id, label, target, "failed", "Stopped")
            raise
        except Exception as exc:
            log.exception("tool %s crashed", tool.name)
            err = SetshineError("The action failed unexpectedly.", code="tool_crashed")
            err.__cause__ = exc
            return self._failed(
                call, activity_id, label, target, err, turn_id, started, ledger, key
            )

        # RESULT_VALIDATION
        if not isinstance(result, ToolResult):
            err = SetshineError("The action returned an invalid result.", code="tool_bad_result")
            return self._failed(
                call, activity_id, label, target, err, turn_id, started, ledger, key
            )
        content = {"status": "succeeded", "result": result.data}
        outcome = self._finish(
            call, activity_id, label, target, "succeeded", content, turn_id, None, started,
            summary=result.summary, limit=getattr(tool, "max_result_chars", MAX_RESULT_CHARS),
        )  # fmt: skip
        ledger.executed[key] = outcome
        return outcome

    # ------------------------------------------------------------ helpers

    def _refuse(
        self,
        call: ToolCall,
        activity_id: str,
        label: str,
        code: str,
        message: str,
        turn_id: str,
        *,
        target: str | None = None,
    ) -> ToolOutcome:
        content = {"status": "failed", "error": message}
        return self._finish(
            call, activity_id, label, target, "failed", content, turn_id, code, 0.0, summary=message
        )

    def _failed(
        self,
        call: ToolCall,
        activity_id: str,
        label: str,
        target: str | None,
        exc: SetshineError,
        turn_id: str,
        started: float,
        ledger: _TurnLedger,
        key: str,
    ) -> ToolOutcome:
        content = {"status": "failed", "error": _say(exc)}
        outcome = self._finish(
            call, activity_id, label, target, "failed", content, turn_id, exc.code, started,
            summary=exc.title,
        )  # fmt: skip
        ledger.executed[key] = outcome
        return outcome

    def _finish(
        self,
        call: ToolCall,
        activity_id: str,
        label: str,
        target: str | None,
        status: ActivityStatus,
        content: dict[str, Any],
        turn_id: str,
        error_code: str | None,
        started: float,
        *,
        summary: str | None = None,
        limit: int = MAX_RESULT_CHARS,
    ) -> ToolOutcome:
        duration = (time.monotonic() - started) * 1000.0 if started else None
        if duration is not None:
            self._metrics.record("tool_duration", duration)
        self._activity(
            activity_id, label, target, status, summary if status != "declined" else None
        )
        if self._audit is not None:
            try:
                self._audit.record(
                    {
                        "id": activity_id,
                        "turn_id": turn_id,
                        "tool": call.name,
                        "tool_version": self._tools[call.name].version
                        if call.name in self._tools
                        else "-",
                        "target": (target or "")[:120] or None,
                        "status": status,
                        "error_code": error_code,
                        "started_at": utcnow(),
                        "duration_ms": duration,
                    }
                )
            except Exception:
                log.exception("audit write failed")
        text = json.dumps(content, ensure_ascii=False)
        if len(text) > limit:
            text = json.dumps({"status": status, "note": "result truncated"})
        return ToolOutcome(call.id, call.name, status, text)

    def _activity(
        self,
        activity_id: str,
        label: str,
        target: str | None,
        status: ActivityStatus,
        detail: str | None = None,
        *,
        turn_id: str | None = None,
    ) -> None:
        if turn_id is not None:
            self._activity_turns[activity_id] = turn_id
        tool = self._activity_tools.get(activity_id)
        self._bus.publish(
            "tool_activity",
            turnId=self._activity_turns.get(activity_id),
            id=activity_id,
            tool=tool.name if tool else None,
            controls=tool.controls if tool else None,
            action=label,
            target=target,
            status=status,
            detail=detail,
            time=time.strftime("%H:%M"),
        )


def _say(exc: SetshineError) -> str:
    """Error text for the model: what happened plus what the user can do."""
    return " ".join(p for p in (exc.title, exc.reason, exc.action) if p)


def _call_key(call: ToolCall) -> str:
    blob = json.dumps({"n": call.name, "a": call.arguments}, sort_keys=True, default=str)
    return hashlib.sha256(blob.encode()).hexdigest()

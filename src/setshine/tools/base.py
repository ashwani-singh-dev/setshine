"""The contract every Setshine tool implements.

A tool declares its name, version, typed input model, whether an action is
sensitive, the macOS permission it needs, a timeout, and how to describe the
action for a confirmation dialog. The executor owns the lifecycle; tools only
validate and run.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, ClassVar, Literal

from pydantic import BaseModel, ConfigDict

if TYPE_CHECKING:
    from setshine.config.settings import Settings
    from setshine.memory.service import MemoryService
    from setshine.tools.macos.applications import AppCatalog


class ToolArgs(BaseModel):
    """Base for tool inputs: unknown fields are rejected, strings are stripped."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, frozen=True)


@dataclass(frozen=True)
class ToolContext:
    settings: Settings
    apps: AppCatalog
    memory: MemoryService | None
    conversation_id: str | None = None
    conversation_title: str | None = None


@dataclass(frozen=True)
class ActionDescription:
    """What the confirmation dialog shows."""

    action: str  # "Open application"
    target: str  # "Visual Studio Code"
    explanation: str
    sensitive: bool = False
    warning: str | None = None


@dataclass(frozen=True)
class ToolResult:
    """What the tool reports back. ``data`` goes to the model as JSON."""

    summary: str  # one non-sensitive line for the activity timeline
    data: dict[str, Any] = field(default_factory=dict)


class Tool:
    name: ClassVar[str]
    version: ClassVar[str] = "1"
    description: ClassVar[str]
    args_model: ClassVar[type[ToolArgs]]
    timeout_s: ClassVar[float] = 10.0
    # Confirm on every call regardless of user rules (e.g. saving a memory).
    always_confirm: ClassVar[bool] = False
    # macOS permission the action needs, shown read-only in the UI.
    system_permission: ClassVar[str | None] = None
    label: ClassVar[str] = ""
    # Calls with identical arguments may run again in one reply (e.g. reading a
    # page that has changed). Otherwise a repeat returns the first outcome.
    repeatable: ClassVar[bool] = False
    # Shown as "Setshine is …" in the on-screen indicator while the tool runs;
    # None for tools that don't act on the Mac (time, memory).
    controls: ClassVar[str | None] = None

    async def prepare(self, args: Any, ctx: ToolContext) -> None:
        """Gather what policy needs before asking (e.g. which website is open)."""

    def remember_key(self, args: Any, ctx: ToolContext) -> str | None:
        """Key for a persistent "Always allow" (``app:<bundle>``, ``web:<domain>``)."""
        return None

    def remember_label(self, args: Any, ctx: ToolContext) -> str | None:
        """What "Always allow for …" names in the dialog."""
        return None

    def turn_grant_key(self, args: Any, ctx: ToolContext) -> str | None:
        """Approving one call grants the rest of this reply for the same key."""
        return None

    def always_allowed(self, args: Any, ctx: ToolContext) -> bool:
        key = self.remember_key(args, ctx)
        return key is not None and key in ctx.settings.tools.always_allow

    def parameters(self, ctx: ToolContext) -> dict[str, Any]:
        """JSON Schema offered to the model; may narrow choices to an allow-list."""
        schema = self.args_model.model_json_schema()
        schema.pop("title", None)
        for prop in schema.get("properties", {}).values():
            prop.pop("title", None)
        return schema

    def available(self, ctx: ToolContext) -> bool:
        return True

    def check(self, args: Any, ctx: ToolContext) -> None:
        """Policy check beyond the schema; raise ToolDenied or ToolValidationError."""

    def is_sensitive(self, args: Any, ctx: ToolContext) -> bool:
        return False

    def describe(self, args: Any, ctx: ToolContext) -> ActionDescription:
        raise NotImplementedError

    def target(self, args: Any) -> str | None:
        """Non-sensitive target for the audit log."""
        return None

    async def run(self, args: Any, ctx: ToolContext) -> ToolResult:
        raise NotImplementedError


def web_allowed(domain: str, ctx: ToolContext) -> bool:
    """True if you chose Always allow for this site (or a parent domain), or listed it as trusted."""
    t = ctx.settings.tools
    trusted = {e[4:] for e in t.always_allow if e.startswith("web:")} | set(t.allowed_url_domains)
    return any(domain == d or ("." in d and domain.endswith("." + d)) for d in trusted)


def site_of(domain: str) -> str:
    """The site an Always-allow choice covers: drop a leading "www."."""
    return domain[4:] if domain.startswith("www.") else domain


ActivityStatus = Literal["proposed", "awaiting", "running", "succeeded", "failed", "declined"]


@dataclass(frozen=True)
class ConfirmationRequest:
    id: str
    tool: str
    action: str
    target: str
    explanation: str
    sensitive: bool
    warning: str | None
    system_permission: str | None
    can_remember: bool
    remember_label: str | None = None


@dataclass(frozen=True)
class ConfirmationDecision:
    approved: bool
    remember: bool = False


ConfirmFn = Callable[[ConfirmationRequest], Awaitable[ConfirmationDecision]]


@dataclass(frozen=True)
class ToolOutcome:
    call_id: str
    tool: str
    status: ActivityStatus
    content: str  # JSON handed back to the model as untrusted data

"""Context-window budgeting.

Chooses which past messages fit the model's context, keeping the newest turns
intact and never splitting a tool call from its results. Token counts are
estimates (no provider tokenizer is loaded); the estimate is deliberately
conservative for non-Latin scripts such as Devanagari.
"""

from __future__ import annotations

from dataclasses import dataclass

from setshine.core.types import ChatMessage

MESSAGE_OVERHEAD_TOKENS = 6


def estimate_tokens(text: str) -> int:
    ascii_chars = sum(1 for ch in text if ord(ch) < 128)
    other = len(text) - ascii_chars
    return int(ascii_chars / 3.6 + other / 1.3) + 1


def message_tokens(message: ChatMessage) -> int:
    tokens = estimate_tokens(message.content) + MESSAGE_OVERHEAD_TOKENS
    for call in message.tool_calls:
        tokens += estimate_tokens(call.name) + estimate_tokens(str(call.arguments))
    return tokens


@dataclass(frozen=True)
class ContextWindow:
    messages: tuple[ChatMessage, ...]
    dropped: int  # how many older history messages didn't fit
    estimated_tokens: int


def _group(history: list[ChatMessage]) -> list[list[ChatMessage]]:
    """Group an assistant tool-call message with the tool results that follow it."""
    groups: list[list[ChatMessage]] = []
    for msg in history:
        if (
            msg.role == "tool"
            and groups
            and (groups[-1][0].tool_calls or groups[-1][-1].role == "tool")
        ):
            groups[-1].append(msg)
        else:
            groups.append([msg])
    return groups


def build_window(
    *,
    system: str,
    history: list[ChatMessage],
    latest: ChatMessage,
    context_tokens: int,
    reserve_output_tokens: int,
    max_messages: int,
    tools_tokens: int = 0,
) -> ContextWindow:
    """Return ``system`` + as much recent history as fits + ``latest``.

    ``latest`` is always included; if it alone overflows the budget it is
    truncated from the middle with a visible marker rather than dropped.
    """
    system_msg = ChatMessage("system", system)
    budget = context_tokens - reserve_output_tokens - tools_tokens - message_tokens(system_msg)
    latest_cost = message_tokens(latest)
    if latest_cost > budget:
        keep_chars = max(200, int(len(latest.content) * (budget / max(latest_cost, 1)) * 0.9))
        half = keep_chars // 2
        latest = ChatMessage(
            latest.role,
            latest.content[:half]
            + "\n[…middle of a long message omitted to fit…]\n"
            + latest.content[-half:],
        )
        latest_cost = message_tokens(latest)
    remaining = budget - latest_cost

    selected: list[ChatMessage] = []
    count = 0
    groups = _group(history)
    kept_groups = 0
    for group in reversed(groups):
        cost = sum(message_tokens(m) for m in group)
        if cost > remaining or count + len(group) > max_messages:
            break
        selected[0:0] = group
        remaining -= cost
        count += len(group)
        kept_groups += 1
    # A window must not start with orphaned tool results.
    while selected and selected[0].role == "tool":
        selected.pop(0)
    dropped = sum(len(g) for g in groups[: len(groups) - kept_groups])
    total = context_tokens - reserve_output_tokens - tools_tokens - remaining
    return ContextWindow((system_msg, *selected, latest), dropped, max(total, 0))

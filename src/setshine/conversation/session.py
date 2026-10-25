"""Conversation sessions: the messages of one conversation, in order.

A session always lives in memory; it is also written to SQLite when history
is enabled. Turning history off stops new writes immediately.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Literal

from setshine.core.types import ChatMessage, ToolCall
from setshine.persistence.database import utcnow
from setshine.persistence.repositories import ConversationRepository, new_id
from setshine.security.policies import PrivacyGuard

log = logging.getLogger(__name__)

MessageStatus = Literal["done", "truncated", "interrupted", "stopped", "tool_step", "failed"]


@dataclass
class Message:
    id: str
    turn_id: str
    role: Literal["user", "assistant", "tool"]
    content: str
    status: MessageStatus = "done"
    origin: Literal["voice", "text"] = "text"
    provider: str | None = None
    model: str | None = None
    tool_calls: list[dict[str, Any]] | None = None
    tool_call_id: str | None = None
    tool_name: str | None = None
    created_at: str = field(default_factory=utcnow)

    def to_chat(self) -> ChatMessage:
        content = self.content
        if self.role == "assistant" and self.status in ("interrupted", "stopped"):
            content = f"{content} [interrupted by the user]" if content else "[interrupted]"
        calls = tuple(
            ToolCall(c["id"], c["name"], c.get("arguments") or {}, c.get("signature"))
            for c in (self.tool_calls or [])
        )
        return ChatMessage(
            self.role,
            content,
            tool_calls=calls,
            tool_call_id=self.tool_call_id,
            name=self.tool_name,
        )

    def to_row(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "turn_id": self.turn_id,
            "role": self.role,
            "content": self.content,
            "status": self.status,
            "origin": self.origin,
            "provider": self.provider,
            "model": self.model,
            "tool_calls": self.tool_calls,
            "tool_call_id": self.tool_call_id,
            "tool_name": self.tool_name,
            "created_at": self.created_at,
        }


@dataclass
class Session:
    id: str
    mode: str
    title: str = "New conversation"
    created_at: str = field(default_factory=utcnow)
    messages: list[Message] = field(default_factory=list)
    summary: str | None = None
    summary_upto: int = 0
    persisted: bool = False

    def history(self) -> list[Message]:
        """Messages a model should see, oldest first."""
        return [m for m in self.messages if m.status != "failed"]

    def last_user(self) -> Message | None:
        return next((m for m in reversed(self.messages) if m.role == "user"), None)


def _title(text: str) -> str:
    line = " ".join(text.split())
    return line if len(line) <= 60 else line[:57].rstrip() + "…"


class SessionStore:
    def __init__(self, repo: ConversationRepository, guard: PrivacyGuard) -> None:
        self._repo = repo
        self._guard = guard

    def new(self, mode: str) -> Session:
        return Session(id=new_id("conv"), mode=mode)

    def append(self, session: Session, message: Message) -> None:
        session.messages.append(message)
        if message.role == "user" and session.title == "New conversation":
            session.title = _title(message.content)
        if not self._guard.history_enabled:
            return
        try:
            if not session.persisted:
                self._repo.create(session.id, session.title, session.mode)
                session.persisted = True
            self._repo.add_message(session.id, message.to_row())
        except Exception:
            # Losing history must not break the conversation itself.
            log.exception("conversation write failed")

    def remove(self, session: Session, message_id: str) -> None:
        session.messages = [m for m in session.messages if m.id != message_id]
        if session.persisted:
            self._repo.delete_message(message_id)

    def set_summary(self, session: Session, summary: str, upto: int) -> None:
        session.summary, session.summary_upto = summary, upto
        if session.persisted:
            self._repo.update_summary(session.id, summary, upto)

    def set_mode(self, session: Session, mode: str) -> None:
        session.mode = mode
        if session.persisted:
            self._repo.update_mode(session.id, mode)

    def load(self, conversation_id: str) -> Session:
        row = self._repo.get(conversation_id)
        messages = [
            Message(
                id=m["id"],
                turn_id=m["turn_id"],
                role=m["role"],
                content=m["content"],
                status=m["status"],
                origin=m["origin"],
                provider=m["provider"],
                model=m["model"],
                tool_calls=m["tool_calls"],
                tool_call_id=m["tool_call_id"],
                tool_name=m["tool_name"],
                created_at=m["created_at"],
            )
            for m in row["messages"]
        ]
        return Session(
            id=row["id"],
            mode=row["mode"],
            title=row["title"],
            created_at=row["created_at"],
            messages=messages,
            summary=row["summary"],
            summary_upto=row["summary_upto"],
            persisted=True,
        )


def display_turns(session: Session) -> list[dict[str, Any]]:
    """Messages grouped for the UI: one entry per user message and per assistant reply."""
    out: list[dict[str, Any]] = []
    for m in session.messages:
        if m.role == "tool":
            continue
        if m.role == "user":
            out.append(
                {
                    "id": m.id,
                    "turnId": m.turn_id,
                    "role": "user",
                    "text": m.content,
                    "origin": m.origin,
                    "createdAt": m.created_at,
                    "status": m.status,
                }
            )
            continue
        last = out[-1] if out else None
        if last and last["role"] == "assistant" and last["turnId"] == m.turn_id:
            joined = " ".join(p for p in (last["text"], m.content) if p)
            last.update(text=joined, status=m.status, id=m.id)
        else:
            out.append(
                {
                    "id": m.id,
                    "turnId": m.turn_id,
                    "role": "assistant",
                    "text": m.content,
                    "origin": m.origin,
                    "createdAt": m.created_at,
                    "status": m.status,
                    "model": m.model,
                    "provider": m.provider,
                }
            )
    return out

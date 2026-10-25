"""SQLite repositories for conversations, memories and the tool audit log."""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from setshine.core.errors import NotFound
from setshine.persistence.database import Database, fts_query, utcnow

MEMORY_KINDS = ("about", "preference", "person", "project", "other")
MAX_MEMORY_CHARS = 500


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:16]}"


class ConversationRepository:
    def __init__(self, db: Database) -> None:
        self._db = db

    def create(self, conversation_id: str, title: str, mode: str) -> None:
        now = utcnow()
        self._db.execute(
            "INSERT OR IGNORE INTO conversations (id, title, mode, created_at, updated_at)"
            " VALUES (?, ?, ?, ?, ?)",
            (conversation_id, title, mode, now, now),
        )

    def exists(self, conversation_id: str) -> bool:
        return (
            self._db.query_one("SELECT 1 AS x FROM conversations WHERE id = ?", (conversation_id,))
            is not None
        )

    def add_message(self, conversation_id: str, message: dict[str, Any]) -> None:
        with self._db.transaction() as conn:
            row = conn.execute(
                "SELECT COALESCE(MAX(seq), 0) + 1 FROM messages WHERE conversation_id = ?",
                (conversation_id,),
            ).fetchone()
            conn.execute(
                "INSERT INTO messages (id, conversation_id, seq, turn_id, role, content, status,"
                " origin, provider, model, tool_calls, tool_call_id, tool_name, created_at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    message["id"],
                    conversation_id,
                    row[0],
                    message["turn_id"],
                    message["role"],
                    message["content"],
                    message.get("status", "done"),
                    message.get("origin", "text"),
                    message.get("provider"),
                    message.get("model"),
                    json.dumps(message["tool_calls"]) if message.get("tool_calls") else None,
                    message.get("tool_call_id"),
                    message.get("tool_name"),
                    message["created_at"],
                ),
            )
            conn.execute(
                "UPDATE conversations SET updated_at = ? WHERE id = ?", (utcnow(), conversation_id)
            )

    def delete_message(self, message_id: str) -> None:
        self._db.execute("DELETE FROM messages WHERE id = ?", (message_id,))

    def update_summary(self, conversation_id: str, summary: str, upto: int) -> None:
        self._db.execute(
            "UPDATE conversations SET summary = ?, summary_upto = ? WHERE id = ?",
            (summary, upto, conversation_id),
        )

    def update_mode(self, conversation_id: str, mode: str) -> None:
        self._db.execute("UPDATE conversations SET mode = ? WHERE id = ?", (mode, conversation_id))

    def get(self, conversation_id: str) -> dict[str, Any]:
        conv = self._db.query_one("SELECT * FROM conversations WHERE id = ?", (conversation_id,))
        if conv is None:
            raise NotFound("That conversation no longer exists.")
        conv["messages"] = [
            {**m, "tool_calls": json.loads(m["tool_calls"]) if m["tool_calls"] else None}
            for m in self._db.query(
                "SELECT * FROM messages WHERE conversation_id = ? ORDER BY seq", (conversation_id,)
            )
        ]
        return conv

    def list(self, query: str | None = None, limit: int = 200) -> list[dict[str, Any]]:
        if query and (match := fts_query(query)):
            return self._db.query(
                "SELECT c.id, c.title, c.mode, c.created_at, c.updated_at,"
                " (SELECT content FROM messages WHERE conversation_id = c.id AND role = 'user'"
                "  ORDER BY seq LIMIT 1) AS preview"
                " FROM conversations c WHERE c.id IN ("
                "  SELECT m.conversation_id FROM messages_fts f JOIN messages m ON m.rowid = f.rowid"
                "  WHERE messages_fts MATCH ?) OR c.title LIKE ?"
                " ORDER BY c.updated_at DESC LIMIT ?",
                (match, f"%{query[:100]}%", limit),
            )
        return self._db.query(
            "SELECT c.id, c.title, c.mode, c.created_at, c.updated_at,"
            " (SELECT content FROM messages WHERE conversation_id = c.id AND role = 'user'"
            "  ORDER BY seq LIMIT 1) AS preview"
            " FROM conversations c ORDER BY c.updated_at DESC LIMIT ?",
            (limit,),
        )

    def delete(self, conversation_id: str) -> None:
        self._db.execute("DELETE FROM conversations WHERE id = ?", (conversation_id,))

    def delete_all(self) -> int:
        cur = self._db.execute("DELETE FROM conversations")
        return cur.rowcount

    def purge_older_than(self, days: int) -> int:
        if days <= 0:
            return 0
        cutoff = (datetime.now(UTC) - timedelta(days=days)).isoformat(timespec="milliseconds")
        return self._db.execute(
            "DELETE FROM conversations WHERE updated_at < ?", (cutoff,)
        ).rowcount

    def count(self) -> int:
        row = self._db.query_one("SELECT COUNT(*) AS n FROM conversations")
        return int(row["n"]) if row else 0


class SqliteMemoryRepository:
    def __init__(self, db: Database) -> None:
        self._db = db

    @staticmethod
    def _clean(text: str) -> str:
        text = " ".join(text.split())
        if not text:
            raise ValueError("memory text is empty")
        return text[:MAX_MEMORY_CHARS]

    def add(
        self, text: str, kind: str, source: str | None = None, source_title: str | None = None
    ) -> dict[str, Any]:
        if kind not in MEMORY_KINDS:
            kind = "other"
        memory_id, now = new_id("mem"), utcnow()
        self._db.execute(
            "INSERT INTO memories (id, text, kind, source_conversation, source_title, created_at,"
            " updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (memory_id, self._clean(text), kind, source, source_title, now, now),
        )
        return self.get(memory_id)

    def get(self, memory_id: str) -> dict[str, Any]:
        row = self._db.query_one("SELECT * FROM memories WHERE id = ?", (memory_id,))
        if row is None:
            raise NotFound("That memory no longer exists.")
        return row

    def update(self, memory_id: str, text: str, kind: str | None = None) -> dict[str, Any]:
        self.get(memory_id)
        if kind is not None and kind in MEMORY_KINDS:
            self._db.execute(
                "UPDATE memories SET text = ?, kind = ?, updated_at = ? WHERE id = ?",
                (self._clean(text), kind, utcnow(), memory_id),
            )
        else:
            self._db.execute(
                "UPDATE memories SET text = ?, updated_at = ? WHERE id = ?",
                (self._clean(text), utcnow(), memory_id),
            )
        return self.get(memory_id)

    def delete(self, memory_id: str) -> None:
        if self._db.execute("DELETE FROM memories WHERE id = ?", (memory_id,)).rowcount == 0:
            raise NotFound("That memory no longer exists.")

    def delete_all(self) -> int:
        return self._db.execute("DELETE FROM memories").rowcount

    def search(self, query: str, limit: int) -> list[dict[str, Any]]:
        match = fts_query(query)
        if not match:
            return []
        return self._db.query(
            "SELECT m.* FROM memories_fts f JOIN memories m ON m.rowid = f.rowid"
            " WHERE memories_fts MATCH ? ORDER BY bm25(memories_fts) LIMIT ?",
            (match, limit),
        )

    def list(self, query: str | None = None) -> list[dict[str, Any]]:
        if query:
            return self._db.query(
                "SELECT * FROM memories WHERE text LIKE ? ORDER BY updated_at DESC",
                (f"%{query[:100]}%",),
            )
        return self._db.query("SELECT * FROM memories ORDER BY updated_at DESC")

    def recent(self, limit: int) -> list[dict[str, Any]]:
        return self._db.query("SELECT * FROM memories ORDER BY updated_at DESC LIMIT ?", (limit,))

    def count(self) -> int:
        row = self._db.query_one("SELECT COUNT(*) AS n FROM memories")
        return int(row["n"]) if row else 0


class ToolAuditRepository:
    def __init__(self, db: Database) -> None:
        self._db = db

    def record(self, entry: dict[str, Any]) -> None:
        self._db.execute(
            "INSERT OR REPLACE INTO tool_audit (id, turn_id, tool, tool_version, target, status,"
            " error_code, started_at, duration_ms) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                entry["id"],
                entry.get("turn_id"),
                entry["tool"],
                entry["tool_version"],
                entry.get("target"),
                entry["status"],
                entry.get("error_code"),
                entry["started_at"],
                entry.get("duration_ms"),
            ),
        )

    def recent(self, limit: int = 50) -> list[dict[str, Any]]:
        return self._db.query("SELECT * FROM tool_audit ORDER BY started_at DESC LIMIT ?", (limit,))

    def delete_all(self) -> int:
        return self._db.execute("DELETE FROM tool_audit").rowcount

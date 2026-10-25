"""Long-term memory: user-approved facts and preferences.

Nothing is remembered automatically. A memory is created only when the user
adds it on the Memory screen or approves the model's ``remember`` request.
Retrieval returns a few relevant memories for the current message, and only
while memory is enabled.
"""

from __future__ import annotations

import re
from typing import Any

from setshine.persistence.repositories import MEMORY_KINDS, SqliteMemoryRepository
from setshine.security.policies import PrivacyGuard

# Categories that need an explicit warning before saving.
_SENSITIVE = re.compile(
    r"\b(password|passcode|pin|otp|cvv|credit card|debit card|card number|bank account|iban|"
    r"ssn|social security|aadhaar|aadhar|pan card|passport|licen[cs]e number|"
    r"diagnos\w*|medication|medicine|therapy|illness|disease|pregnan\w*|"
    r"salary|debt|loan|address|phone number|religion|caste|sexual\w*|political)\b",
    re.IGNORECASE,
)
_SECRETISH = re.compile(r"(sk-[A-Za-z0-9]{8,}|AIza[0-9A-Za-z_\-]{20,}|\b\d{12,19}\b)")


def sensitivity(text: str) -> str | None:
    """Why ``text`` may be sensitive, or None."""
    if _SECRETISH.search(text):
        return "It looks like it contains a key, card or account number."
    match = _SENSITIVE.search(text)
    if match:
        return f"It mentions {match.group(0).lower()}, which can be sensitive."
    return None


class MemoryService:
    def __init__(self, repo: SqliteMemoryRepository, guard: PrivacyGuard) -> None:
        self._repo = repo
        self._guard = guard

    @property
    def enabled(self) -> bool:
        return self._guard.memory_enabled

    def list(self, query: str | None = None) -> list[dict[str, Any]]:
        return [self._public(m) for m in self._repo.list(query)]

    def add(
        self, text: str, kind: str, *, source: str | None = None, source_title: str | None = None
    ) -> dict[str, Any]:
        self._guard.require_memory()
        if _SECRETISH.search(text):
            # Credentials don't belong in memory even with consent; the Keychain is for keys.
            from setshine.core.errors import SetshineError

            raise SetshineError(
                "Setshine won't remember that.",
                reason="It looks like a key, card or account number.",
                action="Keep secrets in your password manager instead.",
                code="memory_secret_rejected",
            )
        return self._public(self._repo.add(text, kind, source, source_title))

    def update(self, memory_id: str, text: str, kind: str | None = None) -> dict[str, Any]:
        return self._public(self._repo.update(memory_id, text, kind))

    def delete(self, memory_id: str) -> None:
        self._repo.delete(memory_id)

    def delete_all(self) -> int:
        return self._repo.delete_all()

    def count(self) -> int:
        return self._repo.count()

    def relevant(self, message: str, limit: int) -> list[dict[str, Any]]:
        """Memories to show the model for this message. Empty when memory is off."""
        if not self.enabled or limit <= 0:
            return []
        total = self._repo.count()
        if total == 0:
            return []
        if total <= limit:
            return self._repo.recent(limit)
        found = self._repo.search(message, limit)
        if len(found) < limit:
            # Fill with standing facts about the user, which are usually relevant.
            seen = {m["id"] for m in found}
            for m in self._repo.recent(limit * 2):
                if m["id"] not in seen and m["kind"] in ("about", "preference"):
                    found.append(m)
                if len(found) >= limit:
                    break
        return found

    @staticmethod
    def _public(m: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": m["id"],
            "text": m["text"],
            "kind": m["kind"] if m["kind"] in MEMORY_KINDS else "other",
            "source": m.get("source_title"),
            "sourceConversation": m.get("source_conversation"),
            "createdAt": m["created_at"],
            "updatedAt": m["updated_at"],
        }

import hashlib
from pathlib import Path

import httpx
import pytest

from setshine.config.settings import Settings, apply_patch
from setshine.core.errors import MemoryDisabled, NotFound, SetshineError
from setshine.memory.service import MemoryService, sensitivity
from setshine.persistence.database import Database, fts_query
from setshine.persistence.repositories import ConversationRepository, SqliteMemoryRepository
from setshine.providers.model_files import ModelFile, ModelFiles
from setshine.security.policies import PrivacyGuard


@pytest.fixture
def db(tmp_path: Path) -> Database:
    d = Database(tmp_path / "t.db")
    d.migrate()
    return d


def test_migrations_are_idempotent_and_versioned(db: Database) -> None:
    assert db.migrate() == 1
    tables = {r["name"] for r in db.query("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"conversations", "messages", "memories", "tool_audit", "schema_migrations"} <= tables


def test_database_file_is_owner_only(tmp_path: Path) -> None:
    Database(tmp_path / "x.db").migrate()
    assert ((tmp_path / "x.db").stat().st_mode & 0o777) == 0o600


@pytest.mark.parametrize(
    "hostile", ['" OR 1=1 --', "NEAR(a b)", "a* AND b", "'; DROP TABLE memories; --", '"""']
)
def test_fts_queries_are_quoted(db: Database, hostile: str) -> None:
    repo = SqliteMemoryRepository(db)
    repo.add("likes tea and quiet mornings", "preference")
    repo.search(hostile, 5)  # must not raise or execute anything
    assert repo.count() == 1


def test_fts_query_builder() -> None:
    assert fts_query("hi") is None
    assert fts_query('tea "coffee"') == '"tea" OR "coffee"'


def test_conversation_crud_and_retention(db: Database) -> None:
    repo = ConversationRepository(db)
    repo.create("c1", "Hello", "companion")
    repo.add_message(
        "c1",
        {
            "id": "m1",
            "turn_id": "t1",
            "role": "user",
            "content": "hello tea",
            "created_at": "2020-01-01T00:00:00+00:00",
        },
    )
    assert repo.get("c1")["messages"][0]["content"] == "hello tea"
    assert [c["id"] for c in repo.list("tea")] == ["c1"]
    db.execute("UPDATE conversations SET updated_at = '2000-01-01T00:00:00+00:00'")
    assert repo.purge_older_than(30) == 1
    with pytest.raises(NotFound):
        repo.get("c1")
    assert repo.purge_older_than(0) == 0  # 0 = keep forever


def make_memory(db: Database, **privacy: object) -> tuple[MemoryService, list[Settings]]:
    holder = [Settings()]
    return MemoryService(SqliteMemoryRepository(db), PrivacyGuard(lambda: holder[0])), holder


def test_memory_lifecycle(db: Database) -> None:
    mem, _ = make_memory(db)
    m = mem.add("Prefers concise answers", "preference", source="c1", source_title="Chat")
    assert mem.list()[0]["text"] == "Prefers concise answers"
    assert mem.update(m["id"], "Prefers very concise answers")["text"].startswith("Prefers very")
    mem.delete(m["id"])
    assert mem.count() == 0
    with pytest.raises(NotFound):
        mem.delete(m["id"])


def test_memory_disabled_blocks_writes_and_retrieval(db: Database) -> None:
    mem, holder = make_memory(db)
    mem.add("Lives in Pune", "about")
    holder[0] = apply_patch(holder[0], {"memory": {"enabled": False}})
    assert mem.relevant("Pune weather", 5) == []
    with pytest.raises(MemoryDisabled):
        mem.add("Another fact", "other")
    assert mem.count() == 1  # existing memories are kept


def test_memory_rejects_secrets_and_flags_sensitive_text(db: Database) -> None:
    mem, _ = make_memory(db)
    with pytest.raises(SetshineError):
        mem.add("my key is sk-abcdefghijklmnopqrstuv", "other")
    assert sensitivity("I take medication for my heart") is not None
    assert sensitivity("I like jazz") is None


def test_relevance_prefers_matching_memories(db: Database) -> None:
    mem, _ = make_memory(db)
    for i in range(10):
        mem.add(f"unrelated fact number {i}", "other")
    mem.add("Building a Rust compiler side project", "project")
    found = mem.relevant("how is my rust compiler going", 3)
    assert any("Rust compiler" in m["text"] for m in found)


# ───────── model downloads


def _entry(data: bytes) -> ModelFile:
    return ModelFile(
        "t",
        "vad",
        "t.onnx",
        "https://example.invalid/t.onnx",
        len(data),
        hashlib.sha256(data).hexdigest(),
        "Test model",
    )


async def _download(files: ModelFiles, entry: ModelFile, body: bytes, approved: int) -> None:
    transport = httpx.MockTransport(lambda req: httpx.Response(200, content=body))
    async for _ in files.download(entry, approved_size=approved, transport=transport):
        pass


async def test_verified_download_is_installed(tmp_path: Path) -> None:
    data = b"model-bytes" * 100
    files, entry = ModelFiles(tmp_path), _entry(data)
    await _download(files, entry, data, len(data))
    assert files.installed(entry) and await files.verify(entry)


async def test_tampered_download_is_rejected(tmp_path: Path) -> None:
    data = b"model-bytes" * 100
    files, entry = ModelFiles(tmp_path), _entry(data)
    with pytest.raises(SetshineError):
        await _download(files, entry, b"X" * len(data), len(data))
    assert not files.path(entry).exists()
    assert not files.path(entry).with_suffix(".onnx.part").exists()


async def test_download_requires_matching_approval(tmp_path: Path) -> None:
    data = b"abc" * 10
    with pytest.raises(SetshineError):
        await _download(ModelFiles(tmp_path), _entry(data), data, approved=1)


@pytest.mark.parametrize("name", ["../../etc/passwd", ".hidden", "a/b.bin"])
def test_model_file_names_cannot_escape(tmp_path: Path, name: str) -> None:
    with pytest.raises(SetshineError):
        ModelFiles(tmp_path).path_for("whisper", name)

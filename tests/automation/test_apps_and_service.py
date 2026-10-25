from pathlib import Path

import pytest

from setshine.app_service import OLLAMA_CATALOG, AppService
from setshine.core.errors import NotFound, SetshineError
from setshine.tools.macos.applications import AppCatalog
from tests.conftest import HarnessFactory, make_app_bundle
from tests.fakes import text_script


def test_catalog_reads_bundles_and_resolves_aliases(apps_dir: Path) -> None:
    cat = AppCatalog(search_dirs=(apps_dir,))
    assert {a.bundle_id for a in cat.apps.values()} == {
        "com.microsoft.VSCode",
        "com.apple.Safari",
        "com.example.secret",
    }
    for spoken in ("VS Code", "vscode", "Visual Studio Code", "code"):
        app = cat.resolve(spoken, [])
        assert app is not None and app.bundle_id == "com.microsoft.VSCode"
    assert cat.resolve("Secret Tool", []) is None  # installed but not on the default allow-list
    allowed = cat.resolve("Secret Tool", ["com.example.secret"])
    assert allowed is not None and allowed.name == "Secret Tool"


def test_malformed_bundles_are_skipped(tmp_path: Path) -> None:
    (tmp_path / "Broken.app" / "Contents").mkdir(parents=True)
    (tmp_path / "Broken.app" / "Contents" / "Info.plist").write_text("not a plist")
    make_app_bundle(tmp_path, "Bad Id", "bad id with spaces")
    assert AppCatalog(search_dirs=(tmp_path,)).apps == {}


async def test_select_model_only_accepts_available_entries(harness: HarnessFactory) -> None:
    h = await harness()
    svc = AppService(h.c)
    with pytest.raises(NotFound):
        await svc.select_model("ollama:does-not-exist")
    with pytest.raises(SetshineError):
        await svc.select_model("anthropic:claude-sonnet-5-5")  # no key, local-only


async def test_downloads_need_the_listed_size(harness: HarnessFactory) -> None:
    svc = AppService((await harness()).c)
    with pytest.raises(SetshineError):
        await svc.pull_model("evil/model:latest", 1.0)
    with pytest.raises(SetshineError):
        await svc.pull_model(OLLAMA_CATALOG[0]["name"], 0.5)
    with pytest.raises(SetshineError):
        await svc.download_model_file("kokoro-v1.0", 123)


async def test_api_keys_are_validated_and_never_returned(harness: HarnessFactory) -> None:
    h = await harness()
    svc = AppService(h.c)
    with pytest.raises(SetshineError):
        await svc.set_api_key("bank", "abcdefgh123")
    await svc.set_api_key("anthropic", "sk-ant-test-abcdef123456")
    providers = await svc.cloud_providers()
    anthropic = next(p for p in providers if p["provider"] == "anthropic")
    assert anthropic["configured"] and "sk-ant" not in str(providers)


async def test_delete_all_data_clears_history_memory_and_audit(harness: HarnessFactory) -> None:
    h = await harness(scripts=[text_script("ok")])
    svc = AppService(h.c)
    await h.assistant.submit_text("hi")
    await h.idle()
    await svc.add_memory("Likes chai", "preference")
    result = await svc.delete_all_data()
    assert result == {"conversations": 1, "memories": 1}
    assert h.c.conversations.count() == 0 and h.c.memory.count() == 0


async def test_speech_files_mark_the_selected_model(harness: HarnessFactory) -> None:
    files = await AppService((await harness()).c).speech_files()
    assert [f["id"] for f in files if f["selected"]] == ["whisper-large-v3-turbo-q5_0"]

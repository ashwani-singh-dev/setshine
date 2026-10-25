"""Builds Setshine's object graph.

This is the one place that knows concrete classes. Everything else receives
its collaborators through constructors, so tests can swap any part for a
labelled fake.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from typing import Any

from setshine.config.manager import SettingsManager
from setshine.config.settings import Settings, SettingsStore
from setshine.conversation.engine import ConversationEngine
from setshine.conversation.orchestrator import Assistant
from setshine.conversation.session import SessionStore
from setshine.core.events import EventBus
from setshine.core.protocols import SecretStore, SpeechToTextProvider, TextToSpeechProvider
from setshine.memory.service import MemoryService
from setshine.observability.logging import configure_logging
from setshine.observability.metrics import Metrics
from setshine.paths import AppPaths
from setshine.persistence.database import Database
from setshine.persistence.repositories import (
    ConversationRepository,
    SqliteMemoryRepository,
    ToolAuditRepository,
)
from setshine.providers.audio.sounddevice_io import MicrophoneInput, SpeakerOutput
from setshine.providers.model_files import BY_ID, ModelFiles
from setshine.providers.registry import LLMRegistry, ProviderFactory
from setshine.security.policies import PrivacyGuard
from setshine.security.secrets import KeychainSecretStore
from setshine.tools.executor import ToolExecutor
from setshine.tools.macos.applications import AppCatalog
from setshine.voice.services import SpeechServices
from setshine.voice.vad import make_vad

log = logging.getLogger(__name__)


@dataclass
class Overrides:
    """Test seams. Anything set here replaces the real implementation."""

    settings: Settings | None = None
    secrets: SecretStore | None = None
    llm_factories: dict[str, ProviderFactory] = field(default_factory=dict)
    stt: SpeechToTextProvider | None = None
    tts: TextToSpeechProvider | None = None
    mic: Any = None
    speaker: Any = None
    vad_factory: Any = None
    apps: AppCatalog | None = None
    persist_settings: bool = True


@dataclass
class Container:
    paths: AppPaths
    settings: SettingsManager
    bus: EventBus
    metrics: Metrics
    db: Database
    secrets: SecretStore
    guard: PrivacyGuard
    llms: LLMRegistry
    memory: MemoryService
    conversations: ConversationRepository
    sessions: SessionStore
    audit: ToolAuditRepository
    apps: AppCatalog
    tools: ToolExecutor
    speech: SpeechServices
    engine: ConversationEngine
    assistant: Assistant
    model_files: ModelFiles
    started_at: float
    # Set by the window layer: "on", "off", "taken" (another app owns ⌥Space),
    # "unavailable", or "not-applicable" when running in a terminal.
    hotkey_status: str = "not-applicable"

    async def start(self) -> None:
        purged = self.conversations.purge_older_than(
            self.settings.get().privacy.history_retention_days
        )
        if purged:
            log.info("retention removed %d conversations", purged)
        await self.assistant.start()
        self.settings.on_change(self._on_settings_change)
        self.metrics.record("engine_init", (time.monotonic() - self.started_at) * 1000)

    async def _on_settings_change(self, old: Settings, new: Settings) -> None:
        # Keep every window in step, whoever made the change.
        self.bus.publish("settings", settings=new.model_dump(mode="json"))
        await self.assistant.apply_settings(old, new)
        if old.tools.allowed_apps != new.tools.allowed_apps:
            self.apps.refresh()

    async def shutdown(self) -> None:
        await self.assistant.shutdown()
        await self.llms.aclose()
        self.speech.close()
        self.db.close()
        self.paths.clear_tmp()


def build(
    paths: AppPaths | None = None, overrides: Overrides | None = None, *, console_log: bool = False
) -> Container:
    started = time.monotonic()
    o = overrides or Overrides()
    paths = paths or AppPaths.default()
    paths.ensure()
    paths.clear_tmp()

    store = SettingsStore(paths.settings_file) if o.persist_settings else None
    settings = SettingsManager(store, o.settings)
    configure_logging(settings.get().logging.level, paths.logs_dir, console=console_log)

    bus = EventBus()
    metrics = Metrics()
    db = Database(paths.database_file)
    db.migrate()
    secrets = o.secrets or KeychainSecretStore()
    guard = PrivacyGuard(settings.get)
    llms = LLMRegistry(settings.get, secrets, guard, factories=o.llm_factories)
    memory = MemoryService(SqliteMemoryRepository(db), guard)
    conversations = ConversationRepository(db)
    sessions = SessionStore(conversations, guard)
    audit = ToolAuditRepository(db)
    apps = o.apps or AppCatalog()

    async def allow_always(key: str) -> None:
        current = settings.get().tools.always_allow
        if key not in current:
            await settings.update({"tools": {"always_allow": [*current, key]}})

    tools = ToolExecutor(
        settings=settings.get,
        apps=apps,
        memory=memory,
        audit=audit,
        bus=bus,
        metrics=metrics,
        allow_always=allow_always,
    )
    speech = SpeechServices(
        settings.get, paths, guard, secrets, stt_override=o.stt, tts_override=o.tts
    )
    engine = ConversationEngine(
        settings=settings.get,
        llms=llms,
        sessions=sessions,
        memory=memory,
        tools=tools,
        metrics=metrics,
    )
    files = ModelFiles(paths.models_dir)
    vad_path = files.path(BY_ID["silero-vad-v5"])
    assistant = Assistant(
        settings=settings.get,
        engine=engine,
        sessions=sessions,
        speech=speech,
        mic=o.mic or MicrophoneInput(),
        speaker=o.speaker or SpeakerOutput(),
        vad_factory=o.vad_factory or (lambda: make_vad(vad_path)),
        bus=bus,
        metrics=metrics,
    )
    return Container(
        paths=paths,
        settings=settings,
        bus=bus,
        metrics=metrics,
        db=db,
        secrets=secrets,
        guard=guard,
        llms=llms,
        memory=memory,
        conversations=conversations,
        sessions=sessions,
        audit=audit,
        apps=apps,
        tools=tools,
        speech=speech,
        engine=engine,
        assistant=assistant,
        model_files=files,
        started_at=started,
    )

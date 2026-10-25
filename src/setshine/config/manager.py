"""Live settings: validated updates, persistence and change notification."""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from typing import Any

from setshine.config.settings import Settings, SettingsStore, apply_patch

log = logging.getLogger(__name__)

Listener = Callable[[Settings, Settings], Awaitable[None]]


class SettingsManager:
    def __init__(self, store: SettingsStore | None, settings: Settings | None = None) -> None:
        self._store = store
        self._settings = settings or (store.load() if store else Settings())
        self._listeners: list[Listener] = []

    def get(self) -> Settings:
        return self._settings

    __call__ = get

    @property
    def load_problem(self) -> str | None:
        return self._store.load_problem if self._store else None

    def on_change(self, fn: Listener) -> None:
        self._listeners.append(fn)

    async def update(self, patch: dict[str, Any]) -> Settings:
        old = self._settings
        new = apply_patch(old, patch)
        if self._store is not None:
            self._store.save(new)
        self._settings = new
        for fn in list(self._listeners):
            try:
                await fn(old, new)
            except Exception:
                log.exception("settings listener failed")
        return new

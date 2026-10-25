"""The JavaScript bridge: a thin adapter from pywebview calls to AppService.

pywebview calls these methods on its own worker threads. Each call is run on
the core event loop with a timeout and returns ``{"ok": True, "data": ...}``
or ``{"ok": False, "error": {...}}`` with user-facing copy only. Attributes
are underscored so pywebview doesn't expose them to the page.
"""

from __future__ import annotations

import asyncio
import json
import logging
import threading
from collections import deque
from collections.abc import Callable, Coroutine
from typing import Any

from setshine.app_service import AppService
from setshine.core.errors import SetshineError
from setshine.core.events import AppEvent

log = logging.getLogger(__name__)

SHORT = 15.0
LONG = 3600.0  # downloads


class Runtime:
    """Runs the core asyncio loop on a background thread."""

    def __init__(self) -> None:
        self.loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self._run, name="setshine-core", daemon=True)

    def _run(self) -> None:
        asyncio.set_event_loop(self.loop)
        self.loop.run_forever()

    def start(self) -> None:
        self._thread.start()

    def call(self, coro: Coroutine[Any, Any, Any], timeout: float) -> Any:
        return asyncio.run_coroutine_threadsafe(coro, self.loop).result(timeout)

    def stop(self) -> None:
        self.loop.call_soon_threadsafe(self.loop.stop)
        self._thread.join(timeout=5)


class EventPump:
    """Batches backend events and delivers them to the page about 30 times a second."""

    def __init__(self, deliver: Callable[[str], None], interval_s: float = 0.033) -> None:
        self._deliver = deliver
        self._interval = interval_s
        self._queue: deque[AppEvent] = deque(maxlen=2000)
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._ready = threading.Event()
        self._thread = threading.Thread(target=self._run, name="setshine-events", daemon=True)

    def push(self, event: AppEvent) -> None:
        with self._lock:
            self._queue.append(event)

    def start(self) -> None:
        self._thread.start()

    def page_ready(self) -> None:
        self._ready.set()

    def stop(self) -> None:
        self._stop.set()

    def _run(self) -> None:
        while not self._stop.wait(self._interval):
            if not self._ready.is_set():
                continue
            with self._lock:
                if not self._queue:
                    continue
                batch = list(self._queue)
                self._queue.clear()
            # Only the newest level reading matters.
            levels = [e for e in batch if e.type == "level"]
            batch = [e for e in batch if e.type != "level"] + levels[-1:]
            payload = json.dumps(
                [{"type": e.type, "payload": e.payload} for e in batch],
                ensure_ascii=True,
                default=str,
            )
            try:
                self._deliver(f"window.__setshine&&window.__setshine.receive({payload})")
            except Exception:
                log.debug("event delivery failed", exc_info=True)


class Bridge:
    def __init__(self, runtime: Runtime, service: AppService, window: Callable[[], Any]) -> None:
        self._rt = runtime
        self._svc = service
        self._window = window

    def _call(
        self, fn: Callable[[], Coroutine[Any, Any, Any]], timeout: float = SHORT
    ) -> dict[str, Any]:
        try:
            return {"ok": True, "data": self._rt.call(fn(), timeout)}
        except SetshineError as exc:
            return {"ok": False, "error": exc.to_payload()}
        except TimeoutError:
            return {
                "ok": False,
                "error": {
                    "code": "timeout",
                    "title": "That took too long.",
                    "action": "Try again.",
                },
            }
        except Exception:
            log.exception("bridge call failed")
            return {
                "ok": False,
                "error": {
                    "code": "internal_error",
                    "title": "Something went wrong.",
                    "action": "Try again. Details are in Settings › Diagnostics.",
                },
            }

    # ---------------------------------------------------------- lifecycle

    def bootstrap(self) -> dict[str, Any]:
        return self._call(self._svc.bootstrap)

    # ---------------------------------------------------------- conversation

    def send_text(self, text: str) -> dict[str, Any]:
        return self._call(lambda: self._svc.c.assistant.submit_text(str(text)))

    def retry(self) -> dict[str, Any]:
        return self._call(self._svc.c.assistant.retry)

    def stop(self) -> dict[str, Any]:
        return self._call(self._svc.c.assistant.stop)

    def ptt_press(self) -> dict[str, Any]:
        return self._call(self._svc.c.assistant.ptt_press, 70.0)

    def ptt_release(self) -> dict[str, Any]:
        return self._call(self._svc.c.assistant.ptt_release)

    def set_muted(self, muted: bool) -> dict[str, Any]:
        return self._call(lambda: self._svc.c.assistant.set_muted(bool(muted)))

    def new_conversation(self) -> dict[str, Any]:
        return self._call(self._svc.c.assistant.new_conversation)

    def open_conversation(self, conversation_id: str) -> dict[str, Any]:
        return self._call(lambda: self._svc.c.assistant.open_conversation(str(conversation_id)))

    def respond_approval(self, request_id: str, approved: bool, remember: bool) -> dict[str, Any]:
        async def go() -> bool:
            return self._svc.c.assistant.respond_confirmation(
                str(request_id), bool(approved), bool(remember)
            )

        return self._call(go)

    # ---------------------------------------------------------- history & memory

    def list_conversations(self, query: str) -> dict[str, Any]:
        return self._call(lambda: self._svc.list_conversations(str(query or "")))

    def delete_conversation(self, conversation_id: str) -> dict[str, Any]:
        return self._call(lambda: self._svc.delete_conversation(str(conversation_id)))

    def delete_all_conversations(self) -> dict[str, Any]:
        return self._call(self._svc.delete_all_conversations)

    def list_memories(self, query: str) -> dict[str, Any]:
        return self._call(lambda: self._svc.list_memories(str(query or "")))

    def add_memory(self, text: str, kind: str) -> dict[str, Any]:
        return self._call(lambda: self._svc.add_memory(str(text), str(kind)))

    def update_memory(self, memory_id: str, text: str, kind: str | None) -> dict[str, Any]:
        return self._call(lambda: self._svc.update_memory(str(memory_id), str(text), kind))

    def delete_memory(self, memory_id: str) -> dict[str, Any]:
        return self._call(lambda: self._svc.delete_memory(str(memory_id)))

    def delete_all_memories(self) -> dict[str, Any]:
        return self._call(self._svc.delete_all_memories)

    def delete_all_data(self) -> dict[str, Any]:
        return self._call(self._svc.delete_all_data)

    # ---------------------------------------------------------- settings & models

    def update_settings(self, patch: dict[str, Any]) -> dict[str, Any]:
        return self._call(lambda: self._svc.update_settings(patch))

    def list_models(self) -> dict[str, Any]:
        return self._call(self._svc.list_models)

    def select_model(self, entry_id: str) -> dict[str, Any]:
        return self._call(lambda: self._svc.select_model(str(entry_id)))

    def model_catalog(self) -> dict[str, Any]:
        return self._call(self._svc.model_catalog)

    def pull_model(self, name: str, approved_gb: float) -> dict[str, Any]:
        return self._call(lambda: self._svc.pull_model(str(name), float(approved_gb)), LONG)

    def cloud_providers(self) -> dict[str, Any]:
        return self._call(self._svc.cloud_providers)

    def set_api_key(self, provider: str, key: str) -> dict[str, Any]:
        return self._call(lambda: self._svc.set_api_key(str(provider), str(key)))

    def delete_api_key(self, provider: str) -> dict[str, Any]:
        return self._call(lambda: self._svc.delete_api_key(str(provider)))

    def test_provider(self, provider: str) -> dict[str, Any]:
        return self._call(lambda: self._svc.test_provider(str(provider)), 45.0)

    # ---------------------------------------------------------- voice

    def list_voices(self) -> dict[str, Any]:
        return self._call(self._svc.list_voices)

    def preview_voice(self, voice: str) -> dict[str, Any]:
        return self._call(lambda: self._svc.preview_voice(str(voice)), 30.0)

    def voice_providers(self) -> dict[str, Any]:
        return self._call(self._svc.voice_providers)

    def secret_status(self, name: str) -> dict[str, Any]:
        return self._call(lambda: self._svc.secret_status(str(name)))

    def get_hotkey_status(self) -> dict[str, Any]:
        return self._call(self._svc.get_hotkey_status)

    def list_audio_devices(self) -> dict[str, Any]:
        return self._call(self._svc.list_audio_devices)

    def mic_test(self, on: bool) -> dict[str, Any]:
        return self._call(lambda: self._svc.mic_test(bool(on)), 70.0)

    def speech_files(self) -> dict[str, Any]:
        return self._call(self._svc.speech_files)

    def download_model_file(self, file_id: str, approved_size: int) -> dict[str, Any]:
        return self._call(
            lambda: self._svc.download_model_file(str(file_id), int(approved_size)), LONG
        )

    def select_stt_model(self, file_id: str) -> dict[str, Any]:
        return self._call(lambda: self._svc.select_stt_model(str(file_id)))

    # ---------------------------------------------------------- tools & system

    def get_tools(self) -> dict[str, Any]:
        return self._call(self._svc.get_tools)

    def list_apps(self) -> dict[str, Any]:
        return self._call(self._svc.list_apps)

    def list_browsers(self) -> dict[str, Any]:
        return self._call(self._svc.list_browsers)

    def list_shortcuts(self) -> dict[str, Any]:
        return self._call(self._svc.list_shortcuts)

    def list_tool_activity(self) -> dict[str, Any]:
        return self._call(self._svc.list_tool_activity)

    def get_diagnostics(self) -> dict[str, Any]:
        return self._call(self._svc.get_diagnostics, 30.0)

    def get_metrics(self) -> dict[str, Any]:
        return self._call(self._svc.get_metrics)

    def get_permissions(self) -> dict[str, Any]:
        return self._call(self._svc.get_permissions)

    def open_settings_pane(self, pane: str) -> dict[str, Any]:
        return self._call(lambda: self._svc.open_settings_pane(str(pane)))

    def open_data_folder(self) -> dict[str, Any]:
        return self._call(self._svc.open_data_folder)

    # ---------------------------------------------------------- window

    def window_drag(self) -> dict[str, Any]:
        from setshine.ui.native import begin_drag

        begin_drag(self._window())
        return {"ok": True, "data": True}

    def window_zoom(self) -> dict[str, Any]:
        from setshine.ui.native import zoom

        zoom(self._window())
        return {"ok": True, "data": True}

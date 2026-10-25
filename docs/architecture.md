# Architecture

Setshine is a modular monolith: one process, with clear boundaries between the parts so any provider can be swapped and any part tested on its own.

```
┌────────────────────────── Setshine process ───────────────────────────┐
│ main thread: Cocoa + WKWebView (pywebview)                            │
│   ui/app.py ── window, native titlebar                                │
│   React UI (single inlined HTML) ⇄ ui/bridge.py (in-process JS bridge)│
│                                     │ run_coroutine_threadsafe        │
│ core thread: asyncio loop           ▼                                 │
│   AppService (UI-independent operations)                              │
│   Assistant  (orchestrator: state machine, turn-taking)               │
│     ├─ ConversationEngine ─ prompts, context window, tool loop        │
│     │    ├─ LLMRegistry → Ollama | OpenAI | Anthropic | Gemini         │
│     │    ├─ ToolExecutor → fixed tool list → runner (3 binaries)       │
│     │    └─ MemoryService → SQLite (FTS5)                              │
│     ├─ SpeechServices → whisper.cpp (STT) · Kokoro | macOS say (TTS)   │
│     └─ VAD · Endpointer · BargeInDetector · SpeechSegmenter            │
│ PortAudio threads: MicrophoneInput · SpeakerOutput (copy + hand-off)   │
└────────────────────────────────────────────────────────────────────────┘
```

## Components

| Package | Responsibility | Depends on |
|---|---|---|
| `core/` | Types, events, errors, protocols. No I/O. | nothing |
| `config/` | Validated settings (Pydantic), JSON store, live updates | core |
| `security/` | Keychain secrets, redaction, privacy policy | config |
| `persistence/` | SQLite connection, migrations, repositories | core |
| `memory/` | Consent rules, sensitivity checks, retrieval | persistence, security |
| `providers/` | LLM, STT, TTS and audio adapters, plus the registry | core, security |
| `tools/` | Tool contract, executor lifecycle, macOS tools, runner | memory, persistence |
| `conversation/` | State machine, modes, context window, engine, orchestrator | everything above |
| `voice/` | VAD, endpointing, barge-in, speech segmentation, speech services | providers |
| `observability/` | Logging with redaction, metrics, diagnostics | core |
| `app_service.py` | Operations the UI calls, toolkit-independent | everything |
| `ui/` | Window, bridge, native tweaks (pywebview only) | app_service |
| `bootstrap.py` | The one place that wires concrete classes together | everything |

Rules that keep it modular:

- Providers have no UI code, and the UI has no business logic: it renders backend events and calls `AppService`.
- Provider-specific request formats stay inside each adapter. The engine sees only `ChatMessage`, `GenerationRequest` and the `LLMEvent` union (`TextDelta`, `ToolCallRequested`, `UsageReported`, `ResponseCompleted`).
- Optional SDKs (`openai`, `anthropic`, `google-genai`, `kokoro-onnx`) are imported lazily, so a local-only install never imports them.
- Every test seam goes through `bootstrap.Overrides`; nothing patches globals.

## Threads and event flow

- **Main thread.** AppKit and WKWebView. pywebview calls `Bridge` methods on its own worker threads.
- **Core thread.** One asyncio loop. All state lives here and is changed only here, so the state machine needs no locks.
- **Audio threads.** PortAudio callbacks only copy samples and hand them to the core loop with `call_soon_threadsafe`. Frames go into a bounded queue (256 frames, about 8 s); on overflow the oldest are dropped and counted.
- **CPU and GPU work.** Kokoro runs on a single-worker thread pool, whisper.cpp in a subprocess, and Ollama in its own process. None of them block the loop.
- **Events to the UI.** Services publish `AppEvent`s on the `EventBus`. `EventPump` batches them, keeps only the latest audio level, and delivers about 30 times a second with `window.run_js`.

## The conversation state machine

`conversation/state_machine.py` enforces these transitions; an illegal one raises.

```
            ┌──────────────── press / speech ─────────────────┐
            ▼                                                  │
 IDLE ──► LISTENING ──► TRANSCRIBING ──► THINKING ──► SPEAKING ──► IDLE
  │ ▲         │ ▲            │  ▲           │  ▲  │       │ │
  │ │ cancel  │ └ press ─────┘  │           │  │  │       │ └► THINKING (playback drained,
  │ └─────────┘   (abandon)     │           │  │  │       │    model still generating)
  │                             │           ▼  │  │       ▼
  └──── text ───────────────────┼──► AWAITING_APPROVAL ◄──┘ (tool needs confirmation)
                                │           │
                  INTERRUPTED ◄─┴───────────┴── barge-in / ⌥Space / Esc
                      │
                      └──► LISTENING (keep talking) · THINKING (typed) · IDLE
 Any state ──► ERROR ──► IDLE | LISTENING | THINKING
```

| From | Allowed next states |
|---|---|
| idle | listening, thinking, error |
| listening | transcribing, idle, error |
| transcribing | thinking, idle, listening, error |
| thinking | speaking, awaiting_approval, idle, interrupted, error |
| awaiting_approval | thinking, idle, interrupted, error |
| speaking | idle, interrupted, thinking, awaiting_approval, error |
| interrupted | listening, idle, thinking, error |
| error | idle, listening, thinking |

The design system's orb has seven states, so `awaiting_approval` is shown as `idle` with the status "Waiting for your approval".

## A turn, step by step

1. **Input.** Typed text, or an utterance from push-to-talk or the hands-free endpointer, is transcribed by whisper.cpp.
2. **Start.** `Assistant._start_turn` cancels any running turn (it is *superseded*), gives the new turn an id, and tags the speaker with that id.
3. **Prompt.** `ConversationEngine.run_turn` appends the user message (persisted if history is on). It then resolves the model through the registry, which applies the privacy policy, and builds the prompt:
   - A stable system prompt (identity, mode, length, voice style, tool rules, date and the summary of older turns), kept stable so Ollama can reuse its prompt cache.
   - As much recent history as fits the token budget, never splitting a tool call from its results.
   - The latest user message, prefixed with relevant memories inside `<memory>` tags as data.
4. **Stream.** Text deltas go to the UI. For voice turns they also feed the `SpeechSegmenter`, whose chunks go to the TTS worker and then the speaker.
5. **Tools.** Requested tools run through `ToolExecutor` (validation, policy, optional confirmation, execution, result validation, audit). Results go back to the model as JSON data, for up to four tool steps.
6. **Finish.** The final assistant message is stored. If the turn was cancelled, only the text the user actually heard is stored, marked `interrupted` or `stopped`.

## Errors

Every failure is a `SetshineError` subclass carrying user-facing copy (`title`, `reason`, `action`, `action_id`) and a stable `code`. Internals stay in `__cause__` and the redacted log. The UI shows the title and offers the action, for example "Open Privacy settings". Provider errors are typed (`ProviderUnavailable`, `ModelNotFound`, `AuthenticationFailed`, `RateLimited`, `ProviderTimeout`, `CapabilityNotSupported`, `MalformedResponse`). The engine uses those types to decide whether a fallback provider may be tried; a policy violation is never retried.

## Provider lifecycle

- **LLMs.** `LLMRegistry.get()` creates adapters lazily and caches them keyed by their configuration (URL, key and so on). Cloud adapters are wrapped in `GuardedProvider`, which re-checks privacy policy on every request. Capabilities come from Ollama's `/api/show` for local models; cloud adapters declare theirs, and per-model support is verified with Settings › AI Models › Test.
- **Ollama.** Never pulls a model implicitly. It unloads idle models after `keep_alive` (10 minutes by default). Cancelling the consuming task closes the HTTP stream, which stops generation.
- **Kokoro.** Loads on first use (0.6 s) and stays loaded. **whisper.cpp** runs once per utterance; the model stays in the OS page cache.

## Packaging and the window process

`make app` builds `dist/Setshine.app`, a 60 KB Swift launcher (`packaging/macos/`) that starts `python -m setshine app` from an installed runtime in `~/Library/Application Support/Setshine/runtime` and waits for it ([ADR 7](architecture-decisions/0007-local-app-bundle.md)). The launcher has no Dock icon. The window process names itself "Setshine", sets the icon before Cocoa starts, and registers the global ⌥Space hot key (`macos/hotkey.py`, Carbon `RegisterEventHotKey`) on the main thread. Its press and release go through the same `Assistant.ptt_press` and `ptt_release` as the in-window shortcut.

If the window closes while a page→Python call is in flight, pywebview strands a non-daemon thread. So once everything is saved, the app exits with `os._exit` (`ui/app.exit_after_window_closed`).

## Configuration

One Pydantic `Settings` model is stored as JSON at `~/Library/Application Support/Setshine/settings.json`, mode 0600, written atomically. Unknown keys are ignored and `schema_version` drives migrations. An unreadable file is moved aside and defaults are used, with a note in Diagnostics. `SettingsManager.update` validates the whole document before saving, then notifies listeners. The container publishes a `settings` event so the UI always reflects the saved state, whoever changed it. The assistant reopens audio devices or changes talk mode, and the window layer installs or removes the global shortcut.

## Where code deviates from the reference layout

- `voice/pipeline.py`, `turn_manager.py` and `interruption.py` are combined in `conversation/orchestrator.py`. Turn-taking, interruption and the state machine share state and must change together on one loop.
- `tools/policy.py` and `audit.py` are part of `tools/executor.py`; the lifecycle reads top to bottom in one place.
- There's no `ui/components` Python package: the UI is React in `ui/` (repo root), built into `src/setshine/ui/static/index.html`.
- `providers/llm/mlx.py` and `providers/stt/faster_whisper.py` don't exist. Ollama already runs `qwen3.5:9b` on its MLX runner, so a separate MLX adapter would add a second large runtime for no measured gain. faster-whisper (CPU-only on macOS) wasn't evaluated in this build: whisper.cpp was already installed and runs on the GPU. See [model-providers.md](model-providers.md).

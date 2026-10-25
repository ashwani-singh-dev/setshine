# 1. A modular monolith in Python

**Status:** accepted · 2026-10-25

**Context.** Setshine runs on one laptop. The ML ecosystem (whisper bindings, ONNX, provider SDKs) is strongest in Python, and the prompt asked for uv and Python.

**Decision.** One process, organised into packages with one-way dependencies (`core` → `config`/`security`/`persistence` → `providers`/`memory`/`tools` → `conversation` → `app_service` → `ui`). All concrete wiring lives in `bootstrap.py`; everything else takes its collaborators through constructors.

**Consequences.** It's simple to run and debug, with no IPC or service discovery. Any part can be extracted later because it already sits behind a protocol. Heavy work runs outside the event loop: a thread pool for Kokoro, a subprocess for whisper.cpp, a separate process for Ollama.

# Changelog

All notable changes to Setshine. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [Semantic Versioning](https://semver.org/). The version is defined once, in `src/setshine/__init__.py`.

## [1.0.0] — 2026-10-25

First working build. Not yet a release candidate; see [docs/roadmap.md](docs/roadmap.md).

### Added after review
- **Browser control** in the browser you already use (Brave, Chrome, Edge, Arc, Vivaldi or Safari): open, read, click, type, choose, tick, scroll and go back. It asks per site, always asks before buying, sending, deleting, posting or signing in, and never types into password, one-time-code or card fields. With a cloud model, the site dialog says that page text is sent to the provider.
- **Always allow:** approval dialogs offer *Don't allow*, *Always allow* and *Allow once* for apps and sites. Choices are saved and can be removed in Automation › Always allowed. Sensitive actions never offer it.
- **On-screen indicator:** a screen-edge glow and a "Setshine is …" bar with Stop while Setshine acts on the Mac, plus a glow and badge inside web pages it's working on.
- **Emotional tone:** replies carry a tone (warm, empathetic, cheerful…) that shapes speaking pace and pitch, or a cloud voice's delivery, and shows as a label. The Emotional expression setting has three levels.
- **Mac controls:** display brightness, keyboard backlight, Wi-Fi on/off, Bluetooth on/off, connecting and disconnecting paired Bluetooth devices, and a status read. Turning things off asks first.
- `make page-check`, which verifies the browser page script in WebKit.

### Changed
- Settings schema version 2. Tools added since a settings file was written are switched on with their defaults. "Open web links" and "Open apps" now ask first, with *Always allow*. Under the old rule ("sensitive"), links would no longer have asked at all.
- Up to 24 tool calls and 16 model steps per reply (was 6), for multi-step browser tasks.
- Bluetooth calls run on their own thread with a timeout, so macOS's first-use permission prompt can't freeze a reply.

### Fixed during final review
- Quitting while a page→Python call was in flight could leave a hung process.
- Interrupting by voice could drop the start of your words; loudspeaker echo could trigger a false interruption at the start of a reply.
- ⌥Space did nothing in hands-free mode, leaving no key to interrupt when Interruption was "Only with ⌥Space".
- The context panel's "Memories used" never updated; settings changed outside the window didn't reach the UI.
- "Talk any time to interrupt" was shown in push-to-talk mode, where the microphone is closed.
- The speaker stream stayed open after replies; it now closes after 5 s idle.

### Added
- Voice conversation: push-to-talk (⌥Space, mic button or orb) and hands-free mode with Silero VAD endpointing, speculative transcription, streaming speech that starts after the first phrase, interruption by key or by voice, and stale-audio suppression.
- Speech recognition with whisper.cpp large-v3-turbo (English, Hindi, Hinglish); speech synthesis with Kokoro (54 voices, automatic Hindi voice for Devanagari) and the macOS voice as fallback.
- Local language model through Ollama (default `qwen3.5:9b`), with capability detection, context budgeting, summaries of older turns, and five conversation modes.
- OpenAI, Anthropic and Gemini adapters (optional), with per-provider consent, local-only mode, request-time policy checks and announced fallback.
- Long-term memory that you control, searchable history with retention, and deletion of everything.
- Seven typed Mac tools with allow-lists, confirmations, timeouts and an audit log; no shell access.
- macOS interface built from the Setshine design system: Voice, History, Explore, Memory, Automation, Settings, onboarding and context panel, in dark and light themes.
- `Setshine.app` (`make install-app`): a native launcher with its own icon, microphone permission and installed runtime.
- Global ⌥Space push-to-talk from any app. In hands-free mode, ⌥Space interrupts.
- Cloud voices (OpenAI, ElevenLabs) in Settings › Voice, behind key and consent.
- `setshine` CLI (`chat`, `voice`, `doctor`), plus benchmark, audio diagnosis, model setup, screenshot and full-flow acceptance scripts; `make audit` and a CI workflow.
- Automated tests, a real-model voice test and a real-app flow check; ruff, pyright and TypeScript checks.

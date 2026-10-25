# Setshine

A personal AI companion for macOS that you talk to. It listens, thinks and answers out loud. You can interrupt it mid-sentence, and it runs on your Mac by default.

**Version 1.0.0** · Apple Silicon · Python 3.12 · local-first, with optional cloud models

![Setshine voice home](docs/images/voice-home.png)

## What it does

- **Voice conversation.** Hold <kbd>⌥ Space</kbd> in any app (or tap the sun) and speak, or switch on hands-free mode and just talk. Replies start speaking after the first phrase is ready, not after the whole answer.
- **Interruption.** Talk over Setshine in hands-free mode, or press <kbd>⌥ Space</kbd> or <kbd>Esc</kbd>, and it stops within one 20 ms audio block. Unspoken text from the old reply is dropped and never plays late. The conversation keeps exactly what you heard.
- **English, Hindi and Hinglish.** Whisper large-v3-turbo recognises all three. Sentences in Devanagari are spoken with a Hindi voice automatically.
- **Natural voices.** 54 local Kokoro neural voices (rated ones are marked) and the macOS voices. Optional cloud voices (OpenAI, ElevenLabs) are available with your own key.
- **Conversation modes.** Companion, Deep Thinking, Tutor, Brainstorming and Technical. These are prompting policies; the model stays the same.
- **Memory you control.** Setshine remembers only what you add or approve, and you can see, edit and delete every memory.
- **Safe Mac actions.** It can open allowed apps, check whether an app is running, open web links, set the volume, brightness and keyboard light, switch Wi-Fi and Bluetooth, connect Bluetooth devices, run approved Shortcuts and tell the time. Opening apps and sites asks first, with *Always allow*. There is no shell access: every action comes from a fixed, typed tool list, and permissions are enforced in code.
- **Browser control.** Setshine can do tasks in the browser you already use: read the page, fill in forms, click, choose and scroll. It asks per site, always asks before buying, sending, deleting or signing in, and never types passwords or card numbers. One-time setup is under Automation › Browser.
- **You can see when it's in control.** A glow around the screen and a "Setshine is …" bar with a Stop button show whenever it acts on your Mac.
- **Feeling in its voice.** Replies carry a tone (warm, empathetic, cheerful…) that shapes how they're spoken. It expresses care honestly; it doesn't claim to have feelings.
- **Local by default, cloud by choice.** Ollama runs the model on your Mac. OpenAI, Anthropic and Gemini are optional and need your own key plus explicit consent, and local-only mode blocks them entirely.

## Requirements

- A Mac with Apple Silicon. Built and measured on a MacBook Air M4 with 16 GB.
- [uv](https://docs.astral.sh/uv/) and Node.js 20 or later (to build the interface)
- [Ollama](https://ollama.com) for the language model
- whisper.cpp for speech recognition: `brew install whisper-cpp`
- About 9 GB of disk for the recommended models

## Install

```sh
make setup              # Python deps (with Kokoro voice) + UI build
make models             # voice models: shows sizes (~930 MB) and asks first
ollama pull qwen3.5:9b  # the language model (~7.6 GB on Apple Silicon)
make doctor             # confirms what's installed and working
make install-app        # builds Setshine.app into ~/Applications
```

Open **Setshine** from Applications or Spotlight. On first launch, a six-step setup checks Ollama, your microphone and your privacy choices, then ends with a real "Say hello" test. The first time you talk, macOS asks whether *Setshine* may use the microphone.

`make app` builds `dist/Setshine.app` without installing it. Re-run `make install-app` after changing the code, because the app runs from its own installed copy. During development, `make run` opens the window straight from the source tree.

Terminal alternatives, which are useful for diagnostics:

```sh
uv run setshine chat               # text conversation
uv run setshine voice              # push-to-talk (Enter to start and stop)
uv run setshine voice --hands-free # continuous listening with interruption
```

## Measured on this Mac (M4, 16 GB)

| Step | Measured |
|---|---|
| App startup (launch → window ready) | 0.79 s |
| `qwen3.5:9b` cold load | 4.9 s (first message after start or idle unload) |
| Time to first token, warm | 147 ms (bare prompt) · 0.5–0.75 s in a conversation with tools |
| Generation speed | 22.5 tokens/s |
| Speech recognition (large-v3-turbo) | 1.7–1.9 s with a fixed language · ~3.0 s with auto-detect |
| First spoken phrase (Kokoro) | 0.39 s |
| End of your speech → Setshine's first audio | 2.9–3.1 s (hands-free, real models; speech fed from a recording) |
| Interruption: audio silenced | < 1 ms after detection |
| Barge-in detection | 0.6–0.9 s after you start talking (includes a 0.35 s guard against false triggers) |
| Memory with the model loaded | 8.5 GB (unloads after 10 minutes idle) |

Speech recognition is the slowest step. See [docs/voice-pipeline.md](docs/voice-pipeline.md#latency-budget) for how to trade accuracy for speed. All numbers come from `make benchmark` and the hardware tests, and nothing here is estimated.

## Checks

```sh
make check          # ruff + pyright + TypeScript + the automated tests (no network, no paid APIs, no audio hardware)
make test-hardware  # real whisper.cpp + Ollama + Kokoro voice loop, including interruption
make flow-check     # drives the real app through the whole user flow (19 checks)
make page-check     # checks the browser page script in WebKit
make audit          # dependency vulnerability checks (pip-audit, npm audit)
```

## Documentation

| | |
|---|---|
| [Setup](docs/setup.md) | Install, first run, switching models |
| [Architecture](docs/architecture.md) | Components, data flow, the state machine, packaging |
| [Voice pipeline](docs/voice-pipeline.md) | Capture, VAD, STT, TTS, turn-taking, interruption |
| [Model providers](docs/model-providers.md) | Local and cloud options, costs, **implementation status** |
| [Security](docs/security.md) | Threat model, tool policy, secrets, prompt injection |
| [Privacy](docs/privacy.md) | What's stored, what leaves the Mac, how to delete it |
| [Dependencies](docs/dependencies.md) | Advisory and licence audit |
| [Testing](docs/testing.md) | Test layout, fakes, hardware and flow checks |
| [Troubleshooting](docs/troubleshooting.md) | Common problems and fixes |
| [Roadmap](docs/roadmap.md) | Done, not done, next |
| [Decisions](docs/architecture-decisions/) | Why the main choices were made |

## Status

**1.0.0 is a complete local build.** Every part of the user flow works end to end on this Mac, and the flow check drives all of it through the real app. It is **not yet a release candidate**:

- The app is ad-hoc signed for this Mac, not notarised for distribution.
- Cloud providers are tested against recorded API responses but not yet with real keys.
- Interrupting by voice through laptop speakers has no acoustic echo cancellation.
- The licence and app identifier are placeholders awaiting the owner's choice.

See [docs/roadmap.md](docs/roadmap.md).

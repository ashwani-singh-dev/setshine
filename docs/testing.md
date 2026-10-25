# Testing

```sh
make test            # default suite: no network, no paid APIs, no audio hardware
make check           # ruff + pyright + tsc + the default suite
make test-hardware   # real whisper.cpp + Ollama + Kokoro voice loop (needs the models)
make flow-check      # drives the real app through the whole user flow
make page-check      # runs the browser page script in WebKit against a test form
make audit           # pip-audit + npm audit
```

Last run (25 Oct 2026, M4):
- **222 passed, 1 deselected** (the hardware test) in about 6 s. Every test runs against fake hardware: no test touches the real display, keyboard light, Wi-Fi or Bluetooth.
- The hardware test passed separately (about 58 s).
- **The flow check passed all 19 checks.**
- **The page check passed 26 of 26.**
- Ruff, pyright (standard mode) and `tsc --strict` report no errors.
- `make audit` found no known vulnerabilities (Python and npm), including the new `pyobjc-framework-IOBluetooth`.

## The flow check

`scripts/ui_flow_check.py` starts the real app with a scratch data folder and the real local model, then clicks and types like a user:

1. Onboarding.
2. A streamed reply.
3. A tool with no approval needed (time).
4. A tool needing approval, declined.
5. *Always allow* for an app: asked once, then opened again without asking; the on-screen overlay shown both times; the entry listed in Automation and removed; browser setup shown.
6. Replies carry a tone label and the tone tag never shows.
7. Saving a memory through its approval dialog.
8. That memory being used and listed under "Memories used".
9. Stopping a reply.
10. Retry without a duplicate message.
11. Opening a conversation from History.
12. Deleting it with Undo.
13. A settings change applying at once, and the emotional expression setting.
14. The global ⌥Space shortcut registering.
15. ⌥Space driving push-to-talk (a synthetic hot-key event through the registered handler).

Step 5 really opens Notes (and quits it afterwards if it wasn't running).

## The page check

`scripts/browser_page_check.py` evaluates the exact page script Setshine sends to browsers inside WKWebView (Safari's engine), against `tests/fixtures/browser_form.html`. It checks:

- the page view: hidden elements left out, password and card fields marked and never read, dropdown options listed, off-screen elements marked;
- typing that fires the input events frameworks listen for, with hostile text arriving as a literal value;
- refusals for password and card fields;
- choosing and ticking;
- submitting the right form;
- clicking, scrolling with stable element numbers, stale and unknown commands;
- the in-page glow.

It needs no browser settings.

It prints PASS or FAIL per step and exits non-zero on any failure.

## Layout

| Folder | What it covers |
|---|---|
| `tests/unit` | Settings validation and migration, redaction, secret storage, the state machine, the context window, prompts, speech segmentation, VAD, endpointing and barge-in, SQLite migrations and FTS escaping, memory consent, verified downloads |
| `tests/contract` | Every LLM adapter against its real wire format (Ollama NDJSON, OpenAI / Anthropic / Gemini SSE) through the real SDKs and mock transports: streaming, tool calls, usage, cancellation, and auth, quota, missing-model and server errors, plus key redaction in errors |
| `tests/security` | Tool and policy enforcement: unknown tools, invalid arguments, shell and argument injection, URL validation, the runner allow-list and timeouts, confirmations, *Always allow* (apps, sites, subdomains, lookalike domains, never for sensitive actions), duplicate suppression, per-turn caps, local-only and consent checks at request time. Browser control against a fake bridge: per-site permission, risky clicks, secret fields, form submission, stale elements, cloud disclosure, page-view compaction, and that model text never enters AppleScript |
| `tests/unit` (controls, tone) | Mac controls against fake hardware (brightness, keyboard light, Wi-Fi, Bluetooth, devices, a stuck Bluetooth call), tone tags in streamed text and their effect on the voice, and the on-screen overlay's show/hide logic |
| `tests/voice` | The orchestrator with fakes: text and push-to-talk turns, empty audio, STT errors, push-to-talk interruption with stale-audio checks, hands-free barge-in, speculative STT, stop, superseded turns, rapid start/stop cycles, TTS fallback, mic permission denied, retry without duplicates, approvals, prompt injection through tool calls, memory retrieval and disable, history off, logs free of content |
| `tests/automation` | App catalogue (bundle parsing, aliases, allow-list) and `AppService` (model selection, approved downloads, key handling, delete-all, speech files) |
| `tests/integration` | `hardware`-marked: the real models end to end, including an interruption |

## Fakes

`tests/fakes.py` holds labelled doubles: `FakeLLM` (scripted events, with optional delays and exceptions), `FakeSTT`, `FakeTTS`, `FakeMic` (pushes frames like PortAudio's callback) and `FakeSpeaker` (consumes audio in scaled real time on a thread and emits started/finished events). Their ids start with `fake`, and the app never imports them.

`tests/conftest.py` builds a full container through `bootstrap.Overrides` with these fakes, a temporary data directory, an in-memory secret store and fake `.app` bundles. Tests drive the real orchestrator, engine, executor, database and policy code.

Cloud SDK tests use `httpx2.MockTransport` (the current SDKs are built on `httpx2`); Ollama tests use `httpx.MockTransport`.

## What isn't covered automatically

- **Real microphone and speaker.** The suite never opens audio devices. `make audio` checks them by hand (it was run during development: built-in mic capture works). The hardware test uses a fake mic fed with synthesised speech and a silent fake speaker.
- **Echo cancellation quality with loudspeakers.** Tested with synthetic echo only. Real-room behaviour needs manual testing.
- **Live cloud APIs.** No keys were available. The adapters are verified against recorded wire formats; use Settings › AI Models › Test with your key.
- **Changing Wi-Fi, Bluetooth, brightness and the keyboard light on real hardware.** The tools are tested against fakes, and reading the real state was checked by hand (brightness, keyboard light, Wi-Fi and Bluetooth all read correctly). Actually switching Wi-Fi or Bluetooth off was deliberately not tried on the development Mac.
- **Browser control in a real browser.** The page script is verified in WebKit by `make page-check`, and the AppleScript layer is tested with a fake runner. Driving Brave, Chrome or Safari end to end needs the browser's "Allow JavaScript from Apple Events" setting, which hasn't been turned on yet on this Mac.
- **The native overlay's look.** It was built, shown, relabelled, stopped and hidden in a real process, and screenshots were reviewed. Its rendering isn't checked automatically.
- **The React UI.** There are no JS unit tests. The UI is type-checked, and `scripts/ui_snapshots.py` drives the real app (isolated data folder) through every screen, including a real conversation and an approval dialog, and saves screenshots for review.
- **Packaging.** `Setshine.app` was launched and checked by hand: LaunchServices registration, microphone permission identity, the hot key, and clean quit. Not automated.
- **CI.** `.github/workflows/check.yml` hasn't run yet, because the repository has no remote.

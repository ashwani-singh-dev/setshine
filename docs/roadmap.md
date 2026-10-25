# Roadmap

## Done in 1.0.0

- Voice conversation with push-to-talk and hands-free modes, streaming replies, interruption by key or by voice, stale-audio suppression, and speculative transcription.
- English, Hindi and Hinglish recognition (Whisper large-v3-turbo); per-sentence Hindi or English voices (Kokoro); the macOS voice as fallback.
- Local model through Ollama (`qwen3.5:9b`, MLX runner), with capability detection, context budgeting, summaries of older turns, and five conversation modes.
- OpenAI, Anthropic and Gemini adapters with consent and policy enforcement and fallback. **Verified against recorded wire formats only.**
- User-approved long-term memory, searchable history with retention, and full deletion.
- Seven typed tools with allow-lists, confirmations, timeouts and an audit log.
- The full design-system UI: Voice, History, Explore, Memory, Automation, Settings (six sections), onboarding, context panel, light and dark themes.
- Diagnostics with measured latencies, `doctor`, benchmark and audio scripts.
- **A double-clickable `Setshine.app`** (`make install-app`): native launcher, icon, its own microphone permission, and a runtime installed outside `~/Documents`. Ad-hoc signed, for this Mac.
- **Global ⌥Space push-to-talk** from any app (Carbon hot key; no Accessibility permission). In hands-free mode, ⌥Space interrupts.
- Cloud voices (OpenAI, ElevenLabs) selectable in Settings › Voice, behind key and consent.
- **Browser control** of the browser you already use: read, click, type, choose, tick, scroll, go back. It asks per site and always before risky steps, and it never types secrets.
- **Always allow** for apps and sites, managed in Automation.
- **An on-screen indicator** (screen-edge glow and a Stop bar) while Setshine acts.
- **Emotional tone:** the model tags each reply with a tone, which shapes the voice's pace and pitch (or a cloud voice's delivery) and shows as a label. Three levels of expressiveness. It's honest about being an AI.
- **Mac controls:** display brightness, keyboard light, Wi-Fi, Bluetooth and Bluetooth devices, plus a status read.
- Automated tests, a real-model voice test, a 19-check flow check that drives the real app, a WebKit check of the browser page script, dependency audits (`make audit`), and a CI workflow.

## Needed before a release candidate

- **A distributable app:** a frozen runtime (py2app or Briefcase), Developer ID signing, notarisation and a permanent bundle identifier in place of `com.example.setshine`. Today's `Setshine.app` is a local build for this Mac.
- **Live verification of cloud providers and voices** with real keys. Everything is wired up and tested against recorded responses.
- **Acoustic echo cancellation** (macOS voice-processing I/O) for reliable barge-in through laptop speakers.
- **Choose a license.** The current one is a placeholder.
- **Run CI** on a hosted runner. `.github/workflows/check.yml` exists but hasn't run, because the repository has no remote yet.
- **Faster recognition:** a persistent whisper process, single-pass language ID, or CoreML/ANE encoder support.
- **Browser control verified live** in Brave, Chrome and Safari (needs "Allow JavaScript from Apple Events" turned on). Also: support for pages inside iframes and shadow DOM, which the page script doesn't reach yet.

## Next

- Partial transcripts that keep up with large-v3-turbo (they currently switch off automatically when recognition takes more than 0.9 s).
- Optional embedding-based memory retrieval, local by default.
- More reversible macOS tools: reminders and calendar read and write, Music control, Focus modes, each behind the same policy.
- A menu-bar mini player with the orb.

## Later: optional, off by default

- **Screen understanding.** An explicit capture action with a visible indicator, excluded apps, local processing where possible, and disclosure before anything is sent to a cloud model. This would also extend control beyond the browser to any app, through Accessibility.
- **Web research.** A dedicated service with configurable providers, source attribution and timeouts; disabled by default.
- **Advanced agents.** Multi-step plans that show each step for approval, built on the same tool executor. No shell access.

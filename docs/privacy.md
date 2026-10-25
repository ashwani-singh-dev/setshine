# Privacy

Setshine keeps your data on your Mac unless you choose a cloud model or voice.

## What's stored, and where

Everything lives in `~/Library/Application Support/Setshine/` (directory mode 0700, files 0600). **Settings › Privacy › Show in Finder** opens it.

| Data | File | Kept for | You control it in |
|---|---|---|---|
| Settings, including apps and sites you chose to *Always allow* | `settings.json` | Until changed | Settings, Automation › Always allowed |
| Conversation history | `setshine.db` (SQLite) | 30 days by default (7, 90, 365 days or forever) | Settings › Privacy, History |
| Memories you approved | `setshine.db` | Until you delete them | Memory |
| Tool activity log | `setshine.db` | Until "Delete all data" | Automation |
| Logs (no conversation text) | `logs/setshine.log` (2 MB × 4 rotation) | Rotated | — |
| Voice models | `models/` | Until you delete them | — |
| API keys | macOS Keychain, not the folder | Until removed | Settings › AI Models |

**Audio is not kept.** Each utterance is written to a private temporary file for whisper.cpp and deleted as soon as it's transcribed. The temp folder is also emptied at startup and shutdown. Partial audio from a mic test is only metered, never stored.

**Logs** record events, timings, error codes and lengths. They never record message text, transcripts or memories (a test checks this), and keys are redacted.

## What leaves the Mac

Nothing, in the default configuration. Ollama, whisper.cpp, Kokoro and macOS speech all run locally.

If you allow a cloud provider and choose one of its models, each reply request sends that provider:

- the system prompt (mode, style, today's date and the summary of earlier turns),
- the recent conversation that fits the context window,
- the memories relevant to your latest message,
- the list of available tools and the results of any tools run in that reply.

**Browser control with a cloud model** also sends the text of the pages Setshine reads (titles, visible text, form labels and the values of ordinary fields; never password or card fields). The site permission dialog says so whenever a cloud model is in use. With the local model, page text stays on the Mac.

It doesn't send your audio (transcription stays local), other conversations, or unrelated memories. A cloud voice (OpenAI speech or ElevenLabs, if enabled) receives the text of each sentence it speaks. The model picker and the composer show **Cloud** and the provider's name whenever this applies.

Model downloads contact Hugging Face, GitHub or Ollama's registry, and only after you approve them.

## Controls

- **Local-only mode** (on by default) blocks every cloud model and voice in the service layer, not just in the UI.
- **Per-provider consent.** Each cloud provider must be allowed separately, with a description of what it will receive.
- **History.** Turn it off and conversations live only in memory for the session; nothing is written to disk.
- **Long-term memory.** Turn it off and no memories are used or saved. Existing ones are kept until you delete them.
- **Delete:** a single conversation (with Undo), all conversations, a single memory, all memories, or **Delete all data** (conversations, memories and the tool log; settings, keys and models stay).

## Memory consent

Setshine never decides on its own to remember something. A memory is created only when you add it on the Memory screen, or when you ask Setshine to remember something and approve the dialog. Text that looks like a password, key, card or account number is refused outright. Health, finances, identity documents and similar topics get an extra warning.

## Permissions

| Permission | Why | When it's requested |
|---|---|---|
| Microphone | To hear you | The first time you talk or test the mic. macOS shows its own prompt naming Setshine. |
| — | The global ⌥Space shortcut | Needs no permission. It registers only that key combination and doesn't monitor typing. |
| Automation (per browser) | Browser control | The first time Setshine controls that browser. The browser's own "Allow JavaScript from Apple Events" setting is also needed. |
| Bluetooth | Turning Bluetooth on or off, connecting devices | The first time a Bluetooth tool runs |
| — | Opening apps and links, volume, brightness, keyboard light, Wi-Fi, Shortcuts | Need no special permission |

Setshine reads permission state but never claims to grant it; every change happens in System Settings. `Setshine.app` holds its own microphone permission. When you run Setshine from a terminal instead (`make run`), macOS attributes it to that terminal app (for example VS Code or Terminal).

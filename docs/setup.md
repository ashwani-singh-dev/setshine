# Setup

## 1. Prerequisites

```sh
brew install whisper-cpp          # speech recognition (Metal)
curl -LsSf https://astral.sh/uv/install.sh | sh   # if uv isn't installed
# Node.js 20+ (for building the interface), e.g. via nvm or brew install node
# Ollama: download the app from https://ollama.com and open it once
```

## 2. Install Setshine

```sh
git clone <your copy> setshine && cd setshine
make setup
```

`make setup` runs `uv sync --extra kokoro --extra cloud` (Python 3.12 environment in `.venv`), then `npm ci` and the UI build.

- Leave out `--extra cloud` if you never want the cloud SDKs installed. Setshine runs without them, and cloud providers then show "support isn't installed".
- Leave out `--extra kokoro` to use only the macOS voice. That skips onnxruntime and espeak-ng (GPL-3.0).

## 3. Download models

```sh
make models              # Whisper large-v3-turbo, Kokoro, Silero VAD: ~930 MB, asks first
ollama pull qwen3.5:9b   # ~7.6 GB
make doctor              # shows what's installed and working
```

Every file is checked against its published SHA-256. You can also install models from inside the app (Settings › AI Models and Settings › Voice), which shows each size and asks before downloading.

## 4. Install the app

```sh
make install-app   # builds Setshine.app and copies it to ~/Applications
```

Then open **Setshine** from Applications or Spotlight. `make app` builds `dist/Setshine.app` without copying it. The app runs from its own installed copy in `~/Library/Application Support/Setshine/runtime`, so **quit Setshine and re-run `make install-app` after changing the code**. For development, `make run` opens the window straight from the source tree.

## 5. First run

Setup walks through six steps:

1. **Welcome.**
2. **On this Mac or Cloud.**
3. **Model.** Detects Ollama and lists installed models.
4. **Microphone and speaker.** Shows the real permission state and offers a live level test.
5. **Privacy.** Memory, history and local-only mode.
6. **Try it.** Say hello; this completes only after a real reply.

Steps 3, 4 and 6 can be skipped, and typing always works.

The first time you talk, macOS asks whether **Setshine** may use the microphone. (If you start it with `make run` from VS Code or Terminal, macOS asks on behalf of that app instead.)

**Talk from any app:** hold ⌥Space anywhere, speak, release. This works while Setshine is running (the window may be hidden), needs no Accessibility permission, and can be turned off in Settings › Voice.

## Switching models and voices later

- **Language model:** the picker in the titlebar, or Settings › AI Models. Installs show their size and ask first.
- **Cloud:** paste a key in Settings › AI Models, allow the provider in Settings › Privacy (and turn off local-only mode), then pick its model. Use **Test** first.
- **Voice:** Settings › Voice: engine (Kokoro or macOS), main voice, Hindi voice, rate, with previews.
- **Recognition language:** Settings › Voice › Language. Auto-detect is about a second slower than a fixed language.
- **Talk mode:** push-to-talk (default) or hands-free.

## Using a different data folder

Set `SETSHINE_HOME=/path` before starting. Tests and the screenshot script use this to stay out of your real data.

## Building just the interface

```sh
cd ui && npm run build    # → src/setshine/ui/static/index.html (git-ignored)
```

`npm run dev` serves the UI in a browser for layout work; without the app around it, the page shows "Setshine's engine isn't connected" instead of fake data.

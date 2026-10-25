# Model providers

## Implementation status

| Capability | Provider | Status | Evidence |
|---|---|---|---|
| Language model | **Ollama** (`qwen3.5:9b`) | ✅ Implemented and tested | Real model: text, tools, Hindi, voice loop; mocked contract tests |
| Language model | OpenAI (Chat Completions) | 🟡 Implemented, not verified live | Real SDK against recorded SSE streams; no API key in this build |
| Language model | Anthropic (Messages) | 🟡 Implemented, not verified live | Real SDK against recorded SSE streams; no API key |
| Language model | Google Gemini | 🟡 Implemented, not verified live | Real SDK against recorded SSE streams; no API key |
| Apple MLX inference | via Ollama's MLX runner | ✅ In use | Ollama runs `qwen3.5:9b` with `runner: mlx` on this Mac |
| Apple MLX inference | Separate `mlx-lm` adapter | ⚪ Planned | Not needed while Ollama provides MLX |
| Speech recognition | **whisper.cpp** (large-v3-turbo q5_0) | ✅ Implemented and tested | Real model, English and Hindi |
| Speech recognition | faster-whisper | ⚪ Not evaluated | — |
| Speech recognition | Cloud STT | ⚪ Planned | — |
| Speech synthesis | **Kokoro** v1.0 (54 voices) | ✅ Implemented and tested | Real model, English and Hindi voices |
| Speech synthesis | macOS `say` | ✅ Implemented and tested | Real synthesis incl. Hindi "Lekha" |
| Speech synthesis | OpenAI speech | 🟡 Implemented, selectable in Settings › Voice, not verified live | Policy and availability tests |
| Speech synthesis | ElevenLabs | 🟡 Implemented, selectable in Settings › Voice, not verified live | Policy and availability tests |
| Voice activity | Silero VAD v5 | ✅ Implemented and tested | Real-model voice test |
| Voice activity | Energy VAD (fallback) | ✅ Implemented and tested | Unit tests |
| Memory | SQLite + FTS5 | ✅ Implemented and tested | |
| Embeddings / vector search | — | ⚪ Planned | Keyword search (FTS5) was enough so far |
| Screen understanding | — | ⚪ Planned | |
| Web research | — | ⚪ Planned | |

✅ implemented and tested · 🟡 implemented, needs live verification · ⚪ planned or not evaluated

## Local (free, private)

### Ollama

Install it from [ollama.com](https://ollama.com) and keep the app running. Setshine talks to `http://127.0.0.1:11434` only; the setting refuses any other host, so "On this Mac" stays true. It reads each model's real capabilities from `/api/show`, never pulls a model without asking, and unloads idle models after 10 minutes (`llm.ollama.keep_alive`).

Models offered in Settings › AI Models, with the download size shown before you confirm:

| Model | Download | Notes |
|---|---|---|
| `qwen3.5:9b` | 7.6 GB (measured: Ollama chose an MLX nvfp4 build) | **Default.** Best quality that fits 16 GB comfortably. Tools, reasoning, vision, Hindi. 8.5 GB resident. |
| `qwen3.5:4b` | ~4.0 GB (listed) | Faster, less depth |
| `gemma4:e4b` | ~6.6 GB (listed; varies by build) | Google, multilingual |
| `llama3.2:3b` | ~2.0 GB (listed) | Small and quick, weaker reasoning |

Larger models (27B and up) don't fit in 16 GB alongside speech models and are deliberately not listed. Any chat model you pull with `ollama pull` also appears.

**Measured** on the M4 / 16 GB with `make benchmark`: `qwen3.5:9b` loads cold in 4.9 s and then gives its first token in 147 ms at 22.5 tokens/s (8K context). Local models won't match leading cloud reasoning models, and Setshine doesn't claim otherwise.

### whisper.cpp

`brew install whisper-cpp`. Model files are downloaded by `make models` or from Settings › Voice, and are checked against their published SHA-256.

| Model | Size | Use |
|---|---|---|
| large-v3-turbo q5_0 | 574 MB | **Default.** English, Hindi, Hinglish |
| small (multilingual) | 488 MB | Faster, weaker Hindi |
| base.en | 148 MB | Fastest, English only |

### Kokoro

`uv sync --extra kokoro` installs kokoro-onnx, onnxruntime and phonemizer with espeak-ng. Model files total 354 MB. The voices cover American and British English, Hindi, Spanish, French, Italian, Portuguese, Japanese and Mandarin (Japanese and Mandarin are marked experimental). Settings › Voice has previews and quality grades from the model card where published.

**Licences.** Kokoro weights are Apache-2.0, kokoro-onnx is MIT, and **espeak-ng is GPL-3.0**. Check what that means before distributing a build that bundles it.

## Cloud (optional, your key, your cost)

Turned off by default. To use one:

1. Settings › AI Models → paste a key. It's saved in the macOS Keychain (environment variables also work for development).
2. Settings › Privacy → turn off local-only mode and allow that provider. Setshine states what will be sent.
3. Choose the model from the picker, which shows a **Cloud** badge. Use **Test** to confirm the model ID and your key with one tiny request.

| Provider | Default model ID | SDK | Notes |
|---|---|---|---|
| OpenAI | `gpt-5.5` | `openai` 3.x, Chat Completions | Reasoning models get `reasoning_effort` low (high in Deep Thinking) |
| Anthropic | `claude-sonnet-5-5` | `anthropic` 2.x, Messages | Tool use via content blocks |
| Google Gemini | `gemini-flash-latest` | `google-genai` 2.x | Thought signatures are echoed back with tool calls; automatic function calling is disabled so tools always go through Setshine |

Model IDs change often and the public sources disagreed when this was written, so the defaults are editable and should be confirmed with **Test**. Each request sends the system prompt, the conversation window, the relevant memories and the tool list; see [privacy.md](privacy.md). Costs depend on your plan with the provider. Setshine shows token usage in Diagnostics but doesn't estimate prices.

### Fallback

Settings › AI Models › Fallback can name a cloud provider to try if the local model fails *before* answering (Ollama not running, model missing, timeout). Cloud fallback only happens for a provider you've allowed. When it happens, the reply says so in a notice. Policy errors are never retried elsewhere.

## Adding a provider

1. Implement the protocol in `core/protocols.py` (`LLMProvider`, `SpeechToTextProvider` or `TextToSpeechProvider`) in a new module under `providers/`. Translate to and from the internal types and raise typed `ProviderError`s.
2. Register it: a factory in `LLMRegistry` (or `SpeechServices`), and a location (`local` or `cloud`).
3. Add settings fields (a model ID, a base URL if needed) and, for cloud, a secret name in `security/secrets.SECRET_ENV`.
4. Add it to the contract tests in `tests/contract/` with recorded wire responses.
5. Document it here and update the status table.

The engine and voice pipeline don't change.

# Dependencies

Run `make audit` to repeat the advisory checks. Last run on 25 Oct 2026.

## Security advisories

| Ecosystem | Tool | Result |
|---|---|---|
| Python (locked, all extras) | `pip-audit` 2.10 over `uv export` | No known vulnerabilities |
| UI (npm) | `npm audit` | 0 vulnerabilities |

## Licences

Runtime Python packages, including both optional extras, are 41 MIT, 16 BSD, 13 Apache-2.0 and 1 PSF, plus these worth knowing about:

| Package | Licence | Notes |
|---|---|---|
| `phonemizer` (via the `kokoro` extra) | **GPL-3.0-or-later** | Converts text to phonemes for Kokoro |
| `espeakng-loader` (via the `kokoro` extra) | none declared; bundles **espeak-ng (GPL-3.0)** | Ships the espeak-ng library |
| `kokoro-onnx` | MIT | Checked in the wheel's LICENSE file (no metadata classifier) |
| `certifi` | MPL-2.0 | Weak copyleft; unmodified use is fine |

The UI's production dependencies (React, React DOM and their three helpers) are MIT. Fonts (Instrument Sans and IBM Plex Mono) are SIL OFL 1.1. Kokoro's model weights are Apache-2.0, Whisper's are MIT, and Silero VAD is MIT. The model `qwen3.5:9b` is downloaded by Ollama under its own licence; check ollama.com before redistributing it.

**Before distributing a build:** the `kokoro` extra brings GPL-3.0 code into the process. Distributing it with a closed licence would need legal review, or a build without Kokoro (the macOS voice works without it). Setshine's own licence is still a placeholder; see `LICENSE`.

## Policy

- Runtime, optional-provider and development dependencies are kept separate (`pyproject.toml` extras and `dev` group).
- Python versions have upper bounds and are locked in `uv.lock`; UI versions are pinned exactly.
- Heavy runtimes are optional: a local-only install needs neither the cloud SDKs nor Kokoro.

# 4. Speech: whisper.cpp large-v3-turbo and Kokoro

**Status:** accepted · 2026-10-25

**Speech recognition.** whisper.cpp was installed with Metal support. The user needs English, Hindi and Hinglish, which rules out English-only models; large-v3-turbo q5_0 (574 MB) is the most accurate multilingual option that fits. It runs as one subprocess per utterance (process start and model load from the page cache are about 0.15–0.3 s) because it's simple, robust and leaves no daemon. Measured: about 1.2 s encoder per pass on the M4 GPU; 1.7–1.9 s per utterance with a fixed language, about 3.0 s with auto-detect. A reduced audio context broke turbo's output. mlx-whisper would need PyTorch, Numba and SciPy and wasn't adopted. Mitigations: greedy decoding, speculative transcription during trailing silence, and a language setting.

**Speech synthesis.** Kokoro 82M through kokoro-onnx on CPU: natural voices with Hindi voices included. Measured 0.39 s for a clause; CPU was faster than CoreML. The macOS voice is the zero-download fallback. The speech planner keeps the first chunk short to cut time to first audio, and routes Devanagari sentences to the Hindi voice.

**Consequences.** Recognition latency dominates the voice loop (end of speech to audio is about 3 s). espeak-ng (GPL-3.0) comes with Kokoro; keep it an optional extra.

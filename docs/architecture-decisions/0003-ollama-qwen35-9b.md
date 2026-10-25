# 3. Local language model: Ollama with qwen3.5:9b

**Status:** accepted · 2026-10-25

**Context.** M4 with 16 GB, shared with speech models and the UI. The user asked for the best model that fits and speaks English, Hindi and Hinglish.

**Decision.** Ollama as the runtime (already installed: model management, streaming, tool calling, capability reporting), with `qwen3.5:9b` as the default. On Apple Silicon, Ollama chose its MLX runner (nvfp4), which covers the "Apple MLX" option without a second runtime.

**Measured.** 7.6 GB download, 8.5 GB resident at 8K context, 4.9 s cold load, 147 ms first token warm, 22.5 tokens/s. It handles tools and Hindi. `qwen3.6` starts at 27B (too large), and `gemma4:e4b` is 6.6–9.5 GB.

**Consequences.** Replies start well within voice latency budgets, but the model uses half the RAM. It unloads after 10 minutes idle. `qwen3.5:4b` is offered for speed.

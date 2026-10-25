# 6. Privacy: local-only by default, consent per provider, checks at request time

**Status:** accepted · 2026-10-25

**Decision.** `privacy.local_only` defaults to on. A cloud provider needs a key, local-only off, and explicit per-provider consent recorded in settings. `PrivacyGuard` is checked when a provider is resolved **and** by `GuardedProvider` on every request, so a stale reference can't leak data after you turn cloud off. Ollama's URL must be loopback. Memories are created only from your own input or your approval. History has retention and can be turned off. Logs carry no content.

**Consequences.** Fallback to cloud is opt-in and announced. The UI labels every cloud model and composer with the provider's name.

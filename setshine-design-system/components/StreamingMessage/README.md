# StreamingMessage

An assistant reply while it arrives, with Stop, and an honest end state when cut short.

**Provide:** `text` so far, `state` (`streaming` · `done` · `stopped` · `interrupted`), `onStop`, `speaking` when playback follows the text.

- `interrupted` (the user spoke over it) and `stopped` fade the tail and add a marker; drop the unspoken remainder — never keep "speaking" an old reply.
- `aria-live="polite"` while streaming; don't announce every token elsewhere.
- No reasoning traces: show the reply, not invented thoughts.

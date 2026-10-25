# VoiceOrb

The Setshine sun: the voice orb that rises, rests on the horizon or dips to show the voice pipeline's real state.

**Provide:** `state` — `idle` · `listening` · `transcribing` · `thinking` · `speaking` · `interrupted` · `error` — from the voice controller; `level` (0–1 RMS) from the mic while listening and from playback while speaking; `size` (default 168); `onClick` to make it a push-to-talk target.

| State | What moves |
|---|---|
| idle | Sun one-third set, faint ripples, no motion |
| listening | Sun fully risen, cool `orb-cool` rim; halo, rim offset and ripples follow `level` |
| transcribing | Sun nearly risen, ripples draw in |
| thinking | Slow cool sweep across the sun, ripples breathe in sequence |
| speaking | Sun risen; halo, scale and ripples follow playback `level` |
| interrupted | Sun drops fast and desaturates — the old reply stops at once |
| error | Sun turns `danger`, half set, still |

- Never set `thinking` or pass invented levels to look busy; without audio data omit `level` and the orb holds still.
- Pair it with a one-line status (`caption`) and visible controls — the orb is never the only way to stop or mute.
- Reduced motion: sweeps and ripples stop, position and colour still change.

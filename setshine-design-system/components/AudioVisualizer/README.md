# AudioVisualizer

Mirrored level bars drawn only from real audio levels — accent for the mic, tide for playback.

**Provide:** `levels` (recent 0–1 RMS frames, oldest first), `bars`, `source`, `paused`, `height`, `label` if it's the only indicator.

- No data → a flat line. Never animate random bars.
- Use beside the orb in compact layouts (menu-bar panel, collapsed workspace) or inside the listening banner.

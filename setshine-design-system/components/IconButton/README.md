# IconButton

Square icon-only button with a required accessible label and optional tooltip.

**Provide:** `icon`, `label` (also the tooltip text), `variant`, `size`; `active` for toggles (mute, context panel) — it sets `aria-pressed`.

- Turn `tooltip` on wherever the icon isn't self-evident; add `shortcut` when a key exists.
- `lg` is round (`radius-pill`) and reserved for the composer's Send/Stop and the push-to-talk button.
- `active` paints `accent-soft` behind an `accent` glyph — use it for state, not emphasis.

# Icon

The Setshine glyph set: 16px grid, 1.5px round strokes, drawn in `currentColor`.

**Provide:** `name` (see `IconName`), optional `size` (12–24) and `title` when the icon is the only label.

- Colour comes from the parent's `color` — set `fg-muted` for idle icons, `fg` on hover, `accent` only for the active nav item and selected states.
- Decorative by default (`aria-hidden`). Give `title` only when no text sits beside it; icon-only buttons get their name from `IconButton`'s `label` instead.
- Mode glyphs (`companion`, `deep`, `tutor`, `brainstorm`, `technical`) belong to `ModeSelector`; `voice` is the brand glyph and the Voice nav item.
- Don't mix in another icon family, and don't fill outlines to show selection — selection is a fill on the container.

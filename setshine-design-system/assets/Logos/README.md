# Logos

The mark is a half-sun setting on a horizon, with three reflection lines below it. The wordmark is Instrument Sans 600 converted to outlines.

- `setshine-lockup-dark.svg` — mark in `accent` (dark value `#F4A261`), wordmark in `fg` (`#ECEDF0`). Use on `surface-0` and `surface-1` in the dark theme.
- `setshine-lockup-light.svg` — mark in `accent` (light value `#A9501A`), wordmark in `fg` (`#16171B`). Use on light surfaces.
- `setshine-mark.svg` — the mark alone in `#F4A261`, for dark grounds: app icon art, the About window.
- `setshine-mark-light.svg` — the mark alone in `#A9501A`, for light grounds.
- `setshine-mark-mono.svg` — single ink `#16171B`, for print, single-colour contexts and the template for a menu-bar template image (macOS recolours template images).

Leave clear space of half the mark's width on every side. Don't recolour outside these inks, add effects, or set the wordmark in any other face. In React, use the `Mark` component (it follows the theme) and set the word as text.

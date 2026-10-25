# Using this design system in your project

This folder is the Setshine design system: tokens, components, guidelines, fonts, the logo and icons.

## Start here
1. `README.md` — the brand rules: colour, type, spacing, motion, voice and copy, accessibility.
2. `screens.md` — how the screens are laid out, the navigation map, and the data each screen expects from the backend.
3. `components/<Name>/README.md` — when and how to use each component.

## Files
| File | What it is |
|---|---|
| `tokens.json` | Every design token (source of truth) |
| `tokens.css` | The same tokens as CSS variables, with dark (default) and light themes via `<html data-theme="light">`, plus the @font-face rules |
| `fonts/` | Instrument Sans (variable) and IBM Plex Mono (SIL Open Font License) |
| `components/src/*.tsx` | React + TypeScript source for all 28 components (`import * as React from 'react'`) |
| `components/bundle.css` | Component styles (`ss-` class prefix) and motion variables |
| `components/index.d.ts` | Props for every component |
| `components/bundle.js` | Pre-built browser bundle (`window.Setshine`), handy for quick prototypes |
| `assets/Logos`, `assets/Icons` | SVG logo lockups, marks, and icons |

## In a React + TypeScript app
- Copy `components/src/` into your source tree (for example `src/design-system/`).
- Import `tokens.css`, then `components/bundle.css`, once at the app root. Keep `fonts/` next to `tokens.css`.
- Use the components: `import { VoiceOrb, Composer, AppShell } from './design-system'`.
- Keep voice state, provider data, memory and tool execution in your own stores and adapters. Pass them in as props.

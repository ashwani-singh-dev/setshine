# Icons

These are the Setshine glyph set as standalone SVGs, matching the paths in the `Icon` component: a 16px grid, 1.5px round strokes, outline only.

These files use a fixed neutral ink, `#7D828C`, so they read on both light and dark grounds (an `<img>` can't inherit colour). In React, use `Icon` instead. It draws in `currentColor` and follows the theme. For other inks, change the `stroke` attribute (and the `fill` of the three dots in `more.svg`).

- Navigation: `voice` (brand glyph), `history`, `explore`, `memory`, `automation`, `settings`, `sidebar`
- Voice: `mic`, `mic-off`, `speaker`, `stop`, `pause`, `play`
- Modes: `companion`, `deep`, `tutor`, `brainstorm`, `technical`
- Status: `check`, `check-circle`, `x-circle`, `alert`, `info`, `activity`, `lock`
- Providers: `device` (on this Mac), `cloud`
- Actions: `send`, `plus`, `search`, `copy`, `retry`, `edit`, `trash`, `more`, `external`, `x`, `keyboard`, and the four chevrons

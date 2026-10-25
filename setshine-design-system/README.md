Setshine is a voice-first AI companion for macOS. The interface should feel like a calm room at dusk: dark, quiet, and lit by one warm source — the sun-shaped voice orb. Everything else steps back so the conversation can lead. Build every screen from the tokens and components here; the **Screens** section says how they assemble.

## Principles

1. **Voice first, never voice only.** The orb and push-to-talk lead the home screen, and a text composer is always one keystroke away. Every voice state has a visible control to stop, mute or interrupt it.
2. **Honest state.** Animation, status and copy report what the system is actually doing. Don't animate "thinking" to look busy, don't call a provider connected because a mock exists, and don't say something succeeded before the operation returns.
3. **One light source.** `accent` (Shine) is the only warm hue. Use it on the orb, the one primary action, and the current selection. If two things on screen are accent, one of them is wrong.
4. **Quiet by default.** Neutral surfaces, few borders, no cards inside cards. Information appears where it's needed (hover actions, the optional context panel) and stays out of the way otherwise.
5. **Local is the default; cloud is always labelled.** Anything that sends data off the Mac says so in words, every time.

## Voice and copy

- Speak like a thoughtful colleague: plain, warm, brief. "Good evening. What's on your mind?" — not "Hello! I'm your AI assistant 🤖".
- Use sentence case everywhere: buttons, titles, menu items. Uppercase is only for `micro` eyebrows ("RECENT", "ON THIS MAC").
- Start buttons with a verb and name the outcome: "Start talking", "Delete 42 memories", "Open System Settings". In confirmations the button repeats the action; avoid "OK" and "Yes".
- Write "you" for the user. Use "Setshine" in system messages ("Setshine wants to act on your Mac"); the assistant uses "I" only inside its own replies.
- Say where data lives: "Stored on this Mac", "Sent to Anthropic", "Saved in your Keychain".
- Errors are three parts: what happened, why (if known), what to do. "Setshine can't hear you. Microphone access is off. Open Privacy settings." Never blame the user, never show stack traces.
- Status words are short and present-tense: Listening… · Transcribing… · Thinking… · Speaking · Interrupted.
- No emoji, no exclamation marks, no filler ("Great question!").

## Colour

Dark is the primary theme and the fallback; light mirrors every token. Themes switch with `data-theme` on `<html>`, following macOS appearance unless the user overrides it in Settings › General.

- **Surfaces step up in light, not in borders.** Canvas `surface-0` → sidebar and context panel `surface-1` → raised items `surface-2` (composer, popovers, dialogs, settings groups) → hover `surface-3` → selected/pressed `surface-4`.
- **Text:** `fg` for content, `fg-muted` for secondary text and idle icons, `fg-subtle` only for hints and placeholders on surfaces 0–2. `fg-disabled` is for disabled controls only.
- **Lines:** use `line` for decorative dividers and `line-strong` for edges that carry meaning (input borders, switch tracks, hollow status rings).
- **Accent (Shine):** a primary-button fill with `on-accent` text, the selected mode and nav icon, the mic button while listening, and the orb (`orb-core`, `orb-glow`, `orb-deep`). Put `accent-soft` behind accent text.
- **Tide** is the cool counter-light. It marks cloud models (`tide-soft` badge), in-progress status, info, and links. `focus` is tide-coloured too, so focus never looks like selection.
- **Status:** `success` (teal), `warning`, `danger`, each with a `-soft` tint for backgrounds. Always pair a status colour with an icon and a word. Success is teal rather than green so it stays distinct from `danger` for colour-blind users.
- **Glass:** use `surface-glass` with a 20px backdrop blur only for chrome that floats over the canvas (the composer, toasts). Fall back to `surface-2`.
- Keep gradients inside the orb and the faint warm wash behind it on the home screen (accent at ~6%). No gradient buttons or text, and no purple.
- Every text token in its noted grounds meets 4.5:1 in both themes. `line-strong` meets 3:1 on surfaces 0–2. `focus` meets 4.8:1 on every surface.

## Type

Set **Instrument Sans** (variable, 400–700) for all UI and **IBM Plex Mono** for code, file paths, model tags and diagnostics. Both ship as files in `fonts/` under the SIL Open Font License; bundle them with the app. The stacks fall back to SF Pro and SF Mono.

- `greeting` (30/36, 560) — the single welcome line on the home screen. Nothing on any screen is larger.
- `title` (20/26) — the top of Memory, Automation, Settings. `heading` (16/22) — dialog titles, group titles, headings inside answers.
- `body-long` (15/24) — assistant replies and live transcript, at most `measure` (680px) wide. Long technical answers need this leading.
- `body` (14/20) — default UI text and user messages. `body-strong` for row titles and the action in a permission request.
- `label` (13/18, 500) — buttons, nav, inputs, chips. `caption` (12/16) — timestamps, hints, status words. `micro` (11/14, uppercase allowed) — badges, keycaps, eyebrows.
- `code` (13/20) in fenced blocks on `code-bg`; inline code on `surface-3` with `radius-xs`. `code-small` for tool targets and diagnostics values.

## Space, layout and shape

- Use a 4px base: `space-1` 4 · `space-2` 8 · `space-3` 12 · `space-4` 16 · `space-5` 20 · `space-6` 24 · `space-8` 32 · `space-12` 48 · `space-16` 64. Controls and rows use 4–16. The voice workspace uses 32–64 — negative space is part of the calm.
- Shell: `titlebar` 52px with 76px reserved for the traffic lights, `sidebar` 240 (collapsed 60), `context-panel` 320, conversation column `measure` 680. The window should work down to 760×560.
- Controls: `control-sm` 24 (row and message actions), `control-md` 30 (default), `control-lg` 36 (dialogs, onboarding, Send), `mic` 56 (push-to-talk).
- Radii: `radius-xs` 4 badges and keycaps · `radius-sm` 6 nav items, menu items, small controls · `radius-md` 8 buttons, inputs, code · `radius-lg` 12 popovers, settings groups, toasts, bubbles · `radius-xl` 18 composer and dialogs · `radius-pill` mode pills, mic, switches.
- Elevation: `shadow-raised` for secondary buttons and the composer, `shadow-popover` for popovers, menus and toasts, `shadow-dialog` for modals. The shadows include a 1px ring, so popovers and dialogs need no border.
- Borders are rare. Separate panels with a single `line` hairline, and rows with hairlines inside one `surface-2` group. Never use a coloured left-border accent.

## Motion

The motion values live in `components/bundle.css` because tokens have no motion family: `--dur-instant` 80ms (press), `--dur-fast` 140ms (hover, menus), `--dur-base` 220ms (panels, switches, toasts), `--dur-slow` 420ms (the orb rising and setting), with `--ease-out` for most motion and `--ease-settle` for the switch thumb.

- Use motion to show a change of state, never as decoration. Popovers rise 4px and fade. Dialogs rise 6px. Toasts slide up 8px.
- Drive level-linked motion (orb halo, ripples, visualiser bars) only from real audio RMS, with 90ms linear smoothing.
- With `prefers-reduced-motion`, sweeps, ripples, shimmer and spinners stop. Position, colour and words still show every state.
- Never block input on an animation. Interrupting must feel instant: the orb drops in `--dur-fast`.

## The voice orb

The orb is a sun on a horizon with its reflection on water — the "set" and the "shine" in the name. It rises fully while listening or speaking, rests one-third set when idle, dips sharply when interrupted, and turns `danger` on error. The thinking state adds only a slow cool sweep. See **VoiceOrb** for the state table. Always pair the orb with a one-line status in `caption` and a real control. The orb can be a push-to-talk target, but it is never the only one.

## Real data and fixtures

- Provider status, microphone permission, model installs and automation results come from adapters, never from the UI.
- Sample data used while the backend is missing carries `fixture: true` and shows the **Fixture** tag (`ProviderBadge`, `ModelSelector`). Never ship a fixture without it.
- OS permissions are read-only facts shown as `StatusIndicator` + "Open System Settings". A switch or button in Setshine never claims to grant them.
- Show writes (delete memory, save setting, run tool) as pending until they return. Show failures as failures.

## Accessibility

- Show a keyboard focus ring on everything: a 2px solid `focus` outline, offset 2px.
- Every action has a keyboard path. Global shortcuts: ⌥Space push-to-talk · ⌘N new conversation · ⌘1–⌘5 sections · ⌘, Settings · ⌘\ collapse sidebar · Esc stops generation or speech, then closes overlays.
- Hit targets are 24px minimum (`control-sm`), 30px for primary rows.
- Icon-only controls require `label`. The orb announces its state ("Setshine voice: Listening"). Streaming text is `aria-live="polite"`. Danger toasts and error banners are `role="alert"`.
- Status is never colour alone: each one has a shape, an icon and a word.

## Iconography

Use Setshine's own glyph set (`Icon`): a 16px grid, 1.5px strokes with round caps and joins, `currentColor`, outline only (the `more` dots are the only solid shape). `voice` (sun on horizon) is the brand glyph and the Voice nav icon. The mode glyphs belong to `ModeSelector`. The SVGs in **Icons** match the component's paths for use outside React. In the native macOS layer, SF Symbols at regular weight are an acceptable equivalent for menu-bar and system menus. Don't use emoji as icons, and don't add third-party provider logos — provider names are text.

## Using the components

Load React 18, `tokens.css`, `components/bundle.css`, then `components/bundle.js`; everything is on `window.Setshine`. Keep provider data, voice state, memory and tool execution in your own state and adapters, and pass them in as props. The components only present.

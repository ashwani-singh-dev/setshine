# Screens

How the components assemble into Setshine's screens. Every screen lives inside `AppShell`: the `Sidebar` on the left, a 52px titlebar toolbar, the workspace, and an optional context panel on the right.

## Navigation map

```
Setshine
├── Voice (default, ⌘1) ─── the home screen; becomes the conversation once you speak or type
│     └── Conversation ──── same screen, with turns above the orb dock
├── History (⌘2) ────────── past conversations: search, open, delete
├── Explore (⌘3) ────────── learning workspace: guided topics in Tutor mode
├── Memory (⌘4) ─────────── what Setshine remembers: search, edit, delete, retention
├── Automation (⌘5) ─────── tools, permissions, recent activity, pending approvals
├── Settings (⌘,) ───────── General · AI Models · Voice · Privacy · Automation · Diagnostics
└── Onboarding (first run) ─ six steps, every optional step skippable
Overlays: ModelSelector popover (titlebar) · PermissionDialog · confirmation Dialogs · Toasts
Context panel (optional, toggled from the titlebar): model · conversation details · memory used · tool activity · pending permissions
```

## Voice — the home screen

The orb leads, with no dashboard and no statistics.

- **Titlebar:** a spacer, then `ModelSelector` (aligned end), then an `IconButton` that toggles the context panel.
- **Centre column** (vertically centred in the free space): the `greeting` line, the `VoiceOrb` at 168–176px, a one-line status in `caption` with a coloured dot, and the controls row — the 56px push-to-talk `IconButton`, plus "Stop speaking" or "Cancel" while the orb is speaking or thinking.
- **Dock** (bottom, `measure` wide): a `ModeSelector` above the `Composer`.
- **Background:** `surface-0` with a faint `accent` wash (about 6%) centred on the orb. No other decoration.
- **Hint copy by state:**

| State | Status line | Visible controls |
|---|---|---|
| idle | Hold ⌥Space or tap the sun to talk. | mic, composer |
| listening | Listening… release to send, with the live transcript under it in `body-long` `fg-muted` | mic (accent, pressed), mute |
| transcribing | Transcribing… | Cancel |
| thinking | Thinking… | Cancel (Esc) |
| speaking | Speaking · talk any time to interrupt, with the streaming reply below | Stop speaking, pause |
| interrupted | Interrupted — go ahead | mic opens at once |
| error | What failed, plus the recovery as a Button (Check microphone access, Choose another model) | recovery action |

The greeting follows the time of day. After the first turn it gives way to the conversation.

## Conversation

The Voice screen, once turns exist.

- The turns column is `measure` wide and scrolls. The orb shrinks to 72px inside the dock, beside the status line, so voice stays one tap away.
- `MessageBubble` for finished turns, `StreamingMessage` for the reply in progress. Leave `space-6` between speakers and `space-3` within one speaker.
- Tool runs appear as a compact `ActivityTimeline` between turns, never inside reply text.
- Scrolling: stick to the bottom while streaming unless the user has scrolled up. Then show a "Jump to latest" ghost button above the composer.
- Interrupting (speaking over Setshine, Esc, or Stop) stops playback and marks the reply `interrupted` or `stopped` in the same frame.

## History

- `title` "History", then a search `Input` (icon `search`), then conversations grouped by Today · Yesterday · Previous 7 days · Older. Each row shows the title, first-line preview, time and mode; hover reveals delete.
- States: `Skeleton` rows while loading · `EmptyState` (icon `history`, "No conversations", Start talking) · inline `ErrorState` with Retry.
- Deleting one conversation offers an Undo toast. Deleting many goes through a confirmation `Dialog`.

## Explore

The learning workspace. A short list of topic starters ("Explain like a tutor", "Quiz me on…", "Walk me through a codebase") opens a conversation in Tutor or Technical mode. It is a list, not a grid of cards. Topics the user chose earlier appear first. If none are configured, show the `EmptyState` with a "Start with a question" action.

## Memory

- Header: `title` "Memory", the master `Switch` (Long-term memory), and a `caption` line: "Saved on this Mac. Setshine uses these to personalise replies."
- Search `Input`, then memories grouped by kind (About you · Preferences · People · Projects). Each row shows the fact, its source conversation and date, plus Edit and Delete on hover.
- Editing happens in place: the row becomes an `Input` with Save and Cancel. Show the row as pending until the save returns. On failure keep the edit open with an inline error.
- "Delete all" opens a `danger` Dialog that names the count. It closes only after success. On failure show a toast: "Nothing was removed."
- Retention lives in Settings › Privacy, with a link from here.
- States: Skeleton · EmptyState ("Nothing remembered yet") · ErrorState · memory off (rows dimmed, with a banner: "Memory is off. Existing memories are kept but not used.").

## Automation

- `title` "Automation". When approvals are pending, they appear first as an `ActivityTimeline` with Review buttons that open the `PermissionDialog`.
- **Tools:** a `SettingsGroup` with one row per tool (Open apps · Open URLs · Media and volume · Files: move to Trash · Messages: draft only). Each row has a `Switch`, the macOS permission it needs as a `StatusIndicator`, and a "Confirmation" `Select` (Always ask · Ask for sensitive actions).
- **Recent activity:** the full `ActivityTimeline`.
- There is no free-form shell tool. Every action comes from the fixed list above.

## Settings

A two-pane page: a section list on the left (General · AI Models · Voice · Privacy · Automation · Diagnostics) and the selected section on the right, made of `SettingsGroup`s and `SettingsRow`s. Never put everything on one page.

- **General:** appearance (System · Dark · Light), launch at login (if implemented), a reference list of keyboard shortcuts.
- **AI Models:** local models (Ollama status, installed models with sizes, Install… with a size confirmation), cloud providers (key `Input` with a Keychain note, plus a Test button that reports real results), default model, fallback policy `Select`.
- **Voice:** microphone and speaker `Select`s with a live `AudioVisualizer` test, speech recognition engine, voice, speech rate, talk mode (Push-to-talk · Hands-free), interruption (Interrupt when I speak · Only with ⌥Space).
- **Privacy:** local-only mode, cloud access per provider, conversation history retention, long-term memory, "Delete all data…".
- **Automation:** the same tool switches and confirmation rules as the Automation screen.
- **Diagnostics:** provider health as `StatusIndicator` rows, audio device status, recent non-sensitive errors in `code-small`, and first-token latency and tokens per second when the backend reports them.

## Onboarding

A centred column, `measure` wide, `space-16` from the top. A step dot row sits above Back and Continue; Skip is shown on optional steps.

1. **Welcome** — the mark, "Setshine is a companion you can talk to." Continue.
2. **Local or cloud** — two large options. "On this Mac" is recommended and needs no account. "Cloud" notes that messages go to the provider.
3. **Model** — local: detect Ollama, list installed models, or offer one download with its size (never download without approval). Cloud: provider plus key. Skippable.
4. **Microphone and speaker** — request permission (with real status), device `Select`s, a live `AudioVisualizer`. Skippable, with typing still available.
5. **Privacy** — memory on or off, history retention, local-only mode. Defaults: memory on, local only if step 2 chose local.
6. **Try it** — the orb at full size: "Say hello." On success, Continue to Voice.

## Context panel

Closed by default and toggled from the titlebar. From the top: the current model (`ProviderBadge`, status, capabilities), conversation details (started, mode, turns), memories used in this conversation (each one removable), tool activity (compact timeline), then pending permissions. At widths under 900px it overlays the workspace instead of taking a column.

## Window sizes

- **≥ 1200px:** sidebar expanded, and the context panel can stay open.
- **900–1199px:** sidebar expanded. Opening the context panel collapses the sidebar.
- **760–899px:** sidebar collapsed, context panel as an overlay, `ModeSelector` compact (icon-only) in the composer toolbar, orb at 140px.

## State the UI expects from the backend

The components take these as props. Adapters supply them, and fixtures stand in until the backend exists.

| Domain | Shape | Source |
|---|---|---|
| Voice | `state: VoiceState`, `level: 0–1` (RMS, ~20 fps), `transcript` | voice controller (mic, STT, TTS) |
| Generation | `text`, `state: streaming / done / stopped / interrupted` | model adapter stream |
| Models | `ModelEntry[]` with real `status` | provider registry (Ollama API, keychain presence, health checks) |
| Memory | records `{ id, text, kind, source, createdAt }` plus write results | local store |
| Tools | `ActivityItem[]`, pending approvals, macOS permission grants | tool executor (fixed allow-list) |
| Permissions | microphone / accessibility / automation: `granted` / `denied` / `not-determined` | macOS APIs, read-only |

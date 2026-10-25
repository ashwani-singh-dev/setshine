# Button

Text buttons in four variants; `primary` marks the one action a view exists for.

**Provide:** a short verb-first label in sentence case ("Start talking", "Delete 42 memories"), `variant`, optional `icon`/`iconRight`, `loading` while an async action runs.

- `primary` (accent) at most once per view. `secondary` is the default. `ghost` for toolbars, rows and low-weight actions. `danger` only to confirm a destructive step, inside a dialog.
- `loading` keeps the label and disables the button; swap the label to the present tense when it helps ("Connecting…"). Never show success until the operation has returned.
- Sizes: `sm` (24px) inside rows and messages, `md` (30px) default, `lg` (36px) in dialogs and onboarding.
- Don't use a button for navigation between sections — that's the Sidebar.

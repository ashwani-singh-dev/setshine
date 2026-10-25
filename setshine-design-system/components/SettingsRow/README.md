# SettingsRow

One setting: title and description on the left, its control on the right; group rows with `SettingsGroup`.

**Provide:** `title`, `description` (what it does and where data goes), the control as children (Switch/Select with `hideLabel`, Button, or StatusIndicator for read-only facts), `htmlFor` matching the control's `id`, `stacked` for wide controls.

- Settings are split into sections — General, AI Models, Voice, Privacy, Automation, Diagnostics — each a page of a few `SettingsGroup`s.
- OS permissions are read-only rows: status + "Open System Settings".
- Changes apply immediately; anything destructive or downloading confirms in a Dialog first.

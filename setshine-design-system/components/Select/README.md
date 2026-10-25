# Select

A listbox picker for one value among a short list (microphone, talk mode, retention).

**Provide:** `label` (use `hideLabel` inside a SettingsRow), `value`, `options` with optional `description`, `disabled` and `icon`, `onChange`.

- Keyboard: ↑/↓ open and move, Home/End, Enter/Space choose, Esc closes and returns focus.
- Use `description` to state consequences ("Sends the message to the provider").
- More than ~8 options or anything needing status and capabilities → use `ModelSelector` or a dedicated list.

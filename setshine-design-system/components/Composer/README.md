# Composer

The text alternative to voice: auto-growing message field with mic toggle and Send/Stop.

**Provide:** `value`/`onChange`, `onSubmit`, `mic` state + `onMicToggle`, `busy` + `onStop` while a reply generates, optional `toolbar` (compact ModeSelector or ModelSelector).

- Enter sends, Shift+Enter adds a line, IME composition is respected.
- Send is disabled when empty; while `busy` it becomes Stop (Esc).
- `mic="unavailable"` when macOS permission is missing — change the placeholder to say so and offer the fix nearby.
- Sits on `surface-glass` at the bottom of the conversation column, max width `measure`.

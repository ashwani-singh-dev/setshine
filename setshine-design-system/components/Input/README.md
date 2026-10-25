# Input

Single-line text field with label, hint and validation message.

**Provide:** `label`, optional `hint`, `error` (replaces the hint and sets `aria-invalid`), `icon` for search, `suffix` for units.

- Validate on blur or submit, not on every keystroke, except for format rules that help as you type (API key prefixes).
- Hints say where data goes: "Stored in your macOS Keychain."
- Edge is `line-strong` (3:1); invalid is a 1.5px `danger` edge plus the message — never colour alone.

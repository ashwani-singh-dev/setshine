# Toast

Brief, non-blocking confirmation or notice, stacked bottom-right above everything.

**Provide:** `tone`, `title`, optional `description`, one `action` (Undo, Retry), `onDismiss`.

- Host them in a region with `aria-live="polite"`; danger toasts use `role="alert"`.
- Success toasts only after the operation has really succeeded. A failed delete says so: "Couldn't delete memory — nothing was removed."
- Auto-dismiss neutral/success after ~5s; keep warning and danger until dismissed.

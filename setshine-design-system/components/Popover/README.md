# Popover

Non-modal floating panel anchored to a trigger — details, quick settings, pickers.

**Provide:** `trigger` element (gets `onClick`, `aria-expanded`, `aria-haspopup`), `label` for the panel, children (or a function receiving `close`), `align`, `side`, optional controlled `open`.

- Outside click and Esc close it and return focus to the trigger.
- Keep content short; anything with a form and a commit step is a Dialog.

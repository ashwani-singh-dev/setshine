# Dialog

Modal dialog with title, optional icon well, body and right-aligned footer.

**Provide:** `open`, `onClose`, `title`, `description`, children, `footer` buttons with the confirming one last; `busy` while an action runs (blocks Esc and scrim); `tone` for the icon well.

- Focus moves into the dialog (to `data-autofocus` if present), Tab is trapped, Esc and the scrim close it, focus returns to the opener.
- For destructive steps put `data-autofocus` on Cancel and make the danger button say exactly what happens ("Delete 42 memories").
- Bulk deletion always goes through a Dialog. Close it only after the operation succeeds; on failure keep it open with an inline ErrorState.

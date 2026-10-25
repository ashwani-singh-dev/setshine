# ErrorState

What went wrong and the action that fixes it — as a panel for a whole section or an inline banner.

**Provide:** `title` (what happened, in plain words), `description` (why, if known), `action` (the recovery: Open Privacy settings, Choose another model, Retry), `secondaryAction`, `code` (a non-sensitive identifier).

- Every error offers a way forward. Never show stack traces, keys or file contents.
- Failed writes say nothing changed: "Memory wasn't deleted."

# ActivityTimeline

Ordered record of tool actions — proposed, waiting for you, running, done, failed, declined.

**Provide:** `items` from the tool executor (action, target, status, time, one-line non-sensitive `detail`), `onReview` to open a PermissionDialog for waiting items, `compact` inside the conversation.

- Status is shown by node colour, glyph and word together.
- Use it in the Automation workspace (full) and the context panel or between messages (compact).
- Never show raw command lines, stack traces or credentials.

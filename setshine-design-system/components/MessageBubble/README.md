# MessageBubble

A turn in the conversation: user turns in a soft bubble on the right, assistant turns as open text on the canvas.

**Provide:** `role`, children (paragraphs, `<code>`, `<pre>`), `time`, `spoken` for voice turns, `copyText` to enable Copy, `onRetry`, `failed` for unsent user turns.

- Assistant text uses `body-long` at `measure` width; no avatar, no bubble — the conversation stays quiet.
- Copy and Retry appear on hover/focus (always on touch). Copy confirms with a checkmark only after the clipboard write succeeds.
- Tool runs never go inside message text; place an ActivityTimeline (compact) between turns.

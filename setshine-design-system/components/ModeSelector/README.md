# ModeSelector

Five conversation modes — Companion, Deep Thinking, Tutor, Brainstorming, Technical — as a single-choice pill group.

**Provide:** `value`, `onChange`; optional `modes` to rename or reorder, `compact` (icon-only, tooltips) for the composer toolbar or narrow windows, `hideDescription`.

- It's a radiogroup: Tab enters once, arrows move and select.
- The description line always carries "the model stays the same" — modes change tone and prompting, never imply a smarter model.
- Keep the selected mode in conversation state and show it in the context panel; changing modes mid-conversation applies from the next reply.

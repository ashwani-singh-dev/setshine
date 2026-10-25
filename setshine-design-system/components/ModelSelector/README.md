# ModelSelector

Model picker grouped into On this Mac and Cloud, with status, capabilities, resources and setup actions.

**Provide:** `models` (`ModelEntry[]` from the provider registry), `value`, `onChange`, `onConfigure` (add a key, or ask before installing), `onManage` (opens Settings › AI Models).

- Only `available` models are selectable. `not-configured` shows Set up; `not-installed` shows Install… — which must open a confirmation stating the download size before anything downloads.
- The Cloud group always carries its note: conversations are sent to the provider's servers.
- Show `resources` (download size, memory) when known — it matters on a 16 GB MacBook Air.
- Never mark a provider Available because a mock exists; fixture entries carry `fixture: true`.

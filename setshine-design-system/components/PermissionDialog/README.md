# PermissionDialog

Confirmation for a macOS automation action, showing the action, its target, why, and the real execution status.

**Provide:** `action` ("Open application"), `target` (wrap paths in `<code>`), `explanation` (one or two plain sentences tied to what the user asked), `sensitive` for anything that deletes, sends or is hard to undo, `status` from the actual executor, `error` on failure, `systemPermission` with the real macOS grant state.

- Never imply a grant: if `systemPermission.granted` is false the confirm button is disabled and the row links to System Settings.
- Sensitive actions: warning icon, Cancel focused first, confirm button labelled with the action itself, no "Always allow".
- After Allow, stay open with `status="running"`; close only when the tool reports success, and log the result in ActivityTimeline. On failure show the reason and offer Try again.
- No unrestricted shell: every action here comes from the app's fixed tool list.

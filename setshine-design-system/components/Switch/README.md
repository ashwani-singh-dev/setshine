# Switch

On/off toggle for a setting that applies immediately.

**Provide:** `checked`, `onChange`, `label` (`hideLabel` when a SettingsRow title labels it via `htmlFor`/`id`).

- The switch reflects the app's setting, not an OS grant: microphone or Accessibility access is a `StatusIndicator` plus an "Open System Settings" button, never a switch.
- If turning it on needs a confirmation or a download, open the dialog first and only flip the switch when the action succeeds.

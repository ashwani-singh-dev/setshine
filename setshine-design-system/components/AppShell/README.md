# AppShell

The window frame: sidebar, titlebar toolbar, main workspace and an optional context panel.

**Provide:** `sidebar`, `toolbar` (laid into the 52px titlebar: model selector, details toggle), children, `contextPanel` + `contextOpen`, `sidebarCollapsed`.

- Main area is `surface-0`; side panels are `surface-1` separated by a hairline, not a border box.
- The context panel (320px) is optional and closed by default; open it for model details, memory references used, tool activity and pending permissions.
- Under 900px wide the sidebar collapses when the context panel is open. Minimum window width is 760px.

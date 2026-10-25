# 2. UI: native WKWebView (pywebview) hosting the React design system

**Status:** accepted · 2026-10-25

**Context.** The user supplied `setshine-design-system`: React 18 + TypeScript components, tokens and fonts. The UI must feel native on macOS and talk to a Python core.

**Options.** (a) pywebview + React; (b) a SwiftUI app talking to a Python backend over IPC; (c) Electron or Tauri with a Python sidecar; (d) a Python-native toolkit (Qt or Toga).

**Decision.** (a). pywebview opens a real `NSWindow` with WKWebView, the same engine as Safari, and exposes Python methods to the page in-process. The UI is built with Vite into **one self-contained HTML file** and loaded with `html=`: pywebview would otherwise start a localhost HTTP server for local files. A transparent, full-height titlebar keeps the traffic lights; the design system's drag regions call `performWindowDragWithEvent`.

**Consequences.**
- The design system is used as designed, with no re-implementation.
- No local network API, and a CSP with `connect-src 'none'`. pywebview needs `'unsafe-eval'` for its bridge.
- WebKit pauses animations in hidden windows (harmless in use; the screenshot script disables animations).
- pywebview can strand a thread if the window closes mid-call, so the app exits with `os._exit` once everything is saved (`ui/app.exit_after_window_closed`).
- No global hotkey from the web layer; that needs native code later.

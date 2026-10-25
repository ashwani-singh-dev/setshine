# 7. A local Setshine.app: a native launcher plus an installed runtime

**Status:** accepted · 2026-10-25

**Context.** Launched from a terminal, macOS gives microphone permission to the terminal (VS Code or Terminal), the Dock shows "Python", and a non-developer can't start the app. A proper bundle is needed, but a full py2app or Briefcase freeze of onnxruntime, PyObjC, WebKit and the SDKs is heavy and fragile, and distribution signing needs a Developer ID the project doesn't have yet.

**Decision.**
- `make app` builds `dist/Setshine.app`. Its executable is a 60 KB Swift launcher (`packaging/macos/Launcher.swift`, `LSUIElement`) that starts `python -m setshine app` as a **child** and stays alive. Because the bundle is the responsible process, macOS records microphone permission for Setshine, using the bundle's `NSMicrophoneUsageDescription`.
- Python is installed, not linked, into `~/Library/Application Support/Setshine/runtime` with `uv pip install .[kokoro,cloud]`. Reading the source tree in `~/Documents` would make macOS hold the app behind a "Documents folder" prompt. This was observed: the first build hung in `open()` reading `pyvenv.cfg`.
- The window process renames itself "Setshine" and sets the icon before Cocoa starts. LaunchServices then lists it as a regular "Setshine" app (version 1.0.0), and WebKit's helpers appear as "Setshine Networking" and "Setshine Web Content".
- The icon is drawn from the brand mark's geometry (`packaging/macos/make_icon.swift`), not traced from a bitmap.
- The bundle is ad-hoc signed.

**Verified.** Launched through LaunchServices, the launcher and the window process share one coalition. Microphone permission for `com.example.setshine` reads `not-determined` (the terminal's was `granted`), so the first use shows macOS's own prompt naming Setshine. The global shortcut registers, and SIGTERM to the launcher ends both processes.

**Consequences.**
- It runs only on Macs with this checkout's toolchain (uv's Python), so it isn't distributable.
- Rebuild after code changes, and quit the app first.
- A distributable build (frozen runtime, Developer ID signing, notarisation, a permanent bundle identifier) remains on the roadmap.

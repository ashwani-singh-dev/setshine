# 5. Mac actions: a fixed, typed tool list enforced in code

**Status:** accepted · 2026-10-25

**Decision.** No shell, no AppleScript built from model text. Each tool declares a Pydantic input model (extra fields forbidden), a policy check, a sensitivity rule, a timeout and a description for the confirmation dialog. `ToolExecutor` runs the same lifecycle for every call (validate, policy, confirm, execute, validate the result, audit). Only three absolute binaries can be started (`open`, `osascript`, `shortcuts`), with argument arrays. Apps resolve to bundle IDs from installed, allow-listed bundles.

**Consequences.** Prompt injection can at most propose an allowed action, and sensitive ones still need your click. Adding a capability means writing and reviewing a tool, which is deliberate.

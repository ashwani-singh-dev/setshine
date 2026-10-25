# Contributing

## Setup

```sh
make setup && make models && ollama pull qwen3.5:9b
make check          # must pass before any change is merged
```

## Ground rules

- **Honest state.** UI status, metrics and copy must reflect what the system actually did. Never mark a provider available because a mock exists. Test doubles live in `tests/fakes.py`, are labelled `fake`, and are never imported by the app.
- **Security in code, not prompts.** New actions are new tools in `src/setshine/tools/` with a typed input model, a policy check, a sensitivity rule, a timeout and tests in `tests/security/`. Never add a shell, `eval`, or string-built AppleScript or SQL.
- **Privacy.** Don't log message text, transcripts or memories. Anything that sends data off the Mac must go through `PrivacyGuard` and be labelled in the UI.
- **Boundaries.** Providers contain no UI code, and the UI contains no business logic (it calls `AppService` and renders events). Wire concrete classes only in `bootstrap.py`.
- **Copy.** Follow `setshine-design-system/README.md` › Voice and copy: sentence case, verbs on buttons, errors as what happened, why, and what to do.
- **Measure, don't guess.** Performance claims in docs come from `make benchmark` or the hardware test.

## Style

`ruff format` and `ruff check` (config in `pyproject.toml`), `pyright` in standard mode, and type hints everywhere. UI: TypeScript strict, design-system components first, tokens only (no new colours or radii).

## The design system

`ui/src/design-system/` is a vendored copy. Change `setshine-design-system/`, then run `make sync-design-system && make ui`. Local patches are listed in `ui/src/design-system/VENDORED.md`.

## Versioning

Bump `__version__` in `src/setshine/__init__.py` and the `ui/package.json` version together, and add a CHANGELOG entry. MAJOR for incompatible changes, MINOR for features, PATCH for fixes.

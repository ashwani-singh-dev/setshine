# Security policy

Setshine runs on your Mac with access to your microphone and, through a fixed tool list, a few actions on your Mac. Please report anything that could let a model, a web page, a file or another app go beyond that.

## Reporting

Report privately to the project owner rather than in a public issue. Include the steps, the Setshine version (`setshine version`), and whether a cloud provider was involved. Don't include real API keys or personal conversations.

## In scope

- Any way to run a program, script or action outside the documented tool list, or without the documented confirmation
- Data reaching a cloud provider while local-only mode is on or without consent
- Secrets or conversation text appearing in logs, diagnostics or the UI
- Tampered model downloads being accepted

## Supported versions

Only the latest release gets fixes. The threat model and mitigations are in [docs/security.md](docs/security.md).

## If a key leaked

Revoke it in the provider's dashboard right away, then replace it in Settings › AI Models. Setshine never sends keys anywhere except to the provider they belong to.

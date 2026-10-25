# Vendored design system

These files are copied from `setshine-design-system/` (components/src/*.tsx,
tokens.css, components/bundle.css → components.css, fonts/). Refresh them with
`make sync-design-system` rather than editing here.

Local patches (re-applied by the sync script):

1. `layout.tsx` line 22: `contextPanel && contextOpen && 'has-context'` can
   evaluate to `0`, which TypeScript rejects as a class name. Patched to
   `!!contextPanel && …`. Behaviour is unchanged. Worth fixing upstream.

Upstream issues found while integrating (not patched here):

2. `components.css` uses `var(--z-dialog)` for `.ss-scrim`, but `tokens.css`
   defines only `--z-popover`. Setshine defines `--z-dialog` and `--z-toast`
   in `ui/src/app.css`. Worth adding to tokens.json upstream.

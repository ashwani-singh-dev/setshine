# StatusIndicator

Provider and model status as colour, shape and word together: Available, Connecting, Loading, Not installed, Not configured, Unavailable, Error.

**Provide:** `status`, optional shorter `label`, `compact` (dot only) where adjacent text already says it.

- Shapes differ so status reads without colour: filled dot, spinning ring, hollow ring, slashed ring, diamond.
- Reflect real state from the provider adapter. Fixture data shows the same states but must carry a `Fixture` tag nearby.

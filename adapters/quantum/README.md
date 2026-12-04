# UAAPI Quantum Adapter

This adapter exposes AQCE's offline-only capability catalogue and planning endpoint.

- `GET /api/quantum/capabilities`: reports mock availability and clearly labels simulator/provider adapters as interface-only or disabled.
- `POST /api/quantum/plan`: validates declared format/backend capabilities and returns a deterministic non-executing plan.
- No submit, cancel, billing, credentials, SDK imports, network access, or hardware access are implemented.

The planner requires `jq` and `sha256sum`. It does not accept credential values. The current route manifest is the API surface; these routes are non-mutating planning endpoints only.

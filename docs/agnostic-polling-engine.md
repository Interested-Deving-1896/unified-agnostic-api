# Agnostic Polling Engine

UAAPI exposes the provider-neutral polling capability through a read-only
capability endpoint. This first slice advertises the shared contract without
starting a scheduler or making outbound requests.

- Endpoint: `GET /api/polling/capabilities`
- Schema: `uaa.polling-capabilities/v1`
- Network I/O: none
- Mutations/remediation: none

Future poll adapters must use existing authentication and authorization
middleware, protected credential references, bounded requests, and explicit
per-target opt-in. The API does not grant permission to poll a provider.

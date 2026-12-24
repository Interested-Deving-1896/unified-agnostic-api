# UAAPI identity-alignment adapter

Status: **design baseline; offline/read-only**. Coordinated by [FSA #1660](https://github.com/Interested-Deving-1896/fork-sync-all/issues/1660).

## Existing contracts to preserve

UAAPI exposes capabilities through adapter directories, manifest.yml metadata and route registration. Preserve adapter names, versions, declared upstream projects, environment-variable declarations and route contracts. An adapter name or route path is a mutable locator, not proof of provider identity.

## UAAPI identity domains

| Domain | Identity evidence | Keep distinct from |
|---|---|---|
| Provider | Provider-issued immutable account/service identifier when available | Provider display name or endpoint URL |
| API/service | Authority-qualified API identity and documented API version | Base URL and route path |
| Adapter | UAAPI adapter key, manifest digest and exact source revision | Directory name alone |
| Capability/tool | Stable capability contract ID, input/output schema digest and implementation revision | CLI label or HTTP path |
| Model | Provider-native model ID plus provider namespace and observed revision/snapshot | Marketing name or mutable model alias |
| Agent | Owning framework identity and immutable source revision | Agent display name |
| Credential principal | Non-secret principal/issuer metadata only, when safely available | Secret/token material |

## Adapter rules

1. Keep provider-native identifiers and provider namespace intact.
2. Treat model aliases as mutable locators; never resolve them to an immutable model identity without authoritative provider evidence.
3. Bind capability identity to versioned input/output schemas and implementation revision.
4. Keep route registration and HTTP paths outside the identity authority.
5. Never include tokens, API keys, authorization headers or secret values in identity envelopes or evidence.
6. Return explicit unknown/unsupported states when providers expose no immutable ID.

## Offline acceptance fixtures

Cover provider rename, endpoint URL change, adapter directory rename, API version change, model alias retargeting, two providers using the same model label, schema digest drift, missing provider ID and secret-redaction assertions.

The baseline adds no routes, credentials, network calls or live provider operations. Runtime adapter registration is intentionally deferred.

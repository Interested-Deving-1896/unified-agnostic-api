# ARRE v1 consumer contract (draft)

**Status:** versioned proposal for consumer implementation; not yet an accepted UAAPI release.  
**Version:** `arre.v1`  
**Authority:** UAAPI owns this contract. FSA, BDFS and KPort are consumers.

## Boundary

ARRE retains and recalls explicitly opted-in knowledge. It is not the Agnostic HandOff Engine (AHE), a task queue, a workflow dispatcher, an identity provider, or an authorization decision service. A trusted caller resolves authorization and supplies a principal plus an auditable `decision_id`; every provider must still enforce that authorization against the exact requested scope. A caller-provided boolean alone is not an authorization proof.

The operation request envelope is defined by [agnostic-recall-operation.schema.json](../../schemas/agnostic-recall-operation.schema.json). Records are defined by [agnostic-recall-record.schema.json](../../schemas/agnostic-recall-record.schema.json).

## Operations

| Operation | Required inputs | Semantics |
|---|---|---|
| `remember` | record, explicit consent, authorization | Append a new record. Identical replay may be idempotent; conflicting ID reuse fails closed. |
| `recall` | exact scope, authorization, optional filters | Read-only; return provenance with each result. Expired records are excluded unless explicitly requested. |
| `reconcile` | replacement record, expected positive integer revision, conflict policy `fail` | Compare-and-swap update only. Never last-write-wins. Unsupported providers return `capability_unsupported`. |
| `expire` | exact scope, authorization, timezone-aware `as_of` | Deterministically identify records whose `expires_at <= as_of`. Default is dry-run. Logical expiry must not be confused with physical erasure. |
| `forget` | record ID, explicit deletion consent, authorization | Append an authoritative tombstone. Tombstones dominate snapshots, replicas and indexes; return propagation status or explicitly report incomplete propagation. |

## Common response

Successful responses carry `api_version`, `operation`, `scope`, `status`, `items` (possibly empty), and `provenance`/evidence where applicable. Errors use stable codes: `authorization_denied`, `scope_mismatch`, `consent_required`, `record_not_found`, `conflict`, `integrity_failure`, `capability_unsupported`, `backend_incomplete`, and `invalid_request`. Do not return partial data as a complete result when integrity or tombstone propagation is unknown.

## Scope and isolation

Scope is an opaque, exact-match identifier. Implementations must not infer tenant, project, repository, host, package, architecture, profile or guest identity from ambient process state. Where a deployment uses multiple dimensions, the caller must encode and authorize the complete composite scope. A mismatch is denial, not a filter fallback.

## Retention and deletion

- No ingestion without explicit user/operator consent.
- Expiry is a logical lifecycle transition; physical purge is a separate backend retention action with auditable completion.
- Forget is a tombstone operation. A backend must report which configured replicas/indexes have acknowledged it; unknown or failed propagation is `backend_incomplete`.
- A snapshot restore must reconcile against an authoritative tombstone journal outside the snapshot rollback domain before exposing records.
- Tombstoned IDs cannot be resurrected by stale snapshots or reused for new content.

## Provenance, freshness and conflicts

Records must retain source provenance. Providers must preserve observed/created/updated timestamps, classify stale or incomplete evidence, and surface conflicts. No provider may silently replace a newer or authoritative record. Recall must not invent missing evidence or present proposals/inferences as verified facts.

## Provider capability declaration

A provider advertises supported operations and backend properties. An operation not advertised is rejected with `capability_unsupported`; callers must not infer support from importability or filesystem presence. Required properties include scope isolation, durable tombstones, expiry handling, compare-and-swap reconciliation, replica/index propagation, encryption-at-rest, transport protection, and audit support. Unknown properties remain unknown, never implicitly true.

## Initial implementation mapping

The current UAAPI JSONL reference backend supports explicit remember, exact-scope recall, expiry filtering, local tombstones, revision-checked `arre.record.v1` reconciliation, and explicit logical expiry (dry-run by default). Reconciliation checks the expected revision and requires the next sequential revision. Public remember, recall, reconcile, expire, and forget operations are serialized with a POSIX `fcntl.flock` sidecar lock, so concurrent processes on one host and a cooperating local filesystem cannot both commit the same expected revision; a concurrent-writer test asserts exactly one winner. Atomic log replacement fsyncs both the new file and its parent directory. Expired versioned records cannot be reconciled back to active. This is still a single-host file reference backend, not distributed atomic-CAS: network filesystems and non-cooperating writers are outside the guarantee. Tombstones are local only; replica/index propagation, encryption guarantees, and a production-grade authorization provider remain unsupported/unclaimed. Do not advertise these as production capabilities.

BDFS must own durable local storage and restore-time tombstone reconciliation. KPort must provide complete package/architecture/profile/guest scope and provenance/freshness. FSA must consume the accepted UAAPI contract through the canonical engine manifest and workflow-binding authorities; it must not create a parallel registry or dispatcher.

## Compatibility

Consumers should negotiate `api_version`, inspect provider capabilities, and fail closed on unknown major versions or unsupported operations. Additive optional fields may be accepted only when the schema version explicitly permits them. Breaking changes require a new major contract version and conformance fixtures.


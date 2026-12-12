# Agnostic Recall & Remembrance Engine (ARRE)

UAAPI owns the canonical provider-neutral contract. FSA, BDFS and KPort consume it; they must not define competing record formats or registries. The versioned consumer operation proposal is documented in [ARRE v1 consumer contract](arre-v1-consumer-contract.md), with its request envelope in [agnostic-recall-operation.schema.json](../schemas/agnostic-recall-operation.schema.json). The proposal is not yet an accepted release contract.

## Lifecycle
- **Remember:** appends a record only with explicit retention consent and exact-scope authorization.
- **Recall:** read-only; returns only active, unexpired records in the exact authorized scope.
- **Reconcile:** the v1 proposal defines compare-and-swap with an expected revision and fail-on-conflict policy. The current JSONL reference backend does not implement it and must report it as unsupported; conflicting reuse of an ID fails closed.
- **Expire:** records with expires_at are hidden by default after expiry. The v1 proposal adds an explicit, deterministic expire operation using a caller-supplied cutoff; the current reference backend only filters expired records during recall.
- **Forget:** appends a tombstone. A forgotten ID cannot be reused. Backends must ensure tombstones dominate old snapshots, replicas, indexes and restored backups.

Record kinds distinguish fact, decision, proposal, inference, outcome and unresolved. Each record requires stable ID, scope, classification and provenance source.

## Canonical record metadata (arre.record.v1)
The record schema retains the original flat record shape for legacy compatibility. New records may opt into `schema_version: "arre.record.v1"`; once selected, the complete versioned metadata set is mandatory:
- **Identity/version:** positive integer `revision`; a future backend must use compare-and-swap and never silently replace a revision.
- **Ownership:** `owner.principal` and optional tenant owner context.
- **Typed scope:** `scope_dimensions` may identify tenant, project, repository, package, architecture, profile, guest and/or environment. The legacy `scope` string remains the exact authorization key; adapters must not infer missing dimensions.
- **Retention/lifecycle:** explicit or ephemeral policy, consent timestamp, optional expiry and explicit active/expired/forgotten lifecycle state.
- **References:** typed URI, record, commit, artifact, issue, pull-request or file targets.
- **Quality:** optional confidence in [0,1], freshness observation/staleness interval and completeness classification.

The local reference engine validates this metadata but does not yet implement revision reconciliation, lifecycle mutation, provider-issued authorization or distributed tombstone propagation. Legacy records remain accepted; consumers must not assume their missing metadata exists.

## Safety
No automatic ingestion. Retention and deletion require explicit consent. Scope matching is exact and fails closed if authorization is absent. Secret-like field names and common token/private-key patterns are rejected. No credential vault, hosted service, model training, automatic cross-account sharing, arbitrary shell-history/log ingestion or vector database is included. Protect the local JSONL store using OS permissions. The reference log is not a distributed replication protocol.

## CLI
Set UAA_ARRE_AUTHORIZED_SCOPE to the exact scope and use --scope with the same value. Set UAA_ARRE_STORE to choose the event-log path. The CLI supports remember --consent --record JSON, recall, and forget --id ID --consent. Record JSON must conform to schemas/agnostic-recall-record.schema.json.

## Project boundaries
- UAAPI: canonical schema, lifecycle, reference implementation and conformance fixtures.
- FSA: explicit recall of project decisions and verified execution evidence; integrate through existing capability registry #1168 and workflow binding #1175.
- BDFS: storage and snapshot/restore integration; forgotten records must not reappear after rollback. Initial adoption must not mutate production filesystems.
- KPort: package/build/hardware-profile context under explicit package, architecture and guest scopes. Host and guest scopes stay isolated.

Agnostic HandOff transfers bounded payloads. ARRE retains and recalls scoped records over time. They may share provenance, integrity and authorization primitives but remain separate contracts.

## Tests
Run: python3 -m unittest discover -s tests -p 'test_arre*.py' -v


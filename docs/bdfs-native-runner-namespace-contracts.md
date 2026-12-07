# BDFS-Native Runner Namespace and Lifecycle Contracts

Tracking: [UAAPI #37](https://github.com/Interested-Deving-1896/unified-agnostic-api/issues/37) · [Storage profile contracts #39](https://github.com/Interested-Deving-1896/unified-agnostic-api/issues/39) · [RAM storage and tier-selection contracts #40](https://github.com/Interested-Deving-1896/unified-agnostic-api/issues/40) · [Swap memory contracts #41](https://github.com/Interested-Deving-1896/unified-agnostic-api/issues/41)

## Purpose

Define provider-neutral contracts for exposing UAAPI as a versioned BDFS blended namespace and consuming it through the BDFS-native runner. The contract family covers Always-On lifecycle, cron job management, architecture profiles, hardware profiles, storage profiles, RAM storage profiles and swap-memory/image-source profiles.

UAAPI owns schemas, validation, normalization and conformance. It does not own FSA authorization, a scheduler daemon, a runner supervisor, hardware/storage discovery, fleet inventory, provider mutation or BDFS mount management.

## Contract families

| Contract | Core semantics |
|---|---|
| Namespace descriptor | namespace ID/revision, API version, schema digest, immutable source revision, capabilities, provenance, integrity, compatibility and freshness |
| Service lifecycle | service ID/revision, desired state, observed state, readiness, liveness, health, heartbeat, lease, dependencies, restart/backoff and resource budget |
| Schedule definition | schedule ID/revision, timezone, calendar, DST policy, misfire policy, overlap/concurrency, jitter, retry/backoff, timeout, idempotency and resource requirements |
| Execution occurrence | occurrence ID, schedule revision, scheduled/start/finish times, attempt, status, correlation ID, evidence references and reconciliation state |
| Architecture profile | profile ID/revision, architecture family, ABI, word size, endianness, features, target/execution distinction, compatibility evidence and provenance |
| Hardware profile | profile ID/revision, privacy-minimized CPU/GPU/NPU/device capability, visibility scope, driver/runtime evidence, capability state, observation time and freshness |
| Storage profile | profile ID/revision, medium/class, capacity with units, topology/visibility, filesystem/block features, capability state, compatibility, health, provenance and freshness |
| RAM storage profile | profile ID/revision, volatile/ephemeral semantics, capacity/headroom, visibility/isolation, backing/filesystem features, pressure/reclaimability evidence, TTL/cleanup and freshness |
| Storage selection policy | ordered eligible profile tiers, workload requirements, fallback chain, triggers, hysteresis, transition identity/evidence and failure semantics |
| Profile index/reference | immutable profile reference, digest, lookup metadata, namespace exposure, cache freshness and integrity state |

These contract families are implemented as versioned JSON Schemas under `schemas/`: `ram-storage-profile.schema.json` and `storage-selection-policy.schema.json`. They are typed contract documents, not a second registry. A schema-set digest and immutable revision must accompany any published namespace descriptor.

## Common rules

- Version every contract and publish a schema-set digest.
- Validate deterministically and return stable machine-readable error codes.
- Preserve unknown, unsupported, stale, unavailable, partial, contradictory and unverified states.
- Separate desired state from observed state, schedule intent from execution, namespace availability from authorization, and target architecture from runner architecture.
- Include provenance, observation time, immutable source/profile revision and integrity evidence.
- Keep namespace and profile resources immutable/read-only by default.
- Do not include credentials, tokens, private keys, provider sessions, serial numbers, WWNs, sensitive raw device paths or secret mount options in ordinary responses.
- A valid profile, schedule, service declaration, receipt or successful schema validation never grants permission.
- Carry a reference to a fresh FSA #1011 decision where needed; UAAPI must not mint, infer, cache as authority or substitute for that decision.

## Cron interoperability

Use IANA timezone identifiers, not an implicit host-local timezone. Define behavior for nonexistent and repeated local times at DST transitions, calendar boundaries, misfires, overlap, concurrency, jitter, retry/backoff, timeouts and idempotency. Each intended execution is an occurrence with a stable identity, so duplicate delivery can be detected and safely reconciled.

A schema-valid schedule is only a declaration. It does not enable a schedule or execute a job.

## Runner and namespace interoperability

The BDFS-native runner consumes a pinned namespace descriptor and typed resources. Namespace mounting/registration, API reachability, cache freshness and operation authorization remain independent. Verify immutable revision and integrity before use. Offline cache results explicitly report stale/unavailable state and reconcile by identity when connectivity returns.

Runner results carry operation/occurrence identity and redacted evidence references for FSA reconciliation. Privileged writes remain default-deny until the actual FSA-controlled writer boundary verifies a fresh #1011 decision.

## Storage profile semantics

Storage profiles describe capabilities and observations; they do not manage storage. Represent storage medium/class (including unknown), capacity/allocatable/used/reserved quantities with explicit units, topology and visibility scope, filesystem and block geometry/features, mount compatibility, and performance observations only when accompanied by units, method, sample window, provenance and limitations. Durability, redundancy, replication, snapshots, checksums, compression, encryption-at-rest and discard/TRIM are explicit declared/observed capability states, never implied guarantees.

Distinguish declared, observed, measured and verified-usable. Preserve partial, unavailable, unsupported, stale and contradictory states. Do not expose serials, WWNs, encryption keys, credentials, secret mount options or sensitive raw device paths by default. FSA owns inventory and provider observations; BDFS owns storage operations; UAAPI owns schema and conformance only. A storage profile, digest or validation result is not authorization.

## RAM storage profiles and selection policy

RAM storage profiles describe volatile memory-backed storage, not a RAM allocator or storage manager. The RAM schema requires `volatility: volatile` and `persistence: none|unknown`, uses byte quantities, and constrains pressure, visibility, lifecycle, freshness and provenance fields. Contracts must explicitly represent volatility/ephemerality, capacity and headroom, allocatable/used/reserved amounts, host/guest/container visibility and isolation, backing/filesystem features, pressure/reclaimability/swap/OOM observations (only with provenance), performance measurement method, TTL/cleanup expectations and freshness. Persistence is none/unknown unless separately evidenced; do not imply durability.

Always-On selection uses the `storage-selection-policy.schema.json` versioned deterministic policy over eligible profiles. "Lowest" means the lowest configured eligible tier according to explicit rank/cost/latency/capability constraints, not smallest capacity or least-safe storage. RAM is eligible only when the workload explicitly accepts volatile, non-durable storage and capacity/headroom/visibility/lifecycle constraints pass. Do not make RAM the unconditional default.

Each policy tier declares eligible evidence provenance states separately from profile freshness; a fresh profile is not automatically trusted merely because it is recent. Fallback/chain order and triggers must be explicitly declared. Contracts describe eligibility, thresholds, hysteresis, transition identity, data semantics, evidence, cleanup and recovery. A policy must never silently downgrade required durability or consistency; if no eligible profile satisfies requirements, report unavailable/fail closed. A contract or transition plan does not allocate, provision, mount, copy, evict, delete or authorize any storage operation. FSA owns selection orchestration and authorization; BDFS owns storage operations; UAAPI owns schema and conformance only.

## Swap memory and image-source contracts

The shared `swap-memory-profile.schema.json` defines the Agnostic Swap Memory Engine and its four subengines. Swap File and Swap Partition are active-swap backing types only when compatibility, availability, activation and provenance evidence support the claim. Swap-file profiles include filesystem support and allocation/fragmentation state; partition profiles include opaque partition reference, partition type, swap-signature state and alignment.

RomFS and TarBall are strictly read-only image sources. RomFS cannot be a writable or active swap target. TarBall describes an archive; archive validation, decompression, extraction and staging are separate explicit capabilities. Neither source may claim active swap, and no implicit conversion/import is permitted. The schema uses a shared role discriminator (active swap backing versus read-only image source) and rejects subengine/role mismatches.

The schema requires explicit non-authority flags: authorization_granted=false, mutation_enabled=false and implicit_conversion=false. Stale/unavailable/unknown states remain representable as evidence, but the FSA consumer fails closed for operational eligibility. Synthetic fixtures for all four subengines and negative role/type/authority cases are under `tests/fixtures/storage/swap-memory/`; `tests/test_swap_memory_contracts.py` validates the JSON Schema Draft 2020-12 and its offline conformance cases.

## Validation and fixture plan

Add network-free synthetic fixtures for:
- valid and invalid schema versions, unknown fields and incompatible schema digests;
- stale, corrupt, incomplete and offline namespace caches;
- DST gaps/folds, misfires, duplicate occurrences, overlap limits and retry exhaustion;
- lease expiry, duplicate workers, restart loops and resource-budget exhaustion;
- unknown architecture, target/execution mismatch and unsupported ABI;
- host/guest/container hardware visibility gaps and unverified driver/runtime compatibility;
- local/block, network, object and virtual storage; capacity unit/partial-value handling; unsupported features; stale/corrupt observations; contradictory provenance; performance method/units; and sensitive-field redaction;
- RAM volatility vs persistence, capacity/headroom, pressure/reclaimability, guest visibility and TTL/cleanup;
- deterministic profile ordering, eligibility, explicit fallback/chain, hysteresis, insufficient capacity, durability mismatch and interrupted transitions;
- missing, stale and contradictory provenance/evidence.

These fixtures must not invoke hardware/storage probes, persistent services, provider APIs, credentials or privileged host operations. `tests/test_storage_contracts.py` validates the schemas and synthetic fixtures with JSON Schema Draft 2020-12, then exercises deterministic offline selection, volatile-storage opt-in, freshness/headroom/pressure eligibility, duplicate-rank rejection, and durability mismatch behavior.

## Authority references

FSA #1011 authorization; #1015 runner lifecycle/capacity; #962 lifecycle; #1136 dispatch; #1168/#1175 registry and workflow bindings; #1192 architecture/bootstrap/hardware foundations; #966 hardware capability discovery.

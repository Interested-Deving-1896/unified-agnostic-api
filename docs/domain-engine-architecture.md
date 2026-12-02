# FSA domain-engine extraction architecture

Status: migration design / inventory baseline. This document does not claim that FSA engines have already been ported.

## Ownership boundary

UAAPI is the canonical home for reusable, provider-neutral domain contracts and implementations:

- versioned request/response schemas and stable domain vocabulary;
- adapter interfaces and capability declarations;
- provider-neutral validation, normalization, planning and evidence models;
- deterministic offline fixtures and conformance tests;
- generic, least-privilege provider adapters where they are independently useful.

FSA remains the operational consumer and authority:

- canonical repository and mirror-chain identity/source-of-truth policy;
- FSA deployment/provider/account registrations and protected credentials;
- organization-specific allowlists, approvals, toggles and mutation policy;
- GitHub/GitLab workflow dispatch, mirror orchestration and FSA-only routes;
- production activation and audit retention policy.

A consumer may extend a UAAPI contract through a namespaced adapter or policy layer. FSA-specific rules must not become UAAPI defaults.

## Source inventory baseline

The first source-backed inventory is derived from FSA's current route manifest, `fsa-api/config/fsa-routes.yml`. It is a route-level inventory only; the underlying scripts, shared libraries, standalone engines, workflows, tests and docs still require path-level classification.

| FSA route domain | Reusable UAAPI candidate | Must remain consumer-side |
|---|---|---|
| workflows | workflow operation schema, normalized run/status model, provider capability interface | FSA workflow allowlist, dispatch policy, credentials and orchestration |
| repos | repository/project identity schema and read-only discovery contract | FSA org scope and onboarding policy |
| notifications | normalized notification/evidence model and classification vocabulary | authenticated inbox triage and mark-read policy |
| quota | provider-neutral quota observation and normalization | provider-specific API calls and scheduling decisions |
| chain | topology, node identity and provenance vocabulary | canonical mirror authority, flush sequencing and write-back |
| bdfs | generic artifact/workspace interchange only where reusable | BDFS image/filesystem semantics and local execution |
| security | normalized finding, severity and evidence schema | host inspection, privileged scanning and remediation |
| skills | skill metadata, provider capability and validation contracts | local export/install and provider-specific execution |
| support-bundles | bundle manifest, provenance and transport interfaces | collection allowlists, workspace confinement and destination authorization |
| deployments | deployment identity, health and operation result schemas | FSA deployment registry and dispatch authorization |
| codebase | repository state, diff and provenance models | canonical source selection and sync mutations |
| docs | documentation catalog and content metadata | FSA publishing and workflow dispatch |
| toggles | feature-flag schema and evaluation vocabulary | FSA toggle policy and authenticated mutation |

The mapping is provisional. A route name is not proof that its implementation is generic; every candidate must be checked against its implementation, dependencies, side effects and tests before extraction.

## Existing boundary and registry rule

FSA's agent guidance identifies `fsa-api/uaa/` as the generic/platform-agnostic layer and `fsa-api/core/` as FSA-specific. The shared UAA/FSA library already provides JSON helpers, route merging, toggle helpers, quota abstraction and a capability registry exposed through `register_capability` / `list_capabilities`.

Before adding a new registry in UAAPI, inventory this existing capability registry and the UAAPI adapter discovery mechanism. Select one canonical registry model, define a compatibility/migration path, and avoid two independently authoritative registries.

## Security and execution gates

UAAPI's current route manifest documents that HTTP method enforcement and bearer-token authentication enforcement are pending in its server backend. Accordingly:

1. Do not copy FSA mutation routes into UAAPI as active endpoints.
2. Keep new extraction work offline/read-only by default.
3. Do not treat `auth: true` in a manifest as proof of effective server enforcement.
4. Verify auth, method enforcement, path confinement, input validation, resource limits and audit behavior end-to-end before any sensitive route is exposed.
5. Keep provider credentials in the consumer's protected runtime configuration; never put secret values in UAAPI manifests, fixtures, docs or operation records.
6. No implicit provider-to-canonical write-back, no production activation, and no privileged host actions as a side effect of discovery.
7. Distinguish software provenance attestations from device/TEE/SEV-SNP attestation; do not merge their trust models.

## Migration sequence

1. **Inventory:** enumerate FSA route adapters, UAA shared code, FSA core libraries, scripts/includes, standalone domain engines, configs, workflows, tests and docs. Record source path, owner, side effects, provider coupling, dependencies, tests and proposed disposition.
2. **Overlap analysis:** enumerate UAAPI adapters, manifests, routes, shared libraries and tests; map existing capabilities and gaps. Include the existing Ageless, vendor and attestation work without duplicating it.
3. **Contract design:** establish versioned schemas, error vocabulary, capability metadata, provenance/evidence records and conformance fixtures.
4. **Read-only extraction:** port one low-risk provider-neutral slice at a time; preserve FSA behavior and add offline parity tests.
5. **Consumer integration:** consume pinned UAAPI revisions through the existing review-based FSA vendor-sync path. Keep changes reviewable and reversible.
6. **Controlled operations:** only after server auth/method enforcement and consumer policy gates pass, add explicit approval-gated operations with idempotency, bounded retries, checkpoints, conflict reporting and audit evidence.
7. **Completion:** publish a coverage matrix with every inventoried component marked ported, reused, FSA-only, BDFS/KPort-owned, deferred or rejected, including evidence and rollback notes.

## Acceptance criteria

- Every inventoried FSA domain component has an explicit disposition.
- UAAPI has one documented canonical contract/registry model, not competing registries.
- Extracted modules are provider-neutral, versioned, documented and covered by offline conformance tests.
- FSA consumes immutable UAAPI revisions through a reviewable sync PR.
- Existing FSA behavior remains unchanged until parity and end-to-end checks pass.
- No protected credentials, FSA account registrations or canonical authority move into UAAPI core.
- No mutation-capable route is activated without verified authentication, authorization and explicit consumer approval.


## Current implementation checkpoint

A path-level disposition checkpoint is maintained in [domain-engine-port-matrix.md](domain-engine-port-matrix.md). It documents the route-backed FSA adapter families, generic UAA helpers already present, and the FSA/BDFS/provider-owned boundaries. It explicitly does not claim that every standalone FSA engine, script, workflow or registry has been inventoried.

UAAPI now defines `contracts/domain-engine.schema.json` as the provider-neutral declaration format for engine identity, lifecycle, authority, provenance and operation safety. CI runs `tests/test-domain-engine-contract.py` to verify the core safety invariants:
- read-only and plan-only operations cannot declare side effects or require approval;
- mutating operations must declare side effects and require approval.

This contract is descriptive and testable; it is not an authorization system, runtime registry, route activation, or permission to execute operations. Existing UAA capability registration remains the registry baseline pending a dedicated compatibility review.

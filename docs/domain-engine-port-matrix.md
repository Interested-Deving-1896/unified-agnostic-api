# FSA domain-engine extraction: path-level disposition checkpoint

This is a source-backed checkpoint, not a claim that every FSA engine has been fully audited. It records the concrete FSA API adapter paths and the first-pass ownership decisions used to sequence the port.

## Inventory basis

Sources inspected on the FSA default branch:
- `fsa-api/config/fsa-routes.yml` — route-to-script map and method/auth/toggle metadata
- `fsa-api/uaa/lib/shared.sh` — existing cross-platform helper implementation
- `fsa-api/core/adapters/**` — representative implementation files for quota, repository discovery, and notifications
- `AGENTS.md` and `fsa-api/README.md` — ownership and adapter-authoring rules
- `DOCS/generated/source-tree.md` — adapter directory/file index

FSA's documented rule is that generic UAA logic belongs in `fsa-api/uaa/`; FSA-specific adapters belong in `fsa-api/core/adapters/<domain>/`. The shared helper already implements JSON response helpers, multi-file route merging, quota abstractions, toggles, and an in-memory capability registry. UAAPI must reconcile and extend these facilities rather than create a parallel registry.

## Route-backed domain disposition

| FSA path family | Current role / evidence | Disposition |
|---|---|---|
| `core/adapters/workflows/{list,run,status}.sh` | Workflow inventory, execution and status | Port normalized workflow identity, operation/result and status contracts. Keep dispatch authorization, credentials and orchestration in FSA. |
| `core/adapters/repos/{list,onboard}.sh` | FSA organization repository listing and onboarding | Port provider-neutral repository identity and read-only discovery contract. Keep FSA org scope and onboarding policy in FSA. |
| `core/adapters/notifications/{list,triage}.sh` | GitHub inbox listing and triage | Port normalized notification/evidence vocabulary. Keep provider inbox access and mark-read/triage policy in FSA adapters. |
| `core/adapters/quota/status.sh` | GitHub `/rate_limit` parsing and bucket health | Port quota observation model and normalization; provider-specific fetching stays in provider adapters. |
| `core/adapters/chain/{status,flush}.sh` | FSA mirror-chain status and flush | Port generic node/edge identity and provenance model only. Canonical chain authority and flush sequencing remain FSA-owned. |
| `core/adapters/bdfs/{status,import,export}.sh` | BDFS workspace/image integration | BDFS owns domain semantics. UAAPI may define generic artifact/workspace interchange only after BDFS contract review. |
| `core/adapters/security/scan.sh` | FSA security scan output | Port normalized finding, severity and evidence contracts. Keep host inspection and privileged remediation consumer-side. |
| `core/adapters/skills/{list,providers,validate,get,export}.sh` | Skill metadata and local validation/export | Port skill metadata/provider capability/validation contracts. Keep local export, install and execution guarded by consumer policy. |
| `core/adapters/support-bundles/{create,inspect,download,send}.sh` | Support bundle lifecycle and transport | Port manifest, provenance and transport interfaces. Keep collection allowlists, workspace confinement and destination authorization in FSA. |
| `core/adapters/deployments/{list,status,workflows,dispatch}.sh` | FSA deployment registry and provider status/dispatch | Port deployment identity, health and operation result schemas. Keep registry and dispatch authorization in FSA. |
| `core/adapters/codebase/{status,drift,log,sync}.sh` | Local repository state and sync | Port repository state/diff/provenance models. Keep canonical source selection and sync mutation in FSA. |
| `core/adapters/docs/{list,status,content,dispatch}.sh` | Documentation catalog/content and publishing workflow | Port catalog/content metadata. Keep FSA publishing workflow and dispatch in FSA. |
| `core/adapters/toggles/{list,set}.sh` | FSA feature toggle inspection/mutation | Port toggle schema/evaluation vocabulary. Keep FSA toggle policy and authenticated mutation in FSA. |

## Existing generic implementation and non-port decisions

| Source path / family | Disposition |
|---|---|
| `fsa-api/uaa/lib/shared.sh` JSON helpers, route merge, quota helpers, toggles | Reconcile with UAAPI `lib/shared.sh`; avoid duplicate helper APIs and preserve compatibility aliases. |
| `fsa-api/uaa/lib/shared.sh` `register_capability/list_capabilities` | Existing in-memory registry is the starting point. Do not introduce a second registry; first specify lifecycle, provenance and safe capability metadata around it. |
| `fsa-api/core/lib/fsa-adapter.sh` and GitHub API helpers | FSA/provider-specific. Do not upstream credentials, FSA org/repo environment variables or GitHub request helpers as generic core. |
| `fsa-api/config/fsa-routes.yml`, `fsa-api/config/fsa-toggles.yml` | FSA consumer configuration. Reuse contract formats where appropriate; do not copy FSA route registrations or toggle defaults into UAAPI. |
| `config/fsa-deployments.yml` and other FSA registries | FSA authority/ownership. UAAPI may model records, but does not become the source of truth. |
| BDFS-specific operations and image/workspace lifecycle | BDFS-owned; defer to BDFS contracts and adapters. |
| GitHub/GitLab workflows, protected environments, credentials, org policy | FSA orchestration and security boundary; never migrate secrets or provider authority into UAAPI. |

## First implementation slice in UAAPI

The new `contracts/domain-engine.schema.json` defines a provider-neutral engine declaration with:
- stable engine identity, domain, semantic version, lifecycle and authority classification;
- operation-level access classification (`read-only`, `plan-only`, `mutate`);
- explicit side-effect and approval declarations;
- optional provenance and input/output schema references.

Safety invariants are enforced by schema conditionals and dependency-free CI tests: read-only and plan-only operations cannot declare side effects or approval requirements; mutating operations must declare both side effects and approval required. This is a contract schema, not a second runtime registry and not an authorization mechanism.

## Remaining audit work

This checkpoint does not yet classify every standalone engine outside the route-backed FSA API, every workflow, every script under `scripts/`, every test fixture, or every configuration registry. Those require path-by-path dependency and side-effect review before migration. In particular, no route or adapter is activated by this documentation/schema work.

## Security and integration gates

- UAAPI route manifests currently document HTTP method and bearer-token enforcement as pending in the server backend. Do not expose protected or mutation-capable routes until enforcement is implemented and tested.
- FSA remains canonical authority and consumes pinned UAAPI revisions through reviewable sync PRs.
- Read-only/offline contract tests precede provider adapters; dry-run and evidence precede any controlled mutation.
- No implicit write-back, no direct writes to protected branches, no credential migration, and no production activation from this workstream.


## Implemented read-only domain slice: quota observations

The route-backed FSA quota adapter (`fsa-api/core/adapters/quota/status.sh`) currently fetches GitHub's `/rate_limit` response and performs provider-specific formatting. The first reusable implementation slice now lives in UAAPI:

| Source capability | UAAPI implementation | Safety / status |
|---|---|---|
| Normalize provider quota buckets | `lib/domain/quota.py` | Implemented; pure offline transformation, no network or credentials |
| Normalize remaining/limit/used/percentage/reset metadata | `normalize_quota_observation()` | Invalid or missing numeric values remain unknown; booleans are rejected as numbers |
| Classify quota health | `healthy`, `low`, `exhausted`, `unknown` | Deterministic threshold; does not authorize or block operations |
| Provider input compatibility | GitHub-style `resources` and generic `buckets` maps | Adapter-supplied observation only; no provider API client |
| Regression coverage | `tests/test-quota-normalizer.py` | Offline tests wired into CI |

The normalizer is intentionally not yet bound to FSA's live quota route. That adapter integration requires parity fixtures against captured, sanitized provider responses and must preserve FSA's current quota policy. The helper reports observations; it does not fetch credentials, apply rate-limit policy, or trigger retries.


The quota slice also has a versioned engine declaration at `engines/quota/manifest.json`, an input contract at `contracts/quota-observation.schema.json`, and an output contract at `contracts/quota-normalized.schema.json`. The manifest declares one read-only operation and links both schemas. Tests verify those references and exercise invalid numeric data and extreme reset timestamps. This remains a standalone UAAPI capability; FSA's production quota route has not yet been switched.


## Implemented read-only domain slice: auditable public transparency

The Auditable Open Public Transparency Engine defines a provider-neutral event record and a deliberately narrow public projection. It accepts caller-supplied metadata only; it does not collect events, publish reports, store records, sign attestations, or authorize disclosure.

| Capability | UAAPI implementation | Safety / status |
|---|---|---|
| Normalize attributable events | `lib/domain/transparency.py` | Offline deterministic validation; no provider/network access |
| Disclosure classification | `public`, `restricted`, `confidential`, `secret` | Public projection exists only for an explicit `public` classification |
| Public projection | Explicit allowlist of event, actor-type/reference, scope, outcome, and source-reference metadata | Arbitrary input fields are withheld and never copied into the public projection |
| Tamper evidence | Canonical JSON SHA-256 record digest and optional previous-digest link | Detects record changes; not a digital signature, trusted timestamp, immutable storage, or proof of actor identity |
| Verification | `verify-record-digest` | Offline read-only digest verification |
| Contracts and regression coverage | `engines/transparency/manifest.json`, two JSON Schemas, `tests/test-transparency-engine.py` | CI-wired; provider and publication integrations not implemented |

FSA remains responsible for authoritative event collection, identity resolution, approval, retention, publication destinations, and audit access policy. Public reports must be generated from the explicit projection only; private evidence must not be made public by default. The FSA adapter integration is a separate consumer-side slice and must not enable public publishing or mutation routes.

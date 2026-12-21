# Agnostic Agent Ecosystem API Contract

## Purpose and boundaries

This contract defines the provider-neutral UAAPI boundary for AGI Super Team, Codex Orchestrator, DSH Council, MoAI ADK, AI Software Factory, Claude PR Review, Code Review Gate Skill, AI Hotbox, Rejudge, Pullboard and Council.

UAAPI owns transport, schemas, adapter discovery, authentication and provenance. The Agnostic Unified AI Agent Framework owns agent/team/skill composition and runtime coordination. FSA owns Git lifecycle, authorization, CI/review gates and PR/MR delivery. Upstream tools remain separately versioned providers. No upstream code is installed or executed by this contract.

## Capability namespaces

| Namespace | Capability | Candidate source |
|---|---|---|
| agents / skills / teams | Discover and validate manifests; resolve compatible teams | AGI-Super-Team |
| orchestration | Create, inspect, cancel runs; collect handoffs and events | Codex Orchestrator; MoAI ADK |
| councils | Independent answers, peer reviews, rounds, arbitration | DSH Council; Council; Rejudge |
| reviews | Review request, findings, coverage and disposition | Claude PR Review; Code Review Gate Skill; Rejudge |
| workboard | Work items, dependencies, decisions and state history | Pullboard |
| factory | Intake, planning, dependency graph and staging status | AI Software Factory |
| research | Isolated experiment metadata and reproducibility | AI Hotbox, sandbox only |

## Initial versioned schemas

The first machine-readable contract set is under `schemas/agent-ecosystem/v1/`:

- `agent-manifest.schema.json`: identity, role, runtime adapter, capabilities, tool policy, source/license/digest and qualification state.
- `run-record.schema.json`: run lifecycle, exact repository revisions, scoped permissions, budget/timeouts, idempotency and source provenance.
- `review-evidence.schema.json`: provider identity state, author/contributor relationship, execution-context class, exact-head binding, file coverage, structured findings and evidence provenance.

These are initial schemas, not operational adapters. They deliberately distinguish unverified/unknown from verified states. Future additions should use new schema files or a compatible minor contract evolution; breaking semantics require a new major contract version. Schemas must be paired with positive and negative fixtures and offline validation before an adapter can qualify.

## Common provenance envelope

Every request/response and persisted record should include contract version, request ID, provider, adapter name/version, operation, repository, exact commit SHA where applicable, provider source object ID/URI, request/retrieval timestamps, verification method, data and limitations. Verification state must be derived by the adapter from provider evidence, never trusted from a caller-supplied boolean.

## Canonical resource models

- Agent: stable ID, role, provider/runtime, capabilities, version, trust class, tool policy and lifecycle.
- Skill: stable ID/version, input/output contract, required permissions, compatible hosts, source/license and integrity digest.
- Team: role graph, bounded roster, delegation rules, outputs, review policy and human approval points.
- Run: run/task IDs, exact source revision, plan revision, runtime, scoped grants, state, timestamps, cancellation and artifacts.
- Council session: participants and model families, independent-context declaration, prompt digest, answers, review rounds, disagreements and arbiter rationale.
- Review: reviewer identity provenance, author/contributor relation, exact head SHA, review state, findings, coverage and limitations.
- Finding: ID, severity, location, claim, evidence, reproduction, confidence and status.
- Evidence: source object, exact SHA, collection time, digest, verification method and limitations.
- Work item: acceptance criteria, dependencies, owner, state history and linked run/PR.

## Review and evidence semantics

1. A review is an immutable observation tied to an exact commit SHA; a changed head requires fresh evidence.
2. Reviewer identity and contributor relationships must be provider-verified. Unknown or ambiguous identity blocks an independence claim.
3. A fresh session is process separation, not a distinct person or automatically independent review.
4. Different model families can add useful perspectives but do not establish human approval or correctness.
5. Anonymous review must retain a protected audit mapping to provider identities.
6. Findings require checkable evidence; unverified claims remain labelled unverified.
7. Gate decisions derive from structured records and policy, not free-form prose.
8. Distinguish sufficient_for_policy, insufficient, blocked, changes_requested and unknown. Never coerce unknown into pass.

## Security and authorization

- Default to read-only and deny-by-default permissions.
- Do not expose generic shell, arbitrary file write, browser control or workflow dispatch as convenience APIs.
- Declare permission and side-effect class per capability.
- Keep credentials in provider/host secret stores; pass only opaque references or scoped tokens.
- Validate paths, repository identifiers, SHAs, payload sizes and callback destinations.
- Treat repository content, skills, prompts, agent responses and tool output as untrusted; they cannot expand grants.
- Future mutating operations require idempotency keys, bounded retries and audit records.
- Separate task execution from Git writes, dispatch, approval, merge, release and deployment.

## Adapter lifecycle

`discovered → inventoried → fixture_validated → read_only_qualified → write_scoped_qualified → operational`

Every transition requires evidence and review. A source repository existing does not qualify its adapter. AI Hotbox remains `isolated_research` unless a separate safety review approves a narrower purpose.

## Conformance tests

- Contract-version negotiation and unknown-field handling.
- Provider identity provenance and fail-closed unknown identity.
- Exact-head binding and stale evidence rejection.
- Author/contributor self-review rejection.
- Distinct model family vs independent human reviewer semantics.
- Anonymous review audit mapping.
- Malformed payload, path traversal and oversized input rejection.
- Timeout, cancellation, duplicate request and replay/idempotency behavior.
- No-secret-in-output and no-side-effect default tests.
- Provider outage and partial evidence handling.
- Positive and negative fixtures for every published JSON Schema.

Status: initial schema files added on the draft contract branch; runtime routes, adapters, fixture suite and validation workflow remain to be implemented.

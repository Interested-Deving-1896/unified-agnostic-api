# ARTEX adapter contract for Unified Agnostic API

Status: design contract / offline integration baseline. The adapter is not enabled and does not connect to an ARTEX instance.

## Source identity

- Upstream: [BaaRai/ARTEX](https://github.com/BaaRai/ARTEX)
- Maintained fork: [Interested-Deving-1896/ARTEX](https://github.com/Interested-Deving-1896/ARTEX)
- Both default branches were observed at `2da648a86574281a769bf7016abb595cc202842f` on 2026-12-19.
- Both repositories report `AGPL-3.0`.

The maintained fork currently has no commit divergence from upstream. Store both repository identities and the exact tested revision in adapter provenance. Pin a reviewed commit or release; do not consume a moving `main` branch at runtime.

## Adapter responsibility

UAAPI owns the generic, platform-agnostic adapter contract. ARTEX owns autonomous offensive-security execution. UAAPI must be an interoperability client, not a second ARTEX runtime or a way to invoke offensive actions indirectly.

A future first adapter tranche, if separately approved and implemented, would be deliberately read-only. The following are target capabilities, not current functionality or authorization to implement a live connection:
- expose integration availability/configuration status without revealing secrets;
- perform a bounded health check against a single operator-configured ARTEX origin;
- normalize explicitly requested, schema-validated finding summaries into the accepted BDFS evidence contract;
- retain source provenance, source severity/confidence, timestamps, report/task identifiers, and opaque evidence references;
- return `unknown` or a degraded error for missing or unverifiable data, never a false clean result.

No scan/task creation, target discovery, retargeting, worker control, interception approval, scope mutation, shell execution, browser automation, Docker control, or remediation endpoint is part of this adapter.

## Contract ownership and mapping

The canonical provider-neutral assessment evidence contract belongs to BDFS, which owns provenance, qualification, and BUN mapping. UAAPI must not create a competing canonical security-finding schema. Its ARTEX adapter is a provider-specific transport and mapping layer: it validates the ARTEX response, preserves source provenance, and maps fields into the versioned BDFS contract once that contract is available. Until then, the following sketch is illustrative only and must not be published as a stable UAAPI schema:

```json
{
  "provider": "artex",
  "provider_origin": "https://operator-configured.example",
  "provider_revision": "2da648a86574281a769bf7016abb595cc202842f",
  "report_id": "operator-selected-id",
  "retrieved_at": "RFC3339 timestamp",
  "status": "available",
  "findings": [
    {
      "source_id": "provider-finding-id",
      "title": "source-reported title",
      "severity": "source-reported value",
      "confidence": "source-reported value",
      "asset_reference": "opaque provider reference",
      "evidence_reference": "opaque provider reference"
    }
  ]
}
```

The sketch is not a stable wire or persistence contract. Implement mapping only after verifying both the exact ARTEX API endpoint, authentication, pagination, and schema for the pinned release and the current BDFS evidence contract. Preserve ARTEX source values and provenance without claiming BDFS qualification. Never invent endpoint paths or translate the normalized evidence into ARTEX write operations.

## Security and privacy requirements

- Dedicated feature toggle `artex`, disabled by default.
- Require explicit operator configuration of one HTTPS origin. Reject userinfo, fragments, unexpected ports, and cross-origin redirects.
- Use only a documented least-privilege ARTEX credential, if one exists. Do not reuse UAAPI bearer tokens, GitHub/GitLab tokens, or FSA credentials.
- Verify TLS; bound connect/read timeouts, response sizes, and pagination.
- Never fetch a remote-provided URL. Resolve opaque identifiers only against the configured origin and allowlisted read paths.
- Treat all provider content, finding text, captured traffic, and LLM-generated content as untrusted. Redact credentials, cookies, personal data, and raw request/response bodies from logs and ordinary API responses.
- Keep evidence references opaque by default; require a separate, explicitly authorized workflow to retrieve sensitive evidence.
- Do not treat an assessment result as proof of authorization or as a command to execute remediation.
- The operator remains responsible for ensuring every assessed target is owned or explicitly authorized.

## Test requirements

Use a fake local HTTP server and synthetic payloads only. Add fixtures for success, authentication failures, timeout, TLS failure, cross-origin redirect, oversized response, malformed JSON, unsupported schema, stale report, untrusted remote URL, and secret redaction. Tests must assert that no write method, task-start path, scope mutation, approval action, or arbitrary command execution is called.

Do not enable the adapter until the ARTEX API contract is verified against a pinned release and an independent security review accepts the implementation.

## Licensing

ARTEX reports `AGPL-3.0`. Keep ARTEX independently maintained and use a protocol adapter rather than copying ARTEX source into UAAPI. Preserve source/license provenance. Any future source reuse, distribution, or combined-work packaging requires a separate license review; this document is not a legal conclusion.


## Verified ARTEX integration transport (2026-12-19)

Repository inspection identified a supported ARTEX integration surface that supersedes the earlier assumption that no documented integration protocol was available: ARTEX ships `cmd/artex-mcp-server`, an MCP JSON-RPC 2.0 server over stdio. Its documented configuration is `ARTEX_URL` plus optional/recommended `ARTEX_TOKEN` (Bearer JWT); it refuses redirects, validates numeric task/finding identifiers, caps RPC input at 1 MiB and HTTP response bodies at 512 KiB, and applies a 30-second HTTP client timeout. The MCP server uses ARTEX's authenticated HTTP API internally.

The verified tool inventory contains eight read-only tools:
- `artex_health`
- `artex_list_tasks`
- `artex_get_task`
- `artex_list_findings`
- `artex_get_task_coverage`
- `artex_get_task_frontier`
- `artex_get_task_egress`
- `artex_get_task_report`

It also exposes two operator-action tools, which are explicitly out of scope and must not be registered, forwarded, or made reachable through the UAAPI read-only integration:
- `artex_create_task`
- `artex_start_finding_retest`

The server source marks read-only tools with `readOnlyHint=true` and both operator actions with `readOnlyHint=false`. UAAPI must enforce an explicit allowlist of the eight read-only names rather than trusting tool annotations alone. The ARTEX MCP server does not expose target-scope changes or approval actions, but the UAAPI boundary must still deny unknown/future tools by default.

### Implementation boundary

The verified protocol is MCP stdio, not an HTTP endpoint that UAAPI can call directly. UAAPI's current adapter authoring contract is shell-script/HTTP-route oriented; no existing MCP client/runtime was found in its current repository tree. Therefore, do not implement a fake REST adapter, shell out to an unreviewed MCP client, or invent an HTTP/SSE transport. The next executable tranche requires a separately reviewed, least-privilege MCP stdio client/bridge in UAAPI with:
- explicit process executable and immutable/version-pinned ARTEX server selection;
- no task workspace, Docker socket, shell tool, browser, or arbitrary command inheritance;
- only the eight read-only tools in the client allowlist;
- bounded stdin/stdout framing, deadlines, response size, and process lifetime;
- strict JSON-RPC response validation and sanitized errors;
- default-off configuration and no credential forwarding from FSA/Git platforms;
- offline fake-server tests proving the two operator-action tools and unknown tools are unreachable.

The ARTEX server's `ARTEX_URL` accepts HTTP or HTTPS and `ARTEX_TOKEN` is an operator Bearer JWT. For any non-loopback deployment, require HTTPS and a dedicated ARTEX credential; never pass the token in command-line arguments or log it. The upstream MCP server's HTTP client timeout and body cap are useful upstream protections, not substitutes for UAAPI's own process/transport limits.

### BDFS evidence contract status

The inspected BDFS repository tree currently contains filesystem/Linux profile schemas and an LFS storage adapter, but no identifiable canonical security-assessment evidence schema or ARTEX-specific evidence contract. The intended architecture remains that BDFS should own the provider-neutral evidence/provenance/qualification/BUN mapping contract, but that contract must be located or designed and reviewed before UAAPI can claim conformance or emit BDFS-qualified evidence. Until then, UAAPI may expose only a clearly labelled, source-provenance-preserving ARTEX MCP result; it must not claim BDFS qualification.


## Current repository enforcement status

The feature branch now includes `adapters/artex/manifest.yml` as policy metadata only. It pins the inspected ARTEX revision, records the exact eight-tool allowlist and two-tool denylist, and explicitly records that process launch, route registration, live connections, and Git-platform credential inheritance are disabled. It is not an executable adapter manifest and must not be interpreted as one.

The `artex` feature toggle is explicitly disabled in `config/toggles.yml`. No ARTEX route is registered. `tests/test-artex-readonly-policy.sh` checks the default-off state, pinned revision, exact allow/deny sets, and absence of ARTEX routes; CI invokes that test. The test was exercised locally against synthetic policy/config fixtures. The repository's hosted CI has not run for this branch because its workflow is configured for main pushes and pull requests, and no pull request was opened under the current authorization/containment gate.

This closes the policy-and-containment documentation tranche only. It does not provide an MCP client, invoke ARTEX, validate live task/finding payloads, or establish the missing BDFS evidence contract.


## BDFS draft contract update (2026-12-19)

A BDFS feature branch now proposes `schemas/bdfs/security-assessment-evidence.schema.json` (Draft 2020-12, version `0.1.0-draft`) with synthetic positive/negative fixtures and a standard-library structural guard. This is a proposal only: it is not yet an accepted BDFS standard, does not establish BUN mapping, and does not qualify any evidence. The proposal requires independent BDFS maintainer/security review and a pinned full JSON Schema validator before adoption.

UAAPI implementation remains blocked on that adoption decision and on the separately reviewed MCP stdio client boundary. Keep `artex.enabled: false`, process launch disabled, routes unregistered, and live connections disabled. Do not emit BDFS-qualified records from the draft schema. When the schema is accepted, implement the mapper against its exact version using synthetic MCP fixtures, preserve unknown values, redact sensitive egress/evidence, and retain `qualification.status=unqualified` until BDFS review explicitly qualifies a record.


## MCP client readiness decision

The current UAAPI runtime is Bash-script/HTTP-route oriented and has no existing MCP client or established subprocess-isolation layer. The implementation decision and required process, protocol, resource, and offline-test controls are documented in [ARTEX MCP client readiness](artex-mcp-client-readiness.md). No executable client, route, process launch, or live connection is present on this branch.

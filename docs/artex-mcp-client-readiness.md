# ARTEX MCP client readiness and implementation decision

Status: architecture assessment; no executable client is authorized or enabled.

## Decision

Do not implement the ARTEX MCP stdio bridge as a Bash adapter or by interpolating provider-controlled values into shell commands. The current UAAPI runtime is Bash-script/HTTP-route oriented: cli/uaa.sh dispatches adapter scripts, server/start.sh loads route manifests, and lib/shared.sh supplies shell helpers. Repository inspection found no existing MCP client/runtime or established subprocess-isolation layer.

The ARTEX integration surface is MCP JSON-RPC over stdio. It is not a REST endpoint and must not be represented as one. A future implementation therefore needs a deliberately isolated process boundary and an explicit dependency/runtime decision. Until that decision and review are complete, retain policy metadata only, keep artex.enabled=false, register no routes, and launch no process.

## Pinned ARTEX server protocol facts

These facts were verified against the maintained ARTEX fork's pinned source revision `2da648a86574281a769bf7016abb595cc202842f` (the same revision recorded in the adapter manifest):

- The server entry point is `cmd/artex-mcp-server/main.go`; its implementation uses Go's standard library for JSON-RPC framing and HTTP access rather than importing a separate MCP SDK.
- The module declares Go `1.26.11`; the server identifies itself as `artex-mcp-server` version `0.1.0`.
- The wire protocol is JSON-RPC 2.0 over newline-delimited stdio. The advertised MCP protocol version is `2024-11-05`.
- The server handles `initialize`, `ping`, `tools/list`, and `tools/call`, plus `notifications/initialized` and `notifications/cancelled`. UAAPI must not expose arbitrary method forwarding.
- Its source caps an incoming JSON-RPC line at 1 MiB and ARTEX HTTP response bodies at 512 KiB, uses a 30-second HTTP client timeout, and refuses redirects.
- The server advertises ten tools: the eight read-only tools listed below plus `artex_create_task` and `artex_start_finding_retest`. The latter two are operator-action capabilities and remain denied by UAAPI policy regardless of provider annotations.
- `artex_get_task_egress` is read-only but returns sandbox egress allowlist and proxy-decision information; UAAPI must treat this output as sensitive.

These are upstream implementation bounds, not substitutes for UAAPI-side bounds. Pinning the ARTEX source revision does not by itself pin or approve a locally built executable; any packaged binary must have a reproducible build, verified digest/provenance, controlled update process, and independent review.

## Required implementation shape

1. Runtime and dependency
   - Select a maintained MCP JSON-RPC client implementation and a supported runtime deliberately; pin the exact dependency version and integrity information.
   - Document the runtime support lifecycle, license, update process, and vulnerability response.
   - Do not download or install an executable at request time.
   - Resolve the ARTEX server executable from a fixed administrator-controlled path or immutable packaged artifact; never accept an executable path from an API request or provider response.

2. Process isolation
   - Use an argument vector, never a shell command string, shell expansion, eval, or a user-controlled working directory.
   - Start with a minimal allowlisted environment. Pass only the configured ARTEX origin and dedicated ARTEX credential; do not inherit GitHub, GitLab, FSA, UAAPI bearer, browser, proxy, Docker, or general shell credentials/capabilities.
   - Run under a dedicated unprivileged account/container with no task workspace, Docker socket, browser, shell tool, host mounts, or unrelated network access.
   - Never put credentials in argv, logs, diagnostics, crash reports, or ordinary API responses.

3. MCP protocol and tool authorization
   - Implement bounded JSON-RPC framing and validate protocol version, message shape, request/response correlation, tool result shape, and error shape.
   - Hard-code the exact allowlist: artex_health, artex_list_tasks, artex_get_task, artex_list_findings, artex_get_task_coverage, artex_get_task_frontier, artex_get_task_egress, and artex_get_task_report.
   - Deny artex_create_task, artex_start_finding_retest, unknown tools, and all future tools by default. Do not rely solely on provider-supplied MCP annotations.
   - Do not expose generic tools/call, arbitrary method forwarding, resource subscriptions, prompts, or provider-selected URLs through the public UAAPI surface.

4. Resource bounds and failure behavior
   - Bound request bytes, response bytes, stderr bytes, concurrent processes, outstanding requests, pagination, and total wall-clock time.
   - Enforce per-request deadlines and process termination/reaping on timeout, cancellation, malformed framing, oversized output, or client disconnect.
   - Treat malformed, incomplete, stale, or unverifiable data as unknown/degraded; never convert errors or missing records into a clean assessment.
   - Sanitize errors and logs. Redact credentials, cookies, personal data, raw evidence, and sensitive egress metadata.

5. Data and evidence
   - Validate ARTEX results against the exact pinned provider contract before mapping.
   - Preserve source severity/status/confidence and provenance separately from normalized values.
   - Do not dereference provider-supplied URLs. Keep evidence references opaque unless a separately reviewed retrieval path is approved.
   - Emit only the accepted BDFS schema version after BDFS maintainer adoption and independent review. Until then, no BDFS-qualified record may be emitted; any future mapped record must remain unqualified absent an explicit BDFS qualification decision.

6. Exposure and activation
   - Keep the feature disabled by default, with no route registration until the implementation passes review.
   - Require one operator-configured origin; require HTTPS for every non-loopback origin; reject redirects and origin changes.
   - Require a dedicated least-privilege ARTEX credential. Do not infer authorization from the presence of a credential.
   - Do not expose ARTEX task creation, retesting, target discovery, scope changes, worker control, approvals, remediation, shell, browser, or Docker operations.

## Offline acceptance tests

Use only a fake local MCP server and synthetic fixtures. The test harness must not require an ARTEX deployment, scan, target, or credential.

Required cases:
- initialize/handshake and each of the eight allowed tools;
- attempted invocation of each denied tool and an arbitrary unknown tool;
- malformed JSON-RPC, wrong protocol version, mismatched response ID, unexpected notification, invalid tool result, and provider error;
- fragmented/oversized frames, oversized stderr, timeout, cancellation, child-process crash, and process cleanup;
- environment allowlist proving no inherited platform credentials or unrelated capabilities;
- origin mismatch, redirect refusal, non-loopback HTTP rejection, and secret redaction;
- sensitive egress/evidence redaction and provider-controlled URL non-dereference;
- stale/partial/unknown assessment behavior and BDFS fixture validation;
- disabled-by-default behavior and proof that no public route or process starts while disabled.

Tests must fail if any code path can reach the two denied ARTEX tools, invoke a generic tool name, or launch an arbitrary executable. Do not add tests that contact a live ARTEX server.

## Current readiness result

The current branch contains policy metadata, a disabled feature toggle, a policy test, and documentation only. The repository's shell-based adapter architecture does not itself provide a safe MCP stdio process boundary. The BDFS evidence schema remains a draft proposal pending maintainer adoption and independent review. Consequently the executable client, mapper, route, and live connection remain intentionally unimplemented.

This is a concrete readiness decision, not a claim that the integration is operational. The next implementation tranche requires a reviewed runtime/dependency choice, an isolated process-boundary design, accepted BDFS evidence contract, synthetic end-to-end harness, and independent security review.

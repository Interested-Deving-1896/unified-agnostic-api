# Pi adapter qualification

UAAPI owns the provider-neutral request, response, capability, and provenance contracts. Pi remains an optional upstream implementation behind this boundary; Pi package APIs are not canonical UAAPI APIs.

## Current state

The profile schema is `schemas/agent-ecosystem/v1/pi-adapter-profile.schema.json`. It describes a pinned upstream source, selected integration mode and transport, advertised capabilities, execution policy, credential policy, and qualification evidence. The valid fixture is synthetic: its commit is a placeholder and its status is deliberately `unqualified`. It is not an installation manifest and must not be used to enable execution.

## Integration boundaries

- Use `pi-ai` only as a candidate model/provider adapter. Preserve provider and model identity, streaming, tool-call shape, usage/cost, cancellation, and provider-specific errors.
- Qualify `pi-agent-core`, `pi-durable`, and `pi-coding-agent` independently; do not assume a package is safe or portable because another package passed.
- Keep secrets outside API request bodies, fixtures, logs, and agent-visible workspaces. Use an external credential reference only where explicitly configured.
- Do not expose executable agent routes by default. A future executable profile requires a disposable externally enforced sandbox, least privilege, no host credentials, explicit filesystem/process/network policy, bounded resources, and teardown.
- Treat all generated output as untrusted proposal material. UAAPI does not authorize repository writes, merges, protected workflow dispatches, or independent review.

## Qualification sequence

1. Record exact fork commit, upstream ancestry, package versions, lockfile digest, license notices, dependency inventory/SBOM, and local patch delta.
2. Run schema and fixture tests offline; do not install or execute Pi as part of this contract test.
3. Add mock-only adapter tests for normalization, streaming, tool-call mapping, cancellation, usage, and error behavior.
4. Validate sandbox enforcement independently before enabling any agent-runtime or coding-agent execution.
5. Promote qualification status only with reproducible evidence and independent review.

The schema intentionally separates `integration_mode` from `execution_policy.enabled`: describing an agent-runtime integration does not grant permission to execute it.

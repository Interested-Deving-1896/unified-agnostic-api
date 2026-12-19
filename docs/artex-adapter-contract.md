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

The first adapter tranche is deliberately read-only:
- expose integration availability/configuration status without revealing secrets;
- perform a bounded health check against a single operator-configured ARTEX origin;
- normalize explicitly requested, schema-validated finding summaries into a provider-neutral evidence envelope;
- retain source provenance, source severity/confidence, timestamps, report/task identifiers, and evidence references;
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

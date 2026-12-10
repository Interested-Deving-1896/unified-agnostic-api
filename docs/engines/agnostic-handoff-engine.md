# UAAPI Agnostic HandOff Engine

## Ownership

UAAPI owns the provider-neutral v1 envelope and the offline reference validator. The canonical contract is `schemas/agnostic-handoff/v1/handoff.schema.json`; its schema and validator changes are proposed together in this draft PR. Consumers must pin the reviewed commit/schema digest until a versioned release is published.

## Canonical schema revision

Reviewed schema commit: `f65b1fa817ed1caf7f11d2d39d697bc16f626b8d`; schema blob SHA-1: `169b61162e462c17b7e38dd52462bb395c0d775b`. This revision remains proposed on draft PR #51 until merged/released.

## Runtime surface

- `python3 scripts/agnostic_handoff.py validate --envelope handoff.json` validates a v1 envelope offline.
- Add `--artifact artifact.bin` to verify the local artifact's exact byte count and SHA-256.
- Add `--require-approved` when the caller's downstream operation requires an approved decision and non-empty approval reference.
- `bash cli/uaa.sh handoff validate ...` exposes the same local-only operation.

This implementation does not resolve opaque remote locators, fetch artifacts, perform network transfer, persist lifecycle state, authenticate provider identities, or independently resolve FSA #1011. The envelope's authorization fields are claims/evidence, not a trusted policy decision. The validator is intentionally offline and read-only.

## Validation behavior

The validator rejects unsupported schema IDs/versions, unknown fields, malformed UUIDs, invalid parties/artifact/provenance/authorization, malformed digests, expired envelopes, denied authorization, duplicate or malformed capability declarations, and credential-bearing fields/values. Optional local artifact verification rejects symlinks and mismatched size/digest.

## Security and integration boundary

No token, password, private key, cookie, signing material, or secret value may appear in an envelope, manifest, log, or artifact. Use opaque access-controlled locators for provider transfer. Read-only validation does not authorize writes. Approval is not proof of identity and cannot bypass the receiving system's authorization. No install, execute, deploy, publish, merge, sign, load, boot, or destructive action is performed.

## Remaining work

Provider locator resolution, authenticated sender/receiver adapters, durable idempotency/replay storage, lifecycle transition service, trusted policy integration, and cross-provider transfer tests remain separate implementation milestones.

# UAAPI Agnostic HandOff Engine

# Agnostic HandOff Engine (AHE)

## Purpose

AHE transfers artifacts and execution context between independently implemented engines and providers through a versioned, provider-neutral contract. It is a transport/orchestration boundary, not a build system, package manager, deployment engine, or authorization bypass.

## Shared contract

The canonical v1 contract is maintained by UAAPI at `schemas/agnostic-handoff/v1/handoff.schema.json`. Producers and consumers must validate the envelope before accepting a handoff. The contract carries sender/recipient identity, artifact name/media type/size/SHA-256/opaque locator, immutable provenance, authorization decision/reference, compatibility requirements, lifecycle state, and timestamps.

## Lifecycle

`pending → validated → staged → accepted`

Terminal alternatives are `rejected`, `expired`, and `failed`. Every transition is recorded with a stable handoff ID and an auditable result. Retries must be idempotent by handoff ID plus artifact digest. A consumer verifies the digest after retrieval and before use. A mismatch, missing provenance, expired request, unsupported schema, ambiguous destination, or denied authorization fails closed.

## Security invariants

- Never serialize tokens, passwords, private keys, cookies, signing material, or other secret values into an envelope, manifest, log, or artifact.
- Use opaque, access-controlled locators; resolve credentials only through the receiving provider's approved credential mechanism.
- Verify SHA-256, declared size, provenance, schema version, expiry, and destination compatibility before acceptance.
- Enforce least privilege, explicit destination allowlists, bounded size/time, replay protection, and audit records.
- No implicit install, execute, deploy, publish, merge, sign, load, boot, or destructive action. Handoff approval is not authorization to perform those downstream actions.
- Preserve original provenance and never silently rewrite source identity or qualification status.

## Direction and compatibility

The envelope supports push, pull, and bidirectional negotiation, but each adapter advertises only implemented modes. Architecture, OS family, consumer version, and capabilities are explicit requirements; unknown or conflicting requirements are rejected rather than guessed.

## Required tests

Schema positive/negative fixtures; missing and malformed digest; size mismatch; unsupported version; expired/replayed ID; denied/missing authorization; unknown destination; unavailable locator; incompatible architecture/capability; retry idempotency; secret-redaction scan; and terminal-state immutability.

## Non-goals for v1

No arbitrary remote command execution, shell interpolation, automatic installation, package-manager invocation, cross-trust-domain secret transfer, or automatic privilege escalation.


## UAAPI ownership

UAAPI owns the canonical contract and language/provider-neutral API surface. The v1 schema is `schemas/agnostic-handoff/v1/handoff.schema.json`. API operations should be transport-neutral equivalents of: create/validate a handoff, inspect status, stage/accept/reject, and report a terminal result. Implementations must expose capability discovery and schema negotiation before transfer. Use stable error codes and idempotency keys; do not bind the contract to GitHub, GitLab, BDFS, KPort, or a particular serialization runtime.

## API invariants

A provider adapter may implement only a subset of push/pull/bidirectional modes and must declare it. Authorization is evaluated by the caller's policy authority and rechecked by the receiving side; UAAPI transports policy evidence but does not mint privilege. Canonical schema changes require versioning and compatibility fixtures.

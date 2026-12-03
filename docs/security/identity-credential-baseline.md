# UAAPI identity, authentication and authorization baseline

Status: security contract and remediation plan. Do not treat this document as proof that every HTTP backend enforces route authentication.

## Threat boundary

UAAPI exposes filesystem, GitHub, browser, operating-system and AI adapters through a local CLI and optional HTTP backends. A route that can write files, change repository permissions, create releases, control a browser or execute an agentic shell is a privileged capability. Loopback binding reduces network exposure but is not authentication and does not protect against untrusted local processes, browser-origin abuse or unsafe CGI/webhook deployment.

## Required identity model

- Local CLI execution runs as the invoking OS user; adapters must not silently elevate privileges.
- HTTP callers must be authenticated before dispatch to any privileged route.
- Authentication must be enforced by a UAAPI-owned trusted boundary or a backend integration whose behavior is covered by automated tests. A route manifest's `auth: true` annotation alone is not enforcement.
- Authorization is separate from authentication. Each route declares required capability, permitted methods, resource scope and risk class. A valid bearer token does not imply access to every adapter.
- Use per-client/per-service credentials with independent revocation and rotation. Avoid one shared static bearer token for all callers.
- Support a secret-provider interface for runtime injection. Never persist token values in route manifests, process arguments, generated hook files or logs.
- Compare bearer tokens in constant time; reject missing, malformed, expired, revoked, wrong-audience and insufficient-scope credentials.
- Never accept credentials from query strings. Reject ambiguous/multiple authorization headers and do not fall back silently between unrelated header types.

## Route policy

Every route must declare:
- stable route ID, HTTP method and script;
- public/read-only/privileged risk classification;
- authentication requirement;
- required capability and resource scope;
- request size/time limits and rate limit;
- audit event category and data sensitivity;
- whether the route is available through CLI, HTTP, CGI or webhook.

Health checks may be unauthenticated only if they disclose no environment, filesystem, dependency, identity or secret information. Browser automation, filesystem writes/mounts, organization permission changes, release creation, clipboard writes and agentic shell execution must remain disabled or denied until authenticated authorization is enforced and tested across the selected backend.

## Transport and backend requirements

- Keep loopback-only binding as the default and fail closed on non-loopback binds.
- Non-loopback deployment requires TLS termination, trusted proxy configuration, host/origin policy, authentication and authorization tests, request limits, rate limiting and an operator-approved deployment profile.
- shell2http, webhook and CGI are distinct execution surfaces. Do not claim parity until each has a tested request-context mapping and negative authorization suite.
- Webhook shared secrets are not a substitute for caller identity or route authorization.
- CGI deployment must preserve authentication context and must not deploy privileged routes in an unprotected directory.
- Do not write secrets to temporary merged route files or hooks JSON. Use restrictive permissions and guaranteed cleanup for non-secret temporary data.

## Credential lifecycle

Use opaque credential IDs and metadata for owner, client, purpose, audience, capabilities, resources, created/expiry/revoked timestamps and rotation state. Keep secret values in an OS secret store or injected runtime environment with restrictive process visibility. Provide issue/revoke/rotate/verify operations through a separate administrative control plane; do not expose token issuance or broad credential inspection as ordinary API routes.

Rotation sequence: issue replacement with equal or narrower scope, verify identity and scope, switch the specific client, verify operation, then revoke the old credential. Revocation must be independently testable. Do not log authorization headers, request bodies containing secrets, raw provider errors or environment dumps.

## Verification requirements

- Unit tests for constant-time comparison wrapper, malformed/missing/expired/revoked token, wrong audience, insufficient scope and resource mismatch.
- Integration tests for every backend proving protected routes reject unauthenticated and unauthorized requests before script execution.
- Tests proving public routes disclose only intended data.
- Tests for duplicate headers, method mismatch, path normalization, request size, timeouts, rate limits and audit redaction.
- A CI gate must fail if a privileged route lacks explicit policy or if a backend lacks an enforcement test.
- Keep browser automation and agentic shell routes disabled until their separate sandbox and authorization reviews pass.

## Current observed boundary

The current route manifest labels several write or high-impact routes with `auth: true`, but its comments say backend method/auth enforcement is pending. The shared `auth_check` helper returns success when `UAA_AUTH` is unset, and the server launcher explicitly retains loopback-only mode because backend enforcement is not verified. This is an intentional containment boundary, not a completed authentication implementation. Preserve it until the enforcement layer and backend-specific tests are implemented.

## Implementation sequence

1. Build a route-policy schema and inventory all routes by risk.
2. Implement a central request authentication/authorization boundary before backend dispatch.
3. Add backend-specific adapters or remove unsupported backends from secure deployment profiles.
4. Add per-client credential issuance, rotation, revocation and audit metadata without storing secrets in Git.
5. Add negative integration tests and CI policy gates.
6. Only then consider non-loopback deployment; retain loopback default.
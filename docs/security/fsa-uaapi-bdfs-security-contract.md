# FSA, UAAPI, and BDFS Security Integration Contract

## Purpose

This document establishes one security model across the three projects without
creating three competing identity or credential registries. It is a design and
integration contract; it does not claim all live endpoints, credential
consumers, local privileged operations, or CI workflows are already migrated.

## System boundaries

### FSA — forge automation identity and credentials

FSA owns GitHub, GitLab, and other source-control provider credential
references, provider-native token classes, the inventory of every workflow
and script consumer, exact-scope permission checks, renewal planning, broker
integration, redacted audit evidence, and credential retirement verification.
FSA may consume verified identity assertions from UAAPI inside a trusted
process/session boundary; it must not treat a user-provided assertion as
authenticated identity.

Preferred workload credentials are same-job GITHUB_TOKEN with explicit
minimal permissions, narrowly scoped GitHub App installation tokens, and
OIDC federation for supported external services. PATs are an exception. When
necessary, use fine-grained/resource-restricted tokens with expiry, named
ownership, a full consumer map, and an independently authenticated rotation
path. GitLab and other provider token classes remain distinct.

### UAAPI — authentication and authorization primitives

UAAPI owns protocol-neutral identity-verification interfaces, WebAuthn/FIDO2
passkey ceremonies, trusted issuer/JWKS configuration, JWT/OIDC or opaque-token
verification adapters, session binding, MFA evidence, endpoint descriptors,
and deny-by-default authorization evaluation.

Passkey verification yields an in-process, tenant-bound identity assertion.
It is not a signed bearer credential or a client-input contract. Cryptographic
token verification is a separate requirement: JWT signatures must be checked
against configured issuer keys with an algorithm allow-list and exact issuer,
audience, subject/tenant and time validation. Opaque credentials require
provider-supported authenticated introspection. Decoding a JWT or trusting
identity claims is never verification.

### BDFS — local operating-system and storage authority

BDFS owns daemon/CLI peer authentication, local user/group and OS authorization,
privileged helpers, filesystem/mount authority, package/image provenance,
signature verification, rollback safety, and integrity evidence. UAAPI identity
can contribute to an authorization context but cannot override local OS
permissions, root ownership, device access rules, mount constraints, or
transaction safety.

BDFS must not become a second PAT/forge credential registry. A source-control
credential cannot authorize local filesystem operations. A verified remote
identity is not equivalent to local root.

## Shared verified-identity contract

Only a trusted verifier running in the server process may create an identity
assertion. The assertion must be bound to a server-owned session and include:
issuer/verifier identity, subject, tenant, audience/resource boundary,
authentication method, verification time, expiry, MFA state and evidence
reference. Roles and scopes are derived from trusted authorization stores,
not copied from untrusted token payloads without validation.

Do not accept the assertion from browser input, URL parameters, request JSON,
cookies not validated by the host, or user-controlled headers. Do not make
the assertion a long-lived bearer token by serializing it into logs, local
storage, artifacts, or cross-service calls without a separately specified
signed-token format, key lifecycle, audience restriction, replay protection,
and verifier.

## Universal secret-material rules

- No raw secret, PAT, OAuth token, App private key, SSH private key, password,
  recovery code, session cookie, or bearer token in source, issue/PR text,
  workflow inputs, command arguments, workflow artifacts, caches, diagnostics,
  test fixtures, generated reports, or blended namespaces.
- Secret references and metadata may be inventoried; secret values must not.
- Never assume log masking sanitizes workflow inputs or transformed secrets.
- Resolve short-lived material only through an approved secret manager or
  workload identity, into the smallest process boundary and lifetime.
- Do not permit a credential to be the sole authority used to rotate itself.
- Secret reads, writes, rotation, propagation, and revocation require separate
  narrowly scoped authorization and consumer-by-consumer verification.
- Keep provider-native classes and semantics explicit: classic/fine-grained
  PAT, App private key/JWT/installation token, Actions token, OAuth token,
  deploy key, GitLab PAT/project/group/CI token, and other provider types are
  not interchangeable.

## Verification evidence

For every protected operation, retain non-secret evidence of verifier and
version, issuer/provider, subject and tenant, exact audience/resource, action,
scope/role decision, policy version, MFA/approval evidence, timestamp,
expiry/freshness, decision, result, and correlation reference.

A successful identity check does not establish authorization. A policy allow
does not prove that the token was cryptographically verified. A CI pass does
not establish artifact provenance or runtime integrity. Missing, stale,
ambiguous, unavailable, or inconsistent evidence is unknown or denied.

## Current implementation status

- **FSA provider credential lifecycle:** FSA has a GitHub Token Engine contract PR and a separate offline credential audit PR. Raw-token rotation is blocked by fail-closed workflow/script guards on feature branches; no live credential has been rotated. The root setup/mirror slice now separates administrative `SYNC_TOKEN` from a distinct, least-privilege `MIRROR_TOKEN`, removes token values from Python argv, removes plaintext Git credential-store use, and adds offline tests. Existing OSP mirror secrets are not yet inventoried or rewritten.
- **FSA UAA HTTP boundary:** the UAA hardening PR makes missing authentication fail closed, keeps only `/health` and `/api/adapters` as discovery routes, and withholds all protected routes from all HTTP backends until verified pre-handler middleware exists. A shared curl wrapper moves sensitive headers to short-lived mode-0600 files; selected AI/GitHub adapters no longer pass credential values through Python argv. This is targeted coverage, not a complete FSA consumer audit.
- **UAAPI authentication/authorization:** the passkey and explicit authorization engines remain preview. Passkey results carry the authenticated tenant and authentication method; authorization requires the same tenant on both request and verified identity and denies mismatches. UAAPI CI explicitly grants only `contents: read`. No production route middleware, general JWT/OIDC signature verifier, opaque-token introspection, durable production stores/session issuer, or account-recovery lifecycle is yet wired.
- **BDFS credential lifecycle:** the raw-token rotation workflow and standalone script are disabled on a draft feature branch. No live PAT, Actions secret, GitLab variable, private key, or session was accessed.
- **BDFS local authority:** the daemon socket feature branch checks kernel `SO_PEERCRED` before command dispatch, requires peer UID to equal daemon effective UID, and sets socket mode `0600`. The kernel `/dev/bdfs_ctl` miscdevice is already declared mode `0600`. No group delegation is implied, no daemon has been installed/restarted, and every ioctl/command/job still needs a broader policy audit.

All security changes described above are open feature branches; none of these changes is assumed to be on the default branch until its PR is reviewed and merged. CI success on a branch is not proof of production deployment, complete coverage, or independent security certification.
## Delivery phases

1. Read-only source and consumer inventory, credential reference schema,
   secret-leak scanner, action/workflow permission audit, and threat model.
2. Trusted authentication adapters (WebAuthn and configured JWT/OIDC or
   opaque-token introspection) with issuer/tenant/audience/time binding.
3. Deny-by-default authorization middleware at every route, daemon command,
   CLI privilege boundary, and integration entry point.
4. Secret-manager broker with independent bootstrap identity, exact scopes,
   renewal preflight, canary, rollback, evidence, and only then revocation.
5. Artifact/source verification: signed provenance, SBOM/dependency controls,
   pinned toolchains/actions, trusted keys, rollback/reproducibility and
   runtime integrity.
6. Per-consumer migration reports, negative tests, incident response drills,
   and independently reviewed release gates.

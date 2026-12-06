# Zero-Trust Security and Centralized Audit — UAAPI contract design

**Status:** architecture baseline; provider-neutral contracts not yet finalized  
**Issue:** [#34](https://github.com/Interested-Deving-1896/unified-agnostic-api/issues/34)  
**Reference:** [End-to-End Security Hardening / Centralized Audit Vault](https://github.com/Interested-Deving-1896/End-to-End-Security-Hardening-Centralized-Audit-Vault-for-FinTech-infrastructure)

## Decision

UAAPI will own canonical, versioned schemas and deterministic semantics for security events, audit streams, integrity evidence, control evidence, vault capability receipts and security findings. FSA will consume these contracts and own fleet inventory, authorization integration, provider adapters and operational writer boundaries.

The reference's Control Plane / Workload Node separation is represented as a provider-neutral topology. RHEL 9, FreeIPA/SSSD/HBAC, LUKS2/Tang/Clevis, Kerberized NFS and auditd/rsyslog are possible implementation profiles, not mandatory dependencies or normative assumptions.

## Proposed contract surfaces

Names remain provisional until the schema collision/reuse audit is complete.

- **Security event:** actor/subject references, tenant/scope, workload/resource identity, action/outcome, event time and observation/ingest time, operation/correlation identity, source revision, classification, provenance, redaction and completeness.
- **Audit stream checkpoint:** source identity, cursor/sequence, collection window, ordering guarantees, gap/duplicate/replay indicators and checkpoint provenance.
- **Integrity evidence:** canonical digest, chain linkage, algorithm identifier, opaque trust/key references, independently supplied signature-verification evidence, result and limitations. A digest alone is never authentication.
- **Security control evidence:** independently scoped evidence for identity/access, host/workload posture, boot/configuration integrity, storage encryption, transport protection, audit forwarding and vault integrity/retention.
- **Vault capability and receipt:** declared operations and guarantees, with separate semantics for encrypted, append-only, tamper-evident, signed/verified and WORM behavior. A declaration is not proof of deployed behavior.
- **Finding/incident evidence:** untrusted severity/classification input, scope, evidence references, confidence, coverage, status and remediation references. Findings do not authorize remediation.

## Existing UAAPI surface and security observations

The current repository is a Bash adapter API with filesystem, GitHub, browser, OS and AI adapters. The route manifest still declares method/auth backend enforcement as pending, so backend-level method enforcement is not established. The shared auth_check helper has now been changed to fail closed when UAA_AUTH is unset and to reject missing or incorrect bearer credentials. This remains adapter-level bearer authentication, not authorization and not proof that every route invokes the helper. The GitHub bulk-permissions writer now defaults to dry-run and rejects dry_run=false until it can verify a fresh FSA #1011 decision at the actual writer boundary. The server launcher also retains its loopback-only bind restriction.

These are bounded containment improvements, not a completed Zero-Trust implementation. Because the current shell2http, webhook and CGI dispatch paths do not enforce the route manifest's method metadata, the server launcher now refuses to start any of those HTTP backends; local CLI use remains available. This is a fail-closed containment measure, not route-method enforcement itself. Complete coverage of all write-capable adapters, cryptographically verifiable FSA #1011 decision receipts and writer-boundary integration remain outstanding.

## Delivery sequence

1. Inventory existing contracts, route/auth semantics, redaction, logging, request parsing, adapter capabilities and write paths.
2. Finalize canonical schema boundaries only after checking existing FSA evidence contracts and UAAPI schemas for overlap.
3. Add JSON Schemas and dependency-free validators/normalizers, plus synthetic fixtures and negative/adversarial tests.
4. Add conformance fixtures consumed by FSA; do not duplicate UAAPI validation logic in FSA.
5. Keep live identity, cryptographic trust, host/provider collection, log forwarding and vault operations behind separately authorized adapters.

## Required semantics

- Distinguish event time from ingest time and source facts from normalized interpretations.
- Preserve source identity/revision, sequence/cursor, provenance, integrity status and collection completeness.
- Represent partial, delayed, unavailable, stale, unverifiable, contradictory and redacted evidence explicitly.
- Hashes do not prove authenticity; signature verification requires independently supplied verifier evidence and trust context.
- Encryption does not imply append-only, immutability, non-repudiation or WORM.
- Never place credentials, private keys, unlock material, bearer tokens or secret payloads in ordinary event records.
- Authorization is an opaque reference to FSA #1011; no UAAPI schema, validator or adapter may issue or infer a grant.
- Offline fixtures are synthetic and never live evidence.

## Non-goals for this slice

No identity-provider integration, key custody, signature issuance, remote host/provider access, live API route, network collection, audit forwarding, vault persistence, retention changes, authorization decisions, provider writes, deployment or production activation.

## Source provenance

The linked reference's visible root currently contains a README and architecture image describing an offline RHEL 9 lab. No reusable source package or license was established by this review. This document generalizes its architecture without copying code or assets.

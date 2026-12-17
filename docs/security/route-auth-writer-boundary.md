# Route authentication and FSA writer-boundary enforcement

## Security boundary

UAAPI validates possession of a configured shared bearer credential and constructs an exact operation request. This does not establish a unique human identity; asserted actor/tenant fields must be reconciled by the trusted FSA verifier with independently authenticated identity evidence. UAAPI does **not** decide whether a mutation is allowed. FSA #1011 remains the sole grant/deny authority. A bearer token, route declaration, fixture, local verifier result, or successful HTTP response is not independently an authorization grant.

## Implemented containment in this branch

- HTTP routes are sent through `server/route-dispatch.sh`; missing method metadata, unknown methods, and method mismatches fail closed.
- Route `auth: true` requires a configured `UAA_AUTH` and a matching Bearer header. Comparison uses `hmac.compare_digest`.
- CGI deployment writes guarded wrappers instead of symlinking raw adapter scripts.
- The webhook backend is disabled because its method/auth forwarding contract is not verified in this codebase.
- Mutating adapters call `authorize_mutation` immediately before their local/provider writer: filesystem write/mount, GitHub release creation, clipboard write, browser automation, shell execution, and BOM output-file write.
- `authorize_mutation` requires exact caller, tenant, scope, route, method, target, mutation class, credential class, canonical input digest, preconditions, expiry, one-time operation ID, and opaque FSA decision reference.
- The verifier is injected as an absolute executable via `UAA_AUTHZ_VERIFIER`. Missing verifier, incomplete bindings, expiry, nonzero exit, malformed output, or mismatched decision/digest/operation identity denies the write.
- GitHub bulk-permissions is now dry-run by default; live permission changes remain blocked until per-repository writer verification and complete paginated inventory are implemented.

## FSA trusted receipt verifier contract

FSA #1011 remains the only authorization authority. The FSA verifier must resolve the opaque decision reference against current authority evidence, validate the signed receipt and policy revision, bind the exact request, independently bind asserted actor/tenant values to trusted authentication evidence, and atomically reject reused operation IDs. It must recheck this decision at the actual writer boundary.

The offline FSA implementation is tracked in [FSA PR #1462](https://github.com/Interested-Deving-1896/fork-sync-all/pull/1462). It defines pluggable decision-resolution, identity-binding, signature-verification and replay-store interfaces. Its included HMAC-SHA256 key and process-local replay store are synthetic fixtures only; they are not production trust roots, asymmetric signature validation, durable replay protection or live authority lookup. UAAPI must treat the FSA verifier as unavailable until those production adapters are separately reviewed and activated.

## Adversarial handoff tests

`tests/test_fsa_writer_boundary_adversarial.py` exercises the UAAPI verifier subprocess with fake FSA verifiers and a fake writer. Explicit denial, malformed output, operation/digest/expiry mismatch and missing verifier must not reach the fake writer. These are offline handoff tests, not proof of exhaustive production writer coverage. FSA's separate verifier tests cover signature mismatch, unknown/revoked key metadata, authority/target/input drift, expiry, identity substitution and replay.

## Known limitations / rollout gate

- The current source inventory covers the routes and adapters identified in UAAPI #36; it is not a claim that every future or dynamically loaded writer is covered.
- The shell2http backend must supply `REQUEST_METHOD`, `HTTP_METHOD`, or `METHOD`. If it does not, requests fail closed with 503; confirm the actual backend behavior before enabling it in production.
- CGI wrappers depend on the web server supplying standard CGI `REQUEST_METHOD` and authorization headers.
- The webhook backend remains unavailable.
- FSA's live receipt resolver, asymmetric key/signature trust, revocation lookup, durable replay storage, authenticated identity adapters, deployment and provider writer integration are not implemented or activated. Without those trusted adapters, every production mutation remains denied.
- The existing server remains loopback-only. No route exposure, deployment, provider call, or live mutation is performed by these changes.

## Validation

Run `bash tests/test-route-dispatch.sh`, `bash tests/test-server-containment.sh`, and `python -m unittest tests.test_fsa_writer_boundary_adversarial`. The standard PR workflow runs these tests automatically. These tests exercise only local fake adapters and synthetic values.


## Strict request canonicalization

The FSA authorization handoff rejects duplicate JSON object keys and non-finite
numeric constants in both the mutation body and precondition metadata before
computing the canonical input digest. This prevents two parsers from assigning
different meanings to the same submitted JSON. The verifier subprocess receives
a fixed minimal PATH rather than inheriting the caller process PATH. These
checks are offline and do not establish caller identity; actor and tenant
values remain assertions until the independently trusted FSA identity binder
confirms them.

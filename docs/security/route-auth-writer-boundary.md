# Route authentication and FSA writer-boundary enforcement

## Security boundary

UAAPI validates possession of a configured shared bearer credential and constructs an exact operation request. This does not establish a unique human identity; asserted actor/tenant fields must be reconciled by the trusted FSA verifier with an independently authenticated identity. UAAPI does **not** decide whether a mutation is allowed. FSA #1011 remains the sole grant/deny authority. A bearer token, route declaration, fixture, local verifier result, or successful HTTP response is not independently an authorization grant.

## Implemented containment in this branch

- HTTP routes are sent through `server/route-dispatch.sh`; missing method metadata, unknown methods, and method mismatches fail closed.
- Route `auth: true` requires a configured `UAA_AUTH` and a matching Bearer header. Comparison uses `hmac.compare_digest`.
- CGI deployment writes guarded wrappers instead of symlinking raw adapter scripts.
- The webhook backend is disabled because its method/auth forwarding contract is not verified in this codebase.
- Mutating adapters call `authorize_mutation` immediately before their local/provider writer: filesystem write/mount, GitHub release creation, clipboard write, browser automation, shell execution, and BOM output-file write.
- `authorize_mutation` requires exact caller, tenant, scope, route, method, target, mutation class, credential class, canonical input digest, preconditions, expiry, one-time operation ID, and opaque FSA decision reference.
- The verifier is injected as an absolute executable via `UAA_AUTHZ_VERIFIER`. Missing verifier, incomplete bindings, expiry, nonzero exit, malformed output, or mismatched decision/digest/operation identity denies the write.
- GitHub bulk-permissions is now dry-run by default; live permission changes remain blocked until per-repository writer verification and complete paginated inventory are implemented.

## Verifier protocol

UAAPI sends one JSON object on stdin to the configured verifier. The verifier is a trusted deployment integration point owned by the FSA control plane; it must independently verify a current #1011 decision and all bound fields. It returns JSON with exactly these required matching fields:

```json
{
  "schema_version": "1.0.0",
  "authority_issue": 1011,
  "authorized": true,
  "decision_ref": "opaque-reference",
  "operation_id": "unique-operation-id",
  "input_digest": "sha256:<64-lowercase-hex>",
  "expires_at": "2030-01-01T00:00:00Z",
  "policy_revision": "pinned-policy-revision"
}
```

UAAPI independently compares the returned authority issue, decision reference, operation ID, input digest and expiry with the request, and requires a non-empty policy revision. The verifier must not mint grants, widen scope, infer approval, or accept fixtures as live authority evidence. Do not expose the verifier over an unauthenticated network.

## Known limitations / rollout gate

- The current source inventory covers the routes and adapters identified in UAAPI #36; it is not a claim that every future or dynamically loaded writer is covered.
- The shell2http backend must supply `REQUEST_METHOD`, `HTTP_METHOD`, or `METHOD`. If it does not, requests fail closed with 503; confirm the actual backend behavior before enabling it in production.
- CGI wrappers depend on the web server supplying standard CGI `REQUEST_METHOD` and authorization headers.
- The webhook backend remains unavailable.
- FSA verifier executable deployment, key/signature trust, revocation lookup, replay storage, and live #1011 integration are not implemented here. Without that trusted verifier, every mutation is denied.
- The existing server remains loopback-only. No route exposure, deployment, provider call, or live mutation is performed by these changes.

## Validation

Run `bash tests/test-route-dispatch.sh` and `bash tests/test-server-containment.sh`. The standard PR workflow runs these tests automatically. These tests exercise only local fake adapters and synthetic values.

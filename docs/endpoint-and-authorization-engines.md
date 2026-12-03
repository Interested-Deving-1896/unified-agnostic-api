# Endpoint Registry and Explicit Authorization Engines

UAAPI defines two separate provider-neutral engines. The Endpoint Registry Engine validates versioned endpoint descriptors (method, local path template, lifecycle, exposure classification, and authorization-policy reference). The Explicit Authorization and Security Controls Engine evaluates access against an identity assertion already verified by a trusted authentication boundary.

Endpoint registration or discovery does not grant invocation permission. An exposure label such as public is descriptive only. Active endpoint descriptors must require authentication and reference an authorization policy.

Authorization policies are deny-by-default. They support explicit allow/deny rules, exact subject/action/resource matching with deliberate `*` wildcards, required scopes and roles, optional MFA and approval requirements, and explicit-deny precedence. Missing or unverified identity is denied. Unknown policy and identity fields are rejected.

These are offline contract engines, not a network server or enforcement middleware. They do not register or dispatch routes, authenticate credentials, validate token signatures/issuer/audience/expiry/revocation, issue tokens, store credentials, or execute operations. Production integration must bind verified identity to the request and enforce the decision before handler execution; evaluator errors and unavailable policies must fail closed.

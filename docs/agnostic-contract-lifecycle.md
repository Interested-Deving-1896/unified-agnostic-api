# Agnostic Contract Lifecycle Engines

Schema version: `1.0.0`  
Canonical schema: `contracts/agnostic-contract-lifecycle.schema.json`

## Four engine responsibilities

| Engine | Owns | Must not do |
|---|---|---|
| Agnostic Contracts Engine | Contract specification identity, versioning, terms, parties, obligation definitions, scope and compatibility | Grant platform permissions or claim legal enforceability |
| Agnostic Contracting Engine | Draft/proposal/review state and explicit party decisions | Infer consent, silently accept, sign or execute a legal instrument |
| Agnostic Contracted Engine | Accepted revision, lifecycle events, obligations, exceptions and evidence references | Mark fulfillment without evidence satisfying the declared acceptance rule |
| Agnostic Contractor Engine | Party/agent reference, declared capabilities, assignment state and qualification/performance evidence references | Treat self-asserted identity/capability as verified or grant authority |

## Lifecycle

`contract` specification -> `contracting` proposal and explicit decisions -> `contracted` agreement and obligation tracking -> `contractor` assignment and evidence -> conformance/exception evaluation.

These are separate record kinds in one versioned schema. Their IDs are immutable and scoped. Revisions are explicit. Lifecycle history must be append-only or tamper-evident in any future stateful implementation.

## Security model

- A contract is data, not an authorization grant.
- A contractor record is a claim, not proof of identity or qualification.
- Evidence references carry a SHA-256 digest, issuer, observation time and verification state. A reference marked `unverified` is never proof.
- Required acceptors are explicit. The proposal is accepted only when every required acceptor has an explicit `accept` decision for the same contract revision; the JSON Schema alone cannot enforce this cross-record invariant.
- Contracted fulfillment requires evidence checked against the obligation's acceptance rule. A status string alone is insufficient.
- Enforce scope/tenant boundaries in the validator and caller; never resolve cross-scope IDs implicitly.
- Keep personal data minimal. Never put credentials, tokens, secrets or unnecessary personal data in these records.
- Future writes, signatures, external notifications, assignments or provider actions require separate implementations and explicit authorization. FSA's existing authorization authority remains authoritative.

## Supported initial use

Offline fixture-backed `inspect`, `validate`, `plan` and read-only `status`. No live negotiation, signature, payment, legal execution, provider mutation, assignment mutation or workflow dispatch is implemented by this contract.

## Validation responsibilities

Schema validation is necessary but not sufficient. UAAPI's semantic validator must check:
- uniqueness and scope consistency of party and obligation IDs;
- all required acceptors explicitly accepted the exact proposal revision;
- no decision replay or conflicting decisions;
- legal lifecycle transitions and revision freshness;
- evidence digest shape and evidence verification state;
- no fulfillment without verified evidence matching acceptance rules;
- contractor assignment references an existing obligation and allowed party;
- no identity, authority or qualification inferred from display names or declarations.

## Explicit exclusions

No legal advice, enforceability guarantee, e-signature provider, smart-contract execution, escrow/payment, HR/personnel database, identity provider, credential vault or autonomous contractor marketplace.

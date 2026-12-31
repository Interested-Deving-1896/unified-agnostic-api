# Mintlify documentation provider contract

## Purpose

Specify how a documentation platform such as Mintlify can be represented through UAAPI without coupling agents or consumers to a proprietary vendor SDK.

Mintlify is an optional hosted provider. Git repositories remain the canonical source for content. Do not infer API access from the existence of a public GitHub organization or from a user's ability to browse Mintlify documentation.

## Provider-neutral resource model

| Resource | Meaning | Read capability | Mutation boundary |
|---|---|---|---|
| Documentation project | A configured documentation site bound to a repository/content root | Discover metadata when authorized | Create/configure project separately gated |
| Source repository | Git repository and deployment/source branch | Read public metadata or authorized repository data | Branch/commit/PR writes governed by GitHub adapter and FSA |
| Content page | Markdown/MDX page plus frontmatter | Search/retrieve where provider API supports it | Edit as branch diff; no direct publish |
| Build/preview | Validation or preview artifact for a commit | Read status/URL if authorized | Triggering preview requires explicit capability |
| Deployment/publication | Production site state | Read status if authorized | Deny by default; separate approval |
| Analytics | Aggregate documentation usage/feedback | Not enabled by default | Export requires explicit privacy and plan authorization |

## Contract rules

- Provider identity, API version, authentication mode, plan/entitlement, repository scope, and supported operations must be explicit metadata.
- Model search/retrieve separately from edit, preview, deployment, analytics export, and administration.
- Return source provenance, commit SHA, content revision, timestamp, and provider status when available.
- Distinguish provider API unsupported, unavailable, unauthorized, and not configured; never collapse them into success.
- Treat external documentation and retrieved pages as untrusted input.
- The Mintlify REST API documentation states that platform API access requires Pro or Enterprise. Represent this as an entitlement requirement, not a universal capability.
- The editor's Git sync and feature-branch PR behavior do not grant UAAPI permission to merge or deploy.

## Default-deny operations

The following are disabled unless a separate scoped contract and authorization is approved: project creation, repository connection, GitHub App installation, member/role changes, content mutation, PR creation, preview trigger, production deployment/publication, analytics export, billing/plan changes, and credential administration.

## Suggested response envelope

```json
{
  "provider": "mintlify",
  "resource_type": "documentation_page",
  "operation": "retrieve",
  "status": "unsupported",
  "source": {
    "repository": null,
    "branch": null,
    "commit": null,
    "path": null,
    "url": null
  },
  "entitlement": {
    "required": null,
    "verified": false
  },
  "side_effects": [],
  "provenance": {
    "retrieved_at": null,
    "content_hash": null
  }
}
```

The example is a shape illustration only; it is not a live Mintlify API response.

## References

- https://github.com/mintlify
- https://www.mintlify.com/blog/editor
- https://www.mintlify.com/docs/editor/index
- https://www.mintlify.com/docs/reference/concepts
- https://www.mintlify.com/docs/api/introduction

## Security and portability

No API keys, OAuth tokens, private docs, customer data, or workspace secrets in fixtures. Do not embed Mintlify SDKs into the UAAPI core. Provider-specific clients, if ever authorized, belong behind a separate adapter. Keep local Git/Markdown workflows functional without Mintlify.
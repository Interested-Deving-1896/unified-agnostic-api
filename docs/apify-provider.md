# Apify provider adapter

UAAPI exposes Apify as an optional provider through the existing adapter and
route-manifest architecture. The adapter does not make Apify a core dependency.

## Routes

All routes are gated by the `apify_provider` toggle (disabled by default),
require `UAA_AUTH` to be configured, and validate the bearer token before
calling the provider.

| Method | Route | Action |
|---|---|---|
| GET | `/api/providers/apify/actors/get` | Actor metadata; requires `actor_id` and pinned `version` query parameters |
| POST | `/api/providers/apify/runs/start` | Start a version-pinned Actor; JSON body: `actor_id`, numeric pinned `version`, `approval_ref`, `purpose`, optional object `input` |
| GET | `/api/providers/apify/runs/get` | Run status; requires `run_id` query parameter |
| POST | `/api/providers/apify/runs/abort` | Abort a run; JSON body: `run_id`, `approval_ref`, `purpose` |
| GET | `/api/providers/apify/datasets/get` | Dataset items; requires `dataset_id`, optional bounded `limit` and `offset` |

The route layer maps the operation to the shared dispatcher using route-specific entrypoints. Read-only operations require the `apify_provider` toggle. Run start and abort additionally require the separate `apify_execution` toggle. Both toggles are disabled by default. State-changing requests must carry an `approval_ref` and `purpose`; these are audit provenance fields, not a substitute for an upstream FSA/workflow approval decision. The adapter normalizes provider/run identifiers, status,
timestamps and dataset IDs. Dataset output is capped by the provider response
size limit. Provider error bodies and authorization headers are never returned.

## Runtime configuration

Set `APIFY_API_TOKEN` in the process environment using a secret manager or
runtime secret injection. Never store it in the repository, fixtures, logs, or
agent prompts. Set `UAA_AUTH` independently for UAAPI request authentication.
The provider and execution toggles must be explicitly enabled by an operator after reviewing deployment authorization and network controls. Execution remains independently disabled until an operator enables the separate execution gate after reviewing an external approval control. The adapter records `approval_ref` and `purpose` but does not itself verify FSA approval:

```yaml
toggles:
  apify_provider:
    enabled: false
  apify_execution:
    enabled: false
```

Run creation and abort are external state-changing operations and may incur
charges. They remain unavailable while the toggle is disabled; enabling them
requires a separate operational approval. CI uses only a local mock HTTP
server and never calls Apify or consumes credits.

## Trust and policy boundary

Actor descriptions, Store listings, input schemas, dataset records and scraped
content are untrusted data. They cannot modify agent policy or grant tools.
Pin Actor versions; validate input/output schemas at the consuming workflow;
apply allowlists, runtime/concurrency/spend bounds and retention controls.
Do not pass GitHub, GitLab, cloud, or other privileged credentials to Actors.
Respect site terms, robots policies, privacy requirements and applicable law.

FSA remains the authority for repository/workflow mutations and its #1011
authorization gate. Agent Framework integrations should call this UAAPI
boundary rather than embed a separate Apify client. Discovery/planning may be
available without execution; paid or external execution needs explicit approval.

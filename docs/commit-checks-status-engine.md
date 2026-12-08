# Commit Checks & Status Engine (contract 1.0)

UAAPI provides a provider-neutral, offline classifier for check evidence bound to one repository and one full commit SHA. Provider adapters collect native evidence; the classifier makes no network calls.

## Important distinction

- `success` means every explicitly required check was observed and satisfied.
- `failure` means a required check failed.
- `pending` means a required check is queued or running.
- `action_required` means a required check was skipped/neutral without explicit policy allowance, or the provider reports action is required.
- `cancelled` and `timed_out` remain distinct.
- `no_checks_reported` means a complete, fresh observation returned zero check records.
- `unknown` means evidence or policy is insufficient, stale, incomplete, inaccessible, conflicting, or not bound to the exact commit.

**No check records is not the same as failed collection.** A collector must set `observation.complete=true` only after every required endpoint/page was successfully read. Inaccessible or partially paginated sources must set it to false.

## Input

See `schemas/commit-check-evidence.schema.json`. The envelope binds every check to `commit_sha`, carries observation completeness/freshness, and supplies explicit `policy.required_checks`. Example fields include `repository`, `observation`, `checks`, `attempt`, `run_id`, `source`, `conclusion`, and `target_url`.

## Run locally

```bash
python3 scripts/commit-checks.py evidence.json
python3 -m unittest discover -s tests -p 'test_commit_checks.py'
```

Use `--now RFC3339` for reproducible freshness evaluation. The module uses only the Python standard library.

## Adapter and policy boundary

Adapters retain native source type and fields: GitHub Check Runs/Check Suites, legacy Commit Statuses, workflow runs/jobs, and GitLab pipelines/jobs must not be collapsed into a boolean. Repository owners provide an explicit required-check policy. UAAPI does not infer required checks from whichever checks happened to be returned.

The first version is offline and read-only. It does not post statuses, create checks, rerun workflows, dispatch or cancel jobs, mutate branch protection, merge, deploy, or remediate failures. Consumer-side authorization remains outside this domain library.

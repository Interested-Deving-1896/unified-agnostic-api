#!/usr/bin/env bash
# Read-only capability description for the Agnostic Polling Engine.
set -euo pipefail
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
source "$REPO_ROOT/lib/adapter.sh"
payload='{"schema":"uaa.polling-capabilities/v1","engine":"agnostic-polling","mode":"planning-only","read_only_default":true,"supports":["interval-policy","bounded-backoff","pause-resume-state","utc-deadlines","provider-neutral-observation-envelope"],"requires":["adapter-authorization","request-timeouts","response-size-limits","protected-secret-references"],"performs_network_io":false,"performs_mutations":false,"status":"available"}'
respond_json 200 "$payload"

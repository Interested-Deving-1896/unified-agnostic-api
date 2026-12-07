#!/usr/bin/env bash
# adapters/github/bulk-permissions.sh — offline planner for org/team permissions
# POST /api/github/org/permissions
# Body: {"org":"...","team":"...","permission":"push|pull|admin|maintain|triage","dry_run":true}
set -euo pipefail
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
source "$REPO_ROOT/lib/adapter.sh"

auth_check
body="$(request_body)"
[[ -z "$body" ]] && { respond_error 400 "empty request body"; exit 0; }

python3 - "$body" <<'PYEOF'
import json, sys

try:
    req = json.loads(sys.argv[1])
except (ValueError, TypeError):
    print(json.dumps({"error": "request body must be valid JSON"}))
    sys.exit(0)

org = req.get("org", "")
team = req.get("team", "")
permission = req.get("permission", "push")
dry_run = req.get("dry_run", True)

if not isinstance(dry_run, bool):
    print(json.dumps({"error": "dry_run must be a boolean"}))
    sys.exit(0)
if dry_run is not True:
    print(json.dumps({
        "error": "live permission changes are disabled until per-repository FSA #1011 authorization and paginated inventory are implemented",
        "dry_run": True,
        "provider_reads_performed": False,
        "provider_writes_performed": False
    }))
    sys.exit(0)
if not org or not team:
    print(json.dumps({"error": "missing org or team", "dry_run": True}))
    sys.exit(0)
valid = {"pull", "push", "admin", "maintain", "triage"}
if permission not in valid:
    print(json.dumps({"error": "invalid permission", "valid_permissions": sorted(valid)}))
    sys.exit(0)

print(json.dumps({
    "status": "planned",
    "org": org,
    "team": team,
    "permission": permission,
    "dry_run": True,
    "repositories": [],
    "inventory_complete": False,
    "provider_reads_performed": False,
    "provider_writes_performed": False,
    "note": "Offline request validation only; repository inventory and live changes require a separately authorized adapter implementation."
}, indent=2))
PYEOF

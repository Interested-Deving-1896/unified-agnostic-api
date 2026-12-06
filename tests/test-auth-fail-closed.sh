#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

run_auth() {
  env -u UAA_AUTH -u HTTP_AUTHORIZATION -u HTTP_X_API_KEY UAA_HTTP_SERVER=1 bash -c '
    source lib/http.sh
    auth_check
  '
}

missing_output="$(run_auth)"
python3 - "$missing_output" <<'PY'
import json, sys
data = json.loads(sys.argv[1])
assert data.get("error") == "authentication is not configured", data
PY

wrong_output="$(UAA_HTTP_SERVER=1 UAA_AUTH='test-secret' HTTP_AUTHORIZATION='Bearer wrong' bash -c 'source lib/http.sh; auth_check')"
python3 - "$wrong_output" <<'PY'
import json, sys
data = json.loads(sys.argv[1])
assert data.get("error") == "unauthorized", data
PY

UAA_HTTP_SERVER=1 UAA_AUTH='test-secret' HTTP_AUTHORIZATION='Bearer test-secret' bash -c '
  source lib/http.sh
  auth_check
'

# Ensure the high-impact organization permission writer remains dry-run-only
# until an FSA #1011 decision is verified at the actual write boundary.
grep -Fq "dry_run    = req.get('dry_run', True)" adapters/github/bulk-permissions.sh
grep -Fq "live permission writes are disabled" adapters/github/bulk-permissions.sh

echo "auth fail-closed and writer containment: ok"

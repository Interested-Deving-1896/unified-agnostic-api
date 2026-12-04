#!/usr/bin/env bash
# GET /api/quantum/capabilities
# Static capability catalogue for the offline AQCE foundation.
set -euo pipefail
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
source "$REPO_ROOT/lib/adapter.sh"

respond_json 200 '{"schema_version":"1.0","engine":"aqce","mode":"offline-only","execution":"none","adapters":[{"id":"aqce.mock","class":"mock","status":"available","capabilities":["openqasm2","openqasm3","shots","seeded-replay"]},{"id":"aqce.local-simulator.contract","class":"simulator","status":"interface-only","capabilities":[]},{"id":"aqce.remote-provider.contract","class":"provider","status":"disabled","capabilities":[]}],"provider_calls":false,"credential_access":false}'

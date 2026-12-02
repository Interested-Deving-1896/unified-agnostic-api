#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
output="$(bash "$REPO_ROOT/adapters/ageless/capabilities.sh")"

python3 - "$output" <<'PYEOF'
import json
import sys

data = json.loads(sys.argv[1])
assert data["engine"] == "ageless"
assert data["contract_version"] == "0.1.0"
assert data["mode"] == "read-only"
assert data["age_data_available"] is False
assert data["age_verification_api"] == "not-implemented"
services = {item["id"]: item for item in data["services"]}
assert set(services) == {
    "ageless-public-site",
    "ageless-documentation",
    "ageless-core",
    "ageless-store",
}
assert services["ageless-public-site"]["remote_api_verified"] is False
assert services["ageless-documentation"]["remote_api_verified"] is False
assert services["ageless-core"]["execution_allowed"] is False
assert services["ageless-store"]["capabilities"] == []
assert all(item["mutations_enabled"] is False for item in services.values())
PYEOF

echo "ageless capability contract: ok"

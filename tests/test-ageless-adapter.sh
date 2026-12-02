#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
output="$(bash "$REPO_ROOT/adapters/ageless/capabilities.sh")"

python3 - "$output" <<'PYEOF'
import json
import sys

data = json.loads(sys.argv[1])
assert data["engine"] == "ageless"
assert data["contract_version"] == "0.2.0"
assert data["mode"] == "read-only"
assert data["age_data_available"] is False
assert data["age_verification_api"] == "not-implemented"
assert data["provenance_state"] == "offline-audit-snapshot-unpinned"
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
for service in services.values():
    assert service["mutations_enabled"] is False
    provenance = service["provenance"]
    assert provenance["source_repository"] == service["repository"]
    assert provenance["source_url"].startswith("https://github.com/")
    assert provenance["source_revision"] is None
    assert provenance["revision_state"] == "not-pinned"
    assert provenance["retrieval_mode"] == "offline-audit-snapshot"
    assert provenance["retrieved_at"] is None
PYEOF

echo "ageless capability contract: ok"

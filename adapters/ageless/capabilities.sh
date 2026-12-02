#!/usr/bin/env bash
# GET /api/ageless/capabilities
# This endpoint reports audited integration capabilities only. It does not
# contact remote hosts, execute project scripts, or infer age information.
set -euo pipefail
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
source "$REPO_ROOT/lib/adapter.sh"

python3 - <<'PYEOF'
import json

services = [
    {
        "id": "ageless-public-site",
        "repository": "Interested-Deving-1896/agelesslinux.org",
        "role": "public-website",
        "integration_state": "static-content-observed",
        "capabilities": ["published-html", "rss-reference"],
        "operations": ["read-metadata"],
        "mutations_enabled": False,
        "remote_api_verified": False,
    },
    {
        "id": "ageless-documentation",
        "repository": "Interested-Deving-1896/agelesslinux.github.io",
        "role": "documentation-publishing",
        "integration_state": "static-content-observed",
        "capabilities": ["published-documentation"],
        "operations": ["read-metadata"],
        "mutations_enabled": False,
        "remote_api_verified": False,
    },
    {
        "id": "ageless-core",
        "repository": "Interested-Deving-1896/agelesslinux",
        "role": "core-project",
        "integration_state": "source-audited-no-service-api",
        "capabilities": ["distribution-conversion-source"],
        "operations": ["read-source-metadata"],
        "mutations_enabled": False,
        "remote_api_verified": False,
        "execution_allowed": False,
        "notes": "become-ageless.sh is a privileged OS-mutating tool and must never be invoked by this adapter",
    },
    {
        "id": "ageless-store",
        "repository": "Interested-Deving-1896/store.agelesslinux.org",
        "role": "storefront",
        "integration_state": "unverified",
        "capabilities": [],
        "operations": [],
        "mutations_enabled": False,
        "remote_api_verified": False,
        "notes": "No store API or catalog contract has been verified; commerce remains disabled",
    },
]

# This is an offline audit snapshot, not a live fetch. Explicitly represent
# unavailable revision/time metadata instead of fabricating freshness.
for service in services:
    service["provenance"] = {
        "source_repository": service["repository"],
        "source_url": "https://github.com/" + service["repository"],
        "source_revision": None,
        "revision_state": "not-pinned",
        "retrieval_mode": "offline-audit-snapshot",
        "retrieved_at": None,
    }

print(json.dumps({
    "engine": "ageless",
    "contract_version": "0.2.0",
    "mode": "read-only",
    "age_data_available": False,
    "age_verification_api": "not-implemented",
    "provenance_state": "offline-audit-snapshot-unpinned",
    "services": services,
}, sort_keys=True))
PYEOF

#!/usr/bin/env bash
# Screenshot capture is intentionally disabled until an isolated browser runner
# and bounded artifact-reference service are implemented and reviewed.
set -euo pipefail
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
source "$REPO_ROOT/lib/adapter.sh"

auth_check
respond_error 503 "screenshot capture is disabled pending sandboxed browser execution and bounded artifact handling"
exit 0

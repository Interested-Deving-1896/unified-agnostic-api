#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export APIFY_ACTION="run_abort"
exec bash "$SCRIPT_DIR/request.sh"

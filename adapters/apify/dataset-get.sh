#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export APIFY_ACTION="dataset_get"
exec bash "$SCRIPT_DIR/request.sh"

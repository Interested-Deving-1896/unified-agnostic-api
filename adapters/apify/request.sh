#!/usr/bin/env bash
# Apify provider route dispatcher. APIFY_ACTION is set by the route manifest.
set -euo pipefail
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
source "$REPO_ROOT/lib/adapter.sh"

# Provider operations are fail-closed: feature toggle, configured API auth,
# and request authentication must all be present.
if ! toggle_enabled apify_provider; then
  respond_error 503 "Apify provider is disabled"
  exit 0
fi
if [[ -z "${UAA_AUTH:-}" ]]; then
  respond_error 503 "Apify routes require UAA_AUTH to be configured"
  exit 0
fi
auth_check

ACTION="${APIFY_ACTION:-}"
if [[ -z "$ACTION" ]]; then
  case "${REQUEST_URI%%\?*}" in
    */actors/get) ACTION="actor_get" ;;
    */runs/start) ACTION="run_start" ;;
    */runs/get) ACTION="run_get" ;;
    */runs/abort) ACTION="run_abort" ;;
    */datasets/get) ACTION="dataset_get" ;;
  esac
fi
case "$ACTION" in
  actor_get|run_start|run_get|run_abort|dataset_get) ;;
  *) respond_error 404 "unknown Apify operation"; exit 0 ;;
esac
exec python3 "$REPO_ROOT/adapters/apify/client.py" "$ACTION"

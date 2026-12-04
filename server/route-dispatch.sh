#!/usr/bin/env bash
# HTTP route guard. Every generated backend route invokes this wrapper before
# the adapter. Do not call adapters directly from an HTTP backend.
set -euo pipefail

if [[ $# -ne 3 ]]; then
  printf 'route dispatcher: invalid invocation\n' >&2
  exit 64
fi

TARGET_SCRIPT="$1"
AUTH_REQUIRED="$2"
EXPECTED_METHOD="$3"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
ADAPTER_ROOT="$(realpath "$REPO_ROOT/adapters")"
TARGET_REAL="$(realpath "$TARGET_SCRIPT" 2>/dev/null || true)"

case "$AUTH_REQUIRED" in true|false) ;; *) printf 'route dispatcher: invalid auth policy\n' >&2; exit 64 ;; esac
case "$EXPECTED_METHOD" in GET|POST|PUT|PATCH|DELETE|HEAD|OPTIONS|ANY) ;; *) printf 'route dispatcher: invalid method policy\n' >&2; exit 64 ;; esac
if [[ -z "$TARGET_REAL" || ! -f "$TARGET_REAL" || "$TARGET_REAL" != "$ADAPTER_ROOT/"* ]]; then
  printf 'route dispatcher: adapter path is outside the adapters directory\n' >&2
  exit 64
fi

UAA_BACKEND="${UAA_BACKEND:-cgi}"
export UAA_BACKEND REPO_ROOT
source "$REPO_ROOT/lib/http.sh"

REQUEST_METHOD="${REQUEST_METHOD:-}"
case "$REQUEST_METHOD" in GET|POST|PUT|PATCH|DELETE|HEAD|OPTIONS) ;; *)
  respond_error 405 "method not allowed"
  [[ "$UAA_BACKEND" == "webhook" ]] && exit 1
  exit 0
  ;;
esac
if [[ "$EXPECTED_METHOD" != "ANY" && "$REQUEST_METHOD" != "$EXPECTED_METHOD" ]]; then
  respond_error 405 "method not allowed"
  [[ "$UAA_BACKEND" == "webhook" ]] && exit 1
  exit 0
fi

export UAA_ROUTE_AUTH="$AUTH_REQUIRED"
auth_check
export UAA_ROUTE_METHOD="$EXPECTED_METHOD"
exec bash "$TARGET_REAL"

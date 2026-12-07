#!/usr/bin/env bash
# Route boundary for all HTTP backends. Unknown methods and policy metadata fail closed.
set -euo pipefail
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SCRIPT="${1:-}"
[[ -n "$SCRIPT" && -f "$SCRIPT" ]] || { printf '{"error":"route adapter missing"}\n'; exit 0; }
EXPECTED="${UAA_ROUTE_METHOD:-}"
ACTUAL="${REQUEST_METHOD:-${HTTP_METHOD:-${METHOD:-}}}"
if [[ -z "$EXPECTED" || -z "$ACTUAL" ]]; then
  UAA_BACKEND="${UAA_BACKEND:-shell2http}" bash -c 'source "$1/lib/http.sh"; respond_error 503 "HTTP method metadata unavailable";' _ "$REPO_ROOT"
  exit 0
fi
if [[ "$EXPECTED" != "ANY" && "$ACTUAL" != "$EXPECTED" ]]; then
  UAA_BACKEND="${UAA_BACKEND:-shell2http}" bash -c 'source "$1/lib/http.sh"; respond_error 405 "method not allowed";' _ "$REPO_ROOT"
  exit 0
fi
export UAA_HTTP_REQUEST=true
export REPO_ROOT
source "$REPO_ROOT/lib/http.sh"
auth_check
exec bash "$SCRIPT"

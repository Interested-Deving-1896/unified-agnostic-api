#!/usr/bin/env bash
# lib/http.sh — HTTP response helpers for adapter scripts
[[ -n "${_UAA_HTTP_LOADED:-}" ]] && return 0
_UAA_HTTP_LOADED=1
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/log.sh"
UAA_BACKEND="${UAA_BACKEND:-shell2http}"

respond_json() {
  local status="${1:-200}" body="${2:-}"
  [[ -n "$body" ]] || body="{}"
  _emit_response "$status" "application/json" "$body"
}
respond_text() {
  local status="${1:-200}" body="${2:-}"
  _emit_response "$status" "text/plain" "$body"
}
respond_error() {
  local status="${1:-500}" msg="${2:-internal error}"
  respond_json "$status" "{\"error\":$(python3 -c "import json,sys; print(json.dumps(sys.argv[1]))" "$msg")}"
}
respond_stream() {
  while IFS= read -r line; do echo "$line"; done
}
_emit_response() {
  local status="$1" content_type="$2" body="$3"
  case "$UAA_BACKEND" in
    cgi) printf 'Status: %s\r\nContent-Type: %s\r\n\r\n%s\n' "$status" "$content_type" "$body" ;;
    *) if [[ "$status" != "200" ]]; then printf 'X-Status: %s\n' "$status" >&2; fi; printf '%s\n' "$body" ;;
  esac
}

# auth_check validates possession of the configured bearer credential only. It does not establish a unique human identity or grant mutation permission.
# Local CLI calls remain local; HTTP calls must carry explicit route metadata.
auth_check() {
  [[ "${UAA_HTTP_REQUEST:-false}" == "true" ]] || return 0
  case "${UAA_ROUTE_AUTH_REQUIRED:-unknown}" in
    false) return 0 ;;
    true) ;;
    *) respond_error 403 "route authentication policy missing or invalid"; exit 0 ;;
  esac
  if [[ -z "${UAA_AUTH:-}" ]]; then
    respond_error 503 "route authentication is not configured"
    exit 0
  fi
  local provided="${HTTP_AUTHORIZATION:-}"
  if [[ "$provided" == "Bearer "* ]]; then provided="${provided#Bearer }"; fi
  if [[ -z "$provided" ]] || ! UAA_EXPECTED_AUTH="$UAA_AUTH" UAA_PROVIDED_AUTH="$provided" python3 - <<'PY'
import hmac, os, sys
sys.exit(0 if hmac.compare_digest(os.environ.get("UAA_EXPECTED_AUTH", ""), os.environ.get("UAA_PROVIDED_AUTH", "")) else 1)
PY
  then
    respond_error 401 "unauthorized"
    exit 0
  fi
}

# authorize_mutation is intentionally not an authorization authority. It delegates
# an exact request envelope to the configured FSA #1011 verifier and fails closed.
authorize_mutation() {
  local target="${1:-}" mutation_class="${2:-}" body="${3:-}" credential_class="${4:-none}"
  [[ -n "$target" && -n "$mutation_class" ]] || { respond_error 403 "mutation target/class missing"; return 1; }
  [[ -n "${UAA_ROUTE_PATH:-}" && -n "${UAA_ROUTE_METHOD:-}" ]] || { respond_error 403 "route identity missing"; return 1; }
  [[ -n "${HTTP_X_FSA_DECISION_REF:-}" && -n "${HTTP_X_OPERATION_ID:-}" ]] || { respond_error 403 "FSA decision reference and operation identity required"; return 1; }
  [[ -n "${UAA_AUTHZ_VERIFIER:-}" && -x "${UAA_AUTHZ_VERIFIER:-}" ]] || { respond_error 503 "FSA #1011 verifier is unavailable"; return 1; }
  local verification
  if ! verification="$(printf '%s' "$body" | python3 "$REPO_ROOT/scripts/verify-route-authorization.py" --target "$target" --mutation-class "$mutation_class" --credential-class "$credential_class" 2>/dev/null)"; then
    respond_error 403 "FSA #1011 authorization denied"
    return 1
  fi
  [[ -n "$verification" ]] || { respond_error 403 "FSA #1011 verifier returned no evidence"; return 1; }
  return 0
}
json_field() {
  local key="$1" json="$2"
  echo "$json" | python3 -c "import json,sys; d=json.load(sys.stdin); print(d.get('$key',''))" 2>/dev/null
}

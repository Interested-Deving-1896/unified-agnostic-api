#!/usr/bin/env bash
# lib/http.sh — HTTP response and route-authentication helpers.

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
  while IFS= read -r line; do
    echo "$line"
  done
}

_emit_response() {
  local status="$1" content_type="$2" body="$3"
  case "$UAA_BACKEND" in
    cgi)
      printf 'Status: %s\r\nContent-Type: %s\r\n\r\n%s\n' "$status" "$content_type" "$body"
      ;;
    shell2http|webhook|*)
      if [[ "$status" != "200" ]]; then
        printf 'X-Status: %s\n' "$status" >&2
      fi
      printf '%s\n' "$body"
      ;;
  esac
}

# auth_check enforces authentication only for HTTP routes explicitly marked
# auth: true. Direct local CLI adapter use remains separate from HTTP policy.
# Protected routes fail closed when the server credential is absent.
auth_check() {
  [[ "${UAA_ROUTE_AUTH:-false}" == "true" ]] || return 0

  if [[ -z "${UAA_AUTH:-}" ]]; then
    respond_error 503 "authentication is not configured"
    [[ "$UAA_BACKEND" == "webhook" ]] && exit 1
    exit 0
  fi

  local provided=""
  if [[ -n "${HTTP_AUTHORIZATION:-}" ]]; then
    case "$HTTP_AUTHORIZATION" in
      "Bearer "*) provided="${HTTP_AUTHORIZATION#Bearer }" ;;
      *) provided="" ;;
    esac
  else
    provided="${HTTP_X_API_KEY:-}"
  fi

  if [[ -z "$provided" ]] || ! printf '%s' "$provided" | UAA_AUTH="$UAA_AUTH" python3 -c 'import hmac, os, sys; supplied=sys.stdin.read(); expected=os.environ.get("UAA_AUTH", ""); sys.exit(0 if supplied and hmac.compare_digest(supplied, expected) else 1)' >/dev/null 2>&1; then
    respond_error 401 "unauthorized"
    [[ "$UAA_BACKEND" == "webhook" ]] && exit 1
    exit 0
  fi
}

json_field() {
  local key="$1" json="$2"
  echo "$json" | python3 -c "import json,sys; d=json.load(sys.stdin); print(d.get('$key',''))" 2>/dev/null
}

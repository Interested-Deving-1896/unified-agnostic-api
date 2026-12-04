#!/usr/bin/env bash
# lib/adapter.sh — adapter lifecycle helpers.
[[ -n "${_UAA_ADAPTER_LOADED:-}" ]] && return 0
_UAA_ADAPTER_LOADED=1

ADAPTER_SCRIPT="${BASH_SOURCE[1]:-$0}"
ADAPTER_DIR="$(cd "$(dirname "$ADAPTER_SCRIPT")" && pwd)"
ADAPTER_NAME="$(basename "$ADAPTER_DIR")"
REPO_ROOT="${REPO_ROOT:-$(cd "$ADAPTER_DIR/../.." && pwd)}"

source "$REPO_ROOT/lib/log.sh"
source "$REPO_ROOT/lib/shared.sh"
source "$REPO_ROOT/lib/http.sh"

# query_param KEY [DEFAULT]. Supports shell2http form vars, CGI QUERY_STRING,
# and webhook's serialized entire-query environment.
query_param() {
  local key="$1" default="${2:-}" var="v_$1" value=""
  if [[ -n "${!var+x}" ]]; then
    value="${!var}"
  elif [[ -n "${UAA_QUERY_JSON:-}" ]]; then
    value="$(python3 - "$key" <<'PY'
import json, os, sys
try:
    data = json.loads(os.environ.get("UAA_QUERY_JSON", "{}"))
    value = data.get(sys.argv[1], "")
    if isinstance(value, list):
        value = value[0] if value else ""
    print(value if isinstance(value, (str, int, float)) else "")
except (ValueError, TypeError):
    raise SystemExit(2)
PY
)" || return 2
  elif [[ -n "${QUERY_STRING:-}" ]]; then
    value="$(python3 - "$key" <<'PY'
import os, sys
from urllib.parse import parse_qs
values = parse_qs(os.environ.get("QUERY_STRING", ""), keep_blank_values=True).get(sys.argv[1], [])
print(values[0] if values else "")
PY
)"
  else
    value="$default"
  fi
  [[ -n "$value" ]] || value="$default"
  printf '%s\n' "$value"
}

# request_body — consume the request body. CGI/shell2http provide stdin;
# webhook safely passes the body in a per-request temporary file.
request_body() {
  if [[ -n "${UAA_REQUEST_BODY_FILE:-}" && -f "$UAA_REQUEST_BODY_FILE" ]]; then
    cat -- "$UAA_REQUEST_BODY_FILE"
  else
    cat -
  fi
}

path_var() {
  local idx="$1"
  echo "${REQUEST_URI:-}" | tr '/' '\n' | sed -n "$((idx+1))p"
}

require_param() {
  local key="$1" val
  val="$(query_param "$key")"
  if [[ -z "$val" ]]; then
    respond_error 400 "missing required parameter: $key"
    exit 0
  fi
  echo "$val"
}

adapter_provides() {
  local name="${1:-$ADAPTER_NAME}" description="${2:-}" version="${3:-0.1.0}"
  cat << EOF
{
  "adapter": "$name",
  "description": "$description",
  "version": "$version",
  "script": "$ADAPTER_SCRIPT"
}
EOF
}

adapter_health() {
  local status="${1:-OK}" msg="${2:-}" ok="true"
  [[ "$status" != "OK" ]] && ok="false"
  respond_json 200 "{\"healthy\":$ok,\"adapter\":\"$ADAPTER_NAME\",\"message\":$(python3 -c "import json,sys; print(json.dumps(sys.argv[1]))" "$msg")}"
}

#!/usr/bin/env bash
# Exercise a pinned real shell2http binary on loopback. No UAAPI routes or
# provider adapters are exposed; this probes only CGI request/response plumbing.
set -euo pipefail

command -v shell2http >/dev/null 2>&1 || {
  echo "shell2http binary is required" >&2
  exit 1
}
command -v curl >/dev/null 2>&1 || {
  echo "curl is required" >&2
  exit 1
}

tmp="$(mktemp -d)"
server_pid=""
cleanup() {
  if [[ -n "$server_pid" ]]; then
    kill "$server_pid" 2>/dev/null || true
    wait "$server_pid" 2>/dev/null || true
  fi
  rm -rf "$tmp"
}
trap cleanup EXIT

# Select an available loopback port, then immediately release the probe socket.
port="$(python3 - <<'PY'
import socket
with socket.socket() as s:
    s.bind(("127.0.0.1", 0))
    print(s.getsockname()[1])
PY
)"

# This endpoint deliberately echoes only fixed, non-secret test request metadata.
command='printf "Status: 202 Accepted\r\nContent-Type: application/json\r\n\r\n"; printf "%s|%s|" "$REQUEST_METHOD" "$HTTP_AUTHORIZATION"; cat'
shell2http -cgi -host 127.0.0.1 -port "$port" /probe "$command" >"$tmp/server.log" 2>&1 &
server_pid=$!

ready=false
for _ in $(seq 1 50); do
  if curl --silent --show-error --max-time 1 "http://127.0.0.1:$port/probe" >/dev/null 2>&1; then
    ready=true
    break
  fi
  sleep 0.1
done
[[ "$ready" == true ]] || {
  cat "$tmp/server.log" >&2
  echo "shell2http did not become ready" >&2
  exit 1
}

status="$(curl --silent --show-error --max-time 5 \
  --request POST \
  --header 'Authorization: Bearer integration-fixture-token' \
  --header 'Content-Type: text/plain' \
  --data-binary 'cgi-body-fixture-7f3a' \
  --dump-header "$tmp/headers" \
  --output "$tmp/body" \
  --write-out '%{http_code}' \
  "http://127.0.0.1:$port/probe")"

[[ "$status" == "202" ]] || {
  cat "$tmp/headers" >&2
  cat "$tmp/body" >&2
  echo "expected CGI status 202, received $status" >&2
  exit 1
}
grep -Eiq '^Content-Type: application/json' "$tmp/headers"
grep -Fq 'POST|Bearer integration-fixture-token|cgi-body-fixture-7f3a' "$tmp/body"

echo "real shell2http CGI integration: method, Authorization header, POST stdin, and HTTP status/content-type passed"

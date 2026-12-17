#!/usr/bin/env bash
# Offline tests for route dispatch, method enforcement and fail-closed authentication.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
cat > "$tmp/adapter.sh" <<'ADAPTER_EOF'
#!/usr/bin/env bash
printf '{"adapter":"called"}\n'
ADAPTER_EOF
base=(UAA_HTTP_REQUEST=true UAA_ROUTE_METHOD=POST UAA_ROUTE_AUTH_REQUIRED=true UAA_ROUTE_PATH=/api/test)
run_guard() {
  env "${base[@]}" "$@" bash "$ROOT/server/route-dispatch.sh" "$tmp/adapter.sh" 2>&1
}
out="$(run_guard REQUEST_METHOD=GET UAA_AUTH=secret HTTP_AUTHORIZATION='Bearer secret' || true)"
grep -q 'method not allowed' <<<"$out"
out="$(run_guard REQUEST_METHOD=POST UAA_AUTH=secret HTTP_AUTHORIZATION='Bearer wrong' || true)"
grep -q 'unauthorized' <<<"$out"
out="$(run_guard REQUEST_METHOD=POST UAA_AUTH= HTTP_AUTHORIZATION='Bearer secret' || true)"
grep -q 'not configured' <<<"$out"
out="$(run_guard UAA_AUTH=secret HTTP_AUTHORIZATION='Bearer secret' || true)"
grep -q 'method metadata unavailable' <<<"$out"
out="$(run_guard UAA_ROUTE_AUTH_REQUIRED=unknown REQUEST_METHOD=POST UAA_AUTH=secret HTTP_AUTHORIZATION='Bearer secret' || true)"
grep -q 'policy missing or invalid' <<<"$out"
out="$(run_guard UAA_ROUTE_AUTH_REQUIRED=false REQUEST_METHOD=POST UAA_AUTH= HTTP_AUTHORIZATION=)"
grep -q '"adapter":"called"' <<<"$out"
out="$(run_guard UAA_ROUTE_METHOD=ANY REQUEST_METHOD=GET UAA_AUTH=secret HTTP_AUTHORIZATION='Bearer secret')"
grep -q '"adapter":"called"' <<<"$out"
out="$(run_guard REQUEST_METHOD=POST UAA_AUTH=secret HTTP_AUTHORIZATION='Bearer secret')"
grep -q '"adapter":"called"' <<<"$out"
echo "route dispatcher security tests: ok"

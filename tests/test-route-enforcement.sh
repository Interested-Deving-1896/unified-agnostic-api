#!/usr/bin/env bash
# Negative and positive checks for the HTTP route dispatcher.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
TMP="$(mktemp -d)"
TARGET="$ROOT/adapters/.route-auth-test-$$.sh"
trap 'rm -rf "$TMP"; rm -f "$TARGET"' EXIT

MARKER="$TMP/executed"
cat > "$TARGET" <<'SH'
#!/usr/bin/env bash
source "$REPO_ROOT/lib/http.sh"
printf 'adapter-executed\n' >> "$UAA_TEST_MARKER"
respond_json 200 '{"ok":true}'
SH

run_guard() {
  env -u UAA_AUTH -u HTTP_AUTHORIZATION REPO_ROOT="$ROOT" UAA_TEST_MARKER="$MARKER" UAA_BACKEND=cgi "$@" \
    bash "$ROOT/server/route-dispatch.sh" "$TARGET" true POST
}

out="$(run_guard REQUEST_METHOD=POST 2>/dev/null || true)"
grep -q 'Status: 503' <<<"$out"
[[ ! -e "$MARKER" ]]

out="$(env -u HTTP_AUTHORIZATION REPO_ROOT="$ROOT" UAA_TEST_MARKER="$MARKER" UAA_BACKEND=cgi UAA_AUTH=correct-token REQUEST_METHOD=POST bash "$ROOT/server/route-dispatch.sh" "$TARGET" true POST 2>/dev/null || true)"
grep -q 'Status: 401' <<<"$out"
out="$(run_guard UAA_AUTH=correct-token HTTP_AUTHORIZATION='Basic wrong' REQUEST_METHOD=POST 2>/dev/null || true)"
grep -q 'Status: 401' <<<"$out"
out="$(run_guard UAA_AUTH=correct-token HTTP_AUTHORIZATION='Bearer wrong-token' REQUEST_METHOD=POST 2>/dev/null || true)"
grep -q 'Status: 401' <<<"$out"
[[ ! -e "$MARKER" ]]

out="$(run_guard UAA_AUTH=correct-token HTTP_AUTHORIZATION='Bearer correct-token' REQUEST_METHOD=POST 2>/dev/null)"
grep -q 'Status: 200' <<<"$out"
grep -q 'adapter-executed' "$MARKER"

: > "$MARKER"
out="$(run_guard UAA_AUTH=correct-token HTTP_AUTHORIZATION='Bearer correct-token' REQUEST_METHOD=GET 2>/dev/null || true)"
grep -q 'Status: 405' <<<"$out"
[[ ! -s "$MARKER" ]]

: > "$MARKER"
out="$(env REPO_ROOT="$ROOT" UAA_BACKEND=cgi UAA_TEST_MARKER="$MARKER" REQUEST_METHOD=GET \
  bash "$ROOT/server/route-dispatch.sh" "$TARGET" false GET 2>/dev/null)"
grep -q 'Status: 200' <<<"$out"
grep -q 'adapter-executed' "$MARKER"

# Route compilation must preserve method/auth policy for both shell2http and webhook.
python3 - "$ROOT" "$TMP" <<'PY'
import json, os, subprocess, sys, yaml
root, tmp = sys.argv[1:]
routes = os.path.join(root, "config/routes.yml")
env = dict(os.environ, REPO_ROOT=root)
shell = subprocess.check_output(
    ["bash", "-c", 'source lib/routes.sh; routes_to_shell2http_args "$1"', "_", routes],
    cwd=root, env=env, text=True
).splitlines()
assert "POST:/api/filesystem/write" in shell
assert any("route-dispatch.sh" in item for item in shell)
hooks = subprocess.check_output(
    ["bash", "-c", 'source lib/routes.sh; routes_to_hooks_json "$1"', "_", routes],
    cwd=root, env=env, text=True
)
data = json.loads(hooks)
write = next(h for h in data if h["id"] == "api-filesystem-write")
assert write["http-methods"] == ["POST"]
assert any(v.get("envname") == "HTTP_AUTHORIZATION" for v in write["pass-environment-to-command"])
assert any(v.get("envname") == "UAA_REQUEST_BODY_FILE" for v in write["pass-file-to-command"])
assert "true" in [v["name"] for v in write["pass-arguments-to-command"]]
print("route policy compilation: ok")
PY

echo "HTTP route authentication and method enforcement: ok"

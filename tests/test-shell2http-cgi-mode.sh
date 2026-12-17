#!/usr/bin/env bash
# Verify shell2http is launched in CGI mode so the dispatcher receives request metadata.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/bin"
cat > "$tmp/bin/shell2http" <<'STUB'
#!/usr/bin/env bash
printf '%s\n' "$@" > "$ARGS_OUT"
printf '%s\n' "${UAA_BACKEND:-}" > "$BACKEND_OUT"
STUB
chmod +x "$tmp/bin/shell2http"
PATH="$tmp/bin:$PATH" ARGS_OUT="$tmp/args" BACKEND_OUT="$tmp/backend" \
  bash "$ROOT/server/start.sh" --backend shell2http --port 0
grep -Fx -- '-cgi' "$tmp/args"
grep -Fx -- '127.0.0.1' "$tmp/args"
[[ "$(cat "$tmp/backend")" == "cgi" ]]
echo "shell2http CGI request metadata mode: ok"

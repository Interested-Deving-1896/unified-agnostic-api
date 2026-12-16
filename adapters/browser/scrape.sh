#!/usr/bin/env bash
# Bounded, allowlisted HTTPS fetch. Redirects and browser execution are forbidden.
set -euo pipefail
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
source "$REPO_ROOT/lib/adapter.sh"

body="$(request_body)"
[[ -z "$body" ]] && { respond_error 400 "empty request body"; exit 0; }

tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
printf '%s' "$body" > "$tmp/request.json"

if ! python3 - "$tmp/request.json" "$tmp/fields.json" <<'PYEOF'
import json, sys
def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON object key")
        result[key] = value
    return result
def reject_constant(value):
    raise ValueError("non-finite JSON number")
try:
    with open(sys.argv[1], encoding="utf-8") as stream:
        request = json.load(stream, object_pairs_hook=unique_object, parse_constant=reject_constant)
    if not isinstance(request, dict):
        raise ValueError("request body must be a JSON object")
    url = request.get("url", "")
    selector = request.get("selector", "")
    fmt = request.get("format", "text")
    if not isinstance(url, str) or not isinstance(selector, str):
        raise ValueError("url and selector must be strings")
    if fmt not in {"text", "html", "markdown"}:
        raise ValueError("format must be text, html, or markdown")
    with open(sys.argv[2], "w", encoding="utf-8") as stream:
        json.dump({"url": url, "selector": selector, "format": fmt}, stream)
except (ValueError, TypeError, OSError, json.JSONDecodeError) as exc:
    print(str(exc), file=sys.stderr)
    raise SystemExit(2)
PYEOF
then
  respond_error 400 "invalid scrape request"
  exit 0
fi

policy="$(python3 - "$REPO_ROOT/scripts/browser-url-policy.py" "$tmp/fields.json" <<'PYEOF'
import json, subprocess, sys
with open(sys.argv[2], encoding="utf-8") as stream:
    request = json.load(stream)
result = subprocess.run(
    [sys.executable, sys.argv[1]],
    input=json.dumps({"url": request["url"]}),
    text=True, capture_output=True, timeout=5,
)
if result.returncode:
    print(result.stderr.strip(), file=sys.stderr)
    raise SystemExit(result.returncode)
print(result.stdout.strip())
PYEOF
)" || { respond_error 400 "URL rejected by browser security policy"; exit 0; }

readarray -t fetch_fields < <(python3 -c 'import json,sys; d=json.loads(sys.argv[1]); print(d["host"]); print(d["ip"]); print(d["url"])' "$policy")
HOST="${fetch_fields[0]}"
IP="${fetch_fields[1]}"
SAFE_URL="${fetch_fields[2]}"

# The helper enforces the byte ceiling while streaming, including chunked or
# otherwise length-unknown responses. DNS is pinned; redirects and proxies are off.
if ! python3 "$REPO_ROOT/scripts/bounded-curl.py" \
  --output "$tmp/page.html" --stderr "$tmp/curl.err" \
  --limit 1048576 --timeout 17 -- \
  curl --noproxy '*' --proto '=https' --resolve "$HOST:443:$IP" \
    --connect-timeout 5 --max-time 15 --max-filesize 1048576 \
    --fail --silent --show-error --max-redirs 0 \
    -A "Mozilla/5.0 (compatible; unified-agnostic-api/1.0)" \
    -H 'Accept: text/html' -o - "$SAFE_URL"; then
  respond_error 502 "bounded HTTPS fetch failed or response exceeded 1 MiB"
  exit 0
fi

python3 - "$tmp/page.html" "$tmp/fields.json" "$SAFE_URL" <<'PYEOF'
import html
import json
import re
import sys

with open(sys.argv[1], "r", encoding="utf-8", errors="replace") as stream:
    source = stream.read()
with open(sys.argv[2], encoding="utf-8") as stream:
    request = json.load(stream)

def strip_tags(value):
    value = re.sub(r"<(script|style)\\b[^>]*>.*?</\\1\\s*>", "", value,
                   flags=re.DOTALL | re.IGNORECASE)
    return re.sub(r"\\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", value))).strip()

fmt = request["format"]
content = source if fmt == "html" else strip_tags(source)
content = content[:50000] + ("...[truncated]" if len(content) > 50000 else "")
print(json.dumps({
    "url": sys.argv[3],
    "format": fmt,
    "selector": request["selector"],
    "selector_applied": False,
    "length": len(content),
    "content": content,
    "fetch_policy": {
        "https_only": True,
        "allowlisted_host": True,
        "dns_pinned_ipv4": True,
        "redirects_followed": False,
        "response_limit_bytes": 1048576,
        "streaming_limit_enforced": True
    }
}, indent=2))
PYEOF

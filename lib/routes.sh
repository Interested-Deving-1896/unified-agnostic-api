#!/usr/bin/env bash
# lib/routes.sh — validate route manifests and generate backend-specific routes.
[[ -n "${_UAA_ROUTES_LOADED:-}" ]] && return 0
_UAA_ROUTES_LOADED=1

source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/log.sh"

merge_routes_files() {
  local toggles_file="$1" out_file="$2"
  shift 2
  python3 scripts/uaa-merge-routes.py "$toggles_file" "$out_file" "$@"
}

# Emit alternating PATH/COMMAND pairs. CGI mode provides REQUEST_METHOD,
# Authorization headers and request-body stdin; METHOD: restricts methods in
# the shell2http router itself before the guard is reached.
routes_to_shell2http_args() {
  local routes_file="$1"
  python3 - "$routes_file" "$REPO_ROOT" <<'PY'
import os, shlex, sys
sys.path.insert(0, os.path.join(sys.argv[2], "scripts"))
from uaa_route_policy import load_routes
routes = load_routes(sys.argv[1], sys.argv[2])
for route in routes:
    method = route["method"]
    path = route["path"] if method == "ANY" else f"{method}:{route['path']}"
    command = "UAA_BACKEND=cgi bash " + shlex.quote(os.path.join(sys.argv[2], "server/route-dispatch.sh"))
    command += " " + shlex.quote(route["script_abs"])
    command += " " + shlex.quote(str(route["auth"]).lower())
    command += " " + shlex.quote(method)
    print(path)
    print(command)
PY
}

# Generate webhook hooks. webhook enforces http-methods before dispatch; the
# guard independently checks REQUEST_METHOD and bearer/API-key credentials.
routes_to_hooks_json() {
  local routes_file="$1"
  python3 - "$routes_file" "$REPO_ROOT" <<'PY'
import json, os, sys
sys.path.insert(0, os.path.join(sys.argv[2], "scripts"))
from uaa_route_policy import load_routes
repo_root = sys.argv[2]
hooks = []
for route in load_routes(sys.argv[1], repo_root):
    method = route["method"]
    methods = ["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"] if method == "ANY" else [method]
    hook_id = route["path"].lstrip("/").replace("/", "-")
    hook = {
        "id": hook_id,
        "execute-command": "/bin/bash",
        "command-working-directory": repo_root,
        "pass-arguments-to-command": [
            {"source": "string", "name": os.path.join(repo_root, "server/route-dispatch.sh")},
            {"source": "string", "name": route["script_abs"]},
            {"source": "string", "name": str(route["auth"]).lower()},
            {"source": "string", "name": method}
        ],
        "pass-environment-to-command": [
            {"source": "request", "name": "method", "envname": "REQUEST_METHOD"},
            {"source": "header", "name": "Authorization", "envname": "HTTP_AUTHORIZATION"},
            {"source": "header", "name": "X-API-Key", "envname": "HTTP_X_API_KEY"},
            {"source": "entire-query", "name": "", "envname": "UAA_QUERY_JSON"},
            {"source": "string", "name": "webhook", "envname": "UAA_BACKEND"}
        ],
        "pass-file-to-command": [
            {"source": "raw-request-body", "envname": "UAA_REQUEST_BODY_FILE"}
        ],
        "http-methods": methods,
        "include-command-output-in-response": True
    }
    if route.get("secret"):
        hook["trigger-rule"] = {
            "match": {
                "type": "value",
                "value": route["secret"],
                "parameter": {"source": "header", "name": "X-Hook-Secret"}
            }
        }
    hooks.append(hook)
print(json.dumps(hooks, indent=2))
PY
}

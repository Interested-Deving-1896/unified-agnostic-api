#!/usr/bin/env bash
# lib/routes.sh — route manifest parser
[[ -n "${_UAA_ROUTES_LOADED:-}" ]] && return 0
_UAA_ROUTES_LOADED=1
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/log.sh"

merge_routes_files() {
  local toggles_file="$1" out_file="$2"
  shift 2
  python3 scripts/uaa-merge-routes.py "$toggles_file" "$out_file" "$@"
}

# Each shell2http route is routed through a metadata-bearing guard. Unknown
# request methods are rejected by route-dispatch.sh instead of guessed.
routes_to_shell2http_args() {
  local routes_file="$1"
  python3 - "$routes_file" "$REPO_ROOT" <<'PYEOF'
import yaml, sys, os, shlex
routes_file, repo_root = sys.argv[1], sys.argv[2]
with open(routes_file, encoding="utf-8") as stream:
    config = yaml.safe_load(stream) or {}
for route in config.get("routes", []):
    path, script = route.get("path"), route.get("script")
    method, auth = route.get("method"), route.get("auth", False)
    if not path or not script or method not in {"GET", "POST", "PUT", "DELETE", "ANY"} or not isinstance(auth, bool):
        raise SystemExit(f"[route-policy] invalid or incomplete route: {route!r}")
    script_abs = os.path.realpath(os.path.join(repo_root, script))
    if not os.path.isfile(script_abs):
        raise SystemExit(f"[route-policy] script not found: {script}")
    dispatcher = os.path.join(repo_root, "server", "route-dispatch.sh")
    command = " ".join([
        "UAA_HTTP_REQUEST=true",
        "UAA_ROUTE_METHOD=" + shlex.quote(method),
        "UAA_ROUTE_AUTH_REQUIRED=" + shlex.quote(str(auth).lower()),
        "UAA_ROUTE_PATH=" + shlex.quote(path),
        "bash", shlex.quote(dispatcher), shlex.quote(script_abs)
    ])
    print(path)
    print(command)
PYEOF
}

# The webhook backend does not provide a verified method/auth contract here.
# Do not generate hooks that could bypass the route dispatcher.
routes_to_hooks_json() {
  echo '[route-policy] webhook backend has no verified method/auth forwarding contract' >&2
  return 1
}

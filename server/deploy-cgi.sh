#!/usr/bin/env bash
# Deploy filtered route wrappers as CGI endpoints. The route dispatcher applies
# method and authentication policy before any adapter can run.
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
source "$REPO_ROOT/lib/log.sh"

CGI_DIR="${1:-/usr/lib/cgi-bin/uaa}"
ROUTES_FILE="${2:-$REPO_ROOT/config/routes.yml}"
[[ -f "$ROUTES_FILE" ]] || { error "routes file not found: $ROUTES_FILE"; exit 1; }
mkdir -p "$CGI_DIR"

python3 - "$ROUTES_FILE" "$CGI_DIR" "$REPO_ROOT" <<'PY'
import os, re, shlex, sys
sys.path.insert(0, os.path.join(sys.argv[3], "scripts"))
from uaa_route_policy import load_routes

routes_file, cgi_dir, repo_root = sys.argv[1:4]
dispatch = os.path.join(repo_root, "server", "route-dispatch.sh")
for route in load_routes(routes_file, repo_root):
    name = route.get("cgi_name", os.path.basename(route["script_abs"]))
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_.-]+", name):
        raise SystemExit(f"invalid CGI name for route {route['path']}")
    target = os.path.join(cgi_dir, name)
    content = "\n".join([
        "#!/usr/bin/env bash",
        "set -euo pipefail",
        "export UAA_BACKEND=cgi",
        "exec bash " + shlex.quote(dispatch) + " " + shlex.quote(route["script_abs"]) +
        " " + shlex.quote(str(route["auth"]).lower()) + " " + shlex.quote(route["method"]),
        ""
    ])
    if os.path.lexists(target):
        os.remove(target)
    with open(target, "w", encoding="utf-8") as stream:
        stream.write(content)
    os.chmod(target, 0o750)
    print(f"  deployed guarded route {route['method']} {route['path']} -> {target}")
PY

info "CGI deployment complete: $CGI_DIR"

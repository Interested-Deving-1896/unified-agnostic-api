#!/usr/bin/env bash
# Deploy route-specific CGI guards; never symlink raw adapters around policy checks.
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
source "$REPO_ROOT/lib/log.sh"
CGI_DIR="${1:-/usr/lib/cgi-bin/uaa}"
ROUTES_FILE="${2:-$REPO_ROOT/config/routes.yml}"
[[ -f "$ROUTES_FILE" ]] || { error "routes file not found: $ROUTES_FILE"; exit 1; }
mkdir -p "$CGI_DIR"
python3 - "$ROUTES_FILE" "$CGI_DIR" "$REPO_ROOT" <<'PYEOF'
import os, sys, yaml, shlex
routes_file, cgi_dir, root = sys.argv[1:]
with open(routes_file, encoding="utf-8") as stream:
    routes = (yaml.safe_load(stream) or {}).get("routes", [])
for route in routes:
    path, script, method = route.get("path"), route.get("script"), route.get("method")
    auth = route.get("auth", False)
    if not path or not script or method not in {"GET","POST","PUT","DELETE","ANY"} or not isinstance(auth, bool):
        raise SystemExit(f"[route-policy] invalid or incomplete route: {route!r}")
    script_abs = os.path.realpath(os.path.join(root, script))
    if not os.path.isfile(script_abs):
        raise SystemExit(f"[route-policy] script not found: {script}")
    name = route.get("cgi_name") or path.strip("/").replace("/", "-") + ".cgi"
    target = os.path.join(cgi_dir, name)
    with open(target, "w", encoding="utf-8") as out:
        out.write("#!/usr/bin/env bash\nset -euo pipefail\n")
        out.write("export UAA_BACKEND=cgi UAA_HTTP_REQUEST=true ")
        out.write("UAA_ROUTE_METHOD=" + shlex.quote(method) + " ")
        out.write("UAA_ROUTE_AUTH_REQUIRED=" + shlex.quote(str(auth).lower()) + " ")
        out.write("UAA_ROUTE_PATH=" + shlex.quote(path) + "\n")
        out.write("exec bash " + shlex.quote(os.path.join(root, "server", "route-dispatch.sh")) + " " + shlex.quote(script_abs) + "\n")
    os.chmod(target, 0o755)
    print(f"  guarded {path} -> {target}")
PYEOF
info "CGI deployment complete: $CGI_DIR"

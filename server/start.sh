#!/usr/bin/env bash
# server/start.sh — unified-agnostic-api HTTP server.
# Usage: ./server/start.sh [--port PORT] [--host HOST] [--backend BACKEND]
# Environment:
#   UAA_PORT (8080), UAA_HOST (127.0.0.1, loopback only)
#   UAA_BACKEND (shell2http | webhook | cgi; default shell2http)
#   UAA_AUTH (required at request time for routes marked auth: true)
#   UAA_SHELL2HTTP_EXPORT_VARS (explicit child-process allowlist)
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
source "$REPO_ROOT/lib/log.sh"
source "$REPO_ROOT/lib/shared.sh"
source "$REPO_ROOT/lib/routes.sh"

UAA_PORT="${UAA_PORT:-8080}"
UAA_HOST="${UAA_HOST:-127.0.0.1}"
UAA_BACKEND="${UAA_BACKEND:-shell2http}"
UAA_LOG="${UAA_LOG:-info}"
UAA_TOGGLES_FILE="${UAA_TOGGLES_FILE:-${UAA_TOGGLES:-$REPO_ROOT/config/toggles.yml}}"
UAA_TOGGLES="$UAA_TOGGLES_FILE"

# Preserve the loopback-only containment guard, before and after CLI overrides.
case "$UAA_HOST" in 127.*|localhost|::1) ;; *)
  error "refusing non-loopback bind ($UAA_HOST): API exposure is not authorized"
  exit 1 ;;
esac

EXTRA_ROUTES=()
while [[ $# -gt 0 ]]; do
  case "$1" in
    --port) UAA_PORT="$2"; shift 2 ;;
    --host) UAA_HOST="$2"; shift 2 ;;
    --backend) UAA_BACKEND="$2"; shift 2 ;;
    --log) UAA_LOG="$2"; shift 2 ;;
    --toggles) UAA_TOGGLES="$2"; UAA_TOGGLES_FILE="$2"; shift 2 ;;
    --routes) EXTRA_ROUTES+=("$2"); shift 2 ;;
    --help|-h) grep '^#' "$0" | sed 's/^# \?//'; exit 0 ;;
    *) warn "unknown argument: $1"; shift ;;
  esac
done
case "$UAA_HOST" in 127.*|localhost|::1) ;; *)
  error "refusing non-loopback bind ($UAA_HOST): API exposure is not authorized"
  exit 1 ;;
esac

export UAA_PORT UAA_HOST UAA_LOG REPO_ROOT UAA_AUTH UAA_FS_ROOTS GH_TOKEN GITHUB_TOKEN GL_TOKEN GITLAB_TOKEN
[[ -f "$UAA_TOGGLES_FILE" ]] && export UAA_TOGGLES_FILE || unset UAA_TOGGLES_FILE

DEFAULT_ROUTES="$REPO_ROOT/config/routes.yml"
[[ -f "$DEFAULT_ROUTES" ]] || { error "config/routes.yml not found"; exit 1; }
ALL_ROUTES=("$DEFAULT_ROUTES" "${EXTRA_ROUTES[@]}")
MERGED_ROUTES="$(mktemp "${TMPDIR:-/tmp}/uaa-merged-routes.XXXXXX")"
trap 'rm -f "$MERGED_ROUTES"' EXIT
merge_routes_files "$UAA_TOGGLES" "$MERGED_ROUTES" "${ALL_ROUTES[@]}"

# Validate all active route declarations before starting/deploying a backend.
python3 - "$MERGED_ROUTES" "$REPO_ROOT" <<'PY'
import os, sys
sys.path.insert(0, os.path.join(sys.argv[2], "scripts"))
from uaa_route_policy import load_routes
load_routes(sys.argv[1], sys.argv[2])
PY

info "unified-agnostic-api server starting"
info "  backend  : $UAA_BACKEND"
info "  listen   : $UAA_HOST:$UAA_PORT (loopback-only safety mode)"
info "  routes   : ${#ALL_ROUTES[@]} manifest(s) merged"
info "  toggles  : $UAA_TOGGLES_FILE"

case "$UAA_BACKEND" in
  shell2http)
    command -v shell2http >/dev/null 2>&1 || { error "shell2http not found"; exit 1; }
    mapfile -t ROUTE_ARGS < <(routes_to_shell2http_args "$MERGED_ROUTES")
    EXPORT_VARS="${UAA_SHELL2HTTP_EXPORT_VARS:-UAA_AUTH,UAA_FS_ROOTS,GH_TOKEN,GITHUB_TOKEN,GL_TOKEN,GITLAB_TOKEN}"
    exec shell2http -cgi -export-vars="$EXPORT_VARS" -host "$UAA_HOST" -port "$UAA_PORT" -log "${ROUTE_ARGS[@]}"
    ;;
  cgi)
    CGI_DIR="${CGI_DIR:-/usr/lib/cgi-bin/uaa}"
    info "deploying guarded CGI routes to $CGI_DIR"
    "$SCRIPT_DIR/deploy-cgi.sh" "$CGI_DIR" "$MERGED_ROUTES"
    info "CGI deployed. Configure the web server to expose only this CGI directory and inject UAA_AUTH through a protected service environment."
    ;;
  webhook)
    command -v webhook >/dev/null 2>&1 || { error "webhook not found"; exit 1; }
    HOOKS_FILE="$(mktemp "${TMPDIR:-/tmp}/uaa-hooks.XXXXXX")"
    trap 'rm -f "$MERGED_ROUTES" "$HOOKS_FILE"' EXIT
    routes_to_hooks_json "$MERGED_ROUTES" > "$HOOKS_FILE"
    exec webhook -hooks "$HOOKS_FILE" -port "$UAA_PORT" -ip "$UAA_HOST" -verbose
    ;;
  *)
    error "unknown backend: $UAA_BACKEND (valid: shell2http | cgi | webhook)"
    exit 1 ;;
esac

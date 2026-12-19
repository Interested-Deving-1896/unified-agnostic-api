#!/usr/bin/env bash
# ARTEX policy is metadata-only, default-off, and strictly read-only.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

python3 - <<'PY'
import yaml

with open("adapters/artex/manifest.yml", encoding="utf-8") as stream:
    policy = yaml.safe_load(stream)
assert policy["status"] == "design-only"
assert policy["enabled"] is False
assert policy["transport"] == "mcp-jsonrpc-stdio"
assert policy["default_policy"] == "deny"
assert policy["server"]["revision"] == "2da648a86574281a769bf7016abb595cc202842f"
assert policy["security"]["process_launch_enabled"] is False
assert policy["security"]["routes_registered"] is False
assert policy["security"]["live_connection_enabled"] is False
assert policy["security"]["inherit_git_platform_credentials"] is False

expected = {
    "artex_health", "artex_list_tasks", "artex_get_task", "artex_list_findings",
    "artex_get_task_coverage", "artex_get_task_frontier", "artex_get_task_egress",
    "artex_get_task_report",
}
denied = {"artex_create_task", "artex_start_finding_retest"}
assert set(policy["allowed_tools"]) == expected
assert set(policy["denied_tools"]) == denied
assert not (set(policy["allowed_tools"]) & denied)

with open("config/toggles.yml", encoding="utf-8") as stream:
    toggles = yaml.safe_load(stream)["toggles"]
assert toggles["artex"]["enabled"] is False

with open("config/routes.yml", encoding="utf-8") as stream:
    routes = yaml.safe_load(stream)["routes"]
assert not any("artex" in route.get("path", "").lower() or "artex" in route.get("script", "").lower() for route in routes)

print("ARTEX read-only policy and default-off containment: ok")
PY

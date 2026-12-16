#!/usr/bin/env bash
# Browser automation is plan-only until an isolated execution boundary is reviewed.
set -euo pipefail
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
source "$REPO_ROOT/lib/adapter.sh"

auth_check
body="$(request_body)"
[[ -z "$body" ]] && { respond_error 400 "empty request body"; exit 0; }

python3 - "$body" <<'PYEOF'
import json
import sys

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
    request = json.loads(sys.argv[1], object_pairs_hook=unique_object,
                         parse_constant=reject_constant)
    if not isinstance(request, dict):
        raise ValueError("request body must be a JSON object")
    url = request.get("url", "")
    steps = request.get("steps", [])
    if not isinstance(url, str) or len(url) > 2048:
        raise ValueError("url must be a string of at most 2048 characters")
    if not isinstance(steps, list) or len(steps) > 50:
        raise ValueError("steps must be an array of at most 50 entries")
    valid_actions = {"click", "type", "wait", "scroll", "navigate", "screenshot", "evaluate"}
    plan = []
    for index, step in enumerate(steps):
        if not isinstance(step, dict):
            raise ValueError(f"step {index} must be an object")
        action = step.get("action", "")
        if not isinstance(action, str):
            raise ValueError(f"step {index} action must be a string")
        status = "dry-run" if action in valid_actions else "unknown-action"
        plan.append({
            "step": index,
            "action": action,
            "selector": step.get("selector", "") if isinstance(step.get("selector", ""), str) else "",
            "status": status
        })
    print(json.dumps({
        "url": url,
        "steps": len(steps),
        "plan": plan,
        "executed": False,
        "execution_enabled": False,
        "reason": "browser automation is disabled pending isolated execution, network policy and resource limits"
    }, indent=2))
except (ValueError, TypeError, json.JSONDecodeError) as exc:
    print(json.dumps({"error": str(exc)}))
    raise SystemExit(2)
PYEOF

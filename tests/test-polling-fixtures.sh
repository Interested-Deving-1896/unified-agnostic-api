#!/usr/bin/env bash
# Cross-project checkpoint fixture metadata and safety assertions.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
python3 - "$ROOT/tests/fixtures/agnostic-polling-checkpoints-v1.json" <<'PY'
import json, sys
from pathlib import Path
data = json.loads(Path(sys.argv[1]).read_text())
assert data["schema"] == "agnostic-polling-checkpoint-fixtures/v1"
assert data["contract"] == "agnostic-polling-checkpoint/v1"
assert data["observation_contract"] == "agnostic-polling-observation/v1"
assert {case["expected"] for case in data["cases"]} == {"due", "paused", "in_progress", "exhausted", "waiting"}
assert all(case["checkpoint"]["schema"] == data["contract"] for case in data["cases"])
assert all(case["checkpoint"]["read_only"] is True for case in data["cases"])
assert all(case["checkpoint"]["schema"] == data["contract"] for case in data["invalid_cases"])
assert {case["name"] for case in data["invalid_cases"]} >= {"negative-failures", "empty-target", "write-enabled", "non-string-cursor"}
print("UAAPI shared polling fixtures: ok")
PY

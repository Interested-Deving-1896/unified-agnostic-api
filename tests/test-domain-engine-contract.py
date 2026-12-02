#!/usr/bin/env python3
"""Dependency-free invariant tests for the UAAPI domain-engine contract."""
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
schema = json.loads((ROOT / "contracts/domain-engine.schema.json").read_text())

required = {"engine_id", "domain", "version", "lifecycle", "authority", "operations"}
assert required <= set(schema["required"])
assert schema["additionalProperties"] is False
assert schema["properties"]["lifecycle"]["enum"] == ["experimental", "preview", "stable", "deprecated"]

def valid_operation(op):
    access = op["access"]
    if access in ("read-only", "plan-only"):
        return op["side_effects"] is False and op["approval_required"] is False
    if access == "mutate":
        return op["side_effects"] is True and op["approval_required"] is True
    return False

fixture = {
    "engine_id": "sample-domain",
    "domain": "sample",
    "version": "1.0.0",
    "lifecycle": "experimental",
    "authority": "provider-neutral",
    "operations": [
        {"operation_id": "inspect-state", "access": "read-only", "side_effects": False, "approval_required": False},
        {"operation_id": "preview-change", "access": "plan-only", "side_effects": False, "approval_required": False},
        {"operation_id": "apply-change", "access": "mutate", "side_effects": True, "approval_required": True},
    ],
}
assert re.fullmatch(r"[a-z][a-z0-9-]{1,62}", fixture["engine_id"])
assert re.fullmatch(r"[0-9]+\\.[0-9]+\\.[0-9]+", fixture["version"])
assert all(valid_operation(op) for op in fixture["operations"])

for access, side_effects, approval in [
    ("read-only", True, False),
    ("plan-only", False, True),
    ("mutate", True, False),
    ("mutate", False, True),
]:
    assert not valid_operation({
        "access": access,
        "side_effects": side_effects,
        "approval_required": approval,
    })

print("domain-engine contract invariants: ok")

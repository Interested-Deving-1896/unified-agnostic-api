#!/usr/bin/env python3
"""Network-free schema and policy conformance tests for storage contracts."""
from __future__ import annotations

import copy
import json
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parents[1]
SCHEMAS = ROOT / "schemas"
FIXTURES = ROOT / "tests" / "fixtures" / "storage"


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def validate(document, schema_path: Path) -> None:
    schema = load_json(schema_path)
    Draft202012Validator.check_schema(schema)
    errors = sorted(
        Draft202012Validator(schema, format_checker=FormatChecker()).iter_errors(document),
        key=lambda error: list(error.path),
    )
    assert not errors, "; ".join(error.message for error in errors)


def select_tier(policy, profiles):
    """Pure selector over supplied fixture evidence; never probes or mutates storage."""
    requirements = policy["requirements"]
    if requirements["durability"] in {"persistent", "replicated"} and requirements["accepts_volatile"]:
        raise ValueError("volatile acceptance cannot override persistent durability")
    ranks = [tier["rank"] for tier in policy["tiers"]]
    if len(ranks) != len(set(ranks)):
        raise ValueError("tier ranks must be unique")
    for tier in sorted(policy["tiers"], key=lambda item: item["rank"]):
        profile = profiles.get(tier["profile_ref"])
        if profile is None:
            continue
        if tier["storage_class"] == "ram":
            if not requirements["accepts_volatile"] or requirements["durability"] not in {"ephemeral", "none"}:
                continue
            if profile.get("volatility") != "volatile" or profile.get("persistence") != "none":
                continue
        if profile.get("freshness", {}).get("state") != "fresh":
            continue
        capacity = profile.get("capacity", {})
        if capacity.get("headroom_bytes", -1) < max(
            requirements["minimum_capacity_bytes"], tier["minimum_headroom_bytes"]
        ):
            continue
        if tier["storage_class"] == "ram" and profile.get("memory_pressure", {}).get("state") in {"critical", "unknown", "unavailable"}:
            continue
        return tier["profile_ref"]
    return None


def main() -> None:
    ram_schema = SCHEMAS / "ram-storage-profile.schema.json"
    policy_schema = SCHEMAS / "storage-selection-policy.schema.json"
    ram = load_json(FIXTURES / "ram-profile.json")
    policy = load_json(FIXTURES / "selection-policy.json")
    validate(ram, ram_schema)
    validate(policy, policy_schema)

    capacity = ram["capacity"]
    assert capacity["used_bytes"] + capacity["reserved_bytes"] <= capacity["allocatable_bytes"]
    assert capacity["headroom_bytes"] <= capacity["allocatable_bytes"]
    assert ram["volatility"] == "volatile" and ram["persistence"] == "none"

    profiles = {
        policy["tiers"][0]["profile_ref"]: ram,
        policy["tiers"][1]["profile_ref"]: {
            "freshness": {"state": "fresh"},
            "capacity": {"headroom_bytes": 536870912},
        },
    }
    assert select_tier(policy, profiles) == policy["tiers"][0]["profile_ref"]

    no_volatile = copy.deepcopy(policy)
    no_volatile["requirements"]["accepts_volatile"] = False
    assert select_tier(no_volatile, profiles) == policy["tiers"][1]["profile_ref"]

    durable = copy.deepcopy(policy)
    durable["requirements"]["durability"] = "persistent"
    durable["requirements"]["accepts_volatile"] = False
    assert select_tier(durable, profiles) == policy["tiers"][1]["profile_ref"]

    insufficient = copy.deepcopy(ram)
    insufficient["capacity"]["headroom_bytes"] = 1
    profiles[policy["tiers"][0]["profile_ref"]] = insufficient
    assert select_tier(policy, profiles) == policy["tiers"][1]["profile_ref"]

    stale = copy.deepcopy(ram)
    stale["freshness"]["state"] = "stale"
    profiles[policy["tiers"][0]["profile_ref"]] = stale
    assert select_tier(policy, profiles) == policy["tiers"][1]["profile_ref"]

    critical = copy.deepcopy(ram)
    critical["memory_pressure"]["state"] = "critical"
    profiles[policy["tiers"][0]["profile_ref"]] = critical
    assert select_tier(policy, profiles) == policy["tiers"][1]["profile_ref"]

    duplicate_rank = copy.deepcopy(policy)
    duplicate_rank["tiers"][1]["rank"] = duplicate_rank["tiers"][0]["rank"]
    try:
        select_tier(duplicate_rank, profiles)
    except ValueError:
        pass
    else:
        raise AssertionError("duplicate tier rank was accepted")

    no_fallback = copy.deepcopy(policy)
    no_fallback["tiers"] = no_fallback["tiers"][:1]
    no_fallback["requirements"]["accepts_volatile"] = False
    assert select_tier(no_fallback, profiles) is None

    forbidden_downgrade = copy.deepcopy(ram)
    forbidden_downgrade["persistence"] = "persistent"
    try:
        validate(forbidden_downgrade, ram_schema)
    except AssertionError:
        pass
    else:
        raise AssertionError("RAM profile incorrectly claimed persistent durability")

    print("storage contracts: schema and deterministic policy fixtures passed")


if __name__ == "__main__":
    main()

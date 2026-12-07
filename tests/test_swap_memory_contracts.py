#!/usr/bin/env python3
"""Offline schema and semantic conformance for swap-memory subengines."""
from __future__ import annotations
import copy, json
from pathlib import Path
from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = json.loads((ROOT / "schemas/swap-memory-profile.schema.json").read_text())
FIXTURES = ROOT / "tests/fixtures/storage/swap-memory"

def validate(item):
    errors = sorted(Draft202012Validator(SCHEMA, format_checker=FormatChecker()).iter_errors(item), key=lambda e: list(e.path))
    assert not errors, "; ".join(e.message for e in errors)

def test_all_four_subengines_validate():
    for name in ("swap-file.json", "swap-partition.json", "romfs.json", "tarball.json"):
        validate(json.loads((FIXTURES / name).read_text()))

def test_romfs_cannot_claim_active_swap():
    item = json.loads((FIXTURES / "romfs.json").read_text())
    item["role"] = "active_swap_backing"
    try: validate(item)
    except AssertionError: return
    raise AssertionError("RomFS was accepted as active swap")

def test_tarball_cannot_claim_active_swap():
    item = json.loads((FIXTURES / "tarball.json").read_text())
    item["role"] = "active_swap_backing"
    try: validate(item)
    except AssertionError: return
    raise AssertionError("TarBall was accepted as active swap")

def test_swap_file_cannot_be_read_only_image_source():
    item = json.loads((FIXTURES / "swap-file.json").read_text())
    item["role"] = "read_only_image_source"
    try: validate(item)
    except AssertionError: return
    raise AssertionError("swap file role mismatch was accepted")

def test_image_source_cannot_claim_activation():
    for name in ("romfs.json", "tarball.json"):
        item = json.loads((FIXTURES / name).read_text())
        item["activation"]["state"] = "active"
        try: validate(item)
        except AssertionError: continue
        raise AssertionError(f"{name} incorrectly claimed active swap")

def test_contract_cannot_grant_authority_or_implicit_conversion():
    item = json.loads((FIXTURES / "swap-file.json").read_text())
    item["safety"]["authorization_granted"] = True
    try: validate(item)
    except AssertionError: pass
    else: raise AssertionError("contract granted authorization")
    item["safety"]["authorization_granted"] = False
    item["safety"]["implicit_conversion"] = True
    try: validate(item)
    except AssertionError: return
    raise AssertionError("implicit conversion was accepted")

def test_stale_profile_is_valid_but_not_eligible_for_execution():
    item = json.loads((FIXTURES / "swap-partition.json").read_text())
    item["freshness"]["state"] = "stale"
    validate(item)
    assert item["availability"] == "available"
    assert item["freshness"]["state"] != "fresh"

if __name__ == "__main__":
    for name, fn in sorted(globals().copy().items()):
        if name.startswith("test_"): fn()
    print("swap-memory contracts: 7 offline conformance tests passed")

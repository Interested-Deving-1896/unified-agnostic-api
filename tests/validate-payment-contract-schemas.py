#!/usr/bin/env python3
"""Validate all UAAPI provider/payment schemas against synthetic offline fixtures."""
import json
from pathlib import Path
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
pairs = [
    ("schemas/payments/provider-contracts.schema.json", "tests/fixtures/payments/rtr-reference-fixtures.json", True),
    ("schemas/provider-integration-contracts.schema.json", "tests/fixtures/provider-integration-fixtures.json", False),
]
for schema_path, fixture_path, is_list in pairs:
    schema = json.loads((ROOT / schema_path).read_text(encoding="utf-8"))
    fixture = json.loads((ROOT / fixture_path).read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema)
    records = fixture if is_list else [fixture]
    for record in records:
        validator.validate(record)
    print(f"validated {len(records)} fixture record(s): {schema_path}")

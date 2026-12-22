#!/usr/bin/env python3
"""Offline Draft 2020-12 schema and fixture conformance tests."""
from pathlib import Path
import json
import unittest

from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_DIR = ROOT / "schemas" / "agent-ecosystem" / "v1"
FIXTURE_DIR = ROOT / "tests" / "fixtures" / "agent-ecosystem" / "v1"
CASES = {
    "agent-manifest": "agent-manifest.schema.json",
    "run-record": "run-record.schema.json",
    "review-evidence": "review-evidence.schema.json",
    "pi-adapter-profile": "pi-adapter-profile.schema.json",
}


class AgentEcosystemSchemaTests(unittest.TestCase):
    def test_schemas_are_valid_draft_2020_12(self):
        for schema_name in CASES.values():
            with self.subTest(schema=schema_name):
                schema = json.loads((SCHEMA_DIR / schema_name).read_text())
                Draft202012Validator.check_schema(schema)

    def test_positive_fixtures_validate(self):
        for fixture_name, schema_name in CASES.items():
            with self.subTest(fixture=fixture_name):
                schema = json.loads((SCHEMA_DIR / schema_name).read_text())
                instance = json.loads((FIXTURE_DIR / f"{fixture_name}.valid.json").read_text())
                errors = list(Draft202012Validator(schema, format_checker=FormatChecker()).iter_errors(instance))
                self.assertEqual([], errors, [error.message for error in errors])

    def test_negative_fixtures_are_rejected(self):
        for fixture_name, schema_name in CASES.items():
            with self.subTest(fixture=fixture_name):
                schema = json.loads((SCHEMA_DIR / schema_name).read_text())
                instance = json.loads((FIXTURE_DIR / f"{fixture_name}.invalid.json").read_text())
                errors = list(Draft202012Validator(schema, format_checker=FormatChecker()).iter_errors(instance))
                self.assertTrue(errors, f"{fixture_name} invalid fixture unexpectedly passed")


if __name__ == "__main__":
    unittest.main(verbosity=2)

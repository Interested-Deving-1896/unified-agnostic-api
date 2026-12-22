#!/usr/bin/env python3
"""Offline conformance tests for the Pi adapter profile; no Pi code or providers run."""
from pathlib import Path
import json
import unittest

from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = ROOT / "schemas/agent-ecosystem/v1/pi-adapter-profile.schema.json"
FIXTURES = ROOT / "tests/fixtures/agent-ecosystem/v1"


class PiAdapterProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = json.loads(SCHEMA.read_text())
        Draft202012Validator.check_schema(cls.schema)
        cls.validator = Draft202012Validator(cls.schema, format_checker=FormatChecker())

    def test_safe_disabled_profile_is_valid(self):
        instance = json.loads((FIXTURES / "pi-adapter-profile.valid.json").read_text())
        self.assertEqual([], list(self.validator.iter_errors(instance)))

    def test_unsafe_profile_is_rejected(self):
        instance = json.loads((FIXTURES / "pi-adapter-profile.invalid.json").read_text())
        self.assertTrue(list(self.validator.iter_errors(instance)))

    def test_agent_execution_requires_sandbox_profile(self):
        instance = json.loads((FIXTURES / "pi-adapter-profile.valid.json").read_text())
        del instance["execution_policy"]["sandbox_profile"]
        self.assertTrue(list(self.validator.iter_errors(instance)))

    def test_enabled_execution_requires_qualification(self):
        instance = json.loads((FIXTURES / "pi-adapter-profile.valid.json").read_text())
        instance["execution_policy"]["enabled"] = True
        self.assertTrue(list(self.validator.iter_errors(instance)))


if __name__ == "__main__":
    unittest.main(verbosity=2)

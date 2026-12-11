import copy
import json
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker


ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = ROOT / "schemas" / "sogi123-resource-catalog.schema.json"
FIXTURE_PATH = ROOT / "fixtures" / "sogi123" / "bc-resource-catalog.json"


class Sogi123SchemaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        cls.fixture = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(cls.schema)
        cls.validator = Draft202012Validator(cls.schema, format_checker=FormatChecker())

    def test_initial_fixture_is_schema_valid(self):
        self.assertEqual(list(self.validator.iter_errors(self.fixture)), [])

    def test_unknown_license_remains_a_valid_unknown_state(self):
        data = copy.deepcopy(self.fixture)
        data["resources"][0]["license_status"] = "unknown"
        self.assertEqual(list(self.validator.iter_errors(data)), [])

    def test_person_level_sensitive_fields_are_rejected(self):
        data = copy.deepcopy(self.fixture)
        data["resources"][0]["gender_identity"] = "must-not-be-collected"
        self.assertTrue(list(self.validator.iter_errors(data)))

    def test_non_https_resource_urls_are_rejected(self):
        data = copy.deepcopy(self.fixture)
        data["resources"][0]["canonical_url"] = "http://example.org/resource"
        self.assertTrue(list(self.validator.iter_errors(data)))

    def test_unknown_source_states_are_rejected(self):
        data = copy.deepcopy(self.fixture)
        data["resources"][0]["source_status"] = "approved"
        self.assertTrue(list(self.validator.iter_errors(data)))


if __name__ == "__main__":
    unittest.main()

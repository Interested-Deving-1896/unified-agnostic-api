#!/usr/bin/env python3
"""Offline tests for the provider-neutral quota observation normalizer."""
import json
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "lib" / "domain"))
from quota import normalize_quota_observation


class QuotaNormalizerTests(unittest.TestCase):
    def test_github_style_resources_are_normalized(self):
        result = normalize_quota_observation(
            {"provider": "github", "resources": {
                "core": {"remaining": 120, "limit": 5000, "reset": 1700000100},
                "search": {"remaining": 0, "limit": 30, "reset": 1700000200},
            }},
            now_epoch=1700000000,
        )
        self.assertEqual(result["summary"]["health"], "low")
        self.assertEqual(result["buckets"]["core"]["used"], 4880)
        self.assertEqual(result["buckets"]["core"]["seconds_until_reset"], 100)
        self.assertEqual(result["buckets"]["search"]["health"], "exhausted")
        self.assertEqual(result["buckets"]["search"]["percent_remaining"], 0)

    def test_unknown_values_are_not_guessed(self):
        result = normalize_quota_observation({"buckets": {"core": {"remaining": "n/a"}}}, now_epoch=1)
        self.assertEqual(result["summary"]["health"], "unknown")
        self.assertIsNone(result["buckets"]["core"]["remaining"])
        self.assertIsNone(result["buckets"]["core"]["limit"])

    def test_invalid_bucket_container_fails_closed(self):
        with self.assertRaises(ValueError):
            normalize_quota_observation({"buckets": []}, now_epoch=1)

    def test_invalid_threshold_is_rejected(self):
        with self.assertRaises(ValueError):
            normalize_quota_observation({"buckets": {}}, low_threshold=-1)

    def test_extreme_reset_timestamp_does_not_crash(self):
        result = normalize_quota_observation(
            {"buckets": {"core": {"remaining": 5, "limit": 10, "reset": 10**100}}}, now_epoch=1
        )
        self.assertIsNone(result["buckets"]["core"]["reset_at"])
        self.assertEqual(result["buckets"]["core"]["seconds_until_reset"], 10**100 - 1)

    def test_engine_manifest_and_schemas_are_consistent(self):
        manifest = json.loads((ROOT / "engines/quota/manifest.json").read_text())
        input_schema = json.loads((ROOT / manifest["operations"][0]["input_schema"]).read_text())
        output_schema = json.loads((ROOT / manifest["operations"][0]["output_schema"]).read_text())
        self.assertEqual(manifest["engine_id"], "quota-observation")
        self.assertEqual(manifest["operations"][0]["access"], "read-only")
        self.assertFalse(manifest["operations"][0]["side_effects"])
        self.assertFalse(manifest["operations"][0]["approval_required"])
        self.assertIn("oneOf", input_schema)
        self.assertEqual(output_schema["properties"]["schema_version"]["const"], "1.0.0")

    def test_boolean_is_not_accepted_as_numeric_quota(self):
        result = normalize_quota_observation(
            {"buckets": {"core": {"remaining": True, "limit": 100}}}, now_epoch=1
        )
        self.assertIsNone(result["buckets"]["core"]["remaining"])
        self.assertEqual(result["buckets"]["core"]["health"], "unknown")


if __name__ == "__main__":
    unittest.main()

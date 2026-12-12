import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = json.loads((ROOT / "schemas/agnostic-recall-operation.schema.json").read_text(encoding="utf-8"))
CONTRACT = (ROOT / "docs/arre-v1-consumer-contract.md").read_text(encoding="utf-8")


class ArreV1ContractTests(unittest.TestCase):
    def test_versioned_operation_union_is_complete(self):
        refs = {item["$ref"] for item in SCHEMA["oneOf"]}
        self.assertEqual(refs, {
            "#/$defs/remember",
            "#/$defs/recall",
            "#/$defs/reconcile",
            "#/$defs/expire",
            "#/$defs/forget",
        })

    def test_each_operation_is_closed_and_versioned(self):
        for operation in ("remember", "recall", "reconcile", "expire", "forget"):
            with self.subTest(operation=operation):
                definition = SCHEMA["$defs"][operation]
                self.assertIs(definition["unevaluatedProperties"], False)
                self.assertEqual(definition["allOf"][0]["$ref"], "#/$defs/base")
                self.assertEqual(definition["allOf"][1]["properties"]["operation"]["const"], operation)
        base = SCHEMA["$defs"]["base"]
        self.assertEqual(base["properties"]["api_version"]["const"], "arre.v1")
        self.assertTrue({"api_version", "operation", "scope", "authorization"}.issubset(base["required"]))

    def test_mutations_require_explicit_consent(self):
        for operation in ("remember", "forget"):
            with self.subTest(operation=operation):
                definition = SCHEMA["$defs"][operation]["allOf"][1]
                self.assertIn("consent", definition["required"])
                self.assertIs(definition["properties"]["consent"]["const"], True)

    def test_reconcile_is_compare_and_swap_and_fail_closed(self):
        definition = SCHEMA["$defs"]["reconcile"]["allOf"][1]
        self.assertTrue({"record", "expected_revision", "conflict_policy"}.issubset(definition["required"]))
        self.assertEqual(definition["properties"]["conflict_policy"]["const"], "fail")
        self.assertEqual(definition["properties"]["expected_revision"]["type"], "integer")
        self.assertEqual(definition["properties"]["expected_revision"]["minimum"], 1)

    def test_expiry_requires_explicit_timezone_aware_cutoff(self):
        definition = SCHEMA["$defs"]["expire"]["allOf"][1]
        self.assertIn("as_of", definition["required"])
        self.assertEqual(definition["properties"]["as_of"]["format"], "date-time")
        self.assertIs(definition["properties"]["dry_run"]["default"], True)

    def test_versioned_record_metadata_is_complete_and_typed(self):
        record = json.loads((ROOT / "schemas/agnostic-recall-record.schema.json").read_text(encoding="utf-8"))
        self.assertEqual(record["properties"]["schema_version"]["const"], "arre.record.v1")
        required_v1 = set(record["allOf"][0]["then"]["required"])
        self.assertTrue({"revision", "owner", "scope_dimensions", "retention", "lifecycle", "references", "quality"}.issubset(required_v1))
        self.assertIn("confidence", record["properties"]["quality"]["properties"])
        self.assertEqual(record["properties"]["lifecycle"]["enum"], ["active", "expired", "forgotten"])

    def test_contract_documents_unsupported_capabilities_and_tombstones(self):
        self.assertIn("capability_unsupported", CONTRACT)
        self.assertIn("backend_incomplete", CONTRACT)
        self.assertIn("authoritative tombstone journal", CONTRACT)
        self.assertIn("POSIX `fcntl.flock` sidecar lock", CONTRACT)
        self.assertIn("not distributed atomic-CAS", CONTRACT)
        self.assertIn("Expired versioned records cannot be reconciled back to active", CONTRACT)
        self.assertIn("Tombstones are local only", CONTRACT)


if __name__ == "__main__":
    unittest.main()



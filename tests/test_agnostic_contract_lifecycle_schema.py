import json
import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
SCHEMA_PATH = ROOT / "contracts" / "agnostic-contract-lifecycle.schema.json"


class ContractLifecycleSchemaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))

    def test_schema_is_versioned_and_has_four_record_kinds(self):
        self.assertEqual(self.schema["$schema"], "https://json-schema.org/draft/2020-12/schema")
        self.assertEqual(self.schema["$id"], "urn:uaapi:agnostic-contract-lifecycle:1.0.0")
        self.assertEqual(
            {entry["$ref"].rsplit("/", 1)[-1] for entry in self.schema["oneOf"]},
            {"contract", "contracting", "contracted", "contractor"},
        )

    def test_each_record_kind_is_closed_and_has_shared_base(self):
        for kind in ("contract", "contracting", "contracted", "contractor"):
            with self.subTest(kind=kind):
                parts = self.schema["$defs"][kind]["allOf"]
                self.assertEqual(parts[0]["$ref"], "#/$defs/base")
                self.assertFalse(parts[1].get("additionalProperties", False))
                self.assertFalse(parts[1].get("unevaluatedProperties", True))
                self.assertEqual(parts[1]["properties"]["kind"]["const"], kind)

    def test_base_identity_and_provenance_are_required(self):
        required = set(self.schema["$defs"]["base"]["required"])
        self.assertTrue(
            {"schema_version", "record_id", "revision", "scope", "created_at", "provenance"}
            <= required
        )

    def test_acceptance_and_fulfillment_are_not_implicit_schema_claims(self):
        contracting = self.schema["$defs"]["contracting"]["allOf"][1]
        contracted = self.schema["$defs"]["contracted"]["allOf"][1]
        self.assertIn("required_acceptors", contracting["required"])
        self.assertIn("decisions", contracting["required"])
        self.assertIn("accepted_revision", contracted["required"])
        self.assertIn("obligations", contracted["required"])

    def test_evidence_requires_digest_issuer_time_and_verification_state(self):
        evidence = self.schema["$defs"]["evidenceRef"]
        self.assertTrue(
            {"evidence_id", "sha256", "issuer", "observed_at", "verification"}
            <= set(evidence["required"])
        )

    def test_contract_is_not_an_authorization_record(self):
        self.assertIn("does not grant platform authorization", self.schema["description"])


if __name__ == "__main__":
    unittest.main()

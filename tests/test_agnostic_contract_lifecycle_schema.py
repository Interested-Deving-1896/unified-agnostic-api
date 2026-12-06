import json
import pathlib
import unittest

from lib.agnostic_contract_lifecycle import validate_lifecycle


ROOT = pathlib.Path(__file__).resolve().parents[1]
SCHEMA_PATH = ROOT / "contracts" / "agnostic-contract-lifecycle.schema.json"
DIGEST = "a" * 64
STAMP = "2026-12-06T12:00:00Z"


def evidence(evidence_id="ev-1"):
    return {
        "evidence_id": evidence_id,
        "sha256": DIGEST,
        "issuer": "fixture-issuer",
        "observed_at": STAMP,
        "verification": "verified",
    }


def fixture():
    base = {
        "schema_version": "1.0.0",
        "revision": 1,
        "scope": "tenant:fixture",
        "created_at": STAMP,
        "provenance": {"source": "offline-fixture", "sha256": DIGEST},
    }
    contract = {
        **base, "kind": "contract", "record_id": "record-contract", "contract_id": "contract-1",
        "title": "Fixture agreement", "status": "published",
        "parties": [
            {"subject_id": "party-a", "role": "provider", "scope": "tenant:fixture"},
            {"subject_id": "party-b", "role": "contractor", "scope": "tenant:fixture"},
        ],
        "terms": ["Fixture-only terms"],
        "obligations": [{
            "obligation_id": "obligation-1", "owner_subject_id": "party-b",
            "description": "Provide fixture evidence", "acceptance_rule": "Verified evidence required",
            "status": "proposed",
        }],
    }
    contracting = {
        **base, "kind": "contracting", "record_id": "record-contracting",
        "contract_id": "contract-1", "proposal_id": "proposal-1", "contract_revision": 1,
        "status": "accepted", "required_acceptors": ["party-a", "party-b"],
        "decisions": [
            {"subject_id": "party-a", "decision": "accept", "decided_at": STAMP, "evidence": evidence("decision-a")},
            {"subject_id": "party-b", "decision": "accept", "decided_at": STAMP, "evidence": evidence("decision-b")},
        ],
    }
    contracted = {
        **base, "kind": "contracted", "record_id": "record-contracted",
        "contract_id": "contract-1", "proposal_id": "proposal-1", "accepted_revision": 1,
        "status": "active",
        "obligations": [{
            "obligation_id": "obligation-1", "owner_subject_id": "party-b",
            "description": "Provide fixture evidence", "acceptance_rule": "Verified evidence required",
            "status": "satisfied", "evidence": [evidence("obligation-evidence")],
        }],
        "events": [],
    }
    contractor = {
        **base, "kind": "contractor", "record_id": "record-contractor",
        "subject_id": "party-b", "display_name": "Fixture Contractor",
        "capabilities": ["fixture-evidence"], "status": "verified",
        "identity_evidence": evidence("identity-evidence"),
        "assignments": [{
            "contract_id": "contract-1", "obligation_id": "obligation-1", "status": "completed",
            "qualification_evidence": [evidence("qualification-evidence")],
        }],
    }
    return [contract, contracting, contracted, contractor]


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

    def test_evidence_requires_digest_issuer_time_and_verification_state(self):
        evidence_schema = self.schema["$defs"]["evidenceRef"]
        self.assertTrue(
            {"evidence_id", "sha256", "issuer", "observed_at", "verification"}
            <= set(evidence_schema["required"])
        )

    def test_valid_offline_lifecycle_fixture(self):
        result = validate_lifecycle(fixture())
        self.assertTrue(result["valid"], result["errors"])

    def test_implicit_acceptance_is_rejected(self):
        records = fixture()
        records[1]["decisions"].pop()
        result = validate_lifecycle(records)
        self.assertFalse(result["valid"])
        self.assertTrue(any("explicit acceptance" in error for error in result["errors"]))

    def test_fulfillment_without_verified_evidence_is_rejected(self):
        records = fixture()
        records[2]["status"] = "fulfilled"
        records[2]["obligations"][0]["evidence"] = []
        result = validate_lifecycle(records)
        self.assertFalse(result["valid"])
        self.assertTrue(any("verified evidence" in error for error in result["errors"]))

    def test_cross_scope_party_is_rejected(self):
        records = fixture()
        records[0]["parties"][1]["scope"] = "tenant:other"
        result = validate_lifecycle(records)
        self.assertFalse(result["valid"])
        self.assertTrue(any("crosses the contract scope" in error for error in result["errors"]))

    def test_unverified_contractor_cannot_claim_verified_status(self):
        records = fixture()
        records[3]["identity_evidence"]["verification"] = "unverified"
        result = validate_lifecycle(records)
        self.assertFalse(result["valid"])
        self.assertTrue(any("verified contractor lacks verified identity evidence" in error for error in result["errors"]))


if __name__ == "__main__":
    unittest.main()

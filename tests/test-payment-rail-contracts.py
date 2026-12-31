#!/usr/bin/env python3
"""Offline tests for the provider-neutral RTR reference contracts."""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = json.loads((ROOT / "schemas/payments/provider-contracts.schema.json").read_text())
FIXTURES = json.loads((ROOT / "tests/fixtures/payments/rtr-reference-fixtures.json").read_text())

class PaymentRailContractTests(unittest.TestCase):
    def test_schema_is_draft_2020_12_and_has_four_contracts(self):
        self.assertEqual(SCHEMA["$schema"], "https://json-schema.org/draft/2020-12/schema")
        self.assertEqual(set(SCHEMA["$defs"]), {"source", "railProfile", "participantProfile", "transferCapability", "providerChannel"})

    def test_fixture_contract_types_and_versions(self):
        expected = {"payments.rail-profile.v1", "payments.participant-profile.v1",
                    "payments.transfer-capability.v1", "payments.provider-channel.v1"}
        self.assertEqual({item["contract_type"] for item in FIXTURES}, expected)
        self.assertTrue(all(item["schema_version"] == "1.0.0" for item in FIXTURES))

    def test_koho_participant_is_indirect_and_not_an_api_claim(self):
        participant = next(x for x in FIXTURES if x["contract_type"] == "payments.participant-profile.v1")
        channel = next(x for x in FIXTURES if x["contract_type"] == "payments.provider-channel.v1")
        self.assertEqual(participant["settlement_role"], "indirect_settlement_participant")
        self.assertEqual(participant["institution_number"], "706")
        self.assertEqual(channel["channel_kind"], "consumer_app")
        self.assertIn("initiate_transfer", channel["denied_operations"])
        self.assertNotIn("initiate_transfer", channel["permitted_operations"])

    def test_fixture_contains_no_customer_or_secret_fields(self):
        forbidden = {"account_number", "transit_number", "balance", "transaction_id",
                     "credential", "access_token", "customer_id", "email"}
        def walk(value):
            if isinstance(value, dict):
                for key, child in value.items():
                    self.assertNotIn(key.lower(), forbidden)
                    walk(child)
            elif isinstance(value, list):
                for child in value:
                    walk(child)
        walk(FIXTURES)

    def test_transfer_capability_preserves_unknown_limits_and_irreversibility(self):
        cap = next(x for x in FIXTURES if x["contract_type"] == "payments.transfer-capability.v1")
        rail = next(x for x in FIXTURES if x["contract_type"] == "payments.rail-profile.v1")
        self.assertEqual(cap["limits_state"], "unknown")
        self.assertIsNone(cap["maximum_amount"])
        self.assertEqual(rail["transfer_properties"]["reversibility"], "irrevocable_after_submission")

if __name__ == "__main__":
    unittest.main()

#!/usr/bin/env python3
"""Offline tests for business, affiliate, fiscal-host, exchange and storage profiles."""
import json
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
SCHEMA=json.loads((ROOT/"schemas/provider-integration-contracts.schema.json").read_text())
FIXTURES=json.loads((ROOT/"tests/fixtures/provider-integration-fixtures.json").read_text())

class ProviderIntegrationContractTests(unittest.TestCase):
    def test_schema_defines_all_provider_families(self):
        self.assertEqual(set(SCHEMA["$defs"]),{"source","businessProvider","affiliateProgram","fiscalHost","exchangeCapability","storageProvider"})
    def test_fixtures_cover_each_provider_family(self):
        kinds={x["contract_type"] for x in FIXTURES}
        self.assertTrue({"business.provider-profile.v1","affiliate.program-profile.v1","fiscal-host.profile.v1","exchange.capability-profile.v1","storage.provider-profile.v1"}.issubset(kinds))
    def test_ownr_and_affiliate_terms_are_not_overclaimed(self):
        ownr=next(x for x in FIXTURES if x["contract_type"]=="business.provider-profile.v1")
        affiliate=next(x for x in FIXTURES if x["contract_type"]=="affiliate.program-profile.v1")
        self.assertFalse(ownr["legal_advice_provided"])
        self.assertFalse(affiliate["commercial_terms_verified"])
        self.assertEqual(affiliate["terms_status"],"unknown")
    def test_platform_and_fiscal_host_are_distinct(self):
        records=[x for x in FIXTURES if x["contract_type"]=="fiscal-host.profile.v1"]
        self.assertEqual({x["entity_kind"] for x in records},{"platform","fiscal_host"})
        self.assertTrue(all(x["funds_operations_enabled"] is False for x in records))
    def test_exchange_mutations_and_credentials_remain_disabled(self):
        exchange=next(x for x in FIXTURES if x["contract_type"]=="exchange.capability-profile.v1")
        self.assertFalse(exchange["credentials_enabled"])
        self.assertEqual(exchange["api_status"],"historical_documentation_only")
        self.assertEqual(set(exchange["denied_write_operations"]),{"place_order","cancel_order","deposit","withdraw","transfer_funds"})
    def test_storage_publication_and_paid_deals_remain_disabled(self):
        for item in FIXTURES:
            if item["contract_type"]=="storage.provider-profile.v1":
                self.assertFalse(item["publication_enabled"])
                self.assertFalse(item["paid_deal_enabled"])
    def test_fixture_excludes_personal_and_secret_fields(self):
        forbidden={"account_number","transit_number","balance","transaction_id","credential","access_token","customer_id","email"}
        def walk(v):
            if isinstance(v,dict):
                for k,x in v.items():
                    self.assertNotIn(k.lower(),forbidden); walk(x)
            elif isinstance(v,list):
                for x in v: walk(x)
        walk(FIXTURES)

if __name__=="__main__":
    unittest.main()

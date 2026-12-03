#!/usr/bin/env python3
"""Offline tests for endpoint descriptors and explicit authorization."""
import json, pathlib, sys, unittest
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "lib" / "domain"))
from endpoints import validate_endpoint, normalize_endpoint_catalog
from authorization import evaluate_authorization

ENDPOINT = {"endpoint_id":"workflow-read","version":"1.0.0","method":"GET","path":"/api/workflows/{name}","state":"active","exposure":"internal","auth":{"required":True,"policy_ref":"workflow-read-policy"}}
POLICY = {"policy_id":"workflow-read-policy","version":"1.0.0","default_effect":"deny","rules":[
 {"effect":"allow","subject":"ci-bot","action":"workflow:read","resource":"repo/workflows","required_scopes":["workflow:read"],"required_roles":["reader"],"mfa_required":False,"approval_required":False}
]}
REQUEST = {"tenant_id":"tenant-a","identity":{"authenticated":True,"assurance":"verified","tenant_id":"tenant-a","principal":"ci-bot","scopes":["workflow:read"],"roles":["reader"],"mfa_verified":False},"action":"workflow:read","resource":"repo/workflows","approval_granted":False}

class EndpointTests(unittest.TestCase):
 def test_valid_active_endpoint_requires_policy(self):
  self.assertFalse(validate_endpoint(ENDPOINT)["dispatch_enabled"])
 def test_active_endpoint_without_auth_is_rejected(self):
  value={**ENDPOINT,"auth":{"required":False,"policy_ref":None}}
  with self.assertRaises(ValueError): validate_endpoint(value)
 def test_path_traversal_and_query_are_rejected(self):
  for path in ("/api/../admin","/api/x?debug=1","//host/path","/api/%2fadmin"):
   with self.subTest(path=path), self.assertRaises(ValueError): validate_endpoint({**ENDPOINT,"path":path})
 def test_unknown_fields_are_rejected(self):
  with self.assertRaises(ValueError): validate_endpoint({**ENDPOINT,"handler":"shell"})
 def test_duplicate_catalog_entries_are_rejected(self):
  with self.assertRaises(ValueError): normalize_endpoint_catalog([ENDPOINT,ENDPOINT])
 def test_catalog_is_deterministically_sorted(self):
  other={**ENDPOINT,"endpoint_id":"z-workflow"}
  self.assertEqual(normalize_endpoint_catalog([other,ENDPOINT])["endpoints"][0]["endpoint_id"],"workflow-read")

class AuthorizationTests(unittest.TestCase):
 def test_explicit_verified_allow(self):
  self.assertEqual(evaluate_authorization(POLICY,REQUEST)["reason"],"explicit_allow")
 def test_default_deny(self):
  self.assertEqual(evaluate_authorization({**POLICY,"rules":[]},REQUEST)["reason"],"default_deny")
 def test_explicit_deny_overrides_allow(self):
  deny={"effect":"deny","subject":"ci-bot","action":"workflow:read","resource":"repo/workflows","required_scopes":[],"required_roles":[],"mfa_required":False,"approval_required":False}
  self.assertEqual(evaluate_authorization({**POLICY,"rules":[POLICY["rules"][0],deny]},REQUEST)["reason"],"explicit_deny")
 def test_cross_tenant_identity_is_denied(self):
  value={**REQUEST,"tenant_id":"tenant-b"}
  self.assertEqual(evaluate_authorization(POLICY,value)["reason"],"tenant_mismatch")
 def test_missing_tenant_binding_is_rejected(self):
  value={k:v for k,v in REQUEST.items() if k!="tenant_id"}
  with self.assertRaises(ValueError): evaluate_authorization(POLICY,value)
 def test_unverified_identity_is_denied(self):
  value={**REQUEST,"identity":{**REQUEST["identity"],"assurance":"unverified"}}
  self.assertEqual(evaluate_authorization(POLICY,value)["reason"],"identity_not_verified")
 def test_missing_scope_role_mfa_and_approval_are_denied(self):
  rule={**POLICY["rules"][0],"mfa_required":True,"approval_required":True}
  policy={**POLICY,"rules":[rule]}
  self.assertEqual(evaluate_authorization(policy,REQUEST)["reason"],"default_deny")
 def test_unknown_rule_fields_are_rejected(self):
  rule={**POLICY["rules"][0],"wildcard":True}
  with self.assertRaises(ValueError): evaluate_authorization({**POLICY,"rules":[rule]},REQUEST)
 def test_manifest_contract_links(self):
  for name in ("endpoints","authorization"):
   manifest=json.loads((ROOT/f"engines/{name}/manifest.json").read_text())
   self.assertEqual(manifest["lifecycle"],"preview")
   self.assertTrue(all(op["access"]=="read-only" and not op["side_effects"] for op in manifest["operations"]))

 def test_contract_schemas_parse_and_are_strict(self):
  for name in ("endpoint-catalog.schema.json", "authorization-request.schema.json", "authorization-decision.schema.json"):
   schema = json.loads((ROOT / "contracts" / name).read_text())
   self.assertFalse(schema.get("additionalProperties", True))
  endpoint_schema = json.loads((ROOT / "contracts/endpoint-catalog.schema.json").read_text())
  self.assertIn("allOf", endpoint_schema["$defs"]["endpoint"])

if __name__ == "__main__": unittest.main()

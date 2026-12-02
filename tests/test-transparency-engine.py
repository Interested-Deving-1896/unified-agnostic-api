#!/usr/bin/env python3
"""Offline tests for the Auditable Open Public Transparency Engine."""
import copy
import json
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "lib" / "domain"))
from transparency import normalize_transparency_event, verify_record_digest


def event(disclosure="public"):
    return {
        "event_id": "run:123",
        "occurred_at": "2026-12-02T16:00:00Z",
        "event_type": "workflow.completed",
        "actor": {"type": "automation", "ref": "internal-actor-42", "public_ref": "automation-bot", "email": "private@example.invalid"},
        "scope": {"type": "repository", "ref": "owner/project", "private_note": "do-not-disclose"},
        "outcome": "success",
        "source_ref": "https://github.com/owner/project/actions/runs/123",
        "disclosure": disclosure,
        "secret_payload": "must-not-appear",
        "token": "never-serialize",
    }


class TransparencyEngineTests(unittest.TestCase):
    def test_public_projection_is_allowlisted_and_digest_verifies(self):
        result = normalize_transparency_event(event())
        self.assertTrue(result["publicly_disclosable"])
        self.assertNotIn("secret_payload", json.dumps(result["public_projection"]))
        self.assertNotIn("token", json.dumps(result["public_projection"]))
        self.assertNotIn("internal-actor-42", json.dumps(result["public_projection"]))
        self.assertEqual(result["public_projection"]["actor_public_ref"], "automation-bot")
        self.assertTrue(verify_record_digest(result))
        self.assertEqual(result["withheld_input_fields"], ["actor.email", "scope.private_note", "secret_payload", "token"])

    def test_public_projection_omits_actor_without_explicit_public_alias(self):
        value = event()
        del value["actor"]["public_ref"]
        result = normalize_transparency_event(value)
        self.assertTrue(result["publicly_disclosable"])
        self.assertNotIn("actor_public_ref", result["public_projection"])
        self.assertNotIn("internal-actor-42", json.dumps(result["public_projection"]))
        self.assertTrue(verify_record_digest(result))

    def test_restricted_records_have_no_public_projection(self):
        result = normalize_transparency_event(event("restricted"))
        self.assertFalse(result["publicly_disclosable"])
        self.assertIsNone(result["public_projection"])
        self.assertTrue(verify_record_digest(result))

    def test_digest_detects_tampering(self):
        result = normalize_transparency_event(event())
        altered = copy.deepcopy(result)
        altered["outcome"] = "failed"
        self.assertFalse(verify_record_digest(altered))

    def test_digest_verification_detects_public_projection_tampering(self):
        result = normalize_transparency_event(event())
        result["public_projection"]["outcome"] = "forged"
        self.assertFalse(verify_record_digest(result))

    def test_withheld_field_manifest_is_digest_protected(self):
        result = normalize_transparency_event(event())
        result["withheld_input_fields"] = []
        self.assertFalse(verify_record_digest(result))

    def test_previous_digest_must_be_sha256(self):
        value = event()
        value["previous_digest"] = "not-a-digest"
        with self.assertRaises(ValueError):
            normalize_transparency_event(value)

    def test_missing_disclosure_fails_closed(self):
        value = event()
        del value["disclosure"]
        with self.assertRaises(ValueError):
            normalize_transparency_event(value)

    def test_unrecognized_disclosure_fails_closed(self):
        with self.assertRaises(ValueError):
            normalize_transparency_event(event("publish-everything"))

    def test_manifest_is_read_only_and_schema_references_exist(self):
        manifest = json.loads((ROOT / "engines/transparency/manifest.json").read_text())
        self.assertEqual(manifest["engine_id"], "auditable-open-public-transparency")
        for operation in manifest["operations"]:
            self.assertEqual(operation["access"], "read-only")
            self.assertFalse(operation["side_effects"])
            self.assertFalse(operation["approval_required"])
            self.assertTrue((ROOT / operation["input_schema"]).is_file())
            self.assertTrue((ROOT / operation["output_schema"]).is_file())


if __name__ == "__main__":
    unittest.main()

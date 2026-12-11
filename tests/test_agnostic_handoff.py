import hashlib
import json
import subprocess
import tempfile
import unittest
import jsonschema
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from scripts.agnostic_handoff import HandoffError, validate_envelope, verify_artifact

def sample():
    payload = b"handoff test payload"
    return {
        "schema_id": "org.openos.agnostic-handoff", "schema_version": "1.0.0",
        "handoff_id": str(uuid.uuid4()), "direction": "push",
        "sender": {"system": "FSA", "engine": "producer", "provider": None},
        "recipient": {"system": "BDFS", "engine": "consumer", "provider": None},
        "artifact": {"name": "fixture.bin", "media_type": "application/octet-stream",
                     "size_bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest(), "locator": "fixture://local/test"},
        "provenance": {"source_revision": "abc123", "created_by": "unit-test"},
        "authorization": {"decision": "approved", "policy_ref": "test-policy", "approval_ref": "approval-1"},
        "requirements": {"architecture": "x86_64", "os_family": "linux", "capabilities": ["artifact.read"]},
        "state": "pending", "created_at": datetime.now(timezone.utc).isoformat(),
        "expires_at": (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat()
    }

class HandoffContractTests(unittest.TestCase):
    def test_valid_contract(self):
        self.assertEqual(validate_envelope(sample(), True)["schema_version"], "1.0.0")
    def test_canonical_json_schema_accepts_fixture(self):
        schema = json.loads((Path(__file__).resolve().parents[1] / "schemas/agnostic-handoff/v1/handoff.schema.json").read_text())
        jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(sample())
    def test_canonical_json_schema_rejects_unknown_fields(self):
        schema = json.loads((Path(__file__).resolve().parents[1] / "schemas/agnostic-handoff/v1/handoff.schema.json").read_text())
        obj = sample(); obj["unexpected"] = True
        self.assertFalse(jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).is_valid(obj))
    def test_missing_digest_rejected(self):
        obj = sample(); del obj["artifact"]["sha256"]
        with self.assertRaises(HandoffError): validate_envelope(obj)
    def test_malformed_digest_rejected(self):
        obj = sample(); obj["artifact"]["sha256"] = "bad"
        with self.assertRaises(HandoffError): validate_envelope(obj)
    def test_unsupported_version_rejected(self):
        obj = sample(); obj["schema_version"] = "2.0.0"
        with self.assertRaises(HandoffError): validate_envelope(obj)
    def test_expired_handoff_rejected(self):
        obj = sample(); obj["expires_at"] = (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat()
        with self.assertRaises(HandoffError): validate_envelope(obj)
    def test_denied_authorization_rejected(self):
        obj = sample(); obj["authorization"]["decision"] = "denied"
        with self.assertRaises(HandoffError): validate_envelope(obj)
    def test_read_only_cannot_satisfy_mutation_approval(self):
        obj = sample(); obj["authorization"]["decision"] = "read-only"
        with self.assertRaises(HandoffError): validate_envelope(obj, True)
    def test_secret_field_rejected(self):
        obj = sample(); obj["artifact"]["access_token"] = "do-not-store"
        with self.assertRaises(HandoffError): validate_envelope(obj)
    def test_unknown_field_rejected(self):
        obj = sample(); obj["extra"] = True
        with self.assertRaises(HandoffError): validate_envelope(obj)
    def test_artifact_digest_and_size_verified(self):
        obj = sample()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "fixture.bin"; path.write_bytes(b"handoff test payload")
            self.assertEqual(verify_artifact(obj, path)["sha256"], obj["artifact"]["sha256"])
    def test_cli_validate_entrypoint(self):
        with tempfile.TemporaryDirectory() as tmp:
            envelope_path = Path(tmp) / "handoff.json"
            envelope_path.write_text(json.dumps(sample()), encoding="utf-8")
            cli = Path(__file__).resolve().parents[1] / "cli/uaa.sh"
            result = subprocess.run(["bash", str(cli), "handoff", "validate", "--envelope", str(envelope_path), "--require-approved"],
                                    capture_output=True, text=True, check=False)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('"valid": true', result.stdout)

    def test_artifact_size_mismatch_rejected(self):
        obj = sample()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "fixture.bin"; path.write_bytes(b"wrong")
            with self.assertRaises(HandoffError): verify_artifact(obj, path)

if __name__ == "__main__":
    unittest.main()

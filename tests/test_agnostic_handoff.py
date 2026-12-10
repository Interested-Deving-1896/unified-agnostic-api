import hashlib
import json
import tempfile
import unittest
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
    def test_artifact_size_mismatch_rejected(self):
        obj = sample()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "fixture.bin"; path.write_bytes(b"wrong")
            with self.assertRaises(HandoffError): verify_artifact(obj, path)

if __name__ == "__main__":
    unittest.main()

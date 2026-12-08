#!/usr/bin/env python3
"""Adversarial offline tests for UAAPI's FSA verifier-to-writer handoff.

All verifiers and writers are local fakes. These tests do not exercise a live
provider or claim that every production writer in the repository is covered.
"""
import datetime as dt
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
VERIFY = ROOT / "scripts" / "verify-route-authorization.py"


class FsaWriterBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.fake = Path(self.tmp.name) / "fake-fsa-verifier.py"
        self.fake.write_text(
            "#!/usr/bin/env python3\n"
            "import json,os,sys\n"
            "r=json.load(sys.stdin)\n"
            "mode=os.environ.get('FAKE_FSA_MODE','allow')\n"
            "if mode == 'malformed': print('not-json'); sys.exit(0)\n"
            "result={'schema_version':'1.0.0','authority_issue':1011,'authorized': mode == 'allow',"
            "'decision_ref':r['decision_ref'],'operation_id':r['operation_id'],"
            "'input_digest':r['input_digest'],'expires_at':r['expires_at'],'policy_revision':'fixture-r1'}\n"
            "if mode == 'wrong-operation': result['operation_id']='different-operation'\n"
            "if mode == 'wrong-digest': result['input_digest']='sha256:'+'0'*64\n"
            "if mode == 'wrong-expiry': result['expires_at']='2000-01-01T00:00:00Z'\n"
            "print(json.dumps(result))\n",
            encoding="utf-8",
        )
        self.fake.chmod(0o755)
        future = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(minutes=5)).isoformat()
        self.env = os.environ.copy()
        self.env.update({
            "UAA_AUTHZ_VERIFIER": str(self.fake),
            "HTTP_X_CALLER_ID": "asserted-fixture-actor",
            "HTTP_X_TENANT_ID": "asserted-fixture-tenant",
            "HTTP_X_FSA_SCOPE": "fixture:write",
            "UAA_ROUTE_PATH": "/api/test/write",
            "UAA_ROUTE_METHOD": "POST",
            "HTTP_X_FSA_PRECONDITIONS": "{}",
            "HTTP_X_FSA_EXPIRES_AT": future,
            "HTTP_X_OPERATION_ID": "fixture-operation-1",
            "HTTP_X_FSA_DECISION_REF": "fixture-decision-1",
        })

    def tearDown(self):
        self.tmp.cleanup()

    def invoke(self, mode="allow", body=None):
        fake_source = (
            "#!/usr/bin/env python3\n"
            "import json,sys\n"
            "r=json.load(sys.stdin)\n"
            "mode=" + json.dumps(mode) + "\n"
            "if mode == 'malformed': print('not-json'); sys.exit(0)\n"
            "result={'schema_version':'1.0.0','authority_issue':1011,'authorized': mode == 'allow',"
            "'decision_ref':r['decision_ref'],'operation_id':r['operation_id'],"
            "'input_digest':r['input_digest'],'expires_at':r['expires_at'],'policy_revision':'fixture-r1'}\n"
            "if mode == 'wrong-operation': result['operation_id']='different-operation'\n"
            "if mode == 'wrong-digest': result['input_digest']='sha256:'+'0'*64\n"
            "if mode == 'wrong-expiry': result['expires_at']='2000-01-01T00:00:00Z'\n"
            "print(json.dumps(result))\n"
        )
        self.fake.write_text(fake_source, encoding="utf-8")
        self.fake.chmod(0o755)
        env = self.env.copy()
        payload = body if body is not None else {"value": "fixture"}
        return subprocess.run(
            [sys.executable, str(VERIFY), "--target", "fixture://resource/1",
             "--mutation-class", "resource.write"],
            input=json.dumps(payload), text=True, capture_output=True,
            env=env, check=False, timeout=8,
        )

    def guarded_writer(self, mode):
        writes = []
        result = self.invoke(mode)
        if result.returncode == 0:
            writes.append("fake-writer-invoked")
        return result, writes

    def test_allow_requires_exact_fake_fsa_result(self):
        result, writes = self.guarded_writer("allow")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(writes, ["fake-writer-invoked"])

    def test_explicit_fsa_denial_never_reaches_writer(self):
        result, writes = self.guarded_writer("deny")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(writes, [])

    def test_malformed_verifier_output_never_reaches_writer(self):
        result, writes = self.guarded_writer("malformed")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(writes, [])

    def test_operation_mismatch_never_reaches_writer(self):
        result, writes = self.guarded_writer("wrong-operation")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(writes, [])

    def test_digest_mismatch_never_reaches_writer(self):
        result, writes = self.guarded_writer("wrong-digest")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(writes, [])

    def test_expiry_mismatch_never_reaches_writer(self):
        result, writes = self.guarded_writer("wrong-expiry")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(writes, [])

    def test_missing_trusted_verifier_never_reaches_writer(self):
        env = self.env.copy()
        env.pop("UAA_AUTHZ_VERIFIER")
        result = subprocess.run(
            [sys.executable, str(VERIFY), "--target", "fixture://resource/1",
             "--mutation-class", "resource.write"],
            input=json.dumps({"value": "fixture"}), text=True,
            capture_output=True, env=env, check=False,
        )
        writes = ["fake-writer-invoked"] if result.returncode == 0 else []
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(writes, [])

    def test_body_change_changes_digest(self):
        first = self.invoke(body={"value": "one"})
        second = self.invoke(body={"value": "two"})
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertNotEqual(json.loads(first.stdout)["input_digest"],
                            json.loads(second.stdout)["input_digest"])


if __name__ == "__main__":
    unittest.main()

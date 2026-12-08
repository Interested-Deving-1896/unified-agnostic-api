#!/usr/bin/env python3
"""Adversarial offline tests for the actual UAAPI verifier-to-writer handoff.

The harness invokes the verifier and then a marker-writing fake writer only
when verification succeeds. No live provider or network client is involved.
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
        self.directory = Path(self.tmp.name)
        self.fake = self.directory / "fake-fsa-verifier.py"
        self.writer = self.directory / "fake-writer.py"
        self.harness = self.directory / "guarded-handoff.py"
        self.marker = self.directory / "writer-invoked"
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
            "FAKE_WRITER_MARKER": str(self.marker),
        })
        self.writer.write_text(
            "import os\nfrom pathlib import Path\n"
            "Path(os.environ['FAKE_WRITER_MARKER']).write_text('invoked')\n",
            encoding="utf-8",
        )
        self.harness.write_text(
            "import subprocess, sys\n"
            "verifier = subprocess.run([sys.executable, sys.argv[1], "
            "'--target', 'fixture://resource/1', '--mutation-class', "
            "'resource.write'], input=sys.stdin.read(), text=True, "
            "capture_output=True, env=__import__('os').environ.copy())\n"
            "sys.stdout.write(verifier.stdout)\n"
            "sys.stderr.write(verifier.stderr)\n"
            "if verifier.returncode != 0: raise SystemExit(verifier.returncode)\n"
            "writer = subprocess.run([sys.executable, sys.argv[2]], "
            "env=__import__('os').environ.copy())\n"
            "raise SystemExit(writer.returncode)\n",
            encoding="utf-8",
        )
        self.write_fake_verifier("allow")

    def tearDown(self):
        self.tmp.cleanup()

    def write_fake_verifier(self, mode):
        source = (
            "#!/usr/bin/env python3\\n"
            "import json,sys\nr=json.load(sys.stdin)\n"
            f"mode={json.dumps(mode)}\n"
            "if mode == 'malformed': print('not-json'); raise SystemExit(0)\n"
            "result={'schema_version':'1.0.0','authority_issue':1011,"
            "'authorized': mode == 'allow','decision_ref':r['decision_ref'],"
            "'operation_id':r['operation_id'],'input_digest':r['input_digest'],"
            "'expires_at':r['expires_at'],'policy_revision':'fixture-r1'}\n"
            "if mode == 'wrong-operation': result['operation_id']='different-operation'\n"
            "if mode == 'wrong-digest': result['input_digest']='sha256:'+'0'*64\n"
            "if mode == 'wrong-expiry': result['expires_at']='2000-01-01T00:00:00Z'\n"
            "print(json.dumps(result))\n"
        )
        self.fake.write_text(source, encoding="utf-8")
        self.fake.chmod(0o755)

    def invoke_handoff(self, mode="allow", body=None, verifier_present=True):
        self.write_fake_verifier(mode)
        env = self.env.copy()
        if not verifier_present:
            env.pop("UAA_AUTHZ_VERIFIER", None)
        payload = body if body is not None else {"value": "fixture"}
        return subprocess.run(
            [sys.executable, str(self.harness), str(VERIFY), str(self.writer)],
            input=json.dumps(payload), text=True, capture_output=True,
            env=env, check=False, timeout=8,
        )

    def assert_writer_not_called(self, mode, **kwargs):
        result = self.invoke_handoff(mode, **kwargs)
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertFalse(self.marker.exists(), "writer ran after denied verification")

    def test_allow_reaches_the_fake_writer_only_after_verification(self):
        result = self.invoke_handoff("allow")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(self.marker.exists())
        self.assertEqual(self.marker.read_text(), "invoked")

    def test_explicit_fsa_denial_never_reaches_writer(self):
        self.assert_writer_not_called("deny")

    def test_malformed_verifier_output_never_reaches_writer(self):
        self.assert_writer_not_called("malformed")

    def test_operation_mismatch_never_reaches_writer(self):
        self.assert_writer_not_called("wrong-operation")

    def test_digest_mismatch_never_reaches_writer(self):
        self.assert_writer_not_called("wrong-digest")

    def test_expiry_mismatch_never_reaches_writer(self):
        self.assert_writer_not_called("wrong-expiry")

    def test_missing_trusted_verifier_never_reaches_writer(self):
        self.assert_writer_not_called("allow", verifier_present=False)

    def test_body_change_changes_digest(self):
        first = self.invoke_handoff(body={"value": "one"})
        first_digest = json.loads(first.stdout)["input_digest"]
        self.marker.unlink()
        second = self.invoke_handoff(body={"value": "two"})
        second_digest = json.loads(second.stdout)["input_digest"]
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertNotEqual(first_digest, second_digest)
        self.assertTrue(self.marker.exists())


if __name__ == "__main__":
    unittest.main()

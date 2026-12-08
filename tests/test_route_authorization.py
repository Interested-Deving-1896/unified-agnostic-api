#!/usr/bin/env python3
"""Offline contract tests for the injected FSA #1011 decision verifier."""
import datetime as dt
import hashlib
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
VERIFIER = ROOT / "scripts" / "verify-route-authorization.py"


class RouteAuthorizationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.fake = pathlib.Path(self.tmp.name) / "fake-verifier.py"
        self.fake.write_text(
            "#!/usr/bin/env python3\n"
            "import json,sys\n"
            "r=json.load(sys.stdin)\n"
            "print(json.dumps({'schema_version':'1.0.0','authority_issue':1011,'authorized':True,'decision_ref':r['decision_ref'],"
            "'operation_id':r['operation_id'],'input_digest':r['input_digest'],'expires_at':r['expires_at'],'policy_revision':'fixture-policy'}))\n",
            encoding="utf-8",
        )
        self.fake.chmod(0o755)
        future = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(minutes=5)).isoformat()
        self.env = os.environ.copy()
        self.env.update({
            "UAA_AUTHZ_VERIFIER": str(self.fake),
            "HTTP_X_CALLER_ID": "fixture-actor",
            "HTTP_X_TENANT_ID": "fixture-tenant",
            "HTTP_X_FSA_SCOPE": "fixture:write",
            "UAA_ROUTE_PATH": "/api/test/write",
            "UAA_ROUTE_METHOD": "POST",
            "HTTP_X_FSA_PRECONDITIONS": "{}",
            "HTTP_X_FSA_EXPIRES_AT": future,
            "HTTP_X_OPERATION_ID": "fixture-operation-1",
            "HTTP_X_FSA_DECISION_REF": "fixture-decision-ref",
        })

    def tearDown(self):
        self.tmp.cleanup()

    def invoke(self, env=None, body=None):
        if body is None:
            body = json.dumps({"path": "/tmp/fixture.txt", "content": "fixture"})
        return subprocess.run(
            [sys.executable, str(VERIFIER), "--target", "/tmp/fixture.txt",
             "--mutation-class", "filesystem.write"],
            input=body, text=True, capture_output=True,
            env=env or self.env, check=False,
        )

    def test_exact_fake_decision_is_accepted(self):
        result = self.invoke()
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertTrue(payload["authorized"])
        self.assertEqual(payload["decision_ref"], "fixture-decision-ref")

    def test_missing_verifier_fails_closed(self):
        env = self.env.copy()
        env.pop("UAA_AUTHZ_VERIFIER")
        result = self.invoke(env)
        self.assertNotEqual(result.returncode, 0)

    def test_missing_binding_fails_closed(self):
        env = self.env.copy()
        env.pop("HTTP_X_TENANT_ID")
        result = self.invoke(env)
        self.assertNotEqual(result.returncode, 0)

    def test_expired_decision_fails_closed(self):
        env = self.env.copy()
        env["HTTP_X_FSA_EXPIRES_AT"] = "2000-01-01T00:00:00Z"
        result = self.invoke(env)
        self.assertNotEqual(result.returncode, 0)

    def test_verifier_response_mismatch_fails_closed(self):
        self.fake.write_text(
            "#!/usr/bin/env python3\n"
            "import json,sys\n"
            "r=json.load(sys.stdin)\n"
            "print(json.dumps({'schema_version':'1.0.0','authority_issue':1011,'authorized':True,'decision_ref':'other',"
            "'operation_id':r['operation_id'],'input_digest':r['input_digest'],'expires_at':r['expires_at'],'policy_revision':'fixture-policy'}))\n",
            encoding="utf-8",
        )
        self.fake.chmod(0o755)
        result = self.invoke()
        self.assertNotEqual(result.returncode, 0)


    def test_duplicate_body_keys_fail_closed(self):
        result = self.invoke(body='{"path":"/tmp/a","path":"/tmp/b"}')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("duplicate JSON", result.stderr)

    def test_duplicate_precondition_keys_fail_closed(self):
        env = self.env.copy()
        env["HTTP_X_FSA_PRECONDITIONS"] = '{"version":"1","version":"2"}'
        result = self.invoke(env)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("duplicate JSON", result.stderr)

    def test_non_finite_body_numbers_fail_closed(self):
        result = self.invoke(body='{"value":NaN}')
        self.assertNotEqual(result.returncode, 0)

    def test_schema_declares_all_binding_fields(self):
        schema = json.loads((ROOT / "schemas" / "route-authorization-request.schema.json").read_text())
        required = set(schema["required"])
        self.assertTrue({
            "actor_id", "tenant_id", "scope", "route", "method", "target",
            "mutation_class", "credential_class", "input_digest", "preconditions", "expires_at",
            "operation_id", "decision_ref",
        }.issubset(required))


if __name__ == "__main__":
    unittest.main()

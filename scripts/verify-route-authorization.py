#!/usr/bin/env python3
"""Verify an exact UAAPI mutation request through an injected FSA #1011 verifier.

This module never grants permission. The configured executable is the only
trusted bridge to FSA's decision/receipt authority; absent or ambiguous output
is a denial. No provider or network client is implemented here.
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import subprocess
import sys


def fail(message):
    print(json.dumps({"authorized": False, "error": message}), file=sys.stderr)
    return 1


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON object key")
        result[key] = value
    return result


def _reject_constant(value):
    raise ValueError("non-finite JSON number is not permitted")


def strict_json_loads(value):
    return json.loads(
        value, object_pairs_hook=_unique_object, parse_constant=_reject_constant
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", required=True)
    parser.add_argument("--mutation-class", required=True)
    parser.add_argument("--credential-class", default="none")
    args = parser.parse_args()

    verifier = os.environ.get("UAA_AUTHZ_VERIFIER", "")
    if not verifier or not os.path.isabs(verifier) or not os.access(verifier, os.X_OK):
        return fail("FSA #1011 verifier is unavailable")
    try:
        raw = sys.stdin.buffer.read()
        body = strict_json_loads(raw.decode("utf-8"))
        if not isinstance(body, (dict, list)):
            return fail("mutation input must be a JSON object or array")
        canonical = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
        digest = "sha256:" + hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        preconditions = strict_json_loads(os.environ.get("HTTP_X_FSA_PRECONDITIONS", "{}"))
        request = {
            "schema_version": "1.0.0",
            "actor_id": os.environ.get("HTTP_X_CALLER_ID", ""),
            "tenant_id": os.environ.get("HTTP_X_TENANT_ID", ""),
            "scope": os.environ.get("HTTP_X_FSA_SCOPE", ""),
            "route": os.environ.get("UAA_ROUTE_PATH", ""),
            "method": os.environ.get("UAA_ROUTE_METHOD", ""),
            "target": args.target,
            "mutation_class": args.mutation_class,
            "credential_class": args.credential_class,
            "input_digest": digest,
            "preconditions": preconditions,
            "expires_at": os.environ.get("HTTP_X_FSA_EXPIRES_AT", ""),
            "operation_id": os.environ.get("HTTP_X_OPERATION_ID", ""),
            "decision_ref": os.environ.get("HTTP_X_FSA_DECISION_REF", ""),
        }
        required = ("actor_id", "tenant_id", "scope", "route", "method",
                    "target", "mutation_class", "credential_class", "expires_at", "operation_id", "decision_ref")
        if any(not isinstance(request[k], str) or not request[k].strip() for k in required):
            return fail("mutation request is missing required binding fields")
        if request["method"] not in {"POST", "PUT", "DELETE"}:
            return fail("mutation method is not a supported write method")
        if not isinstance(preconditions, dict):
            return fail("preconditions must be a JSON object")
        expires = dt.datetime.fromisoformat(request["expires_at"].replace("Z", "+00:00"))
        if expires.tzinfo is None or expires <= dt.datetime.now(dt.timezone.utc):
            return fail("decision reference is expired or has no timezone")
        completed = subprocess.run(
            [verifier], input=json.dumps(request, sort_keys=True, separators=(",", ":")),
            text=True, capture_output=True, timeout=5, check=False,
            env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"},
        )
        if completed.returncode != 0:
            return fail("FSA #1011 verifier denied or could not verify the request")
        result = json.loads(completed.stdout)
        if not isinstance(result, dict):
            return fail("FSA #1011 verifier returned an invalid response")
        expected = {
            "authorized": True,
            "decision_ref": request["decision_ref"],
            "operation_id": request["operation_id"],
            "input_digest": request["input_digest"],
            "schema_version": "1.0.0",
            "authority_issue": 1011,
            "expires_at": request["expires_at"],
        }
        if type(result.get("authorized")) is not bool or result.get("authorized") is not True:
            return fail("FSA #1011 verifier did not return an explicit boolean grant")
        if type(result.get("authority_issue")) is not int or result.get("authority_issue") != 1011:
            return fail("FSA #1011 verifier authority identity is invalid")
        if not isinstance(result.get("policy_revision"), str) or not result["policy_revision"].strip():
            return fail("FSA #1011 verifier omitted policy revision")
        if any(result.get(k) != v for k, v in expected.items()):
            return fail("FSA #1011 verifier response is not bound to this exact request")
        print(json.dumps({"schema_version": "1.0.0", "authority_issue": 1011,
                          "authorized": True, "decision_ref": request["decision_ref"],
                          "operation_id": request["operation_id"], "input_digest": digest,
                          "expires_at": request["expires_at"], "policy_revision": result["policy_revision"]}))
        return 0
    except (ValueError, OSError, subprocess.SubprocessError, json.JSONDecodeError) as exc:
        return fail(f"authorization verification failed: {type(exc).__name__}")


if __name__ == "__main__":
    sys.exit(main())

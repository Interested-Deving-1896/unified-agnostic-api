#!/usr/bin/env python3
"""Offline, fail-closed validator for UAAPI Agnostic HandOff v1 envelopes."""
from __future__ import annotations
import argparse
import datetime as dt
import hashlib
import json
import re
import sys
import uuid
from pathlib import Path

SCHEMA_ID = "org.openos.agnostic-handoff"
SCHEMA_VERSION = "1.0.0"
STATES = {"pending", "validated", "staged", "accepted", "rejected", "expired", "failed"}
DIRECTIONS = {"push", "pull", "bidirectional"}
SECRET_KEY = re.compile(r"(token|password|passwd|secret|private.?key|cookie|authorization_header|signing.?material)", re.I)
SECRET_VALUE = re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|(?:gh[pousr]_[A-Za-z0-9]{20,}|glpat-[A-Za-z0-9_-]{20,})")

class HandoffError(ValueError):
    pass

def _require(condition: bool, message: str) -> None:
    if not condition:
        raise HandoffError(message)

def _nonempty(value, field: str) -> None:
    _require(isinstance(value, str) and bool(value.strip()), f"{field} must be a non-empty string")

def _timestamp(value, field: str):
    _nonempty(value, field)
    try:
        parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise HandoffError(f"{field} must be an ISO-8601 timestamp") from exc
    _require(parsed.tzinfo is not None, f"{field} must include a timezone")
    return parsed

def _scan_secrets(value, path="$") -> None:
    if isinstance(value, dict):
        for key, child in value.items():
            _require(not SECRET_KEY.search(str(key)), f"secret-like field is forbidden at {path}.{key}")
            _scan_secrets(child, f"{path}.{key}")
    elif isinstance(value, list):
        for index, child in enumerate(value):
            _scan_secrets(child, f"{path}[{index}]")
    elif isinstance(value, str):
        _require(not SECRET_VALUE.search(value), f"credential-like value is forbidden at {path}")

def validate_envelope(data: object, require_approved: bool = False) -> dict:
    _require(isinstance(data, dict), "envelope must be a JSON object")
    _scan_secrets(data)
    required = {"schema_id", "schema_version", "handoff_id", "direction", "sender", "recipient",
                "artifact", "provenance", "authorization", "state", "created_at"}
    _require(required.issubset(data), "missing required fields: " + ", ".join(sorted(required - set(data))))
    allowed = required | {"requirements", "expires_at", "result"}
    _require(set(data).issubset(allowed), "unknown top-level fields: " + ", ".join(sorted(set(data) - allowed)))
    _require(data["schema_id"] == SCHEMA_ID, "unsupported schema_id")
    _require(data["schema_version"] == SCHEMA_VERSION, "unsupported schema_version")
    try:
        uuid.UUID(data["handoff_id"])
    except (ValueError, TypeError, AttributeError) as exc:
        raise HandoffError("handoff_id must be a UUID") from exc
    _require(data["direction"] in DIRECTIONS, "unsupported direction")
    for party in ("sender", "recipient"):
        obj = data[party]
        _require(isinstance(obj, dict) and set(obj).issubset({"system", "engine", "provider"}), f"{party} must be an object with known fields")
        _require({"system", "engine"}.issubset(obj), f"{party} requires system and engine")
        _nonempty(obj["system"], f"{party}.system")
        _nonempty(obj["engine"], f"{party}.engine")
        if "provider" in obj and obj["provider"] is not None:
            _nonempty(obj["provider"], f"{party}.provider")
    artifact = data["artifact"]
    _require(isinstance(artifact, dict) and set(artifact).issubset({"name","media_type","size_bytes","sha256","locator","manifest"}), "artifact has invalid fields")
    _require({"name","media_type","size_bytes","sha256","locator"}.issubset(artifact), "artifact is missing required fields")
    for key in ("name", "media_type", "locator"):
        _nonempty(artifact[key], f"artifact.{key}")
    _require(type(artifact["size_bytes"]) is int and artifact["size_bytes"] >= 0, "artifact.size_bytes must be a non-negative integer")
    _require(isinstance(artifact["sha256"], str) and re.fullmatch(r"[a-f0-9]{64}", artifact["sha256"]), "artifact.sha256 must be 64 lowercase hex characters")
    if "manifest" in artifact and artifact["manifest"] is not None:
        _nonempty(artifact["manifest"], "artifact.manifest")
    provenance = data["provenance"]
    _require(isinstance(provenance, dict) and set(provenance).issubset({"source_revision","created_by","build_id","attestation_ref"}), "provenance has invalid fields")
    _require({"source_revision","created_by"}.issubset(provenance), "provenance requires source_revision and created_by")
    _nonempty(provenance["created_by"], "provenance.created_by")
    for key in ("source_revision", "build_id", "attestation_ref"):
        if key in provenance and provenance[key] is not None:
            _nonempty(provenance[key], f"provenance.{key}")
    auth = data["authorization"]
    _require(isinstance(auth, dict) and set(auth).issubset({"decision","policy_ref","approval_ref"}), "authorization has invalid fields")
    _require({"decision","policy_ref"}.issubset(auth), "authorization requires decision and policy_ref")
    _require(auth["decision"] in {"approved","denied","read-only"}, "invalid authorization decision")
    _nonempty(auth["policy_ref"], "authorization.policy_ref")
    if auth.get("approval_ref") is not None:
        _nonempty(auth["approval_ref"], "authorization.approval_ref")
    _require(auth["decision"] != "denied", "authorization decision is denied")
    if require_approved:
        _require(auth["decision"] == "approved" and bool(auth.get("approval_ref")), "an approved decision with approval_ref is required")
    if "requirements" in data:
        req = data["requirements"]
        _require(isinstance(req, dict) and set(req).issubset({"architecture","os_family","minimum_consumer_version","kernel_release","kernel_abi","firmware_constraints","hardware_capabilities","capabilities"}), "requirements has invalid fields")
        for key in ("architecture","os_family","minimum_consumer_version","kernel_release","kernel_abi"):
            if req.get(key) is not None: _nonempty(req[key], f"requirements.{key}")
        for key in ("capabilities", "hardware_capabilities", "firmware_constraints"):
            caps = req.get(key, [])
            _require(isinstance(caps, list) and all(isinstance(x, str) and x.strip() for x in caps) and len(caps) == len(set(caps)), f"requirements.{key} must be unique non-empty strings")
    _require(data["state"] in STATES, "invalid lifecycle state")
    _timestamp(data["created_at"], "created_at")
    if data.get("expires_at") is not None:
        expiry = _timestamp(data["expires_at"], "expires_at")
        _require(expiry > dt.datetime.now(dt.timezone.utc), "handoff has expired")
    if data.get("result") is not None:
        result = data["result"]
        _require(isinstance(result, dict) and set(result).issubset({"code","message","verified_sha256"}), "result has invalid fields")
        if result.get("verified_sha256") is not None:
            _require(isinstance(result["verified_sha256"], str) and re.fullmatch(r"[a-f0-9]{64}", result["verified_sha256"]), "result.verified_sha256 is invalid")
    return data

def verify_artifact(data: dict, artifact_path: Path) -> dict:
    _require(artifact_path.is_file() and not artifact_path.is_symlink(), "artifact path must be a regular, non-symlink file")
    digest = hashlib.sha256()
    size = 0
    with artifact_path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            size += len(chunk)
            digest.update(chunk)
    _require(size == data["artifact"]["size_bytes"], "artifact size mismatch")
    actual = digest.hexdigest()
    _require(actual == data["artifact"]["sha256"], "artifact SHA-256 mismatch")
    return {"size_bytes": size, "sha256": actual}

def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["validate"])
    parser.add_argument("--envelope", required=True, type=Path)
    parser.add_argument("--artifact", type=Path, help="optional local artifact to verify against size and SHA-256")
    parser.add_argument("--require-approved", action="store_true", help="require an approved decision and approval_ref")
    args = parser.parse_args(argv)
    try:
        data = json.loads(args.envelope.read_text(encoding="utf-8"))
        validate_envelope(data, args.require_approved)
        artifact = verify_artifact(data, args.artifact) if args.artifact else None
        print(json.dumps({"valid": True, "handoff_id": data["handoff_id"], "schema_version": SCHEMA_VERSION,
                          "state": data["state"], "artifact_verified": artifact is not None, "artifact": artifact}, sort_keys=True))
        return 0
    except (OSError, json.JSONDecodeError, HandoffError) as exc:
        print(json.dumps({"valid": False, "error": str(exc)}, sort_keys=True), file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())

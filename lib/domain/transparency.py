#!/usr/bin/env python3
"""Provider-neutral, privacy-aware public transparency record normalizer.

This module accepts caller-supplied event metadata only. It performs no network
access, publication, storage, signing, or authorization.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from typing import Any

DISCLOSURE = {"public", "restricted", "confidential", "secret"}
EVENT_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
DIGEST = re.compile(r"^[a-f0-9]{64}$")
PUBLIC_FIELDS = (
    "event_id", "occurred_at", "event_type", "actor_type", "actor_public_ref",
    "scope", "outcome", "source_ref",
)
SAFE_TEXT = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ._:/@+-]{0,255}$")


def _safe_text(value: Any, field: str, *, required: bool = False) -> str | None:
    if value is None and not required:
        return None
    if not isinstance(value, str) or not SAFE_TEXT.fullmatch(value):
        raise ValueError(f"{field} must be a non-empty, bounded identifier/text token")
    return value


def _canonical_digest(value: dict[str, Any]) -> str:
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()
    return hashlib.sha256(encoded).hexdigest()


def normalize_transparency_event(event: dict[str, Any]) -> dict[str, Any]:
    """Validate and normalize one event; only allowlisted metadata can be public."""
    if not isinstance(event, dict):
        raise ValueError("event must be an object")
    event_id = event.get("event_id")
    if not isinstance(event_id, str) or not EVENT_ID.fullmatch(event_id):
        raise ValueError("event_id is required and must be a bounded stable identifier")
    occurred_at = _safe_text(event.get("occurred_at"), "occurred_at", required=True)
    event_type = _safe_text(event.get("event_type"), "event_type", required=True)
    disclosure = event.get("disclosure")
    if disclosure not in DISCLOSURE:
        raise ValueError("disclosure must be public, restricted, confidential, or secret")
    actor = event.get("actor", {})
    if not isinstance(actor, dict):
        raise ValueError("actor must be an object")
    scope = event.get("scope", {})
    if not isinstance(scope, dict):
        raise ValueError("scope must be an object")
    outcome = _safe_text(event.get("outcome"), "outcome", required=True)
    source_ref = _safe_text(event.get("source_ref"), "source_ref")
    actor_type = _safe_text(actor.get("type"), "actor.type", required=True)
    actor_ref = _safe_text(actor.get("ref"), "actor.ref")
    scope_type = _safe_text(scope.get("type"), "scope.type", required=True)
    scope_ref = _safe_text(scope.get("ref"), "scope.ref", required=True)
    previous_digest = event.get("previous_digest")
    if previous_digest is not None and (
        not isinstance(previous_digest, str) or not DIGEST.fullmatch(previous_digest)
    ):
        raise ValueError("previous_digest must be a lowercase SHA-256 hex digest")

    record = {
        "schema_version": "1.0.0",
        "event_id": event_id,
        "occurred_at": occurred_at,
        "event_type": event_type,
        "actor_type": actor_type,
        "actor_ref": actor_ref,
        "actor_public_ref": _safe_text(actor.get("public_ref"), "actor.public_ref"),
        "scope": {"type": scope_type, "ref": scope_ref},
        "outcome": outcome,
        "source_ref": source_ref,
        "disclosure": disclosure,
        "previous_digest": previous_digest,
    }
    supplied = set(event)
    permitted = {"event_id", "occurred_at", "event_type", "actor", "scope",
                 "outcome", "source_ref", "disclosure", "previous_digest"}
    withheld = supplied - permitted
    withheld.update(f"actor.{key}" for key in set(actor) - {"type", "ref", "public_ref"})
    withheld.update(f"scope.{key}" for key in set(scope) - {"type", "ref"})
    record["withheld_input_fields"] = sorted(withheld)
    digest = _canonical_digest(record)
    record["record_digest"] = digest
    record["digest_algorithm"] = "sha256"
    record["publicly_disclosable"] = disclosure == "public"
    if disclosure == "public":
        record["public_projection"] = {
            key: record[key] for key in PUBLIC_FIELDS if record.get(key) is not None
        }
        record["public_projection"]["scope"] = record["scope"]
        record["public_projection"]["record_digest"] = digest
        record["public_projection"]["digest_algorithm"] = "sha256"
    else:
        record["public_projection"] = None
    return record


def _expected_public_projection(record: dict[str, Any]) -> dict[str, Any] | None:
    if record.get("disclosure") != "public":
        return None
    projection = {
        key: record[key] for key in PUBLIC_FIELDS
        if record.get(key) is not None
    }
    projection["scope"] = record["scope"]
    projection["record_digest"] = record["record_digest"]
    projection["digest_algorithm"] = "sha256"
    return projection


def verify_record_digest(record: dict[str, Any]) -> bool:
    """Verify the digest over the normalized record fields, not its public projection."""
    if not isinstance(record, dict) or record.get("digest_algorithm") != "sha256":
        return False
    expected = record.get("record_digest")
    if not isinstance(expected, str) or not DIGEST.fullmatch(expected):
        return False
    payload = {key: value for key, value in record.items()
               if key not in {"record_digest", "digest_algorithm",
                              "publicly_disclosable", "public_projection"}}
    digest_valid = _canonical_digest(payload) == expected
    disclosure = record.get("disclosure")
    try:
        projection_valid = (
            record.get("publicly_disclosable") == (disclosure == "public")
            and record.get("public_projection") == _expected_public_projection(record)
        )
    except (KeyError, TypeError):
        return False
    return digest_valid and projection_valid


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="verify a normalized record digest")
    args = parser.parse_args()
    try:
        value = json.load(sys.stdin)
        if args.verify:
            ok = verify_record_digest(value)
            print(json.dumps({"ok": ok, "verified": ok}, sort_keys=True))
            return 0 if ok else 1
        print(json.dumps({"ok": True, "data": normalize_transparency_event(value)},
                         sort_keys=True, indent=2))
        return 0
    except (ValueError, TypeError, json.JSONDecodeError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Opt-in, local-first Agnostic Recall & Remembrance reference engine."""
import argparse, datetime as dt, functools, inspect, json, os, re, sys, tempfile
from pathlib import Path

class RecallError(ValueError): pass
SECRET_KEY = re.compile(r"(password|passwd|secret|token|api[_-]?key|private[_-]?key|credential)", re.I)
SECRET_VALUE = re.compile(r"(?i)(gh[pousr]_[A-Za-z0-9_]{20,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|Bearer\s+[A-Za-z0-9._~+/-]{16,})")
KINDS = {"fact", "decision", "proposal", "inference", "outcome", "unresolved"}
RECORD_FIELDS = {"id", "scope", "kind", "content", "classification", "provenance", "tags", "created_at", "updated_at", "expires_at", "schema_version", "revision", "owner", "scope_dimensions", "retention", "lifecycle", "references", "quality"}
PROVENANCE_FIELDS = {"source", "observed_at", "commit", "actor", "evidence"}
SCOPE_DIMENSIONS = {"tenant", "project", "repository", "package", "architecture", "profile", "guest", "environment"}
REFERENCE_TYPES = {"uri", "record", "commit", "artifact", "issue", "pull_request", "file"}

def now():
    return dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z")

def parse_timestamp(value, field):
    if not isinstance(value, str):
        raise RecallError(field + " must be timezone-aware ISO-8601")
    try:
        parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None or parsed.utcoffset() is None: raise ValueError()
        return parsed
    except ValueError:
        raise RecallError(field + " must be timezone-aware ISO-8601") from None

def walk(value, path="$"):
    if isinstance(value, dict):
        for key, item in value.items(): yield from walk(item, path + "." + key)
    elif isinstance(value, list):
        for i, item in enumerate(value): yield from walk(item, f"{path}[{i}]")
    else: yield path, value

def validate(record):
    if not isinstance(record, dict): raise RecallError("record must be an object")
    for path, value in walk(record):
        if SECRET_KEY.search(path): raise RecallError("secret-like field rejected at " + path)
        if isinstance(value, str) and SECRET_VALUE.search(value): raise RecallError("secret-like value rejected at " + path)
    unknown = sorted(record.keys() - RECORD_FIELDS)
    if unknown: raise RecallError("unsupported record fields: " + ", ".join(unknown))
    required = {"id", "scope", "kind", "content", "classification", "provenance"}
    missing = sorted(required - record.keys())
    if missing: raise RecallError("missing required fields: " + ", ".join(missing))
    if not all(isinstance(record[k], str) and record[k].strip() for k in ("id", "scope", "content")):
        raise RecallError("id, scope and content must be non-empty strings")
    if not isinstance(record["kind"], str) or record["kind"] not in KINDS: raise RecallError("unsupported kind")
    if not isinstance(record["classification"], str) or record["classification"] not in {"public", "internal", "private"}: raise RecallError("unsupported classification")
    if "schema_version" in record:
        if record["schema_version"] != "arre.record.v1": raise RecallError("unsupported record schema_version")
        required_v1 = {"revision", "owner", "scope_dimensions", "retention", "lifecycle", "references", "quality"}
        if not required_v1.issubset(record): raise RecallError("arre.record.v1 metadata is incomplete")
        if isinstance(record["revision"], bool) or not isinstance(record["revision"], int) or record["revision"] < 1:
            raise RecallError("revision must be a positive integer")
        owner = record["owner"]
        if not isinstance(owner, dict) or set(owner) - {"principal", "tenant"} or not isinstance(owner.get("principal"), str) or not owner["principal"].strip():
            raise RecallError("owner.principal is required and owner fields must be supported")
        dimensions = record["scope_dimensions"]
        if not isinstance(dimensions, dict) or not dimensions or set(dimensions) - SCOPE_DIMENSIONS or not all(isinstance(v, str) and v.strip() for v in dimensions.values()):
            raise RecallError("scope_dimensions must contain supported non-empty typed dimensions")
        retention = record["retention"]
        if not isinstance(retention, dict) or set(retention) - {"policy", "consent_recorded_at", "expires_at"} or retention.get("policy") not in {"explicit", "ephemeral"}:
            raise RecallError("retention policy is invalid")
        if "consent_recorded_at" not in retention: raise RecallError("retention.consent_recorded_at is required")
        parse_timestamp(retention["consent_recorded_at"], "retention.consent_recorded_at")
        if "expires_at" in retention: parse_timestamp(retention["expires_at"], "retention.expires_at")
        if record["lifecycle"] not in {"active", "expired", "forgotten"}: raise RecallError("unsupported lifecycle state")
        if record["lifecycle"] == "forgotten": raise RecallError("forgotten lifecycle records must be represented by tombstones")
        references = record["references"]
        if not isinstance(references, list): raise RecallError("references must be an array")
        for reference in references:
            if not isinstance(reference, dict) or set(reference) - {"type", "target", "relationship"} or reference.get("type") not in REFERENCE_TYPES or not isinstance(reference.get("target"), str) or not reference["target"].strip():
                raise RecallError("reference must have a supported type and non-empty target")
            if "relationship" in reference and (not isinstance(reference["relationship"], str) or not reference["relationship"].strip()):
                raise RecallError("reference relationship must be non-empty")
        quality = record["quality"]
        if not isinstance(quality, dict) or set(quality) - {"confidence", "freshness", "completeness"}:
            raise RecallError("quality metadata is invalid")
        if "confidence" in quality and (isinstance(quality["confidence"], bool) or not isinstance(quality["confidence"], (int, float)) or not 0 <= quality["confidence"] <= 1):
            raise RecallError("quality.confidence must be between 0 and 1")
        if "completeness" in quality and quality["completeness"] not in {"complete", "partial", "unknown"}:
            raise RecallError("quality.completeness is invalid")
        if "freshness" in quality:
            freshness = quality["freshness"]
            if not isinstance(freshness, dict) or set(freshness) - {"observed_at", "stale_after"} or "observed_at" not in freshness:
                raise RecallError("quality.freshness requires observed_at")
            parse_timestamp(freshness["observed_at"], "quality.freshness.observed_at")
            if "stale_after" in freshness and (not isinstance(freshness["stale_after"], str) or not freshness["stale_after"].startswith("P")):
                raise RecallError("quality.freshness.stale_after must be an ISO-8601 duration")
    provenance = record["provenance"]
    if not isinstance(provenance, dict) or not isinstance(provenance.get("source"), str) or not provenance["source"].strip():
        raise RecallError("provenance.source is required")
    unknown_provenance = sorted(provenance.keys() - PROVENANCE_FIELDS)
    if unknown_provenance: raise RecallError("unsupported provenance fields: " + ", ".join(unknown_provenance))
    if "evidence" in provenance and (not isinstance(provenance["evidence"], list) or not all(isinstance(x, str) for x in provenance["evidence"])):
        raise RecallError("provenance.evidence must be an array of strings")
    if "tags" in record and (not isinstance(record["tags"], list) or not all(isinstance(x, str) for x in record["tags"])):
        raise RecallError("tags must be an array of strings")
    for field in ("created_at", "updated_at", "expires_at"):
        if field in record: parse_timestamp(record[field], field)
    if "observed_at" in provenance: parse_timestamp(provenance["observed_at"], "provenance.observed_at")
def events(path):
    if not path.exists(): return []
    result = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip(): continue
        try: event = json.loads(line)
        except json.JSONDecodeError: raise RecallError(f"corrupt event log at line {number}") from None
        if not isinstance(event, dict) or not isinstance(event.get("op"), str) or event["op"] not in {"remember", "forget"}:
            raise RecallError(f"invalid event operation at line {number}")
        operation = event["op"]
        allowed = {"op", "id", "record", "at"} if operation == "remember" else {"op", "id", "scope", "at"}
        if event.keys() - allowed or not isinstance(event.get("id"), str) or not event["id"].strip():
            raise RecallError(f"invalid event fields at line {number}")
        try: parse_timestamp(event.get("at"), "event.at")
        except RecallError: raise RecallError(f"invalid event timestamp at line {number}") from None
        if operation == "remember":
            record = event.get("record")
            try: validate(record)
            except (RecallError, TypeError, AttributeError):
                raise RecallError(f"invalid remembered record at line {number}") from None
            if record["id"] != event["id"]:
                raise RecallError(f"event/record ID mismatch at line {number}")
        elif not isinstance(event.get("scope"), str) or not event["scope"].strip():
            raise RecallError(f"invalid tombstone scope at line {number}")
        result.append(event)
    return result

def append(path, event):
    path.parent.mkdir(parents=True, exist_ok=True)
    all_events = events(path) + [event]
    fd, temp = tempfile.mkstemp(prefix=".arre-", dir=str(path.parent), text=True)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            for item in all_events: stream.write(json.dumps(item, sort_keys=True, separators=(",", ":")) + "\n")
            stream.flush(); os.fsync(stream.fileno())
        os.replace(temp, path)
        directory_fd = os.open(path.parent, os.O_RDONLY)
        try: os.fsync(directory_fd)
        finally: os.close(directory_fd)
    finally:
        if os.path.exists(temp): os.unlink(temp)

def _serialized_store_operation(function):
    """Serialize local readers/writers across POSIX processes using a sidecar lock.

    This is a single-host filesystem guarantee only; it is not distributed CAS.
    """
    @functools.wraps(function)
    def wrapped(*args, **kwargs):
        import fcntl
        bound = inspect.signature(function).bind_partial(*args, **kwargs)
        store = Path(bound.arguments["store"])
        store.parent.mkdir(parents=True, exist_ok=True)
        lock_path = store.with_name(store.name + ".lock")
        with lock_path.open("a", encoding="utf-8") as lock:
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
            return function(*args, **kwargs)
    return wrapped


@_serialized_store_operation
def remember(record, store, *, consent, authorized_scope):
    if not consent: raise RecallError("explicit retention consent is required")
    validate(record)
    if record["scope"] != authorized_scope: raise RecallError("scope authorization denied")
    latest = [e for e in events(store) if e["id"] == record["id"]]
    if latest and latest[-1]["op"] == "forget": raise RecallError("forgotten IDs are tombstoned and cannot be reused")
    if latest:
        existing = latest[-1].get("record", {})
        comparable_existing = {k: v for k, v in existing.items() if k not in {"created_at", "updated_at"}}
        comparable_new = {k: v for k, v in record.items() if k not in {"created_at", "updated_at"}}
        if comparable_existing == comparable_new: return existing
        raise RecallError("record ID conflict; reconcile is not yet supported")
    saved = dict(record); saved.setdefault("created_at", now()); saved["updated_at"] = now()
    append(store, {"op": "remember", "id": saved["id"], "record": saved, "at": now()})
    return saved

@_serialized_store_operation
def reconcile(record, store, *, expected_revision, conflict_policy, authorized_scope):
    """Append a versioned compare-and-swap revision; conflicts never overwrite."""
    validate(record)
    if record.get("schema_version") != "arre.record.v1":
        raise RecallError("reconcile requires arre.record.v1")
    if record["scope"] != authorized_scope:
        raise RecallError("scope authorization denied")
    if isinstance(expected_revision, bool) or not isinstance(expected_revision, int) or expected_revision < 1:
        raise RecallError("expected_revision must be a positive integer")
    if conflict_policy != "fail":
        raise RecallError("unsupported conflict policy")
    history = [e for e in events(store) if e["id"] == record["id"]]
    if not history or history[-1]["op"] != "remember":
        raise RecallError("record not found or tombstoned")
    current = history[-1]["record"]
    if current.get("scope") != authorized_scope:
        raise RecallError("scope authorization denied")
    if current.get("lifecycle", "active") != "active" or record.get("lifecycle", "active") != "active":
        raise RecallError("non-active lifecycle records cannot be reconciled or resurrected")
    current_revision = current.get("revision")
    if current.get("schema_version") != "arre.record.v1" or current_revision != expected_revision:
        raise RecallError("revision conflict")
    if record["revision"] != expected_revision + 1:
        raise RecallError("replacement revision must equal expected_revision + 1")
    saved = dict(record)
    saved.setdefault("created_at", current.get("created_at", now()))
    saved["updated_at"] = now()
    append(store, {"op": "remember", "id": saved["id"], "record": saved, "at": now()})
    return saved


@_serialized_store_operation
def expire(store, *, scope, authorized_scope, as_of, dry_run=True):
    """Return deterministic logical-expiry candidates; mutate only when requested."""
    if not scope or scope != authorized_scope:
        raise RecallError("scope authorization denied")
    instant = parse_timestamp(as_of, "as_of")
    latest = {}
    for event in events(store):
        latest[event["id"]] = event
    candidates = []
    for record_id, event in latest.items():
        if event["op"] != "remember":
            continue
        record = event["record"]
        if record.get("scope") != scope or record.get("lifecycle", "active") != "active":
            continue
        expiry = record.get("expires_at") or record.get("retention", {}).get("expires_at")
        if expiry and parse_timestamp(expiry, "expires_at") <= instant:
            candidates.append(record)
    candidates.sort(key=lambda item: item["id"])
    if not dry_run:
        for record in candidates:
            expired = dict(record)
            expired["lifecycle"] = "expired"
            expired["updated_at"] = now()
            append(store, {"op": "remember", "id": expired["id"], "record": expired, "at": now()})
    return [record["id"] for record in candidates]


@_serialized_store_operation
def recall(store, *, scope, authorized_scope, include_expired=False):
    if not scope or scope != authorized_scope: raise RecallError("scope authorization denied")
    latest = {}
    for event in events(store): latest[event["id"]] = event
    result, instant = [], dt.datetime.now(dt.timezone.utc)
    for event in latest.values():
        if event["op"] != "remember": continue
        record = event["record"]
        if record.get("scope") != scope: continue
        if record.get("lifecycle", "active") != "active" and not include_expired: continue
        expiry = record.get("expires_at") or record.get("retention", {}).get("expires_at")
        if expiry and not include_expired and parse_timestamp(expiry, "expires_at") <= instant: continue
        result.append(record)
    return sorted(result, key=lambda item: (item.get("created_at", ""), item["id"]))

@_serialized_store_operation
def forget(record_id, store, *, scope, authorized_scope, consent):
    if not consent: raise RecallError("explicit deletion consent is required")
    if not record_id or scope != authorized_scope: raise RecallError("scope authorization denied")
    matching = [e for e in events(store) if e["id"] == record_id]
    if not matching: raise RecallError("record not found")
    current = matching[-1]
    if current["op"] == "remember" and current["record"].get("scope") != scope: raise RecallError("scope authorization denied")
    if current["op"] == "forget" and current.get("scope") != scope: raise RecallError("scope authorization denied")
    if current["op"] != "forget": append(store, {"op": "forget", "id": record_id, "scope": scope, "at": now()})

def main():
    parser = argparse.ArgumentParser(description="Agnostic Recall & Remembrance Engine")
    parser.add_argument("--store", default=os.environ.get("UAA_ARRE_STORE", ".uaa/arre/events.jsonl"))
    parser.add_argument("--scope", required=True)
    parser.add_argument("--authorized-scope", default=os.environ.get("UAA_ARRE_AUTHORIZED_SCOPE", ""))
    sub = parser.add_subparsers(dest="command", required=True)
    write = sub.add_parser("remember"); write.add_argument("--record", required=True); write.add_argument("--consent", action="store_true")
    read = sub.add_parser("recall"); read.add_argument("--include-expired", action="store_true")
    delete = sub.add_parser("forget"); delete.add_argument("--id", required=True); delete.add_argument("--consent", action="store_true")
    reconcile_cmd = sub.add_parser("reconcile"); reconcile_cmd.add_argument("--record", required=True); reconcile_cmd.add_argument("--expected-revision", type=int, required=True); reconcile_cmd.add_argument("--conflict-policy", choices=["fail"], default="fail")
    expire_cmd = sub.add_parser("expire"); expire_cmd.add_argument("--as-of", required=True); expire_cmd.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    if not args.authorized_scope or args.scope != args.authorized_scope: parser.error("scope must exactly match the authorized scope")
    store = Path(args.store)
    try:
        if args.command == "remember":
            raw = Path(args.record[1:]).read_text(encoding="utf-8") if args.record.startswith("@") else args.record
            result = {"ok": True, "record": remember(json.loads(raw), store, consent=args.consent, authorized_scope=args.authorized_scope)}
        elif args.command == "recall":
            result = {"ok": True, "records": recall(store, scope=args.scope, authorized_scope=args.authorized_scope, include_expired=args.include_expired)}
        elif args.command == "reconcile":
            raw = Path(args.record[1:]).read_text(encoding="utf-8") if args.record.startswith("@") else args.record
            updated = reconcile(json.loads(raw), store, expected_revision=args.expected_revision, conflict_policy=args.conflict_policy, authorized_scope=args.authorized_scope)
            result = {"ok": True, "record": updated}
        elif args.command == "expire":
            ids = expire(store, scope=args.scope, authorized_scope=args.authorized_scope, as_of=args.as_of, dry_run=not args.apply)
            result = {"ok": True, "dry_run": not args.apply, "expired_ids": ids}
        else:
            forget(args.id, store, scope=args.scope, authorized_scope=args.authorized_scope, consent=args.consent)
            result = {"ok": True, "forgotten": args.id}
        print(json.dumps(result)); return 0
    except (RecallError, json.JSONDecodeError, OSError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}), file=sys.stderr); return 2

if __name__ == "__main__": raise SystemExit(main())



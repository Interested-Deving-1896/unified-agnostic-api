#!/usr/bin/env python3
"""Opt-in, local-first Agnostic Recall & Remembrance reference engine."""
import argparse, datetime as dt, json, os, re, sys, tempfile
from pathlib import Path

class RecallError(ValueError): pass
SECRET_KEY = re.compile(r"(password|passwd|secret|token|api[_-]?key|private[_-]?key|credential)", re.I)
SECRET_VALUE = re.compile(r"(?i)(gh[pousr]_[A-Za-z0-9_]{20,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|Bearer\s+[A-Za-z0-9._~+/-]{16,})")
KINDS = {"fact", "decision", "proposal", "inference", "outcome", "unresolved"}
RECORD_FIELDS = {"id", "scope", "kind", "content", "classification", "provenance", "tags", "created_at", "updated_at", "expires_at"}
PROVENANCE_FIELDS = {"source", "observed_at", "commit", "actor", "evidence"}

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
    finally:
        if os.path.exists(temp): os.unlink(temp)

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

def recall(store, *, scope, authorized_scope, include_expired=False):
    if not scope or scope != authorized_scope: raise RecallError("scope authorization denied")
    latest = {}
    for event in events(store): latest[event["id"]] = event
    result, instant = [], dt.datetime.now(dt.timezone.utc)
    for event in latest.values():
        if event["op"] != "remember": continue
        record = event["record"]
        if record.get("scope") != scope: continue
        expiry = record.get("expires_at")
        if expiry and not include_expired and parse_timestamp(expiry, "expires_at") <= instant: continue
        result.append(record)
    return sorted(result, key=lambda item: (item.get("created_at", ""), item["id"]))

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
    args = parser.parse_args()
    if not args.authorized_scope or args.scope != args.authorized_scope: parser.error("scope must exactly match the authorized scope")
    store = Path(args.store)
    try:
        if args.command == "remember":
            raw = Path(args.record[1:]).read_text(encoding="utf-8") if args.record.startswith("@") else args.record
            result = {"ok": True, "record": remember(json.loads(raw), store, consent=args.consent, authorized_scope=args.authorized_scope)}
        elif args.command == "recall":
            result = {"ok": True, "records": recall(store, scope=args.scope, authorized_scope=args.authorized_scope, include_expired=args.include_expired)}
        else:
            forget(args.id, store, scope=args.scope, authorized_scope=args.authorized_scope, consent=args.consent)
            result = {"ok": True, "forgotten": args.id}
        print(json.dumps(result)); return 0
    except (RecallError, json.JSONDecodeError, OSError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}), file=sys.stderr); return 2

if __name__ == "__main__": raise SystemExit(main())

#!/usr/bin/env python3
"""Small, bounded Apify API adapter. No credentials or provider calls in CI."""
from __future__ import annotations

import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

MAX_INPUT = 1_048_576
MAX_RESPONSE = 1_048_576
DEFAULT_TIMEOUT = 10
ACTOR_ID = re.compile(r"^[A-Za-z0-9._~-]{1,200}$")


class AdapterError(Exception):
    def __init__(self, status: int, message: str):
        self.status = status
        self.message = message


def _json_input() -> dict:
    raw = sys.stdin.buffer.read(MAX_INPUT + 1)
    if len(raw) > MAX_INPUT:
        raise AdapterError(413, "request body too large")
    if not raw:
        return {}
    try:
        value = json.loads(raw)
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise AdapterError(400, "request body must be valid JSON")
    if not isinstance(value, dict):
        raise AdapterError(400, "request body must be a JSON object")
    return value


def _required(data: dict, key: str, limit: int = 200) -> str:
    value = data.get(key)
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise AdapterError(400, f"invalid or missing {key}")
    return value.strip()


def _actor(value: str) -> str:
    if not ACTOR_ID.fullmatch(value):
        raise AdapterError(400, "invalid actor_id")
    return value


def _version(value: str) -> str:
    if not re.fullmatch(r"\d+\.\d+\.\d+", value):
        raise AdapterError(400, "version must be a pinned numeric x.y.z version")
    return value


def _request(method: str, path: str, payload=None):
    token = os.environ.get("APIFY_API_TOKEN", "")
    if not token:
        raise AdapterError(503, "Apify provider is not configured")
    base = os.environ.get("APIFY_API_BASE_URL", "https://api.apify.com/v2").rstrip("/")
    if not base.startswith(("https://", "http://127.0.0.1", "http://localhost")):
        raise AdapterError(500, "invalid Apify API base URL")
    body = None if payload is None else json.dumps(payload, separators=(",", ":")).encode()
    req = urllib.request.Request(
        base + path, data=body, method=method,
        headers={"Authorization": "Bearer " + token,
                 "Accept": "application/json",
                 "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=DEFAULT_TIMEOUT) as response:
            raw = response.read(MAX_RESPONSE + 1)
            if len(raw) > MAX_RESPONSE:
                raise AdapterError(502, "provider response exceeded size limit")
            return json.loads(raw or b"null")
    except urllib.error.HTTPError as exc:
        # Do not relay arbitrary provider error bodies or request headers.
        status = 429 if exc.code == 429 else (502 if exc.code >= 500 else 400)
        raise AdapterError(status, f"Apify API request failed (HTTP {exc.code})")
    except (urllib.error.URLError, TimeoutError, OSError):
        raise AdapterError(502, "Apify API request failed or timed out")
    except json.JSONDecodeError:
        raise AdapterError(502, "Apify returned invalid JSON")


def _run(action: str, data: dict):
    if os.environ.get("APIFY_PROVIDER_ENABLED") != "true":
        raise AdapterError(503, "Apify provider is disabled")
    if action in ("run_start", "run_abort") and os.environ.get("APIFY_EXECUTION_ENABLED") != "true":
        raise AdapterError(503, "Apify execution is disabled")
    if action == "actor_get":
        actor_id = _actor(_required(data, "actor_id"))
        version = _version(_required(data, "version", 128))
        q = urllib.parse.urlencode({"version": version})
        raw = _request("GET", f"/acts/{urllib.parse.quote(actor_id, safe='~') }?{q}")
        return {"provider": "apify", "actor_id": actor_id, "version": version,
                "actor": raw.get("data", raw) if isinstance(raw, dict) else raw}

    if action == "run_start":
        actor_id = _actor(_required(data, "actor_id"))
        version = _version(_required(data, "version", 128))
        approval_ref = _required(data, "approval_ref", 200)
        purpose = _required(data, "purpose", 500)
        actor_input = data.get("input", {})
        if not isinstance(actor_input, dict):
            raise AdapterError(400, "input must be a JSON object")
        q = urllib.parse.urlencode({"version": version})
        raw = _request("POST", f"/acts/{urllib.parse.quote(actor_id, safe='~')}/runs?{q}", actor_input)
        run = raw.get("data", raw) if isinstance(raw, dict) else {}
        return {"provider": "apify", "actor_id": actor_id, "version": version,
                "approval_ref": approval_ref, "purpose": purpose,
                "run_id": run.get("id"), "status": run.get("status"),
                "started_at": run.get("startedAt"), "dataset_id": run.get("defaultDatasetId")}

    if action in ("run_get", "run_abort"):
        run_id = _required(data, "run_id")
        approval_ref = _required(data, "approval_ref", 200) if action == "run_abort" else ""
        purpose = _required(data, "purpose", 500) if action == "run_abort" else ""
        if not ACTOR_ID.fullmatch(run_id):
            raise AdapterError(400, "invalid run_id")
        method = "DELETE" if action == "run_abort" else "GET"
        raw = _request(method, f"/actor-runs/{urllib.parse.quote(run_id, safe='')}")
        run = raw.get("data", raw) if isinstance(raw, dict) else {}
        return {"provider": "apify", "run_id": run.get("id", run_id),
                "status": run.get("status"), "started_at": run.get("startedAt"),
                "finished_at": run.get("finishedAt"),
                "dataset_id": run.get("defaultDatasetId"),
                "approval_ref": approval_ref or None, "purpose": purpose or None,
                "aborted": action == "run_abort"}

    if action == "dataset_get":
        dataset_id = _required(data, "dataset_id")
        if not ACTOR_ID.fullmatch(dataset_id):
            raise AdapterError(400, "invalid dataset_id")
        limit = data.get("limit", 100)
        offset = data.get("offset", 0)
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 1000:
            raise AdapterError(400, "limit must be an integer from 1 to 1000")
        if isinstance(offset, bool) or not isinstance(offset, int) or not 0 <= offset <= 1000000:
            raise AdapterError(400, "offset must be a non-negative integer")
        q = urllib.parse.urlencode({"limit": limit, "offset": offset, "format": "json"})
        raw = _request("GET", f"/datasets/{urllib.parse.quote(dataset_id, safe='')}/items?{q}")
        if not isinstance(raw, list):
            raise AdapterError(502, "Apify dataset response was not a JSON array")
        return {"provider": "apify", "dataset_id": dataset_id, "limit": limit,
                "offset": offset, "items": raw}

    raise AdapterError(404, "unknown Apify operation")


def main():
    action = sys.argv[1] if len(sys.argv) > 1 else ""
    try:
        result = _run(action, _json_input())
        print(json.dumps({"ok": True, "data": result}, separators=(",", ":")))
    except AdapterError as exc:
        print(json.dumps({"ok": False, "error": exc.message, "status": exc.status},
                         separators=(",", ":")))
        raise SystemExit(0)
    except Exception:
        print(json.dumps({"ok": False, "error": "internal adapter error", "status": 500},
                         separators=(",", ":")))
        raise SystemExit(0)


if __name__ == "__main__":
    main()

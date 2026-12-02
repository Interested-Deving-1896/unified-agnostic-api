#!/usr/bin/env python3
"""Provider-neutral normalization for API quota observations.

This module never fetches quota data or decides whether a caller may execute.
Provider adapters supply an observation; this module validates and normalizes it.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from typing import Any


def _non_negative_int(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int) and value >= 0:
        return value
    if isinstance(value, str) and value.isdecimal():
        return int(value)
    return None


def _bucket_items(observation: dict[str, Any]) -> dict[str, dict[str, Any]]:
    raw = observation.get("buckets", observation.get("resources", {}))
    if not isinstance(raw, dict):
        raise ValueError("quota observation 'buckets' must be an object")
    result: dict[str, dict[str, Any]] = {}
    for name, value in raw.items():
        if not isinstance(name, str) or not name or not isinstance(value, dict):
            continue
        result[name] = value
    return result


def normalize_quota_observation(
    observation: dict[str, Any], *, now_epoch: int | None = None, low_threshold: int = 200
) -> dict[str, Any]:
    """Return a stable quota model from a provider-supplied observation.

    Accepted provider input forms:
      {"resources": {"core": {"remaining": 10, "limit": 5000, "reset": 123}}}
      {"buckets": {"core": {"remaining": 10, "limit": 5000, "reset_at": 123}}}

    Missing/invalid numbers remain null rather than being guessed as zero or unlimited.
    """
    if not isinstance(observation, dict):
        raise ValueError("quota observation must be an object")
    if isinstance(low_threshold, bool) or not isinstance(low_threshold, int) or low_threshold < 0:
        raise ValueError("low_threshold must be a non-negative integer")
    now = int(datetime.now(timezone.utc).timestamp()) if now_epoch is None else now_epoch
    if isinstance(now, bool) or not isinstance(now, int) or now < 0:
        raise ValueError("now_epoch must be a non-negative integer")

    buckets: dict[str, dict[str, Any]] = {}
    for name, raw in sorted(_bucket_items(observation).items()):
        remaining = _non_negative_int(raw.get("remaining"))
        limit = _non_negative_int(raw.get("limit"))
        reset = _non_negative_int(raw.get("reset_epoch", raw.get("reset_at", raw.get("reset"))))
        used = max(0, limit - remaining) if limit is not None and remaining is not None else None
        pct = min(100, round(remaining / limit * 100)) if limit and remaining is not None else None
        try:
            reset_at = datetime.fromtimestamp(reset, timezone.utc).isoformat().replace("+00:00", "Z") if reset is not None else None
        except (OverflowError, OSError, ValueError):
            reset_at = None
        seconds = max(0, reset - now) if reset is not None else None
        if remaining is None or limit is None:
            health = "unknown"
        elif remaining == 0:
            health = "exhausted"
        elif remaining <= low_threshold:
            health = "low"
        else:
            health = "healthy"
        buckets[name] = {
            "remaining": remaining,
            "limit": limit,
            "used": used,
            "percent_remaining": pct,
            "reset_at": reset_at,
            "seconds_until_reset": seconds,
            "health": health,
        }

    core = buckets.get("core", {})
    return {
        "schema_version": "1.0.0",
        "provider": observation.get("provider") if isinstance(observation.get("provider"), str) else None,
        "buckets": buckets,
        "summary": {
            "remaining": core.get("remaining"),
            "limit": core.get("limit"),
            "health": core.get("health", "unknown"),
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--now-epoch", type=int, help="fixed epoch for deterministic reset calculations")
    parser.add_argument("--low-threshold", type=int, default=200)
    args = parser.parse_args()
    try:
        observation = json.load(sys.stdin)
        normalized = normalize_quota_observation(
            observation, now_epoch=args.now_epoch, low_threshold=args.low_threshold
        )
    except (ValueError, TypeError, json.JSONDecodeError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}))
        return 2
    print(json.dumps({"ok": True, "data": normalized}, sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

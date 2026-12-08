#!/usr/bin/env python3
"""Classify a JSON commit-check evidence envelope from a file or stdin."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
from commit_checks import classify  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence", nargs="?", help="JSON evidence file; defaults to stdin")
    parser.add_argument("--now", help="fixed RFC3339 evaluation time for deterministic runs")
    args = parser.parse_args()
    try:
        stream = open(args.evidence, encoding="utf-8") if args.evidence else sys.stdin
        with stream:
            payload = json.load(stream)
        print(json.dumps(classify(payload, now=args.now), indent=2, sort_keys=True))
        return 0
    except (OSError, json.JSONDecodeError, TypeError, ValueError) as exc:
        print(json.dumps({"state": "unknown", "reason_codes": ["invalid_input"], "error": str(exc)}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

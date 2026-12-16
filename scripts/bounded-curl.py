#!/usr/bin/env python3
"""Run a command while enforcing a hard streaming stdout byte ceiling."""
from __future__ import annotations

import argparse
import subprocess
import sys


def run_bounded(command: list[str], output: str, stderr: str, limit: int, timeout: int) -> int:
    if not command or limit < 1 or timeout < 1:
        raise ValueError("command, positive limit, and positive timeout are required")
    with open(stderr, "wb") as error_stream:
        process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=error_stream)
        assert process.stdout is not None
        total = 0
        exceeded = False
        try:
            with open(output, "wb") as output_stream:
                while True:
                    chunk = process.stdout.read(min(65536, limit + 1 - total))
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > limit:
                        exceeded = True
                        process.kill()
                        break
                    output_stream.write(chunk)
            process.stdout.close()
            try:
                return_code = process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
                return 124
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()
        if exceeded:
            return 3
        return return_code


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    parser.add_argument("--stderr", required=True)
    parser.add_argument("--limit", type=int, required=True)
    parser.add_argument("--timeout", type=int, default=17)
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    try:
        return run_bounded(command, args.output, args.stderr, args.limit, args.timeout)
    except (OSError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

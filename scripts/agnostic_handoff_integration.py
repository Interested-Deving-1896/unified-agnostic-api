#!/usr/bin/env python3
"""Run the four AHE components in order against local disposable inputs.

This is a local integration harness, not a provider transport. By default it
validates only; --stage explicitly opts into BDFS quarantine staging.
"""
from __future__ import annotations
import argparse
import json
import subprocess
import sys
from pathlib import Path


def require_regular(path: Path, label: str) -> Path:
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"{label} must be an existing regular, non-symlink file: {path}")
    return path.resolve(strict=True)


def run_component(label: str, script: Path, args: list[str]) -> dict:
    completed = subprocess.run(
        [sys.executable, str(script), *args],
        check=False, capture_output=True, text=True, timeout=120,
    )
    if completed.returncode:
        detail = completed.stderr.strip() or completed.stdout.strip() or f"exit {completed.returncode}"
        raise RuntimeError(f"{label} failed (exit {completed.returncode}): {detail}")
    try:
        result = json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"{label} did not return a JSON result") from exc
    if not isinstance(result, dict):
        raise RuntimeError(f"{label} returned a non-object JSON result")
    return result


def execute(args: argparse.Namespace) -> dict:
    envelope = require_regular(args.envelope, "envelope")
    artifact = require_regular(args.artifact, "artifact")
    profile = require_regular(args.profile, "KPort profile")
    scripts = {
        "uaapi": require_regular(args.uaapi_validator, "UAAPI validator"),
        "fsa": require_regular(args.fsa_planner, "FSA planner"),
        "kport": require_regular(args.kport_compat, "KPort compatibility checker"),
        "bdfs": require_regular(args.bdfs_stage, "BDFS staging checker"),
    }
    if not args.allowed_recipient or "/" not in args.allowed_recipient:
        raise ValueError("--allowed-recipient must be an exact SYSTEM/ENGINE value")

    stages = []
    stages.append(("uaapi", run_component("UAAPI validation", scripts["uaapi"], [
        "validate", "--envelope", str(envelope), "--artifact", str(artifact), "--require-approved"
    ])))
    stages.append(("fsa", run_component("FSA dry-run planning", scripts["fsa"], [
        "--envelope", str(envelope), "--allowed-recipient", args.allowed_recipient
    ])))
    stages.append(("kport", run_component("KPort compatibility", scripts["kport"], [
        "--envelope", str(envelope), "--profile", str(profile)
    ])))
    bdfs_args = ["--envelope", str(envelope), "--artifact", str(artifact)]
    if args.stage:
        if args.quarantine is None:
            raise ValueError("--quarantine is required with --stage")
        quarantine = args.quarantine
        if quarantine.is_symlink() or not quarantine.is_dir():
            raise ValueError("--quarantine must be an existing non-symlink directory")
        bdfs_args.extend(["--stage", "--quarantine", str(quarantine.resolve(strict=True))])
    stages.append(("bdfs", run_component("BDFS verification/staging", scripts["bdfs"], bdfs_args)))

    for name, result in stages:
        if name == "uaapi" and result.get("valid") is not True:
            raise RuntimeError("UAAPI did not affirm envelope validity")
        if name == "fsa" and result.get("execution", {}).get("mode") != "dry-run-only":
            raise RuntimeError("FSA result is not explicitly dry-run-only")
        if name == "kport" and result.get("compatible") is not True:
            raise RuntimeError("KPort rejected or could not establish compatibility")
        if name == "bdfs" and result.get("valid") is not True:
            raise RuntimeError("BDFS rejected artifact verification/staging")

    return {
        "integration": "agnostic-handoff/v1",
        "status": "passed",
        "mode": "quarantine-stage-opt-in" if args.stage else "validation-only",
        "stages": [{"component": name, "result": result} for name, result in stages],
        "provider_transfer": False,
        "global_gate_1011": "not_resolved",
        "canonical_engine_registration": "pending_fsa_1168",
        "activation_install_publish_deploy_or_boot_change": False,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--envelope", required=True, type=Path)
    parser.add_argument("--artifact", required=True, type=Path)
    parser.add_argument("--profile", required=True, type=Path)
    parser.add_argument("--allowed-recipient", required=True)
    parser.add_argument("--uaapi-validator", required=True, type=Path)
    parser.add_argument("--fsa-planner", required=True, type=Path)
    parser.add_argument("--kport-compat", required=True, type=Path)
    parser.add_argument("--bdfs-stage", required=True, type=Path)
    parser.add_argument("--stage", action="store_true", help="opt in to BDFS quarantine staging")
    parser.add_argument("--quarantine", type=Path)
    args = parser.parse_args(argv)
    try:
        print(json.dumps(execute(args), sort_keys=True))
        return 0
    except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as exc:
        print(json.dumps({"status": "blocked", "error": str(exc)}, sort_keys=True), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

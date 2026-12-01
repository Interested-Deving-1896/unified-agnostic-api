#!/usr/bin/env python3
"""Create a deterministic, API-only staging export. Does not create BDFS namespaces."""
from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path, PurePosixPath

import yaml

SCHEMA_VERSION = "1.0"
METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE", "ANY"}
SAFE_API_ID = re.compile(r"^[a-z][a-z0-9-]{1,62}$")
SECRET_PATTERNS = (
    re.compile(rb"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(rb"\bgh[pousr]_[A-Za-z0-9]{20,}\b"),
    re.compile(rb"\bgithub_pat_[A-Za-z0-9_]{20,}\b"),
    re.compile(rb"\bAKIA[0-9A-Z]{16}\b"),
)


class ExportError(ValueError):
    """Invalid or unsafe API export input."""


def _load_yaml(path: Path) -> dict:
    try:
        value = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, yaml.YAMLError) as exc:
        raise ExportError(f"cannot read YAML manifest: {path}") from exc
    if not isinstance(value, dict):
        raise ExportError(f"YAML document must be a mapping: {path}")
    return value


def _safe_relative(value: str, field: str) -> PurePosixPath:
    if not isinstance(value, str) or not value or "\\" in value:
        raise ExportError(f"{field} must be a non-empty POSIX relative path")
    path = PurePosixPath(value)
    if path.is_absolute() or any(part in {"", ".", ".."} for part in path.parts):
        raise ExportError(f"{field} contains an unsafe path")
    if path.parts and ":" in path.parts[0]:
        raise ExportError(f"{field} contains a drive-qualified path")
    return path


def _is_secret_path(path: PurePosixPath, patterns: list[str]) -> bool:
    rendered = path.as_posix().lower()
    defaults = (
        "**/.env", "**/.env.*", "**/*credentials*", "**/*secret*",
        "**/*private-key*", "**/id_rsa", "**/id_ed25519",
        "**/.git/**", "**/__pycache__/**", "**/*.pyc",
        "**/node_modules/**", "**/.pytest_cache/**",
    )
    all_patterns = (*defaults, *patterns)
    return any(
        fnmatch.fnmatchcase(rendered, pattern.lower())
        or (pattern.startswith("**/") and fnmatch.fnmatchcase(rendered, pattern[3:].lower()))
        for pattern in all_patterns
    )


def _expand_allowlist(root: Path, includes: list[str], excludes: list[str]) -> list[tuple[str, Path]]:
    selected: dict[str, Path] = {}
    for pattern in includes:
        if not isinstance(pattern, str) or not pattern:
            raise ExportError("include entries must be non-empty strings")
        _safe_relative(pattern.replace("**/", "placeholder/") if pattern.startswith("/") else pattern, "include pattern")
        for candidate in root.glob(pattern):
            relative = candidate.relative_to(root).as_posix()
            rel = _safe_relative(relative, "included path")
            if _is_secret_path(rel, excludes):
                continue
            cursor = root
            for part in rel.parts:
                cursor = cursor / part
                if cursor.is_symlink():
                    raise ExportError(f"symlink is not allowed in API export: {relative}")
            if candidate.is_dir():
                continue
            resolved = candidate.resolve(strict=True)
            if root not in resolved.parents or not resolved.is_file():
                raise ExportError(f"included path is not a regular file inside repository: {relative}")
            selected[relative] = resolved
    if not selected:
        raise ExportError("API export allowlist selected no files")
    return sorted(selected.items())


def _source_revision(root: Path, supplied: str | None) -> str:
    revision = supplied or os.environ.get("GITHUB_SHA")
    if not revision:
        try:
            revision = subprocess.check_output(
                ["git", "-C", str(root), "rev-parse", "HEAD"],
                text=True, stderr=subprocess.DEVNULL,
            ).strip()
        except (OSError, subprocess.CalledProcessError):
            revision = ""
    if not revision or not re.fullmatch(r"[0-9a-fA-F]{40,64}", revision):
        raise ExportError("an immutable 40-64 character source commit SHA is required")
    return revision.lower()


def build_plan(repo_root: Path, manifest_path: Path, source_revision: str | None = None) -> dict:
    root = repo_root.resolve(strict=True)
    manifest_file = manifest_path if manifest_path.is_absolute() else root / manifest_path
    manifest_file = manifest_file.resolve(strict=True)
    if root not in manifest_file.parents:
        raise ExportError("manifest must be inside the repository root")
    config = _load_yaml(manifest_file)
    if config.get("schema_version") != SCHEMA_VERSION:
        raise ExportError("unsupported api export schema_version")
    api_id = config.get("api_id")
    if not isinstance(api_id, str) or not SAFE_API_ID.fullmatch(api_id):
        raise ExportError("api_id must be a stable lowercase identifier")
    api_version = config.get("api_version")
    if not isinstance(api_version, str) or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", api_version):
        raise ExportError("api_version must use semantic version syntax")
    repository = config.get("source_repository")
    if not isinstance(repository, str) or not repository.startswith("https://"):
        raise ExportError("source_repository must be an HTTPS repository URL")
    includes = config.get("include")
    excludes = config.get("exclude", [])
    if not isinstance(includes, list) or not includes or not isinstance(excludes, list):
        raise ExportError("include must be a non-empty list and exclude must be a list")

    selected = _expand_allowlist(root, includes, excludes)
    paths = {name for name, _ in selected}
    routes_rel = _safe_relative(config.get("routes_file"), "routes_file").as_posix()
    if routes_rel not in paths:
        raise ExportError("routes_file must be explicitly included in the API allowlist")
    routes_doc = _load_yaml(root / routes_rel)
    routes = routes_doc.get("routes")
    if not isinstance(routes, list):
        raise ExportError("routes file must contain a routes list")
    route_keys: set[tuple[str, str]] = set()
    route_records = []
    for index, route in enumerate(routes):
        if not isinstance(route, dict):
            raise ExportError(f"route {index} must be a mapping")
        path = route.get("path")
        method = route.get("method")
        script = _safe_relative(route.get("script"), f"route {index} script").as_posix()
        if not isinstance(path, str) or not path.startswith("/") or ".." in path.split("/"):
            raise ExportError(f"route {index} has an unsafe URL path")
        if method not in METHODS:
            raise ExportError(f"route {index} has an unsupported method")
        if "auth" in route and not isinstance(route["auth"], bool):
            raise ExportError(f"route {index} auth must be boolean")
        if script not in paths:
            raise ExportError(f"route adapter is not in API allowlist: {script}")
        key = (method, path)
        if key in route_keys:
            raise ExportError(f"duplicate API route: {method} {path}")
        route_keys.add(key)
        route_records.append({"method": method, "path": path, "script": script, "auth": route.get("auth", False)})

    entries = []
    for relative, absolute in selected:
        data = absolute.read_bytes()
        if any(pattern.search(data) for pattern in SECRET_PATTERNS):
            raise ExportError(f"secret-like material detected in API export path: {relative}")
        entries.append({
            "path": relative,
            "size": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
        })
    revision = _source_revision(root, source_revision)
    payload = {
        "schema_version": SCHEMA_VERSION,
        "api": {"id": api_id, "version": api_version, "source_repository": repository},
        "source": {"commit": revision},
        "routes": sorted(route_records, key=lambda item: (item["path"], item["method"], item["script"])),
        "files": entries,
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    payload["export_digest"] = hashlib.sha256(canonical).hexdigest()
    return payload


def write_export(plan: dict, repo_root: Path, output: Path) -> None:
    root = repo_root.resolve(strict=True)
    destination = output.resolve()
    if destination == root or root in destination.parents:
        raise ExportError("export destination must be outside the source repository")
    if destination.exists():
        raise ExportError("export destination must not already exist")
    destination.mkdir(parents=True)
    try:
        for entry in plan["files"]:
            source = root / entry["path"]
            cursor = root
            for part in _safe_relative(entry["path"], "export path").parts:
                cursor = cursor / part
                if cursor.is_symlink():
                    raise ExportError(f"symlink appeared after planning: {entry['path']}")
            resolved = source.resolve(strict=True)
            if root not in resolved.parents or not resolved.is_file():
                raise ExportError(f"export path escaped repository after planning: {entry['path']}")
            target = destination / entry["path"]
            target.parent.mkdir(parents=True, exist_ok=True)
            data = resolved.read_bytes()
            if hashlib.sha256(data).hexdigest() != entry["sha256"]:
                raise ExportError(f"source changed after planning: {entry['path']}")
            target.write_bytes(data)
        (destination / "api-export-manifest.json").write_text(
            json.dumps(plan, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
    except Exception:
        import shutil
        shutil.rmtree(destination, ignore_errors=True)
        raise


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=Path.cwd())
    parser.add_argument("--manifest", type=Path, default=Path("config/api-export.yml"))
    parser.add_argument("--source-revision")
    parser.add_argument("--export", action="store_true", help="write an API-only staging bundle")
    parser.add_argument("--output", type=Path, help="new destination outside the source repository")
    args = parser.parse_args()
    try:
        plan = build_plan(args.repo_root, args.manifest, args.source_revision)
        if args.export:
            if args.output is None:
                raise ExportError("--export requires --output")
            write_export(plan, args.repo_root, args.output)
            print(json.dumps({"status": "exported_to_staging", "output": str(args.output), "export_digest": plan["export_digest"]}, sort_keys=True))
        else:
            print(json.dumps({"status": "plan_only", "writes_performed": 0, "plan": plan}, sort_keys=True))
        return 0
    except (ExportError, OSError) as exc:
        print(f"api-export: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

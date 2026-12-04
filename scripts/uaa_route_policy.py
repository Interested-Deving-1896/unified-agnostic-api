"""Shared fail-closed validation for UAAPI route manifests."""
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

import yaml

ALLOWED_METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS", "ANY"}
_VALID_ROUTE_PATH = re.compile(r"^/[A-Za-z0-9_:/.-]*$")


def load_routes(routes_file: str, repo_root: str) -> list[dict[str, Any]]:
    root = Path(repo_root).resolve()
    adapters_root = (root / "adapters").resolve()
    with open(routes_file, encoding="utf-8") as stream:
        config = yaml.safe_load(stream) or {}
    raw_routes = config.get("routes", [])
    if not isinstance(raw_routes, list):
        raise ValueError("route manifest must contain a routes list")

    routes: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for index, route in enumerate(raw_routes):
        if not isinstance(route, dict):
            raise ValueError(f"route {index} must be a mapping")
        path = route.get("path")
        method = route.get("method")
        script = route.get("script")
        auth = route.get("auth", False)
        if not isinstance(path, str) or not _VALID_ROUTE_PATH.fullmatch(path):
            raise ValueError(f"route {index} has an invalid absolute path")
        if path.startswith("//") or "//" in path or any(part in {".", ".."} for part in path.split("/")):
            raise ValueError(f"route {index} has a non-canonical path")
        if not isinstance(method, str) or method.upper() not in ALLOWED_METHODS:
            raise ValueError(f"route {index} has an unsupported or missing HTTP method")
        method = method.upper()
        if not isinstance(auth, bool):
            raise ValueError(f"route {index} auth must be a boolean")
        if not isinstance(script, str) or not script or os.path.isabs(script):
            raise ValueError(f"route {index} has an invalid adapter path")
        candidate = (root / script).resolve()
        if os.path.commonpath((str(adapters_root), str(candidate))) != str(adapters_root):
            raise ValueError(f"route {index} adapter must be inside adapters/")
        if not candidate.is_file():
            raise ValueError(f"route {index} adapter does not exist: {script}")
        key = (method, path)
        if key in seen:
            raise ValueError(f"duplicate route declaration: {method} {path}")
        seen.add(key)
        normalized = dict(route)
        normalized["path"] = path
        normalized["method"] = method
        normalized["script_abs"] = str(candidate)
        normalized["auth"] = auth
        routes.append(normalized)
    return routes

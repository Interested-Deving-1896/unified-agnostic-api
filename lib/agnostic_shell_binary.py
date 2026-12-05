"""Offline contract validation for the Agnostic Shell Binary Engine.

This module validates declarative requests only. It does not read source files,
compile code, download toolchains, execute artifacts, or access providers.
"""
from __future__ import annotations

import re
from typing import Any

SCHEMA_VERSION = "1.0"
ENGINE_ID = "agnostic-shell-binary"
SUPPORTED_OPERATIONS = frozenset({"inspect", "validate", "plan"})
SUPPORTED_INTERPRETERS = frozenset({
    "sh", "bash", "dash", "ksh", "zsh", "fish", "pwsh", "powershell"
})
SUPPORTED_FEATURES = frozenset({
    "script_wrapper", "runtime_metadata", "reproducible_build", "sbom",
    "provenance", "shell_completion"
})
PROHIBITED_FEATURES = frozenset({
    "binary_to_shellcode", "payload_generation", "evasion", "stealth_loader",
    "in_memory_execution", "persistence", "anti_analysis",
    "polymorphic_mutation", "encryption", "obfuscation"
})


class ContractError(ValueError):
    """Raised when a request violates the ASBE contract."""


def validate_request(request: dict[str, Any]) -> dict[str, Any]:
    """Validate a request and return a normalized, non-executable summary."""
    if not isinstance(request, dict):
        raise ContractError("request must be an object")
    if request.get("schema_version") != SCHEMA_VERSION:
        raise ContractError("unsupported schema_version")
    if request.get("engine") != ENGINE_ID:
        raise ContractError("engine identifier mismatch")
    operation = request.get("operation")
    if operation not in SUPPORTED_OPERATIONS:
        raise ContractError("operation is not supported by the offline contract")

    source = request.get("source")
    if not isinstance(source, dict):
        raise ContractError("source must be an object")
    path = source.get("path")
    if not isinstance(path, str) or not path.strip() or "\x00" in path:
        raise ContractError("source.path must be a non-empty path string")
    digest = source.get("sha256")
    if not isinstance(digest, str) or not re.fullmatch(r"[a-fA-F0-9]{64}", digest):
        raise ContractError("source.sha256 must be a SHA-256 hex digest")
    interpreter = source.get("interpreter")
    if interpreter not in SUPPORTED_INTERPRETERS:
        raise ContractError("source.interpreter is not supported")

    policy = request.get("policy")
    required_false = ("network", "execute_artifact", "install_artifact", "allow_obfuscation")
    if not isinstance(policy, dict):
        raise ContractError("policy must be an object")
    for key in required_false:
        if policy.get(key) is not False:
            raise ContractError(f"policy.{key} must be false")

    features = request.get("requested_features", [])
    if not isinstance(features, list) or any(not isinstance(item, str) for item in features):
        raise ContractError("requested_features must be a list of strings")
    if len(features) != len(set(features)):
        raise ContractError("requested_features must not contain duplicates")
    prohibited = sorted(set(features) & PROHIBITED_FEATURES)
    if prohibited:
        raise ContractError("prohibited feature requested: " + ", ".join(prohibited))
    unknown = sorted(set(features) - SUPPORTED_FEATURES)
    if unknown:
        raise ContractError("unknown feature requested: " + ", ".join(unknown))

    target = request.get("target", {})
    if not isinstance(target, dict):
        raise ContractError("target must be an object")
    if target and target.get("platform") not in (None, "linux-elf"):
        raise ContractError("only linux-elf is described by the initial contract")

    return {
        "schema_version": SCHEMA_VERSION,
        "engine": ENGINE_ID,
        "operation": operation,
        "source_sha256": digest.lower(),
        "interpreter": interpreter,
        "target_platform": target.get("platform", "unspecified"),
        "features": sorted(features),
        "execution": "not-performed",
        "network": "disabled",
        "installation": "not-performed",
    }

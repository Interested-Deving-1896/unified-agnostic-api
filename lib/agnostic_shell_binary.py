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


RESULT_STATUSES = frozenset({
    "succeeded", "validation_failed", "unsupported_target", "policy_denied",
    "toolchain_unavailable", "isolation_failed", "build_failed", "evidence_failed"
})


def validate_result(result: dict[str, Any]) -> dict[str, Any]:
    """Validate result/evidence invariants without opening or executing artifacts."""
    if not isinstance(result, dict):
        raise ContractError("result must be an object")
    required = {
        "schema_version", "engine", "status", "request_sha256",
        "source_sha256", "target", "execution", "network"
    }
    missing = sorted(required - result.keys())
    if missing:
        raise ContractError("result is missing required fields: " + ", ".join(missing))
    if result["schema_version"] != SCHEMA_VERSION or result["engine"] != ENGINE_ID:
        raise ContractError("result schema or engine identifier mismatch")
    if result["status"] not in RESULT_STATUSES:
        raise ContractError("result.status is unsupported")

    def digest(value: Any, field: str) -> str:
        if not isinstance(value, str) or not re.fullmatch(r"[a-fA-F0-9]{64}", value):
            raise ContractError(f"{field} must be a SHA-256 hex digest")
        return value.lower()

    request_digest = digest(result["request_sha256"], "request_sha256")
    source_digest = digest(result["source_sha256"], "source_sha256")
    if result["execution"] != "not-performed" or result["network"] != "disabled":
        raise ContractError("result must attest no execution and disabled network")
    target = result["target"]
    if not isinstance(target, dict) or target.get("platform") != "linux-elf":
        raise ContractError("result.target must describe linux-elf")
    if target.get("architecture") not in {"x86_64", "aarch64", "i386", "riscv64"}:
        raise ContractError("result.target.architecture is unsupported")
    if target.get("libc", "unknown") not in {"glibc", "musl", "unknown"}:
        raise ContractError("result.target.libc is unsupported")

    if result["status"] != "succeeded":
        if "artifact" in result:
            raise ContractError("failed results must not claim an artifact")
        return {
            "status": result["status"], "request_sha256": request_digest,
            "source_sha256": source_digest, "execution": "not-performed",
            "network": "disabled"
        }

    toolchain = result.get("toolchain")
    if not isinstance(toolchain, dict) or toolchain.get("compiler") not in {"gcc", "clang"}:
        raise ContractError("successful result requires a supported toolchain")
    if not isinstance(toolchain.get("version"), str) or not toolchain["version"].strip():
        raise ContractError("toolchain.version must be non-empty")
    container = toolchain.get("container_digest")
    if not isinstance(container, str) or not re.fullmatch(r"sha256:[a-fA-F0-9]{64}", container):
        raise ContractError("toolchain.container_digest must be a SHA-256 image digest")

    artifact = result.get("artifact")
    if not isinstance(artifact, dict):
        raise ContractError("successful result requires artifact evidence")
    path = artifact.get("path")
    if not isinstance(path, str) or not path or "\\" in path or any(ord(c) < 32 for c in path):
        raise ContractError("artifact.path must be a safe relative POSIX path")
    from pathlib import PurePosixPath
    parsed_path = PurePosixPath(path)
    if parsed_path.is_absolute() or any(part in {".", ".."} for part in parsed_path.parts):
        raise ContractError("artifact.path must not be absolute or traverse directories")
    if artifact.get("format") != "linux-elf":
        raise ContractError("artifact.format must be linux-elf")
    artifact_digest = digest(artifact.get("sha256"), "artifact.sha256")

    dependencies = result.get("runtime_dependencies")
    if not isinstance(dependencies, list):
        raise ContractError("successful result requires runtime_dependencies")
    for item in dependencies:
        if not isinstance(item, dict) or not isinstance(item.get("name"), str) or not item["name"].strip():
            raise ContractError("runtime dependency requires a non-empty name")
        if item.get("kind") not in {"interpreter", "runtime_library", "utility"}:
            raise ContractError("runtime dependency kind is unsupported")
        if "version" in item and not isinstance(item["version"], str):
            raise ContractError("runtime dependency version must be a string")

    evidence = result.get("evidence")
    if not isinstance(evidence, dict):
        raise ContractError("successful result requires evidence")
    evidence_digest = digest(evidence.get("artifact_sha256"), "evidence.artifact_sha256")
    digest(evidence.get("provenance_sha256"), "evidence.provenance_sha256")
    digest(evidence.get("sbom_sha256"), "evidence.sbom_sha256")
    if evidence_digest != artifact_digest:
        raise ContractError("evidence.artifact_sha256 must match artifact.sha256")
    if not isinstance(evidence.get("reproducible"), bool):
        raise ContractError("evidence.reproducible must be boolean")

    return {
        "status": "succeeded", "request_sha256": request_digest,
        "source_sha256": source_digest, "artifact_sha256": artifact_digest,
        "execution": "not-performed", "network": "disabled"
    }

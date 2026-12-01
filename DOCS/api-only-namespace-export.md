# API-only namespace export

## Purpose

The UAAPI export planner selects an explicitly declared API runtime and contract surface for handoff to a downstream namespace owner. It does not export the entire repository and does not create, mount, activate or publish a BDFS namespace.

## Included API material

The canonical allowlist is in config/api-export.yml. It currently includes route and toggle/hook manifests, route adapters, shared API libraries, server runtime scripts, adapter-authoring documentation and the project API README. The CLI, repository workflows, arbitrary project files and build outputs are not included.

Secret-like paths are excluded by policy. The exporter also rejects recognized private-key headers and common GitHub/AWS token formats in selected file contents. This is a defense-in-depth check, not a general-purpose secret scanner; CI secret scanning and review remain required.

## Usage

Plan-only is the default and performs no writes:

    python scripts/export-api-namespace.py --source-revision <40-64-char-commit-sha>

Create an API-only staging bundle only with an explicit destination outside the source repository:

    python scripts/export-api-namespace.py --export --output /tmp/uaapi-export --source-revision <commit-sha>

The output contains the allowlisted API files and api-export-manifest.json with route ownership, immutable source revision, file sizes, SHA-256 digests and a deterministic export digest.

## Ownership boundary

- UAAPI defines and validates its API export surface.
- FSA Multi-API composes UAAPI, FSA-API and opted-in extensions; FSA AAE owns orchestration, authorization and evidence.
- BDFS owns the actual Blended Namespace format, materialization, metadata semantics and verification.

The staging export is not a BDFS namespace. Do not describe it as one until a BDFS-owned API accepts it and returns an independently verified namespace reference.

import importlib.util
import json
from pathlib import Path

import pytest
import yaml

MODULE_PATH = Path(__file__).parents[1] / "scripts" / "export-api-namespace.py"
SPEC = importlib.util.spec_from_file_location("api_namespace_export", MODULE_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)

SHA = "a" * 40


def fixture_repo(tmp_path):
    (tmp_path / "config").mkdir()
    (tmp_path / "adapters" / "meta").mkdir(parents=True)
    (tmp_path / "lib").mkdir()
    (tmp_path / "server").mkdir()
    (tmp_path / "docs").mkdir()
    (tmp_path / "config" / "routes.yml").write_text(
        yaml.safe_dump({"routes": [{"path": "/health", "script": "adapters/meta/health.sh", "method": "GET"}]}),
        encoding="utf-8",
    )
    (tmp_path / "config" / "toggles.yml").write_text("toggles: {}\n", encoding="utf-8")
    (tmp_path / "config" / "hooks.json").write_text("{}\n", encoding="utf-8")
    (tmp_path / "adapters" / "meta" / "health.sh").write_text("#!/bin/sh\nprintf ok\n", encoding="utf-8")
    (tmp_path / "lib" / "adapter.sh").write_text("# shared API helpers\n", encoding="utf-8")
    (tmp_path / "server" / "start.sh").write_text("#!/bin/sh\n", encoding="utf-8")
    (tmp_path / "docs" / "adapter-authoring.md").write_text("# API contract\n", encoding="utf-8")
    (tmp_path / "README.md").write_text("# API\n", encoding="utf-8")
    (tmp_path / "application.bin").write_text("not api\n", encoding="utf-8")
    manifest = {
        "schema_version": "1.0", "api_id": "uaapi", "api_version": "1.0.0",
        "source_repository": "https://example.invalid/uaapi", "routes_file": "config/routes.yml",
        "include": ["config/api-export.yml", "config/routes.yml", "config/toggles.yml", "config/hooks.json",
                    "adapters/**/*.sh", "lib/**/*.sh", "server/**/*.sh", "docs/adapter-authoring.md", "README.md"],
        "exclude": [],
    }
    (tmp_path / "config" / "api-export.yml").write_text(yaml.safe_dump(manifest), encoding="utf-8")
    return tmp_path, tmp_path / "config" / "api-export.yml"


def test_plan_is_deterministic_and_does_not_write(tmp_path):
    root, manifest = fixture_repo(tmp_path)
    before = sorted(p.relative_to(root).as_posix() for p in root.rglob("*"))
    first = MODULE.build_plan(root, manifest, SHA)
    second = MODULE.build_plan(root, manifest, SHA)
    after = sorted(p.relative_to(root).as_posix() for p in root.rglob("*"))
    assert first == second
    assert first["export_digest"] == second["export_digest"]
    assert before == after
    assert all(item["path"] != "application.bin" for item in first["files"])


def test_route_adapter_must_be_allowlisted(tmp_path):
    root, manifest = fixture_repo(tmp_path)
    doc = yaml.safe_load(manifest.read_text())
    doc["include"].remove("adapters/**/*.sh")
    manifest.write_text(yaml.safe_dump(doc))
    with pytest.raises(MODULE.ExportError, match="not in API allowlist"):
        MODULE.build_plan(root, manifest, SHA)


def test_rejects_duplicate_routes(tmp_path):
    root, manifest = fixture_repo(tmp_path)
    route_file = root / "config" / "routes.yml"
    route_file.write_text(yaml.safe_dump({"routes": [
        {"path": "/health", "script": "adapters/meta/health.sh", "method": "GET"},
        {"path": "/health", "script": "adapters/meta/health.sh", "method": "GET"},
    ]}))
    with pytest.raises(MODULE.ExportError, match="duplicate API route"):
        MODULE.build_plan(root, manifest, SHA)


def test_rejects_symlink(tmp_path):
    root, manifest = fixture_repo(tmp_path)
    target = root / "adapters" / "meta" / "health.sh"
    target.unlink()
    target.symlink_to(root / "README.md")
    with pytest.raises(MODULE.ExportError, match="symlink"):
        MODULE.build_plan(root, manifest, SHA)


def test_rejects_traversal_in_route_script(tmp_path):
    root, manifest = fixture_repo(tmp_path)
    route_file = root / "config" / "routes.yml"
    route_file.write_text(yaml.safe_dump({"routes": [
        {"path": "/health", "script": "../outside.sh", "method": "GET"},
    ]}))
    with pytest.raises(MODULE.ExportError, match="unsafe path"):
        MODULE.build_plan(root, manifest, SHA)


def test_rejects_secret_like_content(tmp_path):
    root, manifest = fixture_repo(tmp_path)
    (root / "adapters" / "meta" / "health.sh").write_text("TOKEN=ghp_" + "A" * 30)
    with pytest.raises(MODULE.ExportError, match="secret-like"):
        MODULE.build_plan(root, manifest, SHA)


def test_export_is_staged_and_has_manifest(tmp_path):
    root, manifest = fixture_repo(tmp_path)
    plan = MODULE.build_plan(root, manifest, SHA)
    output = tmp_path.parent / (tmp_path.name + "-staging")
    MODULE.write_export(plan, root, output)
    assert (output / "api-export-manifest.json").is_file()
    exported = json.loads((output / "api-export-manifest.json").read_text())
    assert exported["export_digest"] == plan["export_digest"]
    assert (output / "adapters" / "meta" / "health.sh").is_file()


def test_export_rejects_destination_inside_source(tmp_path):
    root, manifest = fixture_repo(tmp_path)
    plan = MODULE.build_plan(root, manifest, SHA)
    with pytest.raises(MODULE.ExportError, match="outside"):
        MODULE.write_export(plan, root, root / "out")


def test_root_secret_path_is_excluded_even_with_broad_glob(tmp_path):
    root, manifest = fixture_repo(tmp_path)
    (root / ".env").write_text("PASSWORD=do-not-export", encoding="utf-8")
    doc = yaml.safe_load(manifest.read_text())
    doc["include"] = ["**/*"]
    manifest.write_text(yaml.safe_dump(doc), encoding="utf-8")
    plan = MODULE.build_plan(root, manifest, SHA)
    assert all(item["path"] != ".env" for item in plan["files"])


def test_export_rechecks_source_after_plan(tmp_path):
    root, manifest = fixture_repo(tmp_path)
    plan = MODULE.build_plan(root, manifest, SHA)
    target = root / "adapters" / "meta" / "health.sh"
    target.write_text("#!/bin/sh\\nprintf changed\\n", encoding="utf-8")
    output = tmp_path.parent / (tmp_path.name + "-stale-staging")
    with pytest.raises(MODULE.ExportError, match="source changed after planning"):
        MODULE.write_export(plan, root, output)
    assert not output.exists()

import json
import pathlib
import unittest

from lib.agnostic_shell_binary import ContractError, validate_request, validate_result


def valid_request():
    return {
        "schema_version": "1.0",
        "engine": "agnostic-shell-binary",
        "operation": "plan",
        "source": {
            "path": "scripts/hello.sh",
            "sha256": "a" * 64,
            "interpreter": "bash",
            "shebang": "#!/usr/bin/env bash"
        },
        "target": {"platform": "linux-elf", "architecture": "x86_64"},
        "policy": {
            "network": False,
            "execute_artifact": False,
            "install_artifact": False,
            "allow_obfuscation": False
        },
        "requested_features": ["script_wrapper", "provenance"]
    }


class AgnosticShellBinaryContractTests(unittest.TestCase):
    def test_result_schema_requires_complete_evidence_on_success(self):
        root = pathlib.Path(__file__).resolve().parents[1]
        schema = json.loads((root / "contracts/agnostic-shell-binary-result.schema.json").read_text())
        self.assertEqual(schema["properties"]["status"]["enum"], [
            "succeeded", "validation_failed", "unsupported_target", "policy_denied",
            "toolchain_unavailable", "isolation_failed", "build_failed", "evidence_failed"
        ])
        success = schema["allOf"][0]
        self.assertEqual(
            set(success["then"]["required"]),
            {"toolchain", "artifact", "runtime_dependencies", "evidence"}
        )
        self.assertEqual(schema["properties"]["execution"]["const"], "not-performed")
        self.assertEqual(schema["properties"]["network"]["const"], "disabled")
        self.assertIn("artifact", schema["properties"])
        self.assertEqual(schema["properties"]["artifact"]["properties"]["path"]["pattern"],
                         "^(?!/)(?!.*(?:^|/)\\.\\.?(/|$))[A-Za-z0-9._/-]+$")

    def test_result_schema_rejects_artifacts_for_failed_statuses(self):
        root = pathlib.Path(__file__).resolve().parents[1]
        schema = json.loads((root / "contracts/agnostic-shell-binary-result.schema.json").read_text())
        self.assertEqual(schema["allOf"][0]["else"]["not"]["required"], ["artifact"])
        evidence = schema["properties"]["evidence"]["required"]
        self.assertEqual(set(evidence), {
            "artifact_sha256", "provenance_sha256", "sbom_sha256", "reproducible"
        })

    def test_accepts_non_executing_plan(self):
        result = validate_request(valid_request())
        self.assertEqual(result["execution"], "not-performed")
        self.assertEqual(result["network"], "disabled")
        self.assertEqual(result["source_sha256"], "a" * 64)

    def test_rejects_build_or_execute_operation(self):
        request = valid_request()
        request["operation"] = "build"
        with self.assertRaises(ContractError):
            validate_request(request)

    def test_rejects_network_or_execution_policy(self):
        for field in ("network", "execute_artifact", "install_artifact", "allow_obfuscation"):
            request = valid_request()
            request["policy"][field] = True
            with self.subTest(field=field), self.assertRaises(ContractError):
                validate_request(request)

    def test_rejects_shellcode_and_evasion_features(self):
        for feature in ("binary_to_shellcode", "payload_generation", "evasion",
                        "stealth_loader", "in_memory_execution", "persistence",
                        "anti_analysis", "polymorphic_mutation", "obfuscation"):
            request = valid_request()
            request["requested_features"] = [feature]
            with self.subTest(feature=feature), self.assertRaises(ContractError):
                validate_request(request)

    def test_rejects_invalid_digest_and_interpreter(self):
        request = valid_request()
        request["source"]["sha256"] = "not-a-digest"
        with self.assertRaises(ContractError):
            validate_request(request)
        request = valid_request()
        request["source"]["interpreter"] = "unknown-shell"
        with self.assertRaises(ContractError):
            validate_request(request)

    def test_rejects_non_linux_target(self):
        request = valid_request()
        request["target"]["platform"] = "windows-pe"
        with self.assertRaises(ContractError):
            validate_request(request)

    def test_rejects_duplicate_features(self):
        request = valid_request()
        request["requested_features"] = ["provenance", "provenance"]
        with self.assertRaises(ContractError):
            validate_request(request)


    def test_accepts_complete_result_with_matching_artifact_evidence(self):
        digest = "b" * 64
        result = {
            "schema_version": "1.0", "engine": "agnostic-shell-binary",
            "status": "succeeded", "request_sha256": "c" * 64,
            "source_sha256": "a" * 64,
            "target": {"platform": "linux-elf", "architecture": "x86_64"},
            "execution": "not-performed", "network": "disabled",
            "toolchain": {"compiler": "clang", "version": "18.1",
                          "container_digest": "sha256:" + "d" * 64},
            "artifact": {"path": "artifacts/hello", "sha256": digest, "format": "linux-elf"},
            "runtime_dependencies": [{"name": "bash", "kind": "interpreter"}],
            "evidence": {"artifact_sha256": digest, "provenance_sha256": "e" * 64,
                         "sbom_sha256": "f" * 64, "reproducible": True}
        }
        self.assertEqual(validate_result(result)["artifact_sha256"], digest)

    def test_rejects_artifact_evidence_digest_mismatch(self):
        result = self._valid_success_result()
        result["evidence"]["artifact_sha256"] = "9" * 64
        with self.assertRaises(ContractError):
            validate_result(result)

    def test_rejects_unsafe_artifact_paths(self):
        for path in ("/tmp/hello", "../hello", "artifacts/../hello", r"artifacts\hello"):
            result = self._valid_success_result()
            result["artifact"]["path"] = path
            with self.subTest(path=path), self.assertRaises(ContractError):
                validate_result(result)

    def test_rejects_failed_result_claiming_artifact(self):
        result = self._valid_success_result()
        result["status"] = "build_failed"
        with self.assertRaises(ContractError):
            validate_result(result)

    def test_rejects_result_that_claims_execution_or_network(self):
        for field, value in (("execution", "performed"), ("network", "enabled")):
            result = self._valid_success_result()
            result[field] = value
            with self.subTest(field=field), self.assertRaises(ContractError):
                validate_result(result)

    @staticmethod
    def _valid_success_result():
        digest = "b" * 64
        return {
            "schema_version": "1.0", "engine": "agnostic-shell-binary",
            "status": "succeeded", "request_sha256": "c" * 64,
            "source_sha256": "a" * 64,
            "target": {"platform": "linux-elf", "architecture": "x86_64"},
            "execution": "not-performed", "network": "disabled",
            "toolchain": {"compiler": "clang", "version": "18.1",
                          "container_digest": "sha256:" + "d" * 64},
            "artifact": {"path": "artifacts/hello", "sha256": digest, "format": "linux-elf"},
            "runtime_dependencies": [{"name": "bash", "kind": "interpreter"}],
            "evidence": {"artifact_sha256": digest, "provenance_sha256": "e" * 64,
                         "sbom_sha256": "f" * 64, "reproducible": True}
        }


if __name__ == "__main__":
    unittest.main()

import json
import pathlib
import unittest

from lib.agnostic_shell_binary import ContractError, validate_request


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


if __name__ == "__main__":
    unittest.main()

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

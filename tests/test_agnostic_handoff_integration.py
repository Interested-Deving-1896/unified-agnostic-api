import json
import tempfile
import unittest
from pathlib import Path
from scripts.agnostic_handoff_integration import execute


class CrossRepositoryHarnessTests(unittest.TestCase):
    def test_orders_all_four_components_and_defaults_to_read_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            inputs = {}
            for name in ("envelope.json", "artifact.bin", "profile.json"):
                path = root / name
                path.write_text("{}")
                inputs[name] = path
            scripts = {}
            for name, payload in {
                "uaapi.py": {"valid": True},
                "fsa.py": {"execution": {"mode": "dry-run-only"}},
                "kport.py": {"compatible": True},
                "bdfs.py": {"valid": True, "staged": False},
            }.items():
                script = root / name
                script.write_text(
                    "import json" + chr(10) + "print(" + repr(json.dumps(payload)) + ")" + chr(10),
                    encoding="utf-8",
                )
                scripts[name] = script
            class Args:
                envelope = inputs["envelope.json"]
                artifact = inputs["artifact.bin"]
                profile = inputs["profile.json"]
                allowed_recipient = "BDFS/consumer"
                uaapi_validator = scripts["uaapi.py"]
                fsa_planner = scripts["fsa.py"]
                kport_compat = scripts["kport.py"]
                bdfs_stage = scripts["bdfs.py"]
                stage = False
                quarantine = None
            result = execute(Args())
            self.assertEqual([x["component"] for x in result["stages"]], ["uaapi", "fsa", "kport", "bdfs"])
            self.assertEqual(result["mode"], "validation-only")
            self.assertFalse(result["provider_transfer"])
            self.assertEqual(result["global_gate_1011"], "not_resolved")

    def test_rejects_missing_or_symlink_component(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            regular = root / "regular.py"; regular.write_text("print('{}')")
            link = root / "link.py"; link.symlink_to(regular)
            from scripts.agnostic_handoff_integration import require_regular
            with self.assertRaises(ValueError):
                require_regular(link, "test component")


if __name__ == "__main__":
    unittest.main()

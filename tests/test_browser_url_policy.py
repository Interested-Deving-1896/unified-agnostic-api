#!/usr/bin/env python3
"""Offline adversarial tests for the browser URL/DNS policy."""
import importlib.util
import json
import os
from pathlib import Path
import socket
import subprocess
import tempfile
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "scripts" / "browser-url-policy.py"
SPEC = importlib.util.spec_from_file_location("browser_url_policy", MODULE_PATH)
policy = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(policy)


def answer(*addresses):
    return [
        (socket.AF_INET, socket.SOCK_STREAM, 6, "", (address, 443))
        for address in addresses
    ]


class BrowserUrlPolicyTests(unittest.TestCase):
    def resolver(self, records):
        def lookup(host, port, **kwargs):
            self.assertEqual(host, "docs.example.test")
            self.assertEqual(port, 443)
            self.assertEqual(kwargs.get("family"), socket.AF_INET)
            return records
        return lookup

    def test_allowlisted_https_url_is_normalized_and_pinned(self):
        result = policy.validate_url(
            "https://DOCS.example.test:443/guide?q=1#fragment",
            {"docs.example.test"},
            self.resolver(answer("93.184.216.34")),
        )
        self.assertEqual(result, {
            "url": "https://docs.example.test/guide?q=1",
            "host": "docs.example.test",
            "ip": "93.184.216.34",
            "port": 443,
        })

    def test_default_path_is_inserted(self):
        result = policy.validate_url(
            "https://docs.example.test",
            {"docs.example.test"},
            self.resolver(answer("93.184.216.34")),
        )
        self.assertEqual(result["url"], "https://docs.example.test/")

    def test_rejects_empty_allowlist(self):
        with self.assertRaisesRegex(ValueError, "required"):
            policy.validate_url("https://docs.example.test/", set(),
                                self.resolver(answer("93.184.216.34")))

    def test_rejects_host_not_allowlisted(self):
        with self.assertRaisesRegex(ValueError, "not in"):
            policy.validate_url("https://other.example.test/", {"docs.example.test"},
                                self.resolver(answer("93.184.216.34")))

    def test_rejects_http(self):
        with self.assertRaisesRegex(ValueError, "HTTPS"):
            policy.validate_url("http://docs.example.test/", {"docs.example.test"})

    def test_rejects_nonstandard_port(self):
        with self.assertRaisesRegex(ValueError, "port 443"):
            policy.validate_url("https://docs.example.test:8443/", {"docs.example.test"})

    def test_rejects_embedded_credentials(self):
        with self.assertRaisesRegex(ValueError, "credentials"):
            policy.validate_url("https://user:pass@docs.example.test/",
                                {"docs.example.test"})

    def test_rejects_ip_literal(self):
        with self.assertRaisesRegex(ValueError, "IP-literal"):
            policy.validate_url("https://93.184.216.34/", {"93.184.216.34"})

    def test_rejects_loopback_dns_answer(self):
        with self.assertRaisesRegex(ValueError, "non-public"):
            policy.validate_url("https://docs.example.test/", {"docs.example.test"},
                                self.resolver(answer("127.0.0.1")))

    def test_rejects_private_dns_answer(self):
        with self.assertRaisesRegex(ValueError, "non-public"):
            policy.validate_url("https://docs.example.test/", {"docs.example.test"},
                                self.resolver(answer("10.0.0.8")))

    def test_rejects_mixed_public_and_private_dns_answers(self):
        with self.assertRaisesRegex(ValueError, "non-public"):
            policy.validate_url("https://docs.example.test/", {"docs.example.test"},
                                self.resolver(answer("93.184.216.34", "192.168.1.10")))

    def test_rejects_empty_dns_result(self):
        with self.assertRaisesRegex(ValueError, "no public IPv4"):
            policy.validate_url("https://docs.example.test/", {"docs.example.test"},
                                self.resolver([]))

    def test_rejects_dns_failure(self):
        def fail(*args, **kwargs):
            raise socket.gaierror("fixture DNS failure")
        with self.assertRaisesRegex(ValueError, "resolution failed"):
            policy.validate_url("https://docs.example.test/", {"docs.example.test"}, fail)

    def test_rejects_control_characters_and_oversized_url(self):
        for value in ("https://docs.example.test/\nheader", "https://docs.example.test/" + "a" * 2050):
            with self.subTest(value=value[:40]), self.assertRaises(ValueError):
                policy.validate_url(value, {"docs.example.test"})

    def test_cli_rejects_duplicate_json_keys(self):
        result = subprocess.run(
            [sys.executable, str(MODULE_PATH)],
            input='{"url":"https://docs.example.test/","url":"https://evil.test/"}',
            text=True, capture_output=True,
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("duplicate JSON", result.stderr)

    def test_cli_rejects_non_finite_json_numbers(self):
        result = subprocess.run(
            [sys.executable, str(MODULE_PATH)],
            input='{"url":"https://docs.example.test/","extra":NaN}',
            text=True, capture_output=True,
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("non-finite", result.stderr)

    def test_bounded_curl_enforces_streaming_byte_limit(self):
        helper = ROOT / "scripts" / "bounded-curl.py"
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out.bin"
            errors = Path(directory) / "err.txt"
            exact = subprocess.run([
                sys.executable, str(helper), "--output", str(output),
                "--stderr", str(errors), "--limit", "8", "--",
                sys.executable, "-c", "import sys; sys.stdout.buffer.write(b'12345678')"
            ], capture_output=True, text=True, timeout=5)
            self.assertEqual(exact.returncode, 0, exact.stderr)
            self.assertEqual(output.read_bytes(), b"12345678")
            oversized = subprocess.run([
                sys.executable, str(helper), "--output", str(output),
                "--stderr", str(errors), "--limit", "8", "--",
                sys.executable, "-c", "import sys; sys.stdout.buffer.write(b'1234567890')"
            ], capture_output=True, text=True, timeout=5)
            self.assertEqual(oversized.returncode, 3)
            self.assertLessEqual(output.stat().st_size, 8)

    def test_scraper_pins_address_and_disables_redirects(self):
        source = (ROOT / "adapters" / "browser" / "scrape.sh").read_text()
        self.assertIn('--resolve "$HOST:443:$IP"', source)
        self.assertIn("--max-redirs 0", source)
        self.assertIn("--noproxy '*'", source)
        self.assertIn("--max-time 15", source)
        self.assertIn("--max-filesize 1048576", source)
        self.assertIn("bounded-curl.py", source)
        self.assertIn("--limit 1048576", source)
        self.assertIn("streaming_limit_enforced", source)
        self.assertNotIn("curl -sfL", source)

    def test_screenshot_adapter_fails_closed_without_launching_browser(self):
        source = (ROOT / "adapters" / "browser" / "screenshot.sh").read_text()
        self.assertIn("respond_error 503", source)
        self.assertIn("disabled pending sandboxed browser execution", source)
        self.assertNotIn("--no-sandbox", source)
        self.assertNotIn("chromium", source.lower())
        self.assertNotIn("tools/screenshot.js", source)
        env = os.environ.copy()
        env.pop("UAA_AUTH", None)
        result = subprocess.run(
            ["bash", str(ROOT / "adapters" / "browser" / "screenshot.sh")],
            text=True, capture_output=True, env=env, timeout=5,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("screenshot capture is disabled", result.stdout)

    def test_automation_adapter_is_plan_only(self):
        source = (ROOT / "adapters" / "browser" / "automate.sh").read_text()
        self.assertIn('"executed": False', source)
        self.assertIn('"execution_enabled": False', source)
        self.assertNotIn("node ", source)
        self.assertNotIn("tools/automate.js", source)
        env = os.environ.copy()
        env.pop("UAA_AUTH", None)
        result = subprocess.run(
            ["bash", str(ROOT / "adapters" / "browser" / "automate.sh")],
            input=json.dumps({"url": "https://example.invalid/", "steps": [
                {"action": "click", "selector": "#fixture"},
                {"action": "evaluate", "selector": "body"}
            ]}),
            text=True, capture_output=True, env=env, timeout=5,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertFalse(payload["executed"])
        self.assertFalse(payload["execution_enabled"])
        self.assertEqual(payload["steps"], 2)
        self.assertTrue(all(item["status"] == "dry-run" for item in payload["plan"]))


if __name__ == "__main__":
    unittest.main()

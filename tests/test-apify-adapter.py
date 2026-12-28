#!/usr/bin/env python3
"""Offline contract tests for the Apify UAAPI adapter; uses localhost only."""
import http.server
import importlib.util
import json
import os
import threading
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location("apify_client", "adapters/apify/client.py")
client = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(client)


class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith("/v2/acts/"):
            body = {"data": {"id": "owner~actor", "name": "fixture actor"}}
        elif self.path.startswith("/v2/actor-runs/"):
            body = {"data": {"id": "run123", "status": "SUCCEEDED",
                             "startedAt": "2026-01-01T00:00:00Z",
                             "defaultDatasetId": "dataset123"}}
        elif self.path.startswith("/v2/datasets/"):
            body = [{"fixture": True}]
        else:
            self.send_error(404)
            return
        encoded = json.dumps(body).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length", "0")))
        encoded = json.dumps({"data": {"id": "run123", "status": "READY",
                                       "defaultDatasetId": "dataset123"}}).encode()
        self.send_response(201)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def do_DELETE(self):
        encoded = json.dumps({"data": {"id": "run123", "status": "ABORTED"}}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def log_message(self, *_):
        pass


class ApifyAdapterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.server.server_port}/v2"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def call_action(self, action, payload):
        with patch.dict(os.environ, {"APIFY_API_TOKEN": "fixture-token",
                                     "APIFY_API_BASE_URL": self.base,
                                     "APIFY_PROVIDER_ENABLED": "true",
                                     "APIFY_EXECUTION_ENABLED": "true"}):
            return client._run(action, payload)

    def test_actor_metadata_uses_pinned_version(self):
        result = self.call_action("actor_get", {"actor_id": "owner~actor", "version": "1.2.3"})
        self.assertEqual(result["version"], "1.2.3")
        self.assertEqual(result["actor"]["id"], "owner~actor")

    def test_unpinned_latest_version_is_rejected(self):
        with self.assertRaises(client.AdapterError):
            self.call_action("actor_get", {"actor_id": "owner~actor", "version": "latest"})

    def test_start_run_returns_normalized_ids(self):
        result = self.call_action("run_start", {"actor_id": "owner~actor", "version": "1.2.3",
                                                "approval_ref": "approval-fixture-001",
                                                "purpose": "offline adapter test", "input": {"q": "fixture"}})
        self.assertEqual(result["run_id"], "run123")
        self.assertEqual(result["dataset_id"], "dataset123")

    def test_run_start_rejects_unpinned_latest_version(self):
        with self.assertRaises(client.AdapterError):
            self.call_action("run_start", {"actor_id": "owner~actor", "version": "latest",
                                           "approval_ref": "approval-fixture-003",
                                           "purpose": "offline version-pin test", "input": {}})

    def test_execution_gate_is_required_even_with_provider_enabled(self):
        with patch.dict(os.environ, {"APIFY_API_TOKEN": "fixture-token",
                                     "APIFY_API_BASE_URL": self.base,
                                     "APIFY_PROVIDER_ENABLED": "true",
                                     "APIFY_EXECUTION_ENABLED": "false"}):
            with self.assertRaises(client.AdapterError):
                client._run("run_start", {"actor_id": "owner~actor", "version": "1.2.3",
                                          "approval_ref": "approval-fixture", "purpose": "test"})

    def test_state_changing_calls_require_approval_provenance(self):
        with self.assertRaises(client.AdapterError):
            self.call_action("run_start", {"actor_id": "owner~actor", "version": "1.2.3", "input": {}})

    def test_get_run_and_abort(self):
        result = self.call_action("run_get", {"run_id": "run123"})
        self.assertEqual(result["status"], "SUCCEEDED")
        aborted = self.call_action("run_abort", {"run_id": "run123", "approval_ref": "approval-fixture-002",
                                                "purpose": "offline cancellation test"})
        self.assertTrue(aborted["aborted"])

    def test_dataset_pagination_is_bounded(self):
        result = self.call_action("dataset_get", {"dataset_id": "dataset123",
                                                  "limit": 10, "offset": 5})
        self.assertEqual(result["items"], [{"fixture": True}])
        with self.assertRaises(client.AdapterError):
            self.call_action("dataset_get", {"dataset_id": "dataset123", "limit": 1001})

    def test_invalid_actor_and_missing_token_fail_closed(self):
        with self.assertRaises(client.AdapterError):
            self.call_action("actor_get", {"actor_id": "../bad", "version": "1"})
        with patch.dict(os.environ, {"APIFY_API_TOKEN": "", "APIFY_API_BASE_URL": self.base,
                                     "APIFY_PROVIDER_ENABLED": "true",
                                     "APIFY_EXECUTION_ENABLED": "true"}):
            with self.assertRaises(client.AdapterError):
                client._run("actor_get", {"actor_id": "owner~actor", "version": "1"})


if __name__ == "__main__":
    unittest.main(verbosity=2)

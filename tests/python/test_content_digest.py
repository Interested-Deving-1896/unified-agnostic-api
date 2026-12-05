import hashlib
import io
import tempfile
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from lib.content_digest import (
    ALGORITHM, JSON_CANONICALIZATION, RAW_CANONICALIZATION, DigestError,
    canonical_manifest_bytes, digest_bytes, digest_file, digest_json, digest_manifest,
    make_digest_record, sha256_stream, verify_digest_record,
)


class ContentDigestTests(unittest.TestCase):
    def test_empty_bytes_known_sha256(self):
        record = digest_bytes(b"", scope="blob", subject="empty")
        self.assertEqual(record["value"], hashlib.sha256(b"").hexdigest())
        self.assertEqual(record["algorithm"], ALGORITHM)
        self.assertEqual(record["size_bytes"], 0)

    def test_streaming_large_payload_and_size(self):
        payload = b"abc123" * 400_000
        value, size = sha256_stream(io.BytesIO(payload), chunk_size=8191)
        self.assertEqual(value, hashlib.sha256(payload).hexdigest())
        self.assertEqual(size, len(payload))

    def test_file_digest_streams_and_records_scope(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.bin"
            path.write_bytes(bytes(range(256)) * 100)
            record = digest_file(path, subject="artifact/sample.bin", scope="artifact", chunk_size=127)
            self.assertEqual(record["value"], hashlib.sha256(path.read_bytes()).hexdigest())
            self.assertEqual(record["scope"], "artifact")
            self.assertEqual(record["size_bytes"], path.stat().st_size)

    def test_manifest_is_order_independent(self):
        first = [{"path": "z/file", "size": 2}, {"path": "a/file", "size": 1}]
        second = list(reversed(first))
        self.assertEqual(canonical_manifest_bytes(first), canonical_manifest_bytes(second))
        self.assertEqual(digest_manifest(first, subject="tree/root"), digest_manifest(second, subject="tree/root"))

    def test_duplicate_path_rejected(self):
        with self.assertRaises(DigestError):
            canonical_manifest_bytes([{"path": "a/b"}, {"path": "a/b"}])

    def test_unsafe_paths_rejected(self):
        for path in ("../secret", "/absolute", "a//b", "a/./b", "a\\b", ""):
            with self.subTest(path=path), self.assertRaises(DigestError):
                canonical_manifest_bytes([{"path": path}])

    def test_nonfinite_json_values_rejected(self):
        with self.assertRaises(DigestError):
            canonical_manifest_bytes([{"path": "x", "value": float("nan")}])

    def test_typed_verification_and_mismatch(self):
        record = make_digest_record(
            hashlib.sha256(b"payload").hexdigest(), scope="blob", subject="repo/file",
            canonicalization=RAW_CANONICALIZATION, size_bytes=7,
        )
        self.assertTrue(verify_digest_record(
            record, record["value"], scope="blob", subject="repo/file",
            canonicalization=RAW_CANONICALIZATION,
        ))
        self.assertFalse(verify_digest_record(
            record, "0" * 64, scope="blob", subject="repo/file",
            canonicalization=RAW_CANONICALIZATION,
        ))
        self.assertFalse(verify_digest_record(
            {**record, "algorithm": "sha-1"}, record["value"], scope="blob",
            subject="repo/file", canonicalization=RAW_CANONICALIZATION,
        ))

    def test_digest_value_must_be_lowercase_hex(self):
        with self.assertRaises(DigestError):
            make_digest_record("A" * 64, scope="file", subject="x", canonicalization=RAW_CANONICALIZATION)

    def test_canonical_json_digest_is_order_independent(self):
        first = digest_json({"b": 2, "a": 1}, scope="manifest", subject="refs/repo")
        second = digest_json({"a": 1, "b": 2}, scope="manifest", subject="refs/repo")
        self.assertEqual(first, second)
        self.assertEqual(first["canonicalization"], JSON_CANONICALIZATION)

    def test_manifest_declares_json_canonicalization(self):
        record = digest_manifest([{"path": "x"}], subject="manifest/root")
        self.assertEqual(record["canonicalization"], JSON_CANONICALIZATION)

    def test_canonical_json_rejects_floats(self):
        with self.assertRaises(DigestError):
            canonical_manifest_bytes([{"path": "x", "value": 1.5}])

    def test_canonical_json_rejects_unsafe_integers(self):
        with self.assertRaises(DigestError):
            canonical_manifest_bytes([{"path": "x", "value": 9007199254740992}])

    def test_canonical_json_requires_ascii_object_keys(self):
        with self.assertRaises(DigestError):
            canonical_manifest_bytes([{"path": "x", "métadonnée": "value"}])

    def test_canonical_json_rejects_non_json_containers(self):
        with self.assertRaises(DigestError):
            canonical_manifest_bytes([{"path": "x", "value": (1, 2)}])

    def test_malformed_record_metadata_fails_closed(self):
        record = digest_bytes(b"x", scope="blob", subject="x")
        malformed_scope = {**record, "scope": []}
        extra_field = {**record, "unexpected": "value"}
        self.assertFalse(verify_digest_record(
            malformed_scope, record["value"], scope="blob", subject="x",
            canonicalization=RAW_CANONICALIZATION,
        ))
        self.assertFalse(verify_digest_record(
            extra_field, record["value"], scope="blob", subject="x",
            canonicalization=RAW_CANONICALIZATION,
        ))


if __name__ == "__main__":
    unittest.main()

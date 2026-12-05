# Content-integrity digest contract

UAAPI provides the reusable, provider-neutral content-digest contract in
`lib/content_digest.py` and `schema/content-digest.schema.json`. New content
integrity records use SHA-256 (`algorithm: sha-256`) encoded as lowercase
64-character hexadecimal (`encoding: hex-lower`).

A record identifies its schema version, algorithm, encoding, scope,
canonicalization version, subject, digest value, and optional byte size. The
scope is one of `file`, `blob`, `chunk`, `tree`, `manifest`, `archive`,
`package`, `import-payload`, or `artifact`.

## Canonicalization

- Raw file/blob/chunk/artifact bytes use `raw-bytes-v1` and are streamed in
  bounded chunks (1 MiB by default).
- Structured manifests use `json-c14n-v1`: UTF-8 JSON, Unicode preserved,
  ASCII object keys sorted, compact separators, no trailing newline, and
  floating-point values, non-finite numbers, non-ASCII object keys, unsafe
  integers (outside the interoperable IEEE-754 safe range), and non-JSON
  container types rejected. Unicode string values are preserved as UTF-8.
  Entries are sorted by unique normalized relative POSIX
  path. Absolute paths, traversal segments, empty segments, dot segments,
  backslashes, and NULs are rejected.
- Callers explicitly choose which metadata fields enter a manifest. Host-local
  incidental metadata must not be added implicitly.

## Verification and trust boundaries

Recompute the digest from the bytes at each relevant trust boundary. A supplied
`verified` flag is not evidence. Missing, malformed, stale, unsupported, or
mismatched records must remain unknown/incomplete/blocked; do not silently
fall back to another algorithm. Legacy records may be read under their own
explicit algorithm but must never be relabelled as SHA-256.

A matching digest proves content equality only for the exact bytes and scope
that were hashed. It does not prove authenticity, provenance, source identity,
ownership, authorization, license compliance, or trust. Preserve Git commit
IDs and provider-native identifiers as separate identifiers. Do not hash or
publish raw credentials, tokens, private keys, or secret values.

## Offline tests

Run from the repository root:

```sh
python3 -m unittest discover -s tests/python -p 'test_*.py' -v
```

The tests cover known vectors, bounded streaming, file size accounting,
deterministic manifests, path rejection, malformed values, mismatch, and
algorithm downgrade. These tests do not perform network access or mutate a
provider.

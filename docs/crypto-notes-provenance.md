# Cryptography research provenance metadata

UAAPI consumes the shared Framework provenance contract for crypto-notes. It defines provider-neutral metadata and capability descriptions; it does not own ingestion policy or approve cryptographic constructions.

## Pinned source
- Commit/tree: a9d52cd52f439085d5bcb306a8c318cd258878e9
- 54,740 entries, including 50,550 blobs and 4,190 trees.
- Sole substantive note: threshold signatures producing ordinary ML-DSA-65 signatures.
- No source code or scripts were executed.

## Artifact provenance fields
- source.repository, source.commit, source.tree
- artifact.path, artifact.git_blob_sha, artifact.sha256, artifact.kind
- license.declared, license.third_party, license.review_status
- research.topic, research.scheme_family, research.standard_reference
- claims.assumptions, claims.threat_model, claims.evidence_refs, claims.limitations
- review.status, review.reviewer, review.date, review.evidence
- handling.disposition: link-only, metadata-only, copy-permitted, isolated-test-candidate or rejected

Keep capabilities distinct: hashing, symmetric encryption, public-key encryption/KEM, signatures, threshold signatures, key derivation, randomness and protocol composition are not interchangeable. A signature research note must not imply encryption or key-management capability.

## Validation rules
Require immutable source identity; branch names are descriptive only. Unknown/conflicting licensing means quarantine or link-only. Third-party vectors and standards excerpts retain their own rights metadata. Research claims remain untrusted until independently reviewed. Never infer production readiness from tests, benchmarks, Lean files or stated proofs. Never place secrets or private keys in research metadata.

The source README states MIT/CC0 dual licensing but excludes third-party material. File-level licensing clearance is outstanding. This is a schema proposal, not cryptographic assurance or permission to execute source artifacts.
# Cryptography research provenance metadata

UAAPI consumes the shared Framework provenance contract for crypto-notes. It defines provider-neutral metadata and capability descriptions; it does not own ingestion policy or approve cryptographic constructions.

## Pinned source
- Commit/tree: a9d52cd52f439085d5bcb306a8c318cd258878e9
- The earlier recursive inventory recorded 54,740 entries (50,550 blobs; 4,190 trees; 535,256,474 aggregate blob bytes).
- The pinned `notes/` tree SHA `4ecb18cf25e7c2165de5a44781afb575aa3b4a35` contains 223 numbered topic directories. The former “sole substantive note” characterization is withdrawn. Detailed static soundness/generated-vector review so far focuses on `000001-threshold-ml-dsa`; the other topics have not received equivalent review depth.
- No source code or scripts were executed.



## Generated-vector provenance update

The canonical Framework audit independently verifies all 19 SHA-256 input digests recorded in the pinned threshold ML-DSA `cases.txt` header against upstream bytes at pinned NIST ACVP-Server, Wycheproof crate-source and RustCrypto `sha3` refs. This is static provenance correlation for the current small input set only; the generator was not run, and full-mode inputs, output semantics, legal rights and cryptographic security are not established. See [the canonical generated-vector provenance audit](https://github.com/Interested-Deving-1896/Agnostic-Unified-AI-Agent-Framework/blob/main/docs/crypto-notes/generated-vector-provenance-audit.md).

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

## Proof and assurance claim model

Represent assurance as a set of scoped claims, not a repository-level boolean. The source's `SOUNDNESS.md` distinguishes kernel-checked Lean theorems, paper arguments, tests, assumptions and trusted components. It describes machine-code proofs for four programs in two honest-majority Moulin forms on x86-64 and AArch64; that scope must not be generalized to every design or Rust crate. Rust refinement depends on translation tooling and stated laws, some of which are checked against code only by inspection. Crate timing is tested, not generally proved. Many protocol bounds are paper arguments.

Each claim record should support:

- `claim.id`, `claim.subject` (design, theorem, program, binary, protocol rule), and immutable artifact references;
- `claim.evidence_kind` = `kernel_checked`, `paper_argument`, `test_observed`, `assumption`, or `trusted_component`;
- `claim.statement`, `claim.scope`, `claim.target_architecture`, `claim.parameter_set`;
- `claim.assumptions[]`, `claim.trusted_base[]`, `claim.premises[]`, `claim.exclusions[]`;
- `claim.toolchain[]`, `claim.evidence_refs[]`, and independent review status.

Do not use `verified=true` as a substitute for these fields. Unknown, unreviewed or untested is not pass. Preserve distinctions between cryptographic security reductions, refinement correspondence, binary/model results, test observations and side-channel measurements. Operational requirements such as nonce uniqueness, fresh randomness, approvals, rollback resistance, state erasure and committee binding are caller duties, not automatically established by a theorem about a model.

## Canonical schema alignment

The Framework owns the canonical JSON Schema v1.0.0: [`crypto-research-artifact.schema.json`](https://github.com/Interested-Deving-1896/Agnostic-Unified-AI-Agent-Framework/blob/main/schemas/crypto-research-artifact.schema.json). UAAPI field names and serialized records must conform to it. In particular, assurance entries are elements of `claims[]` with explicit `evidence_kind`, `scope`, assumptions, trusted base, premises, exclusions, evidence references and review status. The schema is structural validation, not an approval signal; do not add a repository-wide `verified` boolean or treat a structurally valid record as production assurance.

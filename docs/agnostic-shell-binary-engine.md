# Agnostic Shell Binary Engine (ASBE)

## Responsibility split

UAAPI owns the provider-neutral request contract, validation rules and offline
conformance tests. FSA owns operational authorization, toolchain selection,
isolated build execution, artifact storage and any future installation or
deployment writer. A shared contract does not transfer FSA credentials or
authorization into UAAPI.

## Initial contract scope

The first version supports declarative `inspect`, `validate` and `plan`
requests for shell-script packaging. It records the script digest, interpreter,
target metadata, requested safe features and toolchain provenance fields.
The current implementation is an offline validator only: it does not compile,
read source contents, execute a script or binary, download tools, install
artifacts, or access a provider.

The initial target description is Linux ELF. The contract does not claim that a
wrapper is a fully static or self-contained executable: shell interpreters and
runtime utilities may remain required. A wrapper can also expose the embedded
script at runtime; obfuscation must never be represented as confidentiality.

## Reference project classification

| Reference | Relevance | Integration boundary |
|---|---|---|
| [shell2bin](https://github.com/Interested-Deving-1896/shell2bin) | ELF wrapper around a script using a C launcher | Candidate for later isolated packaging adapter after source/license/build audit |
| [binsh](https://github.com/Interested-Deving-1896/binsh) | Compiled shell/script wrapper with passphrase behavior | Review as a packaging reference; do not treat embedded encryption as strong protection |
| [Convert-ShellScript-to-Binary](https://github.com/Interested-Deving-1896/Convert-ShellScript-to-Binary) | SHC shell wrapper/compiler | Candidate reference; preserve interpreter/runtime dependency disclosure |
| [carapace-bin](https://github.com/Interested-Deving-1896/carapace-bin) | Multi-shell command completion | Adjacent CLI UX integration, not a binary compiler |
| [bincrypter](https://github.com/Interested-Deving-1896/bincrypter) | ELF/script packing, encryption and obfuscation | Metadata/classification only; no operational integration of evasion or stealth behavior |
| [bin2shellcode](https://github.com/Interested-Deving-1896/bin2shellcode) and [bin2shellcode1](https://github.com/Interested-Deving-1896/bin2shellcode1) | Binary-to-shellcode conversion | Excluded from engine operations |
| [bin2shell](https://github.com/Interested-Deving-1896/bin2shell) and [bin2shell1](https://github.com/Interested-Deving-1896/bin2shell1) | Binary/payload-to-shellcode or shell-byte extraction | Excluded from engine operations |

The reference list is not an endorsement or a license audit. Before adopting
any implementation, record the exact upstream commit, license, dependencies,
supported platforms, maintenance status and reproducible-build evidence.

## Security invariants

- No shell command is evaluated by the contract validator.
- No input path is opened and no output artifact is created by this reference
  implementation.
- Network access, artifact execution, installation and obfuscation are
  explicitly false in every request.
- Only `inspect`, `validate` and `plan` are accepted; there is no build or
  execute operation in version 1.0.
- Shellcode conversion, payload generation, evasion, stealth/in-memory loaders,
  persistence, anti-analysis and polymorphic mutation are rejected.
- Do not store secrets or passphrases in an embedded script or binary.
- Future build adapters must use pinned toolchains, isolated disposable
  workspaces, no network by default, explicit input/output paths, resource
  limits, artifact hashes, provenance and SBOM evidence.
- FSA must route any future writer through the existing global authorization
  gate and owning writer. This contract creates no authorization grant.

## Validation

Run the dependency-free tests:

```bash
python3 -m unittest -v tests.test_agnostic_shell_binary
```


## Reference source and license screening (2026-12-05)

This is a metadata/README screening snapshot, not a full source-code security audit. Revisions are the observed default-branch HEADs on the date above. Recheck before any adoption.

| Repository | Screened revision | Declared license | Decision |
|---|---|---|---|
| [shell2bin](https://github.com/Interested-Deving-1896/shell2bin) | `4f19fec026fe4afd55b03902292b2c836bb354cd` | MIT | Primary packaging candidate for a later adapter review. Its documented wrapper writes the embedded script to a temporary file and invokes the script's shebang; runtime interpreter and temporary-file behavior must be explicit. XOR obfuscation is not confidentiality. |
| [carapace-bin](https://github.com/Interested-Deving-1896/carapace-bin) | `72ac1909e54d1699136ef929deb8b77353acd76a` | MIT | Optional adjacent shell-completion integration only; not a compiler or packaging backend. |
| [bincrypter](https://github.com/Interested-Deving-1896/bincrypter) | `c9ab2ab7663610c66d272e4d9d507dcb21201efc` | No license detected | Do not adopt or redistribute. README advertises AV/EDR evasion, signature morphing and in-memory operation; classification only. |
| [bin2shellcode](https://github.com/Interested-Deving-1896/bin2shellcode) | `f80fb699d324028da328609337d98b658a97bd1b` | MIT | Excluded: binary-to-shellcode/payload conversion is outside ASBE scope. |
| [bin2shellcode1](https://github.com/Interested-Deving-1896/bin2shellcode1) | `ed7fe1b5dc1ea64b129393dd098feab4f1e46589` | No license detected | Excluded: shellcode conversion and no declared license. |
| [binsh](https://github.com/Interested-Deving-1896/binsh) | `9d791f3d07b89318aba8359bd361bd26280912c1` | GPL-3.0 | Packaging reference only; its stated purpose includes script obfuscation/encryption and it requires a separate GPL compatibility and implementation review. |
| [bin2shell](https://github.com/Interested-Deving-1896/bin2shell) | `869a7be093b985245abba1c2dd4c2091de34206c` | MIT | Excluded: README describes payload/shellcode conversion. |
| [bin2shell1](https://github.com/Interested-Deving-1896/bin2shell1) | `e18e8596ffe3d6c01ea89fdfafc43a837cfcd811` | No license detected | Excluded: shellcode extraction/conversion and no declared license. |
| [Convert-ShellScript-to-Binary](https://github.com/Interested-Deving-1896/Convert-ShellScript-to-Binary) | `b6fee56b8f7b4bb9d6022f1effb75a700cf60c30` | GPL-2.0 | SHC packaging reference; interpreter remains a runtime dependency. Review GPL-2.0 obligations before copying or linking implementation code. |

No source code from these repositories is vendored by this change. License metadata alone does not establish that every file or dependency is correctly licensed. A future adapter must complete a file-level license/dependency review, pin its selected source revision, and document runtime behavior before implementation.


## Pinned shell2bin implementation review (2026-12-05)

A deeper read-only review was completed against
`shell2bin@4f19fec026fe4afd55b03902292b2c836bb354cd`, including
`src/shell2bin/core.py`, `builder.py`, `cli.py`, `pyproject.toml` and
the MIT license. This is a focused source review, not a full security audit.

Observed behavior and blockers for direct adoption:

- The builder reads the complete input script, generates C, and invokes the
  selected compiler through `subprocess.check_call`. The compiler and extra
  flags are caller-selectable; the reference does not pin or verify them.
- The generated launcher reconstructs the script in a temporary file under
  hard-coded `/tmp`, marks it executable, and invokes it through its shebang.
  The shell interpreter and any runtime commands remain external dependencies.
- The temporary script is deleted after the child exits, but it necessarily
  exists in plaintext while running. XOR is reversible obfuscation, not
  confidentiality or a security boundary.
- The output basename is interpolated into generated C source and the
  temporary-file template without C-string escaping or a strict identifier
  allowlist. This creates a source-generation injection/robustness risk for
  hostile output names.
- The builder does not establish a controlled output-root policy, compiler
  sandbox, resource limits, reproducible environment, network isolation,
  provenance record or SBOM. It accepts arbitrary additional compiler flags.
- The launcher uses a single `write()` call and treats a short write as fatal
  rather than completing a write loop. Cleanup on all abnormal process
  termination paths is not established.

Decision: **do not vendor or invoke this implementation as-is**. It remains a
candidate for design reference only. Any future FSA adapter should implement
a narrower, independently reviewed wrapper/build path with strict output-name
validation, safe temporary-directory handling, pinned compiler identity and
flags, isolated no-network build execution, resource limits, complete-write
handling, explicit runtime dependency metadata, artifact digest/provenance and
SBOM. Do not add an XOR/obfuscation feature as a security control.

This review did not execute the builder, compiler, generated launcher or any
shell script. It did not download dependencies or create artifacts.


## Pinned SHC source review (2026-12-06)

A focused read-only source review was completed against
`Convert-ShellScript-to-Binary@b6fee56b8f7b4bb9d6022f1effb75a700cf60c30`.
Files inspected included `README.md`, `shc-3.8.9.c`, `shc.c`,
`makefile`, `shc.1` and `LICENSE`. The repository declares GPL-2.0;
this is not a legal compatibility determination or a full audit.

Observed behavior and blockers for direct adoption:

- SHC is a wrapper generator, not a native shell-to-machine-code compiler.
  Its own documentation says the output still depends on the selected shell
  interpreter and invokes that interpreter with `-c`; it does not make the
  script self-contained or faster.
- The implementation encodes/encrypts the script using an embedded
  Alleged-RC4-style routine. This is reversible obfuscation, not a
  confidentiality guarantee or secure secret-storage mechanism.
- When built without the traceable option, generated binaries include an
  `untraceable()` path that attempts to inspect/attach to the parent process
  and can kill the process when tracing is detected. This anti-debugging /
  anti-analysis behavior is incompatible with ASBE's transparent,
  auditable packaging requirements and is excluded.
- The Makefile exposes environment-controlled compiler selection and flags
  (`CC` / `CFLAGS`) and includes a test target that compiles and executes a
  generated test wrapper. The upstream `install` target writes into a global
  installation prefix. None of these actions are appropriate as an implicit
  engine operation.
- The generated wrapper has platform/runtime assumptions and an argument-size
  limitation documented by the project. It requires explicit interpreter and
  target compatibility reporting.
- GPL-2.0 obligations require a separate compatibility and distribution review
  before copying, modifying, linking or redistributing SHC code.

Decision: **do not vendor or invoke SHC as-is**. Retain it as a packaging
reference only. The anti-tracing/anti-analysis behavior, encryption/obfuscation
feature and global install path are not to be enabled or reproduced in ASBE.
Any future adapter should be independently implemented around transparent
script invocation, with pinned compiler identity and flags, a disposable
no-network build sandbox, resource limits, no anti-debugging or stealth
behavior, explicit interpreter/runtime dependencies, artifact digest,
provenance and SBOM.

This review did not compile SHC, run its Makefile, execute a generated binary
or shell script, install files, or download dependencies.


## Pinned binsh source review (2026-12-06)

A focused read-only review was completed against
`binsh@9d791f3d07b89318aba8359bd361bd26280912c1`, including
`README.md`, `binsh.c`, `encrypt.c`, `build.sh` and `LICENSE`.
The project declares GPL-3.0. This is not a full security or legal audit.

Observed behavior and limitations:

- The wrapper embeds an encrypted script constant, decrypts it at runtime,
  writes it through a pipe to the selected interpreter and invokes that
  interpreter with `execve`. It is therefore not a self-contained native
  executable; the interpreter remains a runtime dependency.
- The README describes a simple key-based symmetric transformation intended
  to frustrate inspection. This is obfuscation, not a defensible confidentiality
  mechanism. Passphrases or keys must not be treated as secret storage.
- The build script uses unquoted positional parameters and command
  substitution while generating a C preprocessor definition. Input paths and
  passphrases containing shell metacharacters, whitespace or crafted output
  can be mishandled; this is not an acceptable hardened source-generation
  interface.
- The build script compiles helper programs and writes output in its current
  working directory. It does not provide a disposable isolated workspace,
  pinned compiler identity, network isolation, resource limits, reproducible
  build metadata, artifact provenance or an SBOM.
- The runtime wrapper writes decrypted script bytes to a pipe one byte at a
  time and does not check each write result. Error handling and large-input
  behaviour need independent redesign before any production implementation.
- GPL-3.0 requires a separate compatibility and distribution review before
  copying, modifying, linking or redistributing code.

Decision: **do not vendor or invoke binsh as-is**. Retain it as a design
reference for interpreter/argument/environment forwarding only. Do not
reproduce its encryption/obfuscation as a security feature. A future ASBE
adapter should be independently implemented, transparent, hardened and
isolated, with explicit runtime dependency disclosure, pinned toolchain,
artifact digest, provenance and SBOM.

This review did not compile the project, run `build.sh`, execute a generated
binary or script, install files, or download dependencies.


## Independent adapter readiness gate

The version 1.0 contract is intentionally not a build API. A future revision
must not add an operational build operation merely because a compiler is
available. Adapter work is a separately reviewed phase and must satisfy all
of the following before an implementation can be considered for enablement:

1. **Input identity:** bind the request to a content digest and an immutable
   source snapshot; reject ambiguous paths, symlinks escaping the declared
   input root, path traversal, duplicate outputs and non-regular input files.
2. **Toolchain identity:** record compiler, linker, SDK, dependencies, versions,
   source revisions and exact effective flags. Resolve tools from a pinned,
   allowlisted toolchain rather than caller-provided command strings.
3. **Build isolation:** use a disposable workspace with an enforced filesystem
   boundary, non-privileged identity, resource/time/output limits and network
   disabled by default. A configuration flag alone is not proof of isolation;
   the selected backend must provide enforceable controls and test evidence.
4. **Transparent output:** produce a conventional wrapper/package only.
   Do not add shellcode, payload conversion, stealth, evasion, persistence,
   anti-debugging, anti-analysis, in-memory loaders, polymorphic mutation or
   obfuscation features.
5. **Runtime declaration:** report the required shell interpreter, runtime
   utilities, shared libraries, target ABI/architecture and any environment
   assumptions. Never label a dynamically dependent wrapper as self-contained.
6. **Evidence:** emit the artifact SHA-256, normalized build inputs, toolchain
   identity, reproducibility result, provenance and SBOM. Missing evidence is
   a failed readiness condition, not a warning that can be silently ignored.
7. **No side effects:** building must not execute the input script or output
   artifact. Installation, publication, upload and deployment remain separate
   capabilities requiring independent authorization and explicit user intent.
8. **Conformance:** add negative tests for hostile paths/names, symlink escape,
   malformed metadata, unsupported interpreters/targets, resource exhaustion,
   attempted network access and policy bypass. Test the isolation boundary,
   not only request validation.

The contract's future result vocabulary should distinguish validation failure,
unsupported target, policy denial, toolchain unavailable, isolation failure,
build failure and evidence-generation failure. Do not collapse these into a
generic success/failure flag. Any schema addition requires versioned
compatibility tests and synchronized UAAPI/FSA schema copies.

Until those gates are met and separately authorized, the supported operations
remain inspect, validate and plan; there is no builder or executable artifact workflow.


## Build-result and evidence contract (v1.0)

The companion schema `contracts/agnostic-shell-binary-result.schema.json`
defines the normalized result envelope for a future independently reviewed
packaging adapter. It does not add a build operation to the current request
contract and does not implement or authorize a build.

The result distinguishes: `validation_failed`, `unsupported_target`,
`policy_denied`, `toolchain_unavailable`, `isolation_failed`,
`build_failed` and `evidence_failed`. A `succeeded` result is valid only
when it includes the pinned compiler identity and container digest, artifact
path and SHA-256, declared runtime dependencies, provenance digest, SBOM
digest and reproducibility outcome. Failed results cannot claim an artifact.

Every result binds to request and source SHA-256 digests and a target
platform/architecture. Artifact execution remains `not-performed` and network
access remains `disabled`; a successful package build never implies running,
installing, publishing or deploying its output. The artifact digest and
evidence digest fields must agree with the actual evidence bundle when a
future adapter exists.

This is a schema and conformance-test addition only. The current ASBE
implementation remains offline and non-executing.


### Result evidence validation hardening

The offline result validator now rejects unsafe absolute or traversal artifact paths, requires a supported pinned-toolchain evidence shape for successful results, validates runtime dependency declarations and evidence digests, and requires the evidence artifact digest to match the declared artifact digest. Failed results cannot claim an artifact. These checks inspect only the supplied result object; they do not open artifact paths, read artifact bytes, execute outputs, or authorize builds. The JSON Schema also constrains artifact paths to relative POSIX-style paths without traversal segments.

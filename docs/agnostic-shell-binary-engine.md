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

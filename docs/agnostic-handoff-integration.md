# Agnostic HandOff local integration harness

The UAAPI-owned harness `scripts/agnostic_handoff_integration.py` connects the
four separately-owned AHE reference components without adding provider
transport or cross-repository write authority.

## Inputs

Check out the four repositories locally and supply paths to the exact reviewed
component scripts:

- UAAPI: `scripts/agnostic_handoff.py`
- FSA: `scripts/agnostic_handoff_plan.py`
- KPort: `scripts/agnostic_handoff_compat.py`
- BDFS: `scripts/agnostic_handoff_stage.py`

Also supply a v1 envelope, its local artifact bytes, a KPort profile, and an
exact `SYSTEM/ENGINE` recipient allowlist entry. Keep the envelope's
authorization evidence separate from trusted authorization: FSA #1011 remains
an independent gate and the harness reports it as unresolved.

## Validation-only run

```sh
python3 scripts/agnostic_handoff_integration.py \
  --envelope /path/to/handoff.json \
  --artifact /path/to/artifact.bin \
  --profile /path/to/kport-profile.json \
  --allowed-recipient BDFS/consumer \
  --uaapi-validator /path/to/unified-agnostic-api/scripts/agnostic_handoff.py \
  --fsa-planner /path/to/fork-sync-all/scripts/agnostic_handoff_plan.py \
  --kport-compat /path/to/KPort/scripts/agnostic_handoff_compat.py \
  --bdfs-stage /path/to/btrfs-dwarfs-framework/scripts/agnostic_handoff_stage.py
```

The default is validation-only. To explicitly opt into local BDFS quarantine
staging, add `--stage --quarantine /path/to/existing-quarantine-directory`.
The directory must already exist and must not be a symlink. Staging does not
activate or install the artifact.

## Trust and scope

The runner validates the envelope and local artifact, asks FSA for a
read-only plan, checks the supplied KPort compatibility profile, then asks
BDFS to verify (and optionally quarantine-stage) the artifact. Each component
must return a successful JSON result or the pipeline stops. Inputs and
component scripts must be regular non-symlink files.

This harness does not authenticate provider identities, resolve remote
locators, transfer artifacts over a network, make the FSA #1011 decision,
register engines under FSA #1168, persist distributed replay/lifecycle state,
or perform installation, publication, deployment, signing, module, initramfs,
firmware, or boot operations. The local profile and approval references are
evidence inputs, not trust anchors. Run only with disposable test artifacts
and profiles until trusted adapters and policy integrations are independently
reviewed.

## Disposable repository fixture

The repository includes a non-secret, text-only fixture set under
`tests/fixtures/agnostic-handoff/`:

- `envelope.json`
- `artifact.txt`
- `kport-profile.json`

Use those files with the four local component-script paths above to exercise
the same handoff ID, declared size/digest, target profile, and allowlisted
destination end-to-end. The fixture's approval reference is synthetic and
must never be treated as a real authorization grant. Do not use it for any
live provider or production operation.

## CI cross-repository validation

The pull-request workflow `.github/workflows/agnostic-handoff-cross-repo.yml`
checks out the UAAPI PR plus the FSA, BDFS, and KPort implementation commits
at immutable Git commit SHAs. It then invokes the actual four component CLIs
against the disposable fixture set using the validation-only path. The job
has `contents: read`, disables persisted checkout credentials, and does not
enable BDFS staging or provider transfer.

The three component SHAs are intentionally pinned rather than tracking moving
branches. When any component PR receives a new implementation commit, review
that exact commit and update the corresponding pin in the workflow before
treating the cross-repository result as representative of the latest four-PR
state. A passing result validates the selected code snapshots and disposable
fixture only; it does not resolve FSA #1011 or #1168 and is not a live transfer.

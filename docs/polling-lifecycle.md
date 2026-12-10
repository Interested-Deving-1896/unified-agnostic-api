# UAAPI polling lifecycle contract

UAAPI exposes FSA's canonical checkpoint and observation vocabulary without
becoming a second policy authority. Future authenticated plan/status endpoints
must validate `agnostic-polling-checkpoint/v1` and
`agnostic-polling-observation/v1`, preserve opaque cursors, and keep secrets
outside payloads. Capability discovery remains read-only; no scheduler,
persistence, provider request, or mutation is enabled by this contract.

#!/usr/bin/env bash
# Static safety contract for the UAAPI polling capability adapter.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
adapter="$ROOT/adapters/polling/capabilities.sh"
grep -q '"mode":"planning-only"' "$adapter"
grep -q '"performs_network_io":false' "$adapter"
grep -q '"performs_mutations":false' "$adapter"
grep -q '"scheduler_enabled":false' "$adapter"
grep -q '"persistence_enabled":false' "$adapter"
grep -q 'agnostic-polling-observation/v1' "$adapter"
grep -q 'agnostic-polling-checkpoint/v1' "$adapter"
if grep -Eq 'curl|wget|fetch\(|POST|PUT|DELETE' "$adapter"; then
  echo "polling capability adapter must remain metadata-only" >&2
  exit 1
fi
echo "UAAPI polling capability safety contract: ok"

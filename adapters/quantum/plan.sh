#!/usr/bin/env bash
# POST /api/quantum/plan
# Deterministic validation/planning only; never submits or executes a job.
set -euo pipefail
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
source "$REPO_ROOT/lib/adapter.sh"

if ! command -v jq >/dev/null 2>&1 || ! command -v sha256sum >/dev/null 2>&1; then
  respond_error 501 "AQCE offline planner requires jq and sha256sum"
  exit 0
fi

body="$(request_body)"
if ! printf '%s' "$body" | jq -e 'type == "object"' >/dev/null 2>&1; then
  respond_error 400 "request body must be a JSON object"
  exit 0
fi
if ! printf '%s' "$body" | jq -e '.schema_version == "1.0" and (.circuit | type == "object") and (.backend | type == "object") and (.backend.capabilities | type == "array" and all(.[]; type == "string"))' >/dev/null 2>&1; then
  respond_error 400 "request does not match AQCE schema version 1.0"
  exit 0
fi

format="$(printf '%s' "$body" | jq -r '.circuit.format // empty')"
source_text="$(printf '%s' "$body" | jq -r '.circuit.source // empty')"
backend_id="$(printf '%s' "$body" | jq -r '.backend.id // empty')"
backend_kind="$(printf '%s' "$body" | jq -r '.backend.kind // empty')"
capabilities="$(printf '%s' "$body" | jq -c '.backend.capabilities')"

if [[ -z "$format" || -z "$source_text" || -z "$backend_id" ]]; then
  respond_error 400 "circuit format, circuit source, and backend id are required"
  exit 0
fi

required="$format"
case "$format" in
  openqasm2|openqasm3|qiskit|cirq|pennylane|qibo|qubo) ;;
  *) respond_error 400 "unsupported circuit format"; exit 0 ;;
esac

if ! printf '%s' "$body" | jq -e '(.shots == null or (.shots | type == "number" and floor == . and . >= 1)) and (.seed == null or (.seed | type == "number" and floor == . and . >= 0)) and (.cost_limit == null or (.cost_limit | type == "number" and . >= 0))' >/dev/null 2>&1; then
  respond_error 400 "shots, seed, or cost_limit has an invalid value"
  exit 0
fi

hash="$(printf '%s' "$source_text" | sha256sum | awk '{print $1}')"
missing="$(jq -cn --arg required "$required" --argjson caps "$capabilities" 'if ($caps | index($required)) == null then [$required] else [] end')"
errors='[]'
if [[ "$backend_kind" == "provider" || "$backend_kind" == "annealer" ]]; then
  errors='["remote_execution_disabled_by_policy"]'
elif [[ "$backend_kind" != "mock" && "$backend_kind" != "simulator" ]]; then
  errors='["unsupported_backend_kind"]'
fi
if [[ "$missing" != "[]" ]]; then
  errors="$(jq -cn --argjson current "$errors" --argjson missing "$missing" '$current + [("backend_missing_required_capabilities:" + ($missing | join(",")))]')"
fi
if [[ "$(printf '%s' "$body" | jq -r 'has("credential_ref")')" == "true" ]]; then
  errors="$(jq -cn --argjson current "$errors" '$current + ["credential_references_not_consumed_by_offline_planner"]')"
fi

status=planned
[[ "$errors" == "[]" ]] || status=blocked
plan="$(jq -cn --arg status "$status" --arg id "$backend_id" --arg kind "$backend_kind" --arg fmt "$format" --arg hash "$hash" --argjson errors "$errors" --argjson missing "$missing" '{
  schema_version:"1.0", engine:"aqce", status:$status, execution:"none",
  source_mutation:"none", backend:{id:$id,kind:$kind},
  circuit:{format:$fmt,sha256:$hash}, missing_capabilities:$missing,
  errors:$errors, authorization:"not_requested", result:null
}')"
respond_json 200 "$plan"

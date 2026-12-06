"""Offline semantic validation for the UAAPI Agnostic Contract Lifecycle.

This module validates supplied records only. It performs no I/O, identity lookup,
signature verification, provider access, mutation, or legal assessment.
"""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any


_DIGEST = re.compile(r"^[a-f0-9]{64}$")
_KINDS = {"contract", "contracting", "contracted", "contractor"}


def _is_timestamp(value: Any) -> bool:
    if not isinstance(value, str) or not value:
        return False
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed.tzinfo is not None
    except ValueError:
        return False


def _valid_evidence(evidence: Any, *, require_verified: bool = False) -> bool:
    if not isinstance(evidence, dict):
        return False
    if not all(evidence.get(key) for key in ("evidence_id", "issuer")):
        return False
    if not isinstance(evidence.get("sha256"), str) or not _DIGEST.fullmatch(evidence["sha256"]):
        return False
    if not _is_timestamp(evidence.get("observed_at")):
        return False
    state = evidence.get("verification")
    if not isinstance(state, str) or state not in {"unverified", "verified", "rejected", "expired"}:
        return False
    return not require_verified or state == "verified"


def validate_lifecycle(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Validate a complete four-record lifecycle fixture and return stable errors."""
    errors: list[str] = []
    by_kind: dict[str, dict[str, Any]] = {}

    if not isinstance(records, list):
        return {"valid": False, "errors": ["records must be a list"]}

    for index, record in enumerate(records):
        if not isinstance(record, dict):
            errors.append(f"records[{index}] must be an object")
            continue
        kind = record.get("kind")
        if not isinstance(kind, str) or kind not in _KINDS:
            errors.append(f"records[{index}] has an unsupported kind")
            continue
        if kind in by_kind:
            errors.append(f"duplicate {kind} record")
            continue
        by_kind[kind] = record

    missing = sorted(_KINDS - set(by_kind))
    if missing:
        errors.append("missing lifecycle records: " + ", ".join(missing))
        return {"valid": False, "errors": errors}

    for kind, record in by_kind.items():
        for field in ("schema_version", "record_id", "scope", "created_at", "provenance"):
            if not record.get(field):
                errors.append(f"{kind} record missing {field}")
        if record.get("schema_version") != "1.0.0":
            errors.append(f"{kind} record has unsupported schema_version")
        if not isinstance(record.get("revision"), int) or isinstance(record.get("revision"), bool) or record.get("revision", 0) < 1:
            errors.append(f"{kind} record revision must be a positive integer")
        if not _is_timestamp(record.get("created_at")):
            errors.append(f"{kind} record created_at must be an ISO-8601 timestamp")
        provenance = record.get("provenance")
        if not isinstance(provenance, dict) or not provenance.get("source") or not isinstance(
            provenance.get("sha256"), str
        ) or not _DIGEST.fullmatch(provenance["sha256"]):
            errors.append(f"{kind} record has invalid provenance")

    contract = by_kind["contract"]
    contracting = by_kind["contracting"]
    contracted = by_kind["contracted"]
    contractor = by_kind["contractor"]
    scope = contract.get("scope")
    contract_id = contract.get("contract_id")
    proposal_id = contracting.get("proposal_id")

    parties = contract.get("parties")
    party_ids: set[str] = set()
    if not isinstance(parties, list) or len(parties) < 2:
        errors.append("contract must declare at least two parties")
        parties = []
    for party in parties:
        if not isinstance(party, dict) or not isinstance(party.get("subject_id"), str) or not party.get("subject_id"):
            errors.append("contract contains an invalid party reference")
            continue
        subject_id = party["subject_id"]
        if subject_id in party_ids:
            errors.append(f"duplicate party subject_id: {subject_id}")
        party_ids.add(subject_id)
        if party.get("scope") != scope:
            errors.append(f"party {subject_id} crosses the contract scope")
        evidence = party.get("identity_evidence")
        if evidence is not None and not _valid_evidence(evidence):
            errors.append(f"party {subject_id} has invalid identity evidence")

    obligations = contract.get("obligations")
    obligation_map: dict[str, dict[str, Any]] = {}
    if not isinstance(obligations, list):
        errors.append("contract obligations must be a list")
        obligations = []
    for obligation in obligations:
        if not isinstance(obligation, dict) or not obligation.get("obligation_id"):
            errors.append("contract contains an invalid obligation")
            continue
        obligation_id = obligation["obligation_id"]
        if obligation_id in obligation_map:
            errors.append(f"duplicate obligation_id: {obligation_id}")
        obligation_map[obligation_id] = obligation
        if obligation.get("owner_subject_id") not in party_ids:
            errors.append(f"obligation {obligation_id} owner is not a contract party")

    if contracting.get("contract_id") != contract_id:
        errors.append("contracting record references a different contract")
    if contracting.get("contract_revision") != contract.get("revision"):
        errors.append("contracting record references a stale contract revision")
    if contracting.get("scope") != scope:
        errors.append("contracting record crosses the contract scope")

    required = contracting.get("required_acceptors")
    if not isinstance(required, list) or not required or any(not isinstance(item, str) for item in required):
        errors.append("contracting record must declare string required_acceptors")
        required = [item for item in required if isinstance(item, str)] if isinstance(required, list) else []
    if len(set(required)) != len(required):
        errors.append("required_acceptors contains duplicates")
    if any(subject_id not in party_ids for subject_id in required):
        errors.append("required_acceptors includes a non-party subject")

    decisions = contracting.get("decisions")
    if not isinstance(decisions, list):
        errors.append("contracting decisions must be a list")
        decisions = []
    decision_map: dict[str, str] = {}
    for decision in decisions:
        if not isinstance(decision, dict) or not isinstance(decision.get("subject_id"), str) or not decision.get("subject_id"):
            errors.append("contracting record contains an invalid decision")
            continue
        subject_id = decision["subject_id"]
        if subject_id in decision_map:
            errors.append(f"duplicate decision for subject {subject_id}")
        decision_map[subject_id] = decision.get("decision")
        if subject_id not in required:
            errors.append(f"decision from non-required acceptor {subject_id}")
        if not isinstance(decision.get("decision"), str) or decision.get("decision") not in {"accept", "reject", "request_changes", "withdraw"}:
            errors.append(f"invalid decision by {subject_id}")
        if not _is_timestamp(decision.get("decided_at")):
            errors.append(f"decision by {subject_id} has invalid decided_at")
        evidence = decision.get("evidence")
        if evidence is not None and not _valid_evidence(evidence):
            errors.append(f"decision by {subject_id} has invalid evidence")

    all_accepted = bool(required) and all(decision_map.get(subject_id) == "accept" for subject_id in required)
    if contracting.get("status") == "accepted" and not all_accepted:
        errors.append("contracting status accepted without explicit acceptance from every required acceptor")
    if all_accepted and contracting.get("status") != "accepted":
        errors.append("all required acceptors accepted but contracting status is not accepted")

    if contracted.get("contract_id") != contract_id or contracted.get("proposal_id") != proposal_id:
        errors.append("contracted record references a different contract or proposal")
    if contracted.get("scope") != scope:
        errors.append("contracted record crosses the contract scope")
    if contracting.get("status") != "accepted":
        errors.append("contracted record requires an accepted contracting record")
    if contracted.get("accepted_revision") != contract.get("revision"):
        errors.append("contracted record does not reference the accepted contract revision")

    tracked = contracted.get("obligations")
    if not isinstance(tracked, list):
        errors.append("contracted obligations must be a list")
        tracked = []
    tracked_ids: set[str] = set()
    for obligation in tracked:
        if not isinstance(obligation, dict) or not isinstance(obligation.get("obligation_id"), str) or not obligation.get("obligation_id"):
            errors.append("contracted record contains an invalid obligation")
            continue
        obligation_id = obligation["obligation_id"]
        if obligation_id in tracked_ids:
            errors.append(f"duplicate tracked obligation_id: {obligation_id}")
        tracked_ids.add(obligation_id)
        original = obligation_map.get(obligation_id)
        if original is None:
            errors.append(f"contracted record references unknown obligation {obligation_id}")
            continue
        if obligation.get("owner_subject_id") != original.get("owner_subject_id"):
            errors.append(f"tracked obligation {obligation_id} changed its owner")
        if obligation.get("status") == "satisfied":
            evidence = obligation.get("evidence")
            if not isinstance(evidence, list) or not evidence or not all(
                _valid_evidence(item, require_verified=True) for item in evidence
            ):
                errors.append(f"satisfied obligation {obligation_id} lacks verified evidence")
    if contracted.get("status") == "fulfilled":
        if set(obligation_map) != tracked_ids:
            errors.append("fulfilled contract does not track every declared obligation")
        if any(item.get("status") not in {"satisfied", "waived"} for item in tracked if isinstance(item, dict)):
            errors.append("fulfilled contract contains an unsatisfied obligation")

    if contractor.get("scope") != scope:
        errors.append("contractor record crosses the contract scope")
    contractor_id = contractor.get("subject_id")
    if not isinstance(contractor_id, str) or contractor_id not in party_ids:
        errors.append("contractor subject is not a party to the contract")
    if contractor.get("status") == "verified" and not _valid_evidence(
        contractor.get("identity_evidence"), require_verified=True
    ):
        errors.append("verified contractor lacks verified identity evidence")

    assignments = contractor.get("assignments")
    if not isinstance(assignments, list):
        errors.append("contractor assignments must be a list")
        assignments = []
    for assignment in assignments:
        if not isinstance(assignment, dict):
            errors.append("contractor contains an invalid assignment")
            continue
        if assignment.get("contract_id") != contract_id:
            errors.append("contractor assignment references a different contract")
        obligation_id = assignment.get("obligation_id")
        if not isinstance(obligation_id, str):
            errors.append("contractor assignment has an invalid obligation_id")
            continue
        original = obligation_map.get(obligation_id)
        if original is None:
            errors.append(f"contractor assignment references unknown obligation {obligation_id}")
        elif original.get("owner_subject_id") != contractor_id:
            errors.append(f"contractor is not the declared owner of obligation {obligation_id}")
        if assignment.get("status") == "completed":
            tracked_obligation = next(
                (item for item in tracked if isinstance(item, dict) and item.get("obligation_id") == obligation_id),
                None,
            )
            if not tracked_obligation or tracked_obligation.get("status") != "satisfied":
                errors.append(f"completed assignment {obligation_id} lacks satisfied contracted obligation")

    return {"valid": not errors, "errors": errors}

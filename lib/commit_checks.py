"""Provider-neutral, deterministic commit-check evidence classification."""
from __future__ import annotations
from datetime import datetime, timezone
from typing import Any
import re

SHA_RE = re.compile(r"^(?:[0-9a-fA-F]{40}|[0-9a-fA-F]{64})$")
FAILURES = {"failure", "failed", "error"}
PENDING = {"queued", "requested", "waiting", "pending", "in_progress"}


def _time(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    return parsed.astimezone(timezone.utc) if parsed.tzinfo else None


def _outcome(check: dict[str, Any], allowed_neutral: set[str]) -> str:
    status = str(check.get("status", "")).lower()
    conclusion = str(check.get("conclusion") or "").lower()
    if status in PENDING:
        return "pending"
    value = conclusion or status
    if value in {"success", "successful"}: return "success"
    if value in FAILURES: return "failure"
    if value == "cancelled": return "cancelled"
    if value in {"timed_out", "timeout"}: return "timed_out"
    if value == "action_required": return "action_required"
    if value in {"neutral", "skipped"}:
        return "neutral" if check.get("name") in allowed_neutral else "action_required"
    return "unknown"


def classify(evidence: dict[str, Any], *, now: str | None = None) -> dict[str, Any]:
    """Classify one exact commit. Incomplete evidence can never be green."""
    repo = evidence.get("repository") or {}
    sha = str(evidence.get("commit_sha") or "").lower()
    observation = evidence.get("observation") or {}
    checks = evidence.get("checks")
    policy = evidence.get("policy") or {}
    result = {
        "schema_version": "1.0", "repository": repo, "commit_sha": sha,
        "state": "unknown", "reason_codes": [], "required_checks": [],
        "optional_checks": [], "evidence_count": len(checks) if isinstance(checks, list) else 0,
        "observation_complete": bool(observation.get("complete", False)),
        "observed_at": observation.get("observed_at"),
    }
    if not SHA_RE.fullmatch(sha):
        result["reason_codes"] = ["invalid_commit_sha"]; return result
    if not isinstance(checks, list):
        result["reason_codes"] = ["invalid_checks_collection"]; return result
    if not observation.get("complete", False):
        result["reason_codes"] = ["observation_incomplete"]; return result
    observed_at = _time(observation.get("observed_at"))
    evaluated_at = _time(now or evidence.get("evaluated_at")) or datetime.now(timezone.utc)
    if observed_at is None:
        result["reason_codes"] = ["observation_timestamp_missing_or_invalid"]; return result
    max_age = policy.get("max_age_seconds")
    if max_age is None:
        result["reason_codes"] = ["freshness_policy_missing"]; return result
    try: max_age = int(max_age)
    except (TypeError, ValueError):
        result["reason_codes"] = ["invalid_freshness_policy"]; return result
    age = (evaluated_at - observed_at).total_seconds()
    if age < 0 or age > max_age:
        result["reason_codes"] = ["observation_stale_or_future_dated"]; return result
    if not checks:
        result["state"] = "no_checks_reported"
        result["reason_codes"] = ["complete_fresh_observation_contains_no_check_records"]
        return result
    for item in checks:
        if not isinstance(item, dict) or not item.get("name"):
            result["reason_codes"] = ["malformed_check_record"]; return result
        if str(item.get("head_sha") or "").lower() != sha:
            result["reason_codes"] = ["check_commit_sha_mismatch"]; return result
    required = policy.get("required_checks")
    if not isinstance(required, list) or not required:
        result["reason_codes"] = ["required_check_policy_missing"]
        result["optional_checks"] = sorted({str(c["name"]) for c in checks})
        return result
    allowed_neutral = set(policy.get("allowed_neutral_checks") or [])
    latest: dict[str, dict[str, Any]] = {}
    for check in checks:
        name = str(check["name"])
        stamp = _time(check.get("updated_at") or check.get("completed_at") or check.get("started_at"))
        order = (int(check.get("attempt") or 0), stamp.timestamp() if stamp else -1,
                 str(check.get("run_id") or check.get("id") or ""))
        prior = latest.get(name)
        if prior is None or order > prior["_order"]:
            latest[name] = {**check, "_order": order}
        elif order == prior["_order"] and _outcome(check, allowed_neutral) != _outcome(prior, allowed_neutral):
            result["reason_codes"] = ["conflicting_latest_check_evidence"]; return result
    required_names = sorted(set(map(str, required)))
    missing = sorted(set(required_names) - set(latest))
    if missing:
        result["reason_codes"] = ["required_checks_missing"]
        result["missing_required_checks"] = missing
        result["required_checks"] = [{"name": n, "state": "missing"} for n in required_names]
        return result
    outcomes = []
    for name in required_names:
        check = latest[name]
        outcome = _outcome(check, allowed_neutral)
        outcomes.append(outcome)
        result["required_checks"].append({
            "name": name, "state": outcome, "source": check.get("source"),
            "run_id": check.get("run_id"), "attempt": check.get("attempt", 0),
            "target_url": check.get("target_url"),
        })
    result["optional_checks"] = sorted(set(latest) - set(required_names))
    for state in ("failure", "timed_out", "cancelled", "action_required", "unknown", "pending"):
        if state in outcomes:
            result["state"] = state
            result["reason_codes"] = [f"required_check_{state}"]
            return result
    result["state"] = "success" if all(x in {"success", "neutral"} for x in outcomes) else "unknown"
    result["reason_codes"] = ["all_required_checks_satisfied"] if result["state"] == "success" else ["required_check_outcome_unrecognized"]
    return result

import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
from commit_checks import classify

SHA = "a" * 40
NOW = "2026-12-08T12:00:00Z"

def envelope(checks, *, complete=True, required=None, observed=NOW):
    return {
        "repository": {"provider": "github", "full_name": "example/project"},
        "commit_sha": SHA,
        "observation": {"complete": complete, "observed_at": observed},
        "policy": {"required_checks": required if required is not None else ["unit"], "max_age_seconds": 3600},
        "evaluated_at": NOW, "checks": checks,
    }

def check(name="unit", status="completed", conclusion="success", **extra):
    return {"name": name, "head_sha": SHA, "status": status, "conclusion": conclusion,
            "attempt": 1, "run_id": "42", "updated_at": NOW, **extra}

class CommitChecksTests(unittest.TestCase):
    def test_all_required_success(self): self.assertEqual(classify(envelope([check()]))["state"], "success")
    def test_required_failure_wins(self): self.assertEqual(classify(envelope([check(conclusion="failure")]))["state"], "failure")
    def test_pending_is_not_success(self): self.assertEqual(classify(envelope([check(status="in_progress", conclusion=None)]))["state"], "pending")
    def test_legacy_commit_status_success(self): self.assertEqual(classify(envelope([check(status="success", conclusion=None)]))["state"], "success")
    def test_legacy_commit_status_failure(self): self.assertEqual(classify(envelope([check(status="failure", conclusion=None)]))["state"], "failure")
    def test_incomplete_is_unknown(self): self.assertEqual(classify(envelope([check()], complete=False))["state"], "unknown")
    def test_empty_complete_observation_is_no_checks(self): self.assertEqual(classify(envelope([]))["state"], "no_checks_reported")
    def test_empty_incomplete_observation_is_unknown(self): self.assertEqual(classify(envelope([], complete=False))["state"], "unknown")
    def test_missing_check_collection_is_unknown(self):
        data = envelope([]); del data["checks"]
        self.assertEqual(classify(data)["state"], "unknown")
    def test_missing_freshness_policy_is_unknown(self):
        data = envelope([]); del data["policy"]["max_age_seconds"]
        self.assertEqual(classify(data)["state"], "unknown")
    def test_missing_required_check_is_unknown(self):
        result = classify(envelope([check("lint")]))
        self.assertEqual(result["state"], "unknown")
        self.assertIn("unit", result["missing_required_checks"])
    def test_skipped_required_needs_explicit_allowance(self):
        self.assertEqual(classify(envelope([check(conclusion="skipped")]))["state"], "action_required")
        data = envelope([check(conclusion="skipped")]); data["policy"]["allowed_neutral_checks"] = ["unit"]
        self.assertEqual(classify(data)["state"], "success")
    def test_stale_observation_is_unknown(self): self.assertEqual(classify(envelope([check()], observed="2026-12-08T10:00:00Z"))["state"], "unknown")
    def test_sha_mismatch_is_unknown(self):
        data = envelope([check()]); data["checks"][0]["head_sha"] = "b" * 40
        self.assertEqual(classify(data)["state"], "unknown")
    def test_newer_failed_attempt_wins(self):
        data = envelope([check(conclusion="success", attempt=1), check(conclusion="failure", attempt=2, run_id="43")])
        self.assertEqual(classify(data)["state"], "failure")
    def test_optional_failure_does_not_fail_required_policy(self):
        self.assertEqual(classify(envelope([check(), check("advisory", conclusion="failure")]))["state"], "success")
    def test_required_policy_must_be_explicit(self): self.assertEqual(classify(envelope([check()], required=[]))["state"], "unknown")
    def test_cancelled_is_preserved(self): self.assertEqual(classify(envelope([check(conclusion="cancelled")]))["state"], "cancelled")
    def test_timeout_is_preserved(self): self.assertEqual(classify(envelope([check(conclusion="timed_out")]))["state"], "timed_out")

if __name__ == "__main__": unittest.main()

import multiprocessing, tempfile, unittest
from pathlib import Path
from engines.recall_remembrance import RecallError, remember, recall, forget, reconcile, expire
SCOPE="repo:example/project"
def rec(**kw):
 d={"id":"r1","scope":SCOPE,"kind":"decision","content":"Keep the API provider-neutral.","classification":"internal","provenance":{"source":"https://example.invalid/decision/1"}}
 d.update(kw); return d
class EngineTests(unittest.TestCase):
 def setUp(self): self.tmp=tempfile.TemporaryDirectory(); self.store=Path(self.tmp.name)/"events.jsonl"
 def tearDown(self): self.tmp.cleanup()
 def test_consent_and_exact_scope(self):
  with self.assertRaisesRegex(RecallError,"consent"): remember(rec(),self.store,consent=False,authorized_scope=SCOPE)
  with self.assertRaisesRegex(RecallError,"scope"): remember(rec(),self.store,consent=True,authorized_scope="repo:other")
 def test_roundtrip_and_conflict(self):
  remember(rec(),self.store,consent=True,authorized_scope=SCOPE)
  self.assertEqual(len(recall(self.store,scope=SCOPE,authorized_scope=SCOPE)),1)
  with self.assertRaisesRegex(RecallError,"conflict"): remember(rec(content="different"),self.store,consent=True,authorized_scope=SCOPE)
 def test_identical_remember_is_idempotent(self):
  first=remember(rec(),self.store,consent=True,authorized_scope=SCOPE)
  second=remember(rec(),self.store,consent=True,authorized_scope=SCOPE)
  self.assertEqual(first,second)
  self.assertEqual(len(self.store.read_text(encoding="utf-8").splitlines()),1)
 def test_secret_rejection(self):
  with self.assertRaisesRegex(RecallError,"secret-like field"): remember(rec(api_token="never"),self.store,consent=True,authorized_scope=SCOPE)
 def test_bearer_credential_rejection(self):
  with self.assertRaisesRegex(RecallError,"secret-like value"):
   remember(rec(content="Authorization: Bearer abcdefghijklmnopqrstuvwxyz0123456789"),self.store,consent=True,authorized_scope=SCOPE)
 def test_expiry(self):
  remember(rec(expires_at="2000-01-01T00:00:00Z"),self.store,consent=True,authorized_scope=SCOPE)
  self.assertEqual(recall(self.store,scope=SCOPE,authorized_scope=SCOPE),[])
  self.assertEqual(len(recall(self.store,scope=SCOPE,authorized_scope=SCOPE,include_expired=True)),1)
 def test_tombstone_and_reuse_block(self):
  remember(rec(),self.store,consent=True,authorized_scope=SCOPE)
  forget("r1",self.store,scope=SCOPE,authorized_scope=SCOPE,consent=True)
  self.assertEqual(recall(self.store,scope=SCOPE,authorized_scope=SCOPE),[])
  with self.assertRaisesRegex(RecallError,"tombstoned"): remember(rec(),self.store,consent=True,authorized_scope=SCOPE)
 def test_forget_requires_consent(self):
  remember(rec(),self.store,consent=True,authorized_scope=SCOPE)
  with self.assertRaisesRegex(RecallError,"consent"): forget("r1",self.store,scope=SCOPE,authorized_scope=SCOPE,consent=False)
 def test_corrupt_log_fails_closed(self):
  self.store.write_text("{broken\n",encoding="utf-8")
  with self.assertRaisesRegex(RecallError,"corrupt"): recall(self.store,scope=SCOPE,authorized_scope=SCOPE)
 def test_unknown_record_field_rejected(self):
  with self.assertRaisesRegex(RecallError,"unsupported record fields"):
   remember(rec(unreviewed_payload="ignored"),self.store,consent=True,authorized_scope=SCOPE)
 def test_unknown_provenance_field_rejected(self):
  with self.assertRaisesRegex(RecallError,"unsupported provenance fields"):
   remember(rec(provenance={"source":"fixture","host_label_extra":"ignored"}),self.store,consent=True,authorized_scope=SCOPE)
 def test_tags_must_be_strings(self):
  with self.assertRaisesRegex(RecallError,"tags must be an array"):
   remember(rec(tags=["ok", 7]),self.store,consent=True,authorized_scope=SCOPE)
 def test_timestamps_must_be_timezone_aware(self):
  with self.assertRaisesRegex(RecallError,"timezone-aware"):
   remember(rec(expires_at="2030-01-01T00:00:00"),self.store,consent=True,authorized_scope=SCOPE)
 def test_tombstone_scope_is_enforced(self):
  remember(rec(),self.store,consent=True,authorized_scope=SCOPE)
  forget("r1",self.store,scope=SCOPE,authorized_scope=SCOPE,consent=True)
  with self.assertRaisesRegex(RecallError,"scope"):
   forget("r1",self.store,scope="repo:other",authorized_scope="repo:other",consent=True)
 def test_unknown_event_operation_fails_closed(self):
  self.store.write_text('{"op":"rewrite","id":"r1","at":"2026-01-01T00:00:00Z"}\n',encoding="utf-8")
  with self.assertRaisesRegex(RecallError,"invalid event operation"):
   recall(self.store,scope=SCOPE,authorized_scope=SCOPE)
 def test_non_string_event_operation_fails_closed(self):
  self.store.write_text('{"op":[],"id":"r1","at":"2026-01-01T00:00:00Z"}\n',encoding="utf-8")
  with self.assertRaisesRegex(RecallError,"invalid event operation"):
   recall(self.store,scope=SCOPE,authorized_scope=SCOPE)
 def test_event_record_id_mismatch_fails_closed(self):
  import json
  event={"op":"remember","id":"other","record":rec(),"at":"2026-01-01T00:00:00Z"}
  self.store.write_text(json.dumps(event)+"\n",encoding="utf-8")
  with self.assertRaisesRegex(RecallError,"ID mismatch"):
   recall(self.store,scope=SCOPE,authorized_scope=SCOPE)
 def test_malformed_tombstone_fails_closed(self):
  self.store.write_text('{"op":"forget","id":"r1","scope":"","at":"2026-01-01T00:00:00Z"}\n',encoding="utf-8")
  with self.assertRaisesRegex(RecallError,"tombstone scope"):
   recall(self.store,scope=SCOPE,authorized_scope=SCOPE)

 def test_versioned_record_requires_complete_typed_metadata(self):
  versioned=rec(schema_version="arre.record.v1",revision=1,owner={"principal":"user:fixture"},
   scope_dimensions={"project":"example/project"},
   retention={"policy":"explicit","consent_recorded_at":"2026-01-01T00:00:00Z"},
   lifecycle="active",references=[{"type":"commit","target":"abc123","relationship":"derived_from"}],
   quality={"confidence":0.9,"freshness":{"observed_at":"2026-01-01T00:00:00Z"},"completeness":"complete"})
  self.assertEqual(remember(versioned,self.store,consent=True,authorized_scope=SCOPE)["revision"],1)
 def test_versioned_record_rejects_missing_owner_or_bad_confidence(self):
  base={"schema_version":"arre.record.v1","revision":1,"owner":{"principal":"user:fixture"},
   "scope_dimensions":{"project":"example/project"},
   "retention":{"policy":"explicit","consent_recorded_at":"2026-01-01T00:00:00Z"},
   "lifecycle":"active","references":[],"quality":{"confidence":1.5}}
  with self.assertRaisesRegex(RecallError,"metadata is incomplete"):
   remember(rec(**{k:v for k,v in base.items() if k!="owner"}),self.store,consent=True,authorized_scope=SCOPE)
  with self.assertRaisesRegex(RecallError,"confidence"):
   remember(rec(**base),self.store,consent=True,authorized_scope=SCOPE)
 def test_versioned_retention_expiry_is_enforced(self):
  versioned=rec(schema_version="arre.record.v1",revision=1,owner={"principal":"user:fixture"},
   scope_dimensions={"project":"example/project"},
   retention={"policy":"explicit","consent_recorded_at":"2026-01-01T00:00:00Z","expires_at":"2000-01-01T00:00:00Z"},
   lifecycle="active",references=[],quality={})
  remember(versioned,self.store,consent=True,authorized_scope=SCOPE)
  self.assertEqual(recall(self.store,scope=SCOPE,authorized_scope=SCOPE),[])
  self.assertEqual(len(recall(self.store,scope=SCOPE,authorized_scope=SCOPE,include_expired=True)),1)
 def test_non_active_lifecycle_is_not_recalled(self):
  versioned=rec(schema_version="arre.record.v1",revision=1,owner={"principal":"user:fixture"},
   scope_dimensions={"project":"example/project"},
   retention={"policy":"explicit","consent_recorded_at":"2026-01-01T00:00:00Z"},
   lifecycle="expired",references=[],quality={})
  remember(versioned,self.store,consent=True,authorized_scope=SCOPE)
  self.assertEqual(recall(self.store,scope=SCOPE,authorized_scope=SCOPE),[])
  self.assertEqual(len(recall(self.store,scope=SCOPE,authorized_scope=SCOPE,include_expired=True)),1)
 def test_versioned_scope_dimensions_reject_unknown_or_empty_values(self):
  base={"schema_version":"arre.record.v1","revision":1,"owner":{"principal":"user:fixture"},
   "scope_dimensions":{"project":" "},
   "retention":{"policy":"explicit","consent_recorded_at":"2026-01-01T00:00:00Z"},
   "lifecycle":"active","references":[],"quality":{}}
  with self.assertRaisesRegex(RecallError,"scope_dimensions"):
   remember(rec(**base),self.store,consent=True,authorized_scope=SCOPE)

 def versioned(self, revision=1, **overrides):
  value=rec(schema_version="arre.record.v1",revision=revision,owner={"principal":"user:fixture"},
   scope_dimensions={"project":"example/project"},
   retention={"policy":"explicit","consent_recorded_at":"2026-01-01T00:00:00Z"},
   lifecycle="active",references=[],quality={"completeness":"complete"})
  value.update(overrides)
  return value
 def test_reconcile_compare_and_swap_increments_revision(self):
  first=self.versioned()
  remember(first,self.store,consent=True,authorized_scope=SCOPE)
  second=self.versioned(revision=2,content="Updated decision.")
  updated=reconcile(second,self.store,expected_revision=1,conflict_policy="fail",authorized_scope=SCOPE)
  self.assertEqual(updated["revision"],2)
  self.assertEqual(recall(self.store,scope=SCOPE,authorized_scope=SCOPE)[0]["content"],"Updated decision.")
 def test_reconcile_rejects_stale_expected_revision(self):
  remember(self.versioned(),self.store,consent=True,authorized_scope=SCOPE)
  with self.assertRaisesRegex(RecallError,"revision conflict"):
   reconcile(self.versioned(revision=2),self.store,expected_revision=2,conflict_policy="fail",authorized_scope=SCOPE)
 def test_reconcile_requires_sequential_revision(self):
  remember(self.versioned(),self.store,consent=True,authorized_scope=SCOPE)
  with self.assertRaisesRegex(RecallError,"expected_revision"):
   reconcile(self.versioned(revision=3),self.store,expected_revision=1,conflict_policy="fail",authorized_scope=SCOPE)
 def test_reconcile_cannot_cross_scope_or_resurrect_tombstone(self):
  remember(self.versioned(),self.store,consent=True,authorized_scope=SCOPE)
  with self.assertRaisesRegex(RecallError,"scope"):
   reconcile(self.versioned(scope="repo:other",revision=2),self.store,expected_revision=1,conflict_policy="fail",authorized_scope=SCOPE)
  forget("r1",self.store,scope=SCOPE,authorized_scope=SCOPE,consent=True)
  with self.assertRaisesRegex(RecallError,"tombstoned"):
   reconcile(self.versioned(revision=2),self.store,expected_revision=1,conflict_policy="fail",authorized_scope=SCOPE)
 def test_expire_defaults_to_dry_run_and_uses_explicit_as_of(self):
  remember(rec(expires_at="2030-01-02T00:00:00Z"),self.store,consent=True,authorized_scope=SCOPE)
  self.assertEqual(expire(self.store,scope=SCOPE,authorized_scope=SCOPE,as_of="2030-01-03T00:00:00Z"),["r1"])
  self.assertEqual(len(recall(self.store,scope=SCOPE,authorized_scope=SCOPE)),1)
 def test_expire_apply_marks_logical_lifecycle(self):
  remember(rec(expires_at="2030-01-02T00:00:00Z"),self.store,consent=True,authorized_scope=SCOPE)
  self.assertEqual(expire(self.store,scope=SCOPE,authorized_scope=SCOPE,as_of="2030-01-03T00:00:00Z",dry_run=False),["r1"])
  self.assertEqual(recall(self.store,scope=SCOPE,authorized_scope=SCOPE),[])
  self.assertEqual(recall(self.store,scope=SCOPE,authorized_scope=SCOPE,include_expired=True)[0]["lifecycle"],"expired")
 def test_expired_versioned_record_cannot_be_reconciled_back_to_active(self):
  remember(self.versioned(),self.store,consent=True,authorized_scope=SCOPE)
  self.assertEqual(expire(self.store,scope=SCOPE,authorized_scope=SCOPE,
   as_of="2030-01-03T00:00:00Z",dry_run=False),[])
  # Explicitly transition a record with a due retention expiry.
  expired=self.versioned(retention={"policy":"explicit","consent_recorded_at":"2026-01-01T00:00:00Z",
   "expires_at":"2030-01-02T00:00:00Z"})
  self.store.unlink()
  remember(expired,self.store,consent=True,authorized_scope=SCOPE)
  self.assertEqual(expire(self.store,scope=SCOPE,authorized_scope=SCOPE,
   as_of="2030-01-03T00:00:00Z",dry_run=False),["r1"])
  with self.assertRaisesRegex(RecallError,"cannot be reconciled or resurrected"):
   reconcile(self.versioned(revision=2),self.store,expected_revision=1,
    conflict_policy="fail",authorized_scope=SCOPE)

 def test_expire_requires_exact_scope_and_timezone_aware_time(self):
  with self.assertRaisesRegex(RecallError,"scope"):
   expire(self.store,scope=SCOPE,authorized_scope="repo:other",as_of="2030-01-03T00:00:00Z")
  with self.assertRaisesRegex(RecallError,"timezone-aware"):
   expire(self.store,scope=SCOPE,authorized_scope=SCOPE,as_of="2026-01-03T00:00:00")
 def test_concurrent_reconcile_allows_only_one_revision_winner(self):
  import multiprocessing
  remember(self.versioned(),self.store,consent=True,authorized_scope=SCOPE)
  context=multiprocessing.get_context("fork")
  barrier=context.Barrier(2)
  results=context.Queue()
  workers=[context.Process(target=_concurrent_reconcile_worker,
   args=(str(self.store),barrier,results,f"winner-{index}")) for index in range(2)]
  for worker in workers: worker.start()
  for worker in workers:
   worker.join(10)
   self.assertEqual(worker.exitcode,0)
  outcomes=[results.get(timeout=2),results.get(timeout=2)]
  self.assertCountEqual(outcomes,["committed","conflict"])
  self.assertEqual(recall(self.store,scope=SCOPE,authorized_scope=SCOPE)[0]["revision"],2)


def _concurrent_reconcile_worker(store, barrier, results, content):
 barrier.wait()
 candidate={"id":"r1","scope":SCOPE,"kind":"decision","content":content,"classification":"internal",
  "provenance":{"source":"fixture"},"schema_version":"arre.record.v1","revision":2,
  "owner":{"principal":"user:fixture"},"scope_dimensions":{"project":"example/project"},
  "retention":{"policy":"explicit","consent_recorded_at":"2026-01-01T00:00:00Z"},
  "lifecycle":"active","references":[],"quality":{"completeness":"complete"}}
 try:
  reconcile(candidate,Path(store),expected_revision=1,conflict_policy="fail",authorized_scope=SCOPE)
  results.put("committed")
 except RecallError:
  results.put("conflict")

if __name__=="__main__": unittest.main()



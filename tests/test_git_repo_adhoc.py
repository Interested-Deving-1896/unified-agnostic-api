import unittest
from lib.git_repo_adhoc import InventoryError, build_inventory, evaluate_action_gate

def obs(revision="abc"):
    return {"observed_at":"2026-12-04T00:00:00Z","revision":revision,"freshness":"fresh","completeness":"complete","evidence":["fixture:1"]}

def fixture():
    repo={"schema_version":"1.0.0","logical_repository_id":"uaapi-main","canonical_identity":"Interested-Deving-1896/unified-agnostic-api","provider":"github","provider_repository_id":"12345","default_branch":"main","ownership":{"owner_system":"uaapi","owner_id":"uaapi"},"lifecycle_state":"active","observation":obs()}
    nodes=[{"node_id":"github-primary","logical_repository_id":"uaapi-main","node_kind":"forge_repository","provider":"github","provider_node_id":"12345","management_state":"read_only","observation":obs()},{"node_id":"runtime-checkout","logical_repository_id":"uaapi-main","node_kind":"runtime_checkout","provider":"local","provider_node_id":"workspace-1","management_state":"read_only","observation":obs()}]
    edge={"edge_id":"checkout-edge","logical_repository_id":"uaapi-main","source_node_id":"github-primary","target_node_id":"runtime-checkout","relationship":"checks_out_to","direction":"source_to_target","ref_mapping":{"main":"main"}}
    return {"schema_version":"1.0.0","hub_id":"uaapi-self","inventory_state":"complete","repositories":[repo],"nodes":nodes,"edges":[edge],"evidence":["fixture:inventory"]}

class GitRepoAdHocTests(unittest.TestCase):
    def test_graph_keeps_runtime_distinct(self):
        self.assertEqual(build_inventory(fixture())["nodes"][1]["node_kind"],"runtime_checkout")
    def test_duplicate_repo_denied(self):
        d=fixture(); d["repositories"].append(dict(d["repositories"][0]))
        with self.assertRaisesRegex(InventoryError,"duplicate logical_repository_id"): build_inventory(d)
    def test_unknown_edge_node_denied(self):
        d=fixture(); d["edges"][0]["target_node_id"]="missing"
        with self.assertRaisesRegex(InventoryError,"unknown node"): build_inventory(d)
    def test_unknown_repo_node_denied(self):
        d=fixture(); d["nodes"][0]["logical_repository_id"]="missing"
        with self.assertRaisesRegex(InventoryError,"unknown repository"): build_inventory(d)
    def test_closed_gate_denies(self):
        i=build_inventory(fixture()); d=evaluate_action_gate(activation_enabled=False,inventory_state="complete",target_node_ids=["github-primary"],inventory=i,authorized=True,plan_revision="abc")
        self.assertFalse(d.allowed); self.assertIn("activation_gate_closed",d.reasons)
    def test_incomplete_inventory_denies(self):
        i=build_inventory(fixture()); d=evaluate_action_gate(activation_enabled=True,inventory_state="incomplete",target_node_ids=["github-primary"],inventory=i,authorized=True)
        self.assertFalse(d.allowed)
    def test_unauthorized_denies(self):
        i=build_inventory(fixture()); d=evaluate_action_gate(activation_enabled=True,inventory_state="complete",target_node_ids=["github-primary"],inventory=i,authorized=False)
        self.assertFalse(d.allowed)
    def test_stale_node_denies(self):
        f=fixture(); f["nodes"][0]["observation"]["freshness"]="stale"; i=build_inventory(f)
        d=evaluate_action_gate(activation_enabled=True,inventory_state="complete",target_node_ids=["github-primary"],inventory=i,authorized=True)
        self.assertFalse(d.allowed)
    def test_revision_drift_denies(self):
        i=build_inventory(fixture()); d=evaluate_action_gate(activation_enabled=True,inventory_state="complete",target_node_ids=["github-primary"],inventory=i,authorized=True,plan_revision="changed")
        self.assertFalse(d.allowed)
    def test_empty_target_list_denies(self):
        i=build_inventory(fixture()); d=evaluate_action_gate(activation_enabled=True,inventory_state="complete",target_node_ids=[],inventory=i,authorized=True)
        self.assertFalse(d.allowed); self.assertIn("no_explicit_targets",d.reasons)

if __name__ == "__main__": unittest.main()

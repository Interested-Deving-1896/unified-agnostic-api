"""Provider-neutral, read-only Git repository Ad-Hoc Hub reference model."""
from __future__ import annotations
from collections import Counter
from dataclasses import dataclass
from typing import Any

class InventoryError(ValueError):
    """Raised when repository inventory identities or graph references conflict."""

@dataclass(frozen=True)
class HubDecision:
    allowed: bool
    reasons: tuple[str, ...]

def _required(item: dict[str, Any], fields: tuple[str, ...], label: str) -> None:
    missing = [field for field in fields if not item.get(field)]
    if missing:
        raise InventoryError(f"{label} missing required fields: {', '.join(missing)}")

def validate_repository(profile: dict[str, Any]) -> None:
    _required(profile, ("logical_repository_id", "provider", "provider_repository_id", "default_branch", "ownership", "observation"), "repository")
    if profile.get("schema_version") != "1.0.0":
        raise InventoryError("unsupported repository schema_version")
    if profile["observation"].get("freshness") not in ("fresh", "stale", "unknown"):
        raise InventoryError("invalid repository freshness")
    if profile["observation"].get("completeness") not in ("complete", "incomplete", "unknown"):
        raise InventoryError("invalid repository completeness")

def validate_node(node: dict[str, Any]) -> None:
    _required(node, ("node_id", "logical_repository_id", "node_kind", "provider", "provider_node_id", "management_state", "observation"), "node")
    if node["node_kind"] not in ("forge_repository", "mirror", "replica", "runtime_checkout", "deployment_target", "execution_node"):
        raise InventoryError("unknown node_kind")
    if node["management_state"] not in ("read_only", "managed", "unmanaged", "unknown"):
        raise InventoryError("invalid management_state")

def build_inventory(inventory: dict[str, Any]) -> dict[str, Any]:
    """Validate and normalize an inventory without contacting any provider."""
    repositories, nodes, edges = inventory.get("repositories", []), inventory.get("nodes", []), inventory.get("edges", [])
    for repo in repositories: validate_repository(repo)
    for node in nodes: validate_node(node)
    repo_ids, node_ids = [r["logical_repository_id"] for r in repositories], [n["node_id"] for n in nodes]
    if any(c > 1 for c in Counter(repo_ids).values()): raise InventoryError("duplicate logical_repository_id")
    if any(c > 1 for c in Counter(node_ids).values()): raise InventoryError("duplicate node_id")
    known_repos, known_nodes = set(repo_ids), set(node_ids)
    for node in nodes:
        if node["logical_repository_id"] not in known_repos: raise InventoryError(f"node references unknown repository: {node['node_id']}")
    for edge in edges:
        _required(edge, ("edge_id", "logical_repository_id", "source_node_id", "target_node_id", "relationship", "direction"), "edge")
        if edge["logical_repository_id"] not in known_repos: raise InventoryError(f"edge references unknown repository: {edge['edge_id']}")
        if edge["source_node_id"] not in known_nodes or edge["target_node_id"] not in known_nodes: raise InventoryError(f"edge references unknown node: {edge['edge_id']}")
        if edge["source_node_id"] == edge["target_node_id"]: raise InventoryError(f"self-referencing edge: {edge['edge_id']}")
    return {"schema_version": inventory.get("schema_version", "1.0.0"), "hub_id": inventory.get("hub_id", "offline"), "inventory_state": inventory.get("inventory_state", "unknown"), "repositories": repositories, "nodes": nodes, "edges": edges, "evidence": inventory.get("evidence", [])}

def evaluate_action_gate(*, activation_enabled: bool, inventory_state: str, target_node_ids: list[str], inventory: dict[str, Any], authorized: bool, plan_revision: str | None = None) -> HubDecision:
    """Fail-closed preflight only; this function never executes an operation."""
    reasons: list[str] = []
    if not activation_enabled: reasons.append("activation_gate_closed")
    if inventory_state != "complete": reasons.append("inventory_not_complete")
    if not authorized: reasons.append("authorization_not_granted")
    known_nodes = {node["node_id"]: node for node in inventory.get("nodes", [])}
    if not target_node_ids: reasons.append("no_explicit_targets")
    if len(set(target_node_ids)) != len(target_node_ids): reasons.append("duplicate_targets")
    for node_id in target_node_ids:
        node = known_nodes.get(node_id)
        if node is None:
            reasons.append(f"unknown_target:{node_id}")
            continue
        observation = node.get("observation", {})
        if observation.get("freshness") != "fresh": reasons.append(f"stale_or_unknown_target:{node_id}")
        if observation.get("completeness") != "complete": reasons.append(f"incomplete_target:{node_id}")
        if plan_revision is not None and observation.get("revision") != plan_revision: reasons.append(f"plan_revision_drift:{node_id}")
    return HubDecision(not reasons, tuple(reasons))

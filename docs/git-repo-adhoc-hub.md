# Git Repository Ad-Hoc Profiles and Hub

UAAPI provides provider-neutral contracts and an offline reference model. FSA and UAAPI maintain separate fleet ownership and operational authority.

## Capabilities

- **Git Repo Ad-Hoc Profile:** one logical repository, independent of hosting location.
- **Git Repo Ad-Hoc Node/Mirror Profile:** a forge copy, mirror, replica, runtime checkout, deployment target, or execution node. These node kinds are distinct.
- **Git Repo Ad-Hoc Hub:** an evidence-bearing inventory graph over repositories, nodes, and explicit directed relationships.

## Identity and evidence

Provider-native immutable IDs identify provider objects. Names and URLs are mutable attributes. Every observation carries an observation time, revision, freshness, completeness, and evidence references. Unknown or incomplete observations must remain unknown; they are never upgraded to healthy or complete by inference.

A runtime checkout is not a mirror. A deployment target is not a forge repository. Mirror direction is represented only by an explicit graph edge.

## Safety gate

The reference implementation is read-only. Action planning is denied unless an external authority explicitly supplies an enabled activation gate, complete/fresh inventory, unambiguous targets, and an authorization decision. The default gate is disabled. UAAPI does not own FSA credentials or FSA mutation authority.

The cross-system activation gate remains closed until FSA's canonical GitHub and GitLab repositories achieve verified parity, counterpart identity and sync direction are verified, and FSA-API/UAAPI communication is demonstrated. No schema, UI, or local configuration can enable that gate by itself.

## Files

- schemas/: versioned JSON Schema contracts.
- lib/git_repo_adhoc.py: dependency-free offline graph and action-gate reference implementation.
- tests/test_git_repo_adhoc.py: adversarial unit tests.

This package does not discover providers, access credentials, dispatch workflows, synchronize mirrors, deploy code, or mutate repositories.

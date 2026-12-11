# SOGI educational-resource catalogue contract

Status: **proposed, read-only metadata contract**. This is not an enabled network adapter or production endpoint.

FSA owns the Agnostic Sogi123 Engine lifecycle and orchestration ([FSA #1535](https://github.com/Interested-Deving-1896/fork-sync-all/issues/1535)). UAAPI owns this reusable schema and, after the existing browser/transport security boundaries are satisfied, may expose read-only API/CLI consumers ([UAAPI #54](https://github.com/Interested-Deving-1896/unified-agnostic-api/issues/54)). The existing browser security work in [#6](https://github.com/Interested-Deving-1896/unified-agnostic-api/issues/6) remains a prerequisite for any network-backed fetch path.

## Files

- [JSON Schema](../schemas/sogi123-resource-catalog.schema.json)
- [Initial BC metadata fixture](../fixtures/sogi123/bc-resource-catalog.json)

The fixture links to public source pages and records provenance and source status. It does not copy lesson plans, PDFs, images, or other third-party content. All license states are unknown until reviewed.

## Contract rules

- GET/read-only semantics only. No source mutation endpoints.
- Metadata-first and link-out by default. No content republication without verified license and permission.
- Use bounded pagination, response sizes and timeouts; strict HTTPS host allowlists; validate every redirect and resolved destination before any future live fetch.
- Offline schema/fixture tests must not require network access.
- Keep publisher transition status separate from government policy announcements.
- Unknown license, suitability, freshness or source state remains unknown.
- Age/grade suitability is included only when explicitly stated by the publisher.
- Do not ingest student records, classroom rosters, private communications, personal accounts or identifiable personal stories.
- Never infer, store, label, score or profile any person's sexual orientation, gender identity or gender expression. No identity-based recommendations or user-level search analytics.

## Initial source profile

The fixture distinguishes:
1. SOGI 123 publisher information and its own transition update;
2. the BC regional resource page;
3. a separate BC government policy announcement dated 2026-11-25; and
4. UBC's Robert Quartermain Centre as an independent institutional source.

These sources are not presented as affiliates, endorsements or interchangeable policy authorities.

## Status

This PR adds only the versioned metadata schema, sample fixture and contract documentation. It does not implement a network client, API route, CLI command, source scraper, production deployment or live availability check.

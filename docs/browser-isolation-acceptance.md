# Browser Isolation Acceptance Contract

Status: design and offline-contract documentation only. Browser capture remains disabled.

This document defines the security boundary required before UAAPI browser navigation, screenshot capture, or automation can be used by unattended FSA workflows. The bounded HTTP scraper is a separate capability; it is not a browser sandbox and must not be treated as one.

## Current verified state

The browser hardening work in PR #56 provides:

- HTTPS-only exact-host allowlisting for the bounded scraper.
- Public IPv4 DNS validation and address pinning for the scraper request.
- Redirect refusal, proxy bypass, connection/total timeouts, and a streaming 1 MiB response ceiling.
- Screenshot fail-closed behavior (HTTP 503); no Puppeteer/Chromium fallback.
- Automation plan-only behavior; no Node/Puppeteer execution.
- Offline tests for URL policy, DNS classes, response bounds, and disabled screenshot/automation paths.

These controls do not constrain a real browser process. In particular, they do not cover navigation redirects, subresources, service workers, WebSockets, downloads, browser extensions, DNS rebinding during browser activity, or JavaScript-triggered network access.

## Required isolation architecture

A future browser worker must be a separately supervised, disposable execution boundary. It must not run inside the API server's trust domain.

### 1. Worker boundary

- Run the browser as a non-root user in a disposable container or stronger sandbox with a read-only root filesystem.
- Retain the browser's native sandbox; never add `--no-sandbox` as a compatibility fallback.
- Drop Linux capabilities, prohibit privilege escalation, apply seccomp/AppArmor or an equivalent mandatory policy, and bound process count, memory, CPU, file descriptors, and wall-clock lifetime.
- Use a fresh profile and temporary filesystem per job; destroy both after completion.
- Do not mount host home directories, Docker/container sockets, SSH agents, cloud credentials, repository write credentials, or arbitrary host paths.
- Keep the API control plane outside the worker. The worker receives a narrowly scoped, signed job description and returns only a bounded result envelope.

### 2. Network egress boundary

- Deny all egress by default at the network layer; application URL checks alone are insufficient.
- Permit only explicitly configured fixture origins and required resolver/proxy endpoints.
- Enforce destination policy at connection time for IPv4 and IPv6, including loopback, private, link-local, multicast, reserved, carrier-grade NAT, IPv4-mapped IPv6, and cloud metadata ranges.
- Resolve and validate every destination at connection time; prevent DNS rebinding by binding the validated address to the actual connection.
- Apply the same policy to top-level navigation, redirects, frames, scripts, images, stylesheets, fonts, XHR/fetch, WebSockets, service workers, preloads, downloads, and popup windows.
- Reject redirects to any destination outside the same explicit allowlist. Do not inherit trust from the initial URL.
- Do not provide a general-purpose Internet proxy or a user-controlled allowlist.

### 3. Job and browser resource limits

The worker contract must enforce and report bounded values for:

- Navigation timeout and total job deadline.
- Maximum redirect count and navigation count.
- Viewport width/height and device scale factor.
- Maximum response bytes per resource and aggregate transfer bytes.
- Maximum page count, frames, tabs, popups, and concurrent jobs.
- CPU, memory, process count, temporary disk, and artifact size.
- Browser version, driver version, OS image digest, policy version, and fixture revision.

Limits must be enforced by the supervisor/container/network layer as well as by the browser automation API. A browser-side timeout alone is not an execution boundary.

### 4. Artifact and evidence handling

- Never place screenshot bytes, page contents, cookies, headers, tokens, or browser profiles in CI logs.
- Return an opaque, access-controlled artifact reference rather than base64 media in an API response.
- Bind each artifact to job ID, source commit, workflow run, target profile, fixture revision, policy version, and SHA-256 digest.
- Apply explicit retention, deletion, redaction, and access-audit policies.
- Reject oversized, malformed, untrusted, or unverifiable artifact references.
- Keep public issue comments and public CI artifacts free of private visual evidence.

### 5. Control-plane contract

The API server must authenticate callers and separately authorize each operation. Bearer-token possession is not approval to execute a browser job.

A job request must declare:

- Exact fixture/target identifier (not an arbitrary URL).
- Requested action (inspect, screenshot, or bounded interaction test).
- Approved browser/OS profile and policy version.
- Resource budget and deadline within operator-defined maxima.
- Artifact policy and retention class.
- Correlation IDs for commit, workflow run, and test case.

The worker must reject unknown fields, stale policy versions, unapproved targets, expired jobs, duplicate job IDs, and requests exceeding the configured budget. The result must explicitly distinguish planned, started, executed, failed, timed out, denied, and cancelled states.

## Acceptance test matrix

| Area | Required negative tests | Required positive fixture test |
|---|---|---|
| Identity and authorization | Missing/invalid caller identity; bearer token without operation approval; expired/replayed job | Approved fixture job accepted with exact policy and target |
| Network | Loopback/private/link-local/metadata IPv4 and IPv6; mapped IPv6; DNS rebinding; redirect to forbidden host; disallowed subresource; WebSocket; download; popup | Only an allowlisted disposable fixture origin is reachable |
| Isolation | Root execution; capability present; writable host mount; host socket/credential mount; sandbox disabled | Non-root worker starts with sandbox and disposable profile |
| Resources | Excessive viewport, timeout, redirects, pages, frames, bytes, CPU, memory, disk, concurrency | Small fixture completes within every configured bound |
| Lifecycle | Worker crash, cancellation, timeout, stale job, duplicate job, cleanup failure | Worker and profile are destroyed after successful and failed jobs |
| Evidence | Oversized output, malformed reference, digest mismatch, unauthorized fetch, retention expiry | Bounded redacted artifact reference resolves only for authorized reader |
| Reporting | Plan misreported as execution; partial capture reported as complete; skipped test reported as pass | Exact execution state and provenance are emitted for a fixture run |

Tests must include a disposable local fixture server and a network-policy test harness. The fixture must not require public Internet access or real credentials. A passing URL-policy unit test is not a substitute for testing the actual worker's network namespace/egress enforcement.

## Activation gates

Browser capture and automation remain disabled until all of the following are independently verified:

1. A reviewed worker image and sandbox profile are pinned by immutable digest.
2. Native browser sandboxing is retained and tested.
3. Network egress is denied by default and every browser request class is constrained.
4. Resource limits are enforced outside the browser process.
5. Artifact storage, access control, redaction, integrity, and retention are implemented.
6. The control-plane authorization contract is bound to the FSA #1011 decision path without treating bearer authentication as approval.
7. The full acceptance matrix passes on the exact candidate revision.
8. A narrowly scoped fixture-only pilot is separately authorized and its evidence reviewed.

Until then, screenshot must remain fail-closed and automation must remain plan-only. No live capture, arbitrary URL navigation, public artifact publication, fleet rollout, or workflow activation is implied by this contract.

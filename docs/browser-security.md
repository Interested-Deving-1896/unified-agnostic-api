# Browser URL and fetch containment

The optional browser-capture routes remain disabled in `config/toggles.yml`. This document describes the additional guard on the simple HTML scraper and the fail-closed state of screenshot and automation adapters. It does **not** authorize enabling browser capture, exposing routes, or running a browser.

## Scraper policy

Before any fetch, `scripts/browser-url-policy.py` requires:

- An explicit comma-separated `UAA_BROWSER_ALLOWED_HOSTS` exact-host allowlist.
- HTTPS only, port 443 only, no embedded credentials, no IP-literal hosts, and a bounded URL length.
- A successful IPv4 DNS lookup whose returned addresses are all globally routable. Any private, loopback, link-local, reserved, or otherwise non-global answer rejects the request.
- A single returned public IPv4 address is pinned with curl `--resolve`; proxy environment variables are bypassed with `--noproxy '*'`.
- Redirects are not followed. Fetches have connect and total timeouts, a 1 MiB response ceiling, and a 50,000-character output ceiling.

The allowlist is an operator-controlled trust boundary. Do not populate it with user-controlled values or broad wildcard domains. DNS is checked at request time and the chosen address is pinned for the connection to reduce DNS-rebinding risk.

## Screenshot and automation

The screenshot adapter now returns a fail-closed 503 response. It no longer launches Puppeteer, Chromium, or another renderer. This removes the prior unsandboxed Chromium fallback from the active adapter path.

The automation adapter is plan-only. It validates a bounded list of proposed steps and reports `executed: false`; it never invokes Node, Puppeteer, or the browser automation helper.

## Important limitations

The scraper policy applies only to the simple HTML fetch. It does not constrain browser navigation, subresources, service workers, downloads, or JavaScript execution. No browser sandbox, network namespace, egress firewall, or bounded artifact-reference service is implemented by this change.

The selector field remains descriptive and is not applied by the lightweight parser. The adapter returns this explicitly as `selector_applied: false`.

## Activation gate

Keep `browser_capture.enabled: false`. Do not enable the routes until any future browser engine has an isolated execution boundary, deny-by-default egress policy covering redirects and subresources, strict CPU/memory/time/download/output limits, safe artifact handling, and local-fixture-only integration tests. Authentication and FSA writer authorization are separate requirements; see UAAPI PR #43 and FSA #1011. The offline fake-verifier tests are not production authorization evidence.

## Validation

Run:

```bash
python3 tests/test_browser_url_policy.py
bash tests/test-server-containment.sh
```

All URL/DNS tests use injected resolver fixtures. They do not perform DNS queries or HTTP requests.

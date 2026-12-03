# Adapter Authoring Guide

An adapter is a directory under `adapters/` containing one or more Bash scripts, each implementing a single operation.

## Minimal adapter

```bash
#!/usr/bin/env bash
set -euo pipefail
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
source "$REPO_ROOT/lib/adapter.sh"

value="$(query_param name default)"
respond_json 200 '{"ok":true}'
```

## Adapter contract

- Write logs to stderr with the helpers from `lib/log.sh`.
- Write response bodies with `respond_json` or `respond_text`.
- Use `request_body` for request bodies. It supports CGI stdin and webhook per-request body files.
- Use `query_param` for query values. It supports shell2http form variables, CGI query strings and webhook query data.
- Use `auth_check` at the top of any mutating adapter as defense in depth.
- Do not expose secrets in arguments, output, error messages or logs.
- Validate all user-controlled paths, URLs, command arguments and payload sizes at the adapter boundary too.

## Registering an HTTP route

Add an entry to `config/routes.yml`:

```yaml
- path: /api/example/read
  script: adapters/example/read.sh
  method: GET
  auth: false
- path: /api/example/write
  script: adapters/example/write.sh
  method: POST
  auth: true
```

The server validates the route before registering it. Every HTTP backend invokes `server/route-dispatch.sh` before the adapter. The dispatcher checks the actual request method, verifies that the target adapter remains inside `adapters/`, and enforces `auth: true` before execution. Missing server credentials fail closed. Public read routes should be explicitly declared `auth: false`; mutating or privileged routes should be `auth: true`.

Direct CLI adapter invocation is a separate local-execution interface and does not receive the HTTP route policy. Do not call adapters directly from a network-facing backend.

## Authentication configuration

Set `UAA_AUTH` in the server's protected process environment. Do not put the token in YAML, shell history, command arguments, source code or logs. Send it as `Authorization: Bearer <token>`; the legacy `X-API-Key` request header is also accepted. Comparison uses constant-time equality. Route-level authentication is independent of provider tokens such as GitHub/GitLab credentials.

## Backend notes

- shell2http is launched in CGI mode so it supplies request method, headers, query string and body to the dispatcher.
- webhook receives a method allowlist and passes request metadata, auth headers, query data and a per-request body file to the dispatcher. Command denials appear as HTTP 500 with command output because webhook does not offer a dynamic per-request status from its command result.
- CGI deployments create guarded wrapper scripts instead of symlinking raw adapters. The CGI host must supply `UAA_AUTH` through a protected process environment and must keep the CGI directory inside the intended trust boundary.

## Testing

Run:

```bash
bash tests/test-route-enforcement.sh
bash tests/test-server-containment.sh
```

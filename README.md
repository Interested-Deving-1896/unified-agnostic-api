# unified-agnostic-api

[![Built with Ona](https://ona.com/build-with-ona.svg)](https://app.ona.com/#https://github.com/Interested-Deving-1896/unified-agnostic-api) [![KDE Eco](https://img.shields.io/badge/KDE%20Eco-certified-brightgreen?logo=kde&logoColor=white&style=flat-square)](https://eco.kde.org/) [![Blue Angel](https://img.shields.io/badge/Blue%20Angel-DE--UZ%20215-0055a4?style=flat-square)](https://www.blauer-engel.de/en/certification/criteria)

A modular, Bash-based API that exposes filesystem, GitHub, browser, operating-system, and AI capabilities through a consistent adapter interface. Use adapters directly from the CLI or expose them over HTTP through a configurable server backend.

## Security boundary

The HTTP launcher binds to `127.0.0.1` by default and rejects non-loopback addresses. Do not weaken this guard as a substitute for authentication. Every HTTP route is passed through the route dispatcher, which enforces the manifest's exact method and `auth` policy before the adapter executes. Routes marked `auth: true` fail closed when `UAA_AUTH` is not configured and require a bearer token (or the supported API-key header). Configure the token through a protected service environment, never in a manifest, source file, URL, or logs.

The dispatcher applies to shell2http, webhook and generated CGI wrappers. Webhook reports command-level denials as HTTP 500 because its command execution contract does not support per-request dynamic status codes; the adapter is still not executed. CGI deployments must configure the web server so the CGI directory is not exposed outside the intended loopback trust boundary and inject `UAA_AUTH` through a protected process environment.

The API's loopback default is a containment measure, not a complete security boundary against untrusted local processes. The CLI remains an explicit local execution interface; direct local adapter invocation does not imply HTTP authentication.

## What it does

- **One adapter interface:** group related operations behind predictable CLI commands and HTTP routes.
- **Multiple integration areas:** filesystem operations, GitHub repository and release management, browser automation, OS utilities, and AI helpers.
- **Flexible HTTP serving:** shell2http, webhook, or CGI backends.
- **Declarative routing:** define exact endpoint paths, allowed HTTP methods, adapter scripts, and optional authentication in `config/routes.yml`.
- **Local-first CLI:** run adapter scripts directly without starting an HTTP server.
- **Extensible design:** add an adapter script and register its route.

## Architecture

```text
CLI ───────────────────────────────► adapter scripts ──► JSON/text responses
HTTP request ─► backend ─► route dispatcher ─► adapter script
                    ▲              ▲
                    │              │
             config/routes.yml ────┘
```

- `cli/uaa.sh` dispatches local adapter commands.
- `adapters/` contains operation-specific scripts.
- `lib/` provides shared logging, input parsing, authentication and response helpers.
- `config/routes.yml` maps HTTP paths and methods to adapter scripts.
- `server/` validates route manifests, enforces route policy and starts the selected backend.

## Install

```bash
git clone https://github.com/Interested-Deving-1896/unified-agnostic-api.git
cd unified-agnostic-api
```

Python 3 and PyYAML are required to start the HTTP server. The default backend is shell2http; install it using [msoap/shell2http](https://github.com/msoap/shell2http). The alternative webhook backend requires [adnanh/webhook](https://github.com/adnanh/webhook). CGI mode requires a web server configured to execute the deployed CGI wrappers.

## Run locally

```bash
bash cli/uaa.sh help
bash cli/uaa.sh health
bash cli/uaa.sh adapters list
```

## Start the HTTP server

```bash
bash server/start.sh
```

The HTTP server defaults to `127.0.0.1:8080`. It refuses non-loopback binds. For protected routes, set `UAA_AUTH` in the server process environment using a protected secret source. A protected request without a configured server token receives a fail-closed response and never reaches the adapter.

Example protected request:

```bash
curl -X POST http://127.0.0.1:8080/api/filesystem/write \
  -H 'Content-Type: application/json' \
  -H "Authorization: Bearer $UAA_AUTH" \
  -d '{"path":"/tmp/example.txt","content":"Hello from UAA"}'
```

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `UAA_PORT` | `8080` | Listen port |
| `UAA_HOST` | `127.0.0.1` | Loopback interface/address |
| `UAA_BACKEND` | `shell2http` | HTTP backend: `shell2http`, `webhook`, or `cgi` |
| `UAA_LOG` | `info` | Log level |
| `UAA_AUTH` | unset | Required at request time for protected routes |
| `UAA_SHELL2HTTP_EXPORT_VARS` | Explicit safe allowlist | Environment variables available to shell2http adapter processes |
| `UAA_TOGGLES_FILE` | `config/toggles.yml` | Feature-toggle configuration |

The shell2http child-process allowlist defaults to `UAA_AUTH,UAA_FS_ROOTS,GH_TOKEN,GITHUB_TOKEN,GL_TOKEN,GITLAB_TOKEN`. Override it with `UAA_SHELL2HTTP_EXPORT_VARS` when adding an integration credential; do not use `-export-all-vars` as a shortcut.

## Route manifest

`config/routes.yml` declares one route per method/path pair:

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

The route loader rejects missing/unsupported methods, non-canonical paths, duplicate method/path pairs, invalid auth values, and adapter paths outside `adapters/`. `ANY` is supported for explicitly method-agnostic routes; prefer a specific method. Disabled feature-toggle routes are removed before validation and backend deployment.

See [Adapter Authoring Guide](docs/adapter-authoring.md).

## CI

The CI workflow runs ShellCheck, validates active route manifests, tests adapters, verifies loopback containment and exercises positive and negative route-authentication cases.

## Mirror chain

Changes are coordinated through [fork-sync-all](https://github.com/Interested-Deving-1896/fork-sync-all). Downstream mirror propagation remains a separate reviewed operation.

## License

No LICENSE file is currently present in this repository. Add a license file before redistributing the project.

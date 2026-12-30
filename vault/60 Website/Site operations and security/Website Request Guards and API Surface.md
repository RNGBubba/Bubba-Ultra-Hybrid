# Website Request Guards and API Surface

Status: written 2026-12-30 for vault batch 3. Level: Builder and Maintainer. Path: P3 and P4.
Folder: `60 Website\Site operations and security\`.

A **request guard** is a check that runs before a route does any work. HTTP is the request and reply text protocol of the web. The website service shares its guard code with the other local services in `scripts/service_guard.py`. A **route family** is a group of `/api/...` paths that start the same way, for example `/api/chat/...`. This note covers the guards, the error shapes and the route families. The full path list is in [[API and Route Reference]].

## The shared guards

`scripts/service_guard.py` holds the functions that `scripts/website_service.py` calls on every request:

| Function | Rule |
| --- | --- |
| `host_allowed(host_header, port)` | `Host` must be `127.0.0.1:<port>` or `localhost:<port>`. Any other name or port returns false. |
| `origin_allowed(origin_header, port, allowed_ports)` | A missing `Origin` is allowed (a same-site `GET` or a local tool often sends none). A present `Origin` must be `http://127.0.0.1:<port>` or `http://localhost:<port>` with no path or query. |
| `content_type_is_json(header)` | Every `POST` must use `Content-Type: application/json` (a `; charset=...` suffix is accepted). |
| `read_json_object(handler)` | Reads a JSON object from a `Content-Length` or chunked body. Both are capped at `MAX_BODY_BYTES = 2_000_000` bytes. |
| `drain_body(handler, cap=DRAIN_CAP)` | Before a refusal reply, reads and throws away up to 1 MiB (`DRAIN_CAP = 1024 * 1024`) of the request body so the client can read the reply instead of getting an aborted connection. |
| `close_after_reply()` | Closes the connection when more body bytes remain after the drain cap. |
| `write_log(path, text, failed)` | Writes a log through a temp file, and keeps a separate failed copy when a run fails. |
| `test_port_base(pid, ...)` | Picks a claimed free test port base in the 20000 to 48000 range for tests. |

## Refusals and error shapes

Error replies are JSON objects with `ok: false` and a plain `error` sentence. The service never sends an HTML error page.

| Status | When | Example `error` text |
| ---: | --- | --- |
| 403 | Wrong `Host` | `local host only (127.0.0.1)` |
| 403 | Foreign `Origin` | `cross-origin POST blocked; Origin must match this local site` |
| 415 | `POST` without JSON content type | `POST requests must use Content-Type: application/json` |
| 413 | Body over the cap | a plain sentence naming the body limit |
| 400 | Bad JSON, bad `Content-Length` or bad chunked body | a plain sentence naming the parse problem |
| 404 | Unknown path or blocked static path | `not found` |
| 409 | A busy GPU or benchmark lock | `busy: true` or `waiting_for_gpu: true` with a reason |

On `GET`, `_static_target()` in `scripts/website_service.py` blocks the first path part `api`, `admin` or `data`, resolves the path against the static folder, and refuses any path that climbs outside it. That stops a path traversal attempt (a path that tries to climb out of its folder) from reading `website/data` or a parent folder.

## The coding write exception

Coding write routes (`POST /api/coding/write` and the related create, rename and delete routes) need a much larger body than a normal JSON request. They use the limits from `config/coding.json`:

- `maxBodyBytes: 2147483648` (2 GiB) for a coding write body.
- `writeRouteTimeoutS: 3600` seconds for one write request.
- `minFreeBytesReserve: 16777216` (16 MiB) free disk space kept before a write.

These routes stream the body to a temporary file and swap the file into place, instead of holding the whole body in memory. The 2,000,000 byte guard cap still applies to every other `POST`. See [[Coding Tools, Paged Reads and API]].

## API surface by family

`scripts/website_service.py` matched 182 unique `/api/...` path literals at this check (about 181 route families after dropping trailing fragments). The families are:

| Family | Examples |
| --- | --- |
| Auth, system and status | `/health`, `/api/status`, `/api/models`, `/api/services`, `/api/graph`, `/api/paths`, `/api/config`, `/api/site/kill`, `/admin/shutdown` |
| Chat | `/api/chat`, `/api/chat/stream`, `/api/chat/stop`, `/api/chat/list`, `/api/chat/history`, `/api/chat/branches`, `/api/chat/branch/restore`, `/api/chat/rename`, `/api/chat/project`, `/api/chat/search`, `/api/chat/vote`, `/api/attachments/*` |
| Coding | `/api/coding/projects*`, `/api/coding/tree`, `/api/coding/read`, `/api/coding/write`, `/api/coding/search/*`, `/api/coding/chat`, `/api/coding/changes*`, `/api/coding/mission/*` |
| Agents, skills, commands and MCP | `/api/agents*`, `/api/skills*`, `/api/skills-market/*`, `/api/commands*`, `/api/mcp*` |
| Models, serving and context | `/api/modes`, `/api/context-limits*`, `/api/model-sources*`, `/api/endpoints*`, `/api/serving/*`, `/api/llama-swap/*`, `/api/models/unload` |
| Themes and settings | `/api/themes*`, `/api/settings*` |
| Fine-tuner and benchmarks | `/api/finetune/*`, `/api/benchmarks/*` |
| Browser, FreeDive and computer use | `/api/browser/*`, `/api/freedive/*`, `/api/computer/*` |
| Usage and limits | `/api/usage`, `/api/usage/model/delete`, `/api/limits*`, `/api/reasoning`, `/api/concurrency*` |

Separate services keep their own endpoints: memory on 8084 (`/tools`, `/tools/<name>`, `/admin/unload`, `/admin/shutdown`), J-Space on 8087, graph on 8088 and FreeDive on 8090. See [[Memory Service API and Tools]], [[J-Space Tools and Workspace Format]] and [[Graph Data Model and Tools]].

## Worked example: allowed and refused requests

```
# Allowed: local Host, local Origin, JSON type, small body
POST /api/settings/save HTTP/1.1
Host: 127.0.0.1:8089
Origin: http://127.0.0.1:8089
Content-Type: application/json
{"id": "website.json::service.max_tokens", "value": 1024}
-> 200 {"ok": true, ...}

# Refused: wrong Host
Host: attacker.example:8089 -> 403 {"ok": false, "error": "local host only (127.0.0.1)"}

# Refused: foreign Origin
Origin: http://evil.example -> 403 cross-origin POST blocked

# Refused: plain text body
Content-Type: text/plain -> 415 POST requests must use Content-Type: application/json

# Refused: 3,000,000 byte body on a normal POST -> 413 with a plain sentence
```

## Flow

```
request
  |
  v
Host check -> Origin check -> (POST) JSON type check -> size cap / drain
  |
  v
route match in do_GET / do_POST
  |
  +--> service method -> reply JSON (no-store)
  +--> static file from website/ (no-cache)
  |
  v
CSP and security headers on every reply
```

## Links

- Hub: [[Trainer Website]]
- Siblings: [[Website Service Architecture]], [[Front End, Static Files and CodeMirror]], [[Website Config, Data Folders and Privacy]], [[Website QA and Browser Testing]], [[Website Troubleshooting and Recovery]]
- Related: [[Server and Ports]], [[API and Route Reference]], [[Coding Tools, Paged Reads and API]], [[Settings Pages and Forms]], [[Words - Website, Chat and Coding]], [[Index]]

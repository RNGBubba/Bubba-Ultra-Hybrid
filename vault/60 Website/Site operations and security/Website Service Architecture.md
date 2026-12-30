# Website Service Architecture

Status: written 2026-12-30 for vault batch 3. Level: Builder and Maintainer. Path: P3 and P4.
Folder: `60 Website\Site operations and security\`.

`scripts/website_service.py` is one Python file that runs the local website on `127.0.0.1:8089`. That address is **loopback**: it answers only requests from this PC. HTTP is the request and reply text protocol of the web. The file serves the static page, answers the `/api/...` routes and runs the website features inside its own process. The file is large (about 10,300 lines at this check). This note shows its main parts so a builder can find the right place for a change before reading code.

## Main parts

| Part | Role |
| --- | --- |
| `WebsiteService` | Owns state, config and every feature object: chat history, commands, skills, MCP servers, browser, coding workspace, fine-tuner, benchmarks, FreeDive bridge, themes and settings. |
| `make_handler(service)` | Builds the `Handler` class that answers HTTP requests. |
| `Handler(BaseHTTPRequestHandler)` | Checks guards, dispatches routes, sends JSON or static files, serves `/admin/shutdown`. |
| `FrontDoor` | Starts, stops and probes the llama-swap front door on 8080 and the serving API key. |
| `SiteCloser` | Runs the shutdown steps in order when the site closes. |
| `ThreadingHTTPServer` | Handles requests in threads (small workers inside one process) so a long chat stream does not block status reads. |
| `main()` | Reads CLI options and the config, builds `WebsiteService`, then serves until stopped. |

Feature code is imported as modules that live in `scripts/` and run in the same process. Examples are `agent_hub.py`, `coding_workspace.py`, `coding_mission.py`, `finetune_service.py`, `benchmark_service.py`, `skills_store.py`, `mcp_client.py`, `browser_service.py`, `freedive_bridge.py` and `freedive_orchestrator.py`. The website calls llama-swap (8080), memory (8084), J-Space (8087), graph (8088) and the optional FreeDive service on 8090 over HTTP. `freedive_bridge.py` talks to the FreeDive service over HTTP; `freedive_service.py` runs as its own process on 8090.

## Request path

Every request takes the same path through `Handler`:

1. Check the `Host` header with `host_allowed()`. A wrong host gets HTTP 403 with `{"ok": false, "error": "local host only (127.0.0.1)"}`.
2. Check the `Origin` header with `origin_allowed()`. A foreign origin gets HTTP 403 with a cross-origin error sentence.
3. On `POST`, require `Content-Type: application/json` (HTTP 415 with a plain sentence) and read the body with `service_guard.read_json_object()`, capped at `MAX_BODY_BYTES` (2,000,000 bytes).
4. Match the path in `do_GET` or `do_POST`. Each branch calls a method on `WebsiteService` or one of its feature objects and returns `_send_json(status, obj, action=...)`.
5. If no API route matches on `GET`, `_static_target()` serves a file from `website/`. The first path part `api`, `admin` or `data` returns not found, and the resolved file must stay inside the static folder.
6. A malformed body raises `ValueError` and returns HTTP 400 with `{"ok": false, "error": ...}`. An oversize body returns HTTP 413.

`_send_json` adds the security headers and the strict `Content-Security-Policy` (`CSP`): `default-src 'self'`, `script-src 'self'`, `connect-src 'self'`, `frame-ancestors 'none'` and related rules. Static files use `no-cache`; API replies use `no-store`. There is no login. The site trusts only loopback plus these guards, so a foreign web page cannot drive it. See [[Website Request Guards and API Surface]] and [[Server and Ports]].

## Shutdown path

`POST /admin/shutdown` starts a short daemon thread that runs the shutdown steps. `WebsiteService.shutdown()` cancels active benchmark runs, stops fine-tune workers, stops missions, stops FreeDive, closes the browser service, and then shuts down the HTTP server. Stop order matters because a worker or browser left behind would hold a file or port. The normal user route is the launcher: see [[Launchers and Start Stop Flow]].

## How to add a route safely

1. Choose `GET` for reads and `POST` for changes. Add the branch in `do_GET` or `do_POST` next to related routes.
2. Read the body with `self._body()` for `POST`, validate every field in the feature method, and raise `ValueError` with a plain sentence for bad input.
3. Return `self._send_json(status, result, action="name")`. Never return raw HTML or a stack trace.
4. Add the route name to the `/api` endpoint list in the `("/docs", "/api")` reply.
5. Add a light test in `scripts/website_*_test.py` or `scripts/pass*_test.py` that calls the route on a temporary port and temporary data folder.
6. Update [[API and Route Reference]] and the matching feature note the same pass.

```
browser -> 127.0.0.1:8089
        |
        v
Handler (Host check -> Origin check -> POST JSON guard -> route match)
        |
        +--> static file from website/
        +--> WebsiteService method (chat, coding, models, settings, themes, ...)
        |        |
        |        +--> feature module in the same process (benchmark, finetune, skills, MCP, browser)
        |        +--> HTTP: llama-swap 8080, memory 8084, J-Space 8087, graph 8088
        |
        v
JSON reply (no-store) or stream (NDJSON: one small JSON object per line)
```

## Logs and data

The service writes its own log and a request log (JSON lines) to the paths from `config/website.json` (`service.log_file` and `service.request_log`). Saved chats and other user files live under the website data folder (`website/data` by default), which static serving never exposes. See [[Website Config, Data Folders and Privacy]].

## Links

- Hub: [[Trainer Website]]
- Siblings: [[Front End, Static Files and CodeMirror]], [[Website Config, Data Folders and Privacy]], [[Website Request Guards and API Surface]], [[Website QA and Browser Testing]], [[Website Troubleshooting and Recovery]]
- Related: [[API and Route Reference]], [[Server and Ports]], [[Launchers and Start Stop Flow]], [[Words - Website, Chat and Coding]], [[Index]]

# API and Route Reference

Status: written 2026-12-29 for vault batch 2. Level: Builder and Maintainer. Path: P4.
Folder: `90 Reference\Technical reference\`.

An **API** is the set of addresses one program uses to ask another program for something. The
website is one Python process on `127.0.0.1:8089`. It serves the page files and a large set of
JSON routes under `/api/...`, plus `/health` and `/admin/shutdown`. At the 2026-12-29 check,
`scripts\website_service.py` held **183 unique `/api/...` path literals** (including two run-folder
prefixes and one parameterised export route). This note maps them by family. Open the handler in
`scripts\website_service.py` for exact fields; the main feature notes are linked from each row.
The feature scripts are listed in [[Script Catalog - Website and Features]].

## Shared rules for every route

- **Local only:** the service binds loopback. The Host guard allows only `127.0.0.1` or
  `localhost` on the site port and returns 403 for anything else.
- **Reads are GET, actions are POST.** POST routes require `Content-Type: application/json` (415
  otherwise). If an `Origin` header is present it must be the site's own origin (403 otherwise).
  The body must be a JSON object.
- **Errors are plain:** bad input returns 400 with a short message. A service that is down returns
  503 with a plain message. No route blocks on a model load; GPU work waits or is refused with a
  clear note.
- **No secrets in replies:** the config view hides keys. `website\data\` is never served.
- **Shared guard code:** `scripts\service_guard.py` holds the same Host, Origin and JSON checks for
  memory, J-Space, graph and the FreeDive bridge service.

## Core, status and paths

| Routes | What they do |
| --- | --- |
| `GET /health`, `POST /admin/shutdown` | Service health and clean stop of the website process. |
| `GET /api/status`, `GET /api/services`, `GET /api/config` | Combined snapshot with a 2 s cache, service panels, public config view. |
| `GET /api/llama-swap/status`, `/start`, `/stop`, `/key`, `/key/new` | Front-door state and control, serving key show and rotate. See [[Serving Front Door and API Key]]. |
| `POST /api/site/kill` | Emergency stop of the whole site process tree. |
| `GET /api/paths`, `GET /api/paths/browse` | Read folder settings and browse for a folder. See [[Paths and Portability]]. |
| `GET /api/graph` | Read-only snapshot of the graph notes and links. |
| `GET /api/words-list` | The plain-word list for the page. |

## Chat and attachments

| Routes | What they do |
| --- | --- |
| `POST /api/chat`, `POST /api/chat/stream`, `POST /api/chat/stop` | Main chat, streaming chat (NDJSON), stop button. See [[Chat Loop and Streaming]] and [[Bubba Modes and Stop]]. |
| `GET /api/chat/list`, `/history`, `/search`, `/delete-info`; `POST /api/chat/delete`, `/rename`, `/action` | History list, one chat's messages, search, rename, archive, pin and delete. See [[Chat History, Projects and Pins]]. |
| `GET/POST /api/chat/branches`, `POST /api/chat/branch/restore`, `/api/chat/action` | Reply versions and branches on disk. See [[Edit Resend, Branches and Reply Versions]]. |
| `GET/POST /api/chat/prefs`, `/project`, `/pick-again`, `/switch-model`, `/memory/edit` | Per-chat picks, project link, Auto pick clear, mid-chat model switch, memory row edit. |
| `POST /api/chat/vote`, `GET /api/chat/votes/summary` | Good or Bad votes and their summary. See [[Chat Model Choice Votes Panels]]. |
| `POST /api/attachments/upload`, `/delete`, `GET /api/attachments/file` | Files attached to a message. See [[Chat Attachments and Images]]. |
| `GET/POST /api/commands`, `POST /api/commands/delete` | Slash commands. See [[Slash Commands]]. |

## Coding workspace and missions

| Routes | What they do |
| --- | --- |
| `GET/POST /api/coding/projects`, `POST /api/coding/projects/open`, `/create`, `/forget`, `/pin` | Project list, open, create, forget and pin. See [[Coding Projects and File Tree]]. |
| `POST /api/coding/tree`, `/read`, `/write`, `/create`, `/delete`, `/rename`, `/state`, `/memory` | File tree, paged read, streaming write, file actions, per-project state and `BUBBA.md` memory. |
| `POST /api/coding/search/files`, `/search/content` | File-name search and content search. |
| `POST /api/coding/chat`, `/api/coding/chat/stop`, `GET /api/coding/chat/history`, `GET/POST /api/coding/chats` | Coding chat, stop, history and saved chats. See [[Coding Chat and Change Log]]. |
| `GET /api/coding/changes`, `/changes/get`; `POST /api/coding/changes/keep`, `/undo` | Change log: list, view, Keep and Undo. |
| `GET /api/coding/mission/state`; `POST /api/coding/mission/start`, `/pause`, `/resume`, `/stop`, `/clear` | Long coding mission control. See [[Coding Missions]]. |

## Benchmarks

| Routes | What they do |
| --- | --- |
| `GET /api/benchmarks/options`, `/runs`, `/progress` | Choices, saved runs and live progress. See [[Benchmarks Guide]]. |
| `POST /api/benchmarks/run`, `/compare` | Start a per-part or full-system run; compare two saved runs. |
| `GET/POST /api/benchmarks/public`; `POST /api/benchmarks/public/run`, `/public/control` | Public benchmark card, start a run, pause, resume or stop. See [[Public Benchmarks and Published Scores]]. |
| `GET/POST /api/benchmarks/diagnostic`; `POST /api/benchmarks/diagnostic/run`, `/diagnostic/judge` | Diagnostic card, start a run, optional judge pass. See [[Diagnostic Benchmark Suites]]. |
| `GET /api/benchmarks/runs/` | Prefix for one saved run's detail view. |

## Fine-tuner

| Routes | What they do |
| --- | --- |
| `GET /api/finetune/options`, `/models`, `/datasets`, `/runs`, `/browse` | Page choices, base list, saved datasets, runs and folder browse. See [[Fine-tuner UI Guide]]. |
| `POST /api/finetune/datasets`, `/suggest` | Save or load a dataset (guarded); suggest safe settings. |
| `GET /api/finetune/runs/`, `POST /api/finetune/runs/<id>/export`, `/auto-merge`, `/rollback` | One run's detail, export, auto-merge setting and rollback. See [[Fine-tune Job Lifecycle]] and [[Fine-tune Export, Quantize and Publish]]. |
| `POST /api/finetune/embedder/switch` | Gated embedder switch with backup and re-embed. See [[Memory Update Delete and Re-embed]]. |

## Models, sources, limits and reasoning

| Routes | What they do |
| --- | --- |
| `GET /api/models`, `POST /api/models/unload`, `GET /api/modes`, `POST /api/model-modes/save`, `GET /api/reasoning` | Fleet state, unload all local models, Bubba Modes A to D, mode limits and reasoning levels. |
| `GET/POST /api/model-sources`; `POST /api/model-sources/local`, `/local/remove`, `/map`, `/map/clear`, `/scan` | Model sources, local GGUF add and remove, front-door mapping, folder scan. See [[Add Model, Model Mapping and Swap]]. |
| `GET/POST /api/endpoints`; `POST /api/endpoints/test`, `/delete`; `GET/POST /api/endpoints/models`; `GET /api/serving/prefs` | Remote endpoints, test call, model list and serving preferences. See [[Remote Endpoints and Local Model Servers]]. |
| `GET/POST /api/context-limits`; `POST /api/context-limits/save`, `/scan` | Context limits per model. See [[Context Limits and GGUF Scan]]. |
| `GET/POST /api/limits`, `POST /api/limits/action` | Token limit card and its four actions. See [[Token Limits and Resume]]. |

## Agents, skills, MCP and queue

| Routes | What they do |
| --- | --- |
| `GET/POST /api/agents`, `POST /api/agents/add`, `/save`, `/delete`, `/reset`; `POST /api/agents/chat` | Agent Hub list, edit, reset to template, delete and one-agent chat. See [[Agent Hub]]. |
| `GET/POST /api/concurrency`, `POST /api/concurrency/stop` | Max concurrent agents and Stop all. See [[Agent Concurrency and Resource Guard]]. |
| `GET/POST /api/skills`, `POST /api/skills/upload`, `/delete`, `/reset`; `GET /api/skills-market/catalogue`, `/this-computer`; `POST /api/skills-market/llm-search`, `/prepare`, `/save`, `/discard`, `/delete` | Skills, skill upload and the Skills Marketplace. See [[Skills]]. |
| `GET/POST /api/mcp`, `POST /api/mcp/test`, `/keep`, `/undo`, `/delete`; `GET /api/mcp-market/list`, `/this-computer`, `/private`; `POST /api/mcp-market/search`, `/private/delete` | MCP tool servers, approvals and the MCP Marketplace. |

## Browser and computer use

| Routes | What they do |
| --- | --- |
| `GET/POST /api/browser/config`, `/state`, `POST /api/browser/shot`, `/keep`, `/undo`, `/close`, `/stop` | Built-in browser panel: fetch mode or debug port, screenshot, approval, close and stop. |
| `GET/POST /api/computer/state`, `/scope`, `/readonly`, `/continue`, `/emergency-stop`, `/log/save` | Computer Use panel: state, deny list, read-only switch, Carry on, emergency stop and action log save. See [[Do-Not-Touch List]]. |
| `GET/POST /api/freedive/state`, `/toggle`, `/shot`, `/keep`, `/undo`, `/stop`, `/orchestrate`, `/orchestrator` | FreeDive toggle, consent, screenshots, approvals, stop and orchestrator. |

## Settings, themes and usage

| Routes | What they do |
| --- | --- |
| `GET /api/settings`, `POST /api/settings/save`, `/reset`, `/import`, `/export`, `/presets/add`, `/scan` | Settings rows, save, reset one value, export and dry-run import, local server presets, loopback scan. See [[Settings]]. |
| `GET/POST /api/themes`, `/active`, `/read`, `/save`, `/rename`, `/duplicate`, `/delete`, `/editor-prefs`, `/preview`, `/validate`, `/export`, `/import`, `/reset-role`, `/upload-asset` | Themes, active theme and the theme editor. See [[Themes]]. |
| `GET /api/usage`, `POST /api/usage/model/delete` | Usage tables by time window and group; delete one model's usage rows. See [[Token Usage Counter]]. |

## Service APIs on the other ports

These are not website routes. The browser never calls them; the website and tests call them on
loopback.

| Service | Port | Routes |
| --- | ---: | --- |
| llama-swap front door | 8080 | Chat-completions compatible `/v1/models`, `/v1/chat/completions`, `/running`, `/health`, unload and swap controls. See [[Models and Endpoints]]. |
| Memory | 8084 | `GET /health`, `/stats`, `/tools`; `POST /tools/<tool>`; `POST /admin/unload`, `/admin/shutdown`; plus short aliases. See [[Memory Service API and Tools]]. |
| Memory child servers | 8085, 8086 | Embedder and reranker model servers, started on demand by the memory service. |
| J-Space | 8087 | `GET /health`, `/stats`, `/tools`; `POST /tools/jspace_*`; `POST /admin/shutdown`; plus aliases. See [[J-Space Tools and Workspace Format]]. |
| Graph | 8088 | `GET /health`, `/tools`, `/stats`; `POST /tools/graph_add_note`, `graph_add_link`, `graph_search`, `graph_get`, `graph_update_note`, `graph_update_link`, `graph_delete_note`, `graph_delete_link`; aliases `/graph/...` and short names; `POST /admin/shutdown`. |
| Website | 8089 | The `/api/...` routes above. |
| FreeDive bridge | 8090 to 8092 | `GET /health`, `/tools`; `POST /tools/freedive_screenshot`, `_click`, `_type`, `_key`, `_open`, `_stop`; `POST /admin/shutdown`. Every route except health needs the per-run token in the `X-Bubba-Token` header. |

## Worked example: one chat request

```
POST http://127.0.0.1:8089/api/chat
Content-Type: application/json

{
  "message": "Where is the shed key?",
  "model": "bubba-4b",
  "tool": "auto",
  "thinking": false,
  "history": [],
  "session": "chat-demo"
}
```

The reply carries `reply`, `tool_calls`, `rounds`, `usage_total`, `elapsed_s`, `tool_service`,
`tools_attached`, `auto_reason` and `reply_details`. A wrong `model` or an empty message returns
400. If llama-swap is down the reply is 503 with a short plain message.

## Route flow diagram

```
Browser (same origin 127.0.0.1:8089)
   |
   v
website_service.py: Host guard -> route match -> POST guard (Origin, JSON)
   |
   +--> static file from website\ (data\ blocked) OR JSON reply
   |
   +--> chat/coding: llama-swap :8080 -> tool services :8084 / :8087 / :8088
   +--> coding: project files on disk under allowed roots
   +--> fine-tune: finetune_service.py -> worker child process
   +--> benchmarks: benchmark_service.py -> public_bench / public_suites / diagnostic_bench
   +--> settings, themes: config files + website\data stores
   |
   v
JSON reply (or NDJSON stream for chat and coding)
```

## Limits and rules to keep

- Match the method before the body: a read route called with POST gets 404 or 405, never an
  action.
- Never add a route that serves `website\data\` or any file outside the allowed roots.
- Never add a route that starts a model load, training or benchmark without the shared service
  lock and the GPU-ready check.
- When you add a route, add its row here and its feature link, and rerun the vault check.

## Links

- [[Script Catalog - Website and Features]]
- [[Script Catalog - Tests, QA and Proofs]]
- [[Trainer Website]]
- [[Memory Service API and Tools]]
- [[J-Space Tools and Workspace Format]]
- [[Graph and Graph RAG]]
- [[Index]]

## Complete path literal list

All 183 unique `/api/...` path literals found in `scripts\website_service.py` at the
2026-12-29 check, sorted as the code lists them. The family tables above shorten repeated
prefixes; this list is exact.

```text
/api/agents /api/agents/add /api/agents/chat /api/agents/delete /api/agents/reset /api/agents/save
/api/attachments/delete /api/attachments/file /api/attachments/upload /api/benchmarks/compare
/api/benchmarks/diagnostic /api/benchmarks/diagnostic/judge /api/benchmarks/diagnostic/run
/api/benchmarks/options /api/benchmarks/progress /api/benchmarks/public
/api/benchmarks/public/control /api/benchmarks/public/run /api/benchmarks/run /api/benchmarks/runs
/api/benchmarks/runs/ /api/browser/close /api/browser/config /api/browser/keep /api/browser/shot
/api/browser/state /api/browser/stop /api/browser/undo /api/chat /api/chat/action
/api/chat/branch/restore /api/chat/branches /api/chat/delete /api/chat/delete-info /api/chat/history
/api/chat/list /api/chat/memory/edit /api/chat/pick-again /api/chat/prefs /api/chat/project
/api/chat/rename /api/chat/search /api/chat/stop /api/chat/stream /api/chat/switch-model
/api/chat/vote /api/chat/votes/summary /api/coding/changes /api/coding/changes/get
/api/coding/changes/keep /api/coding/changes/undo /api/coding/chat /api/coding/chat/history
/api/coding/chat/stop /api/coding/chats /api/coding/create /api/coding/delete /api/coding/memory
/api/coding/mission/clear /api/coding/mission/pause /api/coding/mission/resume
/api/coding/mission/start /api/coding/mission/state /api/coding/mission/stop /api/coding/projects
/api/coding/projects/create /api/coding/projects/forget /api/coding/projects/open
/api/coding/projects/pin /api/coding/read /api/coding/rename /api/coding/search/content
/api/coding/search/files /api/coding/state /api/coding/tree /api/coding/write /api/commands
/api/commands/delete /api/computer/continue /api/computer/emergency-stop /api/computer/log/save
/api/computer/readonly /api/computer/scope /api/computer/state /api/concurrency
/api/concurrency/stop /api/config /api/context-limits /api/context-limits/save
/api/context-limits/scan /api/endpoints /api/endpoints/delete /api/endpoints/models
/api/endpoints/test /api/finetune/auto-merge /api/finetune/browse /api/finetune/datasets
/api/finetune/embedder/switch /api/finetune/models /api/finetune/options /api/finetune/rollback
/api/finetune/runs /api/finetune/runs/ /api/finetune/runs/<id>/export /api/finetune/suggest
/api/freedive/keep /api/freedive/orchestrate /api/freedive/orchestrator /api/freedive/shot
/api/freedive/state /api/freedive/stop /api/freedive/toggle /api/freedive/undo /api/graph
/api/limits /api/limits/action /api/llama-swap/key /api/llama-swap/key/new /api/llama-swap/start
/api/llama-swap/status /api/llama-swap/stop /api/mcp /api/mcp-market/list /api/mcp-market/private
/api/mcp-market/private/delete /api/mcp-market/search /api/mcp-market/this-computer /api/mcp/delete
/api/mcp/keep /api/mcp/test /api/mcp/undo /api/model-modes/save /api/model-sources
/api/model-sources/local /api/model-sources/local/remove /api/model-sources/map
/api/model-sources/map/clear /api/model-sources/scan /api/models /api/models/unload /api/modes
/api/paths /api/paths/browse /api/reasoning /api/services /api/serving/prefs /api/settings
/api/settings/export /api/settings/import /api/settings/presets/add /api/settings/reset
/api/settings/save /api/settings/scan /api/site/kill /api/skills /api/skills-market/catalogue
/api/skills-market/delete /api/skills-market/discard /api/skills-market/llm-search
/api/skills-market/prepare /api/skills-market/save /api/skills-market/this-computer
/api/skills/delete /api/skills/reset /api/skills/upload /api/status /api/themes /api/themes/active
/api/themes/delete /api/themes/duplicate /api/themes/editor-prefs /api/themes/export
/api/themes/import /api/themes/preview /api/themes/read /api/themes/rename /api/themes/reset-role
/api/themes/save /api/themes/upload-asset /api/themes/validate /api/usage /api/usage/model/delete
/api/words-list
```

## Vault batch 3 links

- [[Config Reference]]
- [[File and Folder Map]]
- [[Data Formats and Schemas]]
- [[Environment Variables and Launch Flags]]
- [[Website Service Architecture]]
- [[Website Request Guards and API Surface]]
- [[Website Config, Data Folders and Privacy]]
- [[Index]]

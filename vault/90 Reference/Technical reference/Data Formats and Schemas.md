# Data Formats and Schemas

Status: written 2026-12-30 for vault batch 3. Level: Builder and Maintainer. Path: P3 and P4.
Folder: `90 Reference\Technical reference\`.

A **schema** is the agreed shape of saved data: which fields exist and what each one means. **JSON** is a plain text format with keys and values. **JSONL** is JSON lines: one small JSON object per line, used for records that grow over time. **SQLite** is the small local database format used by the memory and graph services. **Redaction** means hiding secret values before showing data. This note maps every local data store. Plain words are in [[Words - Website, Chat and Coding]].

## Website data stores (under `website\data\`)

| Store | Format | What it holds | Related note |
| --- | --- | --- | --- |
| `chat\` | JSONL files plus `defaults.json` | One file per chat; saved composer defaults; reply branches on disk. | [[Chat History, Projects and Pins]], [[Edit Resend, Branches and Reply Versions]] |
| `chat\defaults.json` | JSON object | `model`, `mode`, `reasoning`, `tool`, `project_id`, `acceptance`. | [[Chat Composer and Controls]] |
| `coding\` | JSON and JSONL files | `projects.json` with `version` and a `projects` list; coding chats, change snapshots and mission state. | [[Coding Workspace]], [[Coding Chat and Change Log]], [[Coding Missions]] |
| `usage\usage.jsonl` | JSONL | One usage record per recorded model call, grouped by model and time in the UI. | [[Token Usage Counter]] |
| `usage\limits.json` | JSON object | Saved token limit and resume state per chat. | [[Token Limits and Resume]] |
| `agents\` | JSON records and prompt files | Agent records and each agent's prompt text file (`agents/<id>/agents.md`). | [[Agent Hub]] |
| `skills\`, `skills-downloaded\` | Text or JSON skill files | Saved skills and marketplace downloads. | [[Skills]] |
| `commands\` | Markdown files | Slash command definitions, one file per command. | [[Slash Commands]] |
| `mcp\servers.json` | JSON object | `servers` list of MCP tool server records. Secrets stay in this local file. | [[MCP Tool Servers]] |
| `marketplace\cache.json` | JSON object | Marketplace catalog cache. | [[MCP Tool Servers]], [[Skills]] |
| `themes\` | JSON theme files, `active.json`, `editor-prefs.json` | Theme files in schema v2, the active theme (`id`, `mode`, `set`), editor preferences. | [[Themes]] |
| `settings\defaults.json` | JSON object | Default values keyed by `file::key`, used by Settings export, import and reset. | [[Settings]] |
| `model-sources\` | JSON files | `registry.json` (known local model sources), `model-map.json` (app ID to source ID map), `context-limits.json` (saved context limits). | [[Add Model, Model Mapping and Swap]], [[Context Limits and GGUF Scan]] |
| `endpoints\` (when used) | JSON files | Remote endpoint records and `endpoint-keys.json`, the local endpoint key store. Never print key values. | [[Remote Endpoints and Local Model Servers]] |
| `safety\do-not-touch-log.jsonl` | JSONL | Log of do-not-touch refusals and decisions. | [[Do-Not-Touch List]] |
| `freedive\state.json` | JSON object | `on`, `consent`, `whole_screen_consent`, `model`, `turned_on_at`. | [[FreeDive Computer Use]] |
| `finetune\` | Run folders and dataset records | `runs\<run id>\` with `run.json`, `run.md`, progress, events, checkpoints; `datasets\` saved datasets. | [[Fine-tune Job Lifecycle]] |
| `benchmarks\runs\` | Run folders | One folder per per-part, full-system, public, public-style or diagnostic run with its record and replies. | [[Benchmarks Guide]], [[Public Benchmarks and Published Scores]], [[Diagnostic Benchmark Suites]] |

## Local setup and databases

- `config\setup.json` holds first-start answers: `version`, `first_start_done`, `data_root`, `answers`, `completed`, `step`. It is local and gitignored.
- `memory\memory.db` (SQLite) holds these tables: `raw`, `episodes`, `facts`, `chunks`, `entities`, `summaries`, `graph_nodes`, `graph_edges`, `searches` and `tier_info`. See [[Memory Store Schema]].
- `graph\graph.db` (SQLite) holds `notes`, `links` and `searches`. See [[Graph and Graph RAG]].
- `jspace\` holds one JSON workspace file per workspace plus `.seq_counter`.

## Minimal examples (secrets omitted)

Chat defaults, `website\data\chat\defaults.json`:

```json
{
  "model": "auto",
  "mode": "off",
  "reasoning": "auto",
  "tool": "auto",
  "project_id": "",
  "acceptance": "ask"
}
```

MCP server list, `website\data\mcp\servers.json`:

```json
{"servers": []}
```

Active theme, `website\data\themes\active.json`:

```json
{"id": "dark", "mode": "dark", "set": "2026-12-29T11:14:25-06:00"}
```

A run folder holds a **run record** `run.json` (target, state, settings, times, guard result, export facts) and a readable `run.md`. A worker writes `progress.json` with step, percent, loss and state, and reads `control.json` for pause and stop. See [[Fine-tune Job Lifecycle]].

## Sensitive fields

- Key values live in `config\serving-auth.json`, `website\data\endpoints\endpoint-keys.json` and `config\judge-auth.json`. Never copy a value into a note, a report or a chat.
- Chats, coding files, attachments, usage, memory facts and safety logs are private local data. Do not commit them.
- A redacted example replaces a key value with a short placeholder such as `<hidden>`.

## Store map

```
website\data\
  chat, coding, commands, agents, skills  -> user content
  usage, settings, themes, safety         -> counters, defaults, look, logs
  model-sources, endpoints, mcp           -> local records and key stores
  finetune, benchmarks                    -> run folders
config\setup.json                         -> first-start answers
memory\memory.db, graph\graph.db          -> SQLite stores (gitignored)
jspace\                                   -> JSON workspaces (gitignored)
```

## Links

- Glossary: [[Words - Website, Chat and Coding]]

- Hub: [[Config Reference]]
- Siblings: [[Script Catalog - Model, Server and Services]], [[Script Catalog - Training, Data and Release]], [[File and Folder Map]], [[Environment Variables and Launch Flags]]
- Related: [[Public Data and Privacy]], [[Memory Store Schema]], [[Graph and Graph RAG]], [[Settings]], [[Token Usage Counter]], [[Themes]], [[Chat History, Projects and Pins]], [[Index]]

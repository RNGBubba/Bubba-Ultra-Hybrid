# Website Config, Data Folders and Privacy

Status: written 2026-12-30 for vault batch 3. Level: Maintainer. Path: P4.
Folder: `60 Website\Site operations and security\`.

The website reads one config file, `config/website.json`, and saves user data under a **data folder** (`website/data` by default). Loopback means the local address that answers only this PC. An API key is a secret string that lets a program call a service. The data folder is never served as static files and is left out of the public set. This note lists the config keys, the data folders, which files hold private values and what can leave the PC.

## Config: `config/website.json`

| Key group | Keys and values at this check |
| --- | --- |
| `service` | `name: bubba-website`, `host: 127.0.0.1`, `port: 8089`, `static_dir: website`, `data_dir: website/data`, `ram_limit_gb: 19.2`, `request_timeout_s: 30`, `chat_timeout_s: 300`, `max_tool_rounds: 8`, `max_tokens: 1024`, `max_history: 8`, `max_message_chars: 8000`, `status_cache_s: 2.0`, `cache_prompt: true`, `log_file: logs/phase8-website-service.log`, `request_log: logs/phase8-website-requests.jsonl`. |
| `upstreams` | `llama_swap: http://127.0.0.1:8080`, `memory: http://127.0.0.1:8084`, `jspace: http://127.0.0.1:8087`, `graph: http://127.0.0.1:8088`. |
| `chat_models` | The 5 chat model ids: `bubba-4b`, `bubba-4b-256k`, `bubba-4b-coding`, `bubba-9b`, `bubba-9b-long`. |
| `tool_precedence` | `memory`, then `jspace`, then `graph`. |
| `skills` | `dir` (empty means the data folder) and `max_attach: 3`. |
| `auto` | `roles`: `general: bubba-4b`, `coding: bubba-4b-coding`, `long: bubba-4b-256k`; `context_soft_limit: 6000` characters. |

The four other config files that the page reads (`paths.json`, `coding.json`, `finetune.json`, `benchmark-tests.json`) live in `config`. `scripts/phase3_slot_config.py` validates this file and lists the website service in the generated `config/llama-swap.yaml` header.

## The data folder

The data folder comes from `config/paths.json` and defaults to `website/data`. At this check it held 15 top-level folders and 48 folders in all:

```
website/data/
  agents/          agent records and prompt files
  benchmarks/      benchmark run folders
  chat/            saved chat files (JSONL: one JSON object per line)
  coding/          projects, chats, changes and mission state
  commands/        slash command files
  freedive/        FreeDive screenshots and session state
  marketplace/     marketplace cache
  mcp/             MCP server records and pending approvals
  model-sources/   saved local models, endpoints and mode models
  safety/          FreeDive consent and safety state
  settings/        saved defaults for Settings reset
  skills/          skill files
  skills-downloaded/ downloaded marketplace skills
  themes/          theme folders, active.json and CSS cache
  usage/           token usage records
```

Other folders appear when a feature saves: `attachments/`, `endpoints/`, `votes/` and `finetune/`. `website/data` is never in git and is left out of the public set (see `START.md`, "What is not included"). Static serving blocks the first path part `data`, so the browser cannot fetch a chat file or a key file by URL.

## Private files and secrets

- `config/serving-auth.json` holds the serving API key and is gitignored (not tracked by git, the version control tool). Settings export skips it.
- Endpoint API keys live in the local endpoint store under `website/data/endpoints/`, never in tracked config and never in a settings export.
- Chats, attachments, usage, votes, agent prompts, coding projects and benchmark runs are personal data. They stay on this PC unless the owner copies them out.
- `scripts/website_data_check.py` reads the folder without changing it. It reports counts (chats, votes, coding projects, coding chats, commands, agents and usage rows) and a per-file SHA-256 snapshot (SHA-256 is a file fingerprint), so a test or repair can prove the folder is byte-for-byte the same. `scripts/vault_local_only.py` lists the local-only paths that never ship.

## What can leave the PC

By default the site makes no external call. Three optional paths can send data out:

1. **Remote endpoints.** If the user adds a chat-completions compatible endpoint under Settings > Models, the prompt goes to that address. See [[Remote Endpoints and Local Model Servers]].
2. **Marketplace search.** Opening SkillsLLM search or the MCP marketplace asks a public registry from the website backend. See [[Skills Marketplace and SkillsLLM]].
3. **FreeDive computer use.** When the owner turns on the optional FreeDive helper, it can control the desktop and use the browser. It stays off by default and has a do-not-touch list. See [[Computer Use Scope and Stop]].

The local models and all local services (llama-swap 8080, memory 8084, J-Space 8087, graph 8088) stay on loopback.

## Backups

`scripts/backup.py` copies `vault`, `scripts`, `config` and `website` (the website tree includes `website/data`) into a dated folder under `backups/<slot>/<YYYY-MM-DD>/`. It verifies file counts and hashes before it deletes an old slot. Backups stay on the PC and are never in git. Because the copy includes the data folder, a backup also carries chats and local keys; keep the `backups` folder private.

## Boundary diagram

```
browser (same PC)
   |  static files: website/*.js, styles.css, index.html
   |  API: /api/... on 127.0.0.1:8089
   v
website_service.py
   |            \
   |             \--> data folder website/data (never served, not in git)
   |                    chats, usage, attachments, keys, themes, runs
   |
   +--> loopback services: llama-swap 8080, memory 8084, J-Space 8087, graph 8088
   |
   +--> optional network: endpoint the user added, marketplace search
```

## Links

- Hub: [[Trainer Website]]
- Siblings: [[Website Service Architecture]], [[Front End, Static Files and CodeMirror]], [[Website Request Guards and API Surface]], [[Website QA and Browser Testing]], [[Website Troubleshooting and Recovery]]
- Related: [[Paths and Portability]], [[Settings Import, Export and Presets]], [[Remote Endpoints and Local Model Servers]], [[Words - Website, Chat and Coding]], [[Index]]

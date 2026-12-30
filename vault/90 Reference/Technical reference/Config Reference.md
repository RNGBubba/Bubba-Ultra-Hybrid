# Config Reference

Status: written 2026-12-30 for vault batch 3. Level: Builder and Maintainer. Path: P3 and P4.
Folder: `90 Reference\Technical reference\`.

A **config file** is a small text file that holds settings a program reads at start. Most files here are **JSON** (a plain text format with keys and values). One is **YAML** (a text format with indentation), and it is **generated**: a script writes it from other configs, so do not edit it by hand. This note lists every tracked file in `config\` and the local runtime files. Plain words are in [[Words - Models and Engine]].

## Tracked config files (23)

`git ls-files config` lists 22 JSON files and the generated `llama-swap.yaml`. Folder paths come from [[Paths and Portability]].

| File | Main keys | Read by | Related note |
| --- | --- | --- | --- |
| `config\paths.json` | `root`, `models`, `tools`, `data`, `memory`, `jspace`, `graph`, `logs`, `backups`, `vault`, `website`, `temp` | `scripts\bubba_paths.py` and every service | [[Paths and Portability]] |
| `config\drafter.json` | `drafter.model`, `drafting.mode`, `drafting.n_max`, `drafting.mtp_head`, `slot.host`, `models` | `phase3_slot_config.py`, `router.py`, services | [[Drafter Slot]] |
| `config\ornith.json` | `model`, `lora`, `port`, `flags`, `mtp_flags`, `entries` (`bubba-9b`, `bubba-9b-long`) | `phase3_slot_config.py` | [[Ornith - Bubba 9B]] |
| `config\llama-swap.yaml` | **Generated** model and group entries, `healthCheckTimeout`, `routing` groups | llama-swap on 8080 | [[Server and Ports]] |
| `config\memory.json` | `service` (`host`, `port`, `data_dir`, `database`, `ram_limit_gb`, `gpu_min_free_mib`, `idle_unload_seconds`, `ephemeral_modes`, `gpu_tight_modes`, `retrieval`), `models` | `memory_service.py` | [[Memory Overview]] |
| `config\jspace.json` | `service` (`port`, `data_dir`, `max_workspaces`, `max_steps_per_workspace`, `max_text_chars`), `tools` | `jspace_service.py` | [[J-Space]] |
| `config\graph.json` | `service` (`port`, `database`, `max_notes`, `max_links`, `max_hops`, `max_paths`, `max_search_seeds`), `tools` | `graph_service.py` | [[Graph and Graph RAG]] |
| `config\website.json` | `service` (`host`, `port`, `static_dir`, `data_dir`, `max_tool_rounds`, `max_tokens`, `max_history`), `upstreams`, `chat_models`, `tool_precedence`, `skills`, `auto` | `website_service.py` | [[Trainer Website]] |
| `config\website-prompts.json` | `plain_system`, `coding_system`, `system_prompts`, `auto_keywords` | `website_service.py` | [[Prompts, Auto Rules and Tool Precedence]] |
| `config\coding.json` | file limits, `maxBodyBytes` 2147483648, `writeRouteTimeoutS` 3600, `defaultAcceptanceMode`, `thinkingTiers`, `modelReasoning`, mission caps | `coding_workspace.py`, `coding_mission.py`, `website_service.py` | [[Coding Workspace]] |
| `config\finetune.json` | `trainingPython`, `runs_subdir`, `datasets_subdir`, `auto_merge`, command lists, `context_min` and `context_max`, `max_dataset_bytes`, `targets` (8) | `finetune_service.py`, `finetune_worker.py`, `auto_merge.py` | [[Fine-tuner UI Guide]] |
| `config\benchmark-tests.json` | `format`, `runs_subdir`, `tests` (8 per-part tests) | `benchmark_service.py` | [[Benchmarks Guide]] |
| `config\agents.json` | `default_reasoning`, `fallback_model` | `agent_hub.py` | [[Agent Hub]] |
| `config\concurrency.json` | `defaults` (`local`, `endpoint`, `bubba`), `perAgent`, `resources`, `queueWhenBusy`, `pollS` | `agent_concurrency.py` | [[Agent Concurrency and Resource Guard]] |
| `config\browser.json` | `browserPath`, `browserCandidates`, `headless`, timeouts, `max_fetch_bytes`, `max_text_chars`, `max_links`, `max_sessions` | `browser_service.py` | [[Built-in Browser]] |
| `config\freedive.json` | `installHome`, `pythonExe`, `helperScript`, data folders, `denyListFile`, `portCandidates`, limits | `freedive_service.py`, `freedive_bridge.py` | [[FreeDive Computer Use]] |
| `config\mcp.json` | `servers` template list | `mcp_store.py`, `website_service.py` | [[MCP Tool Servers]] |
| `config\skills-marketplace.json` | `schema`, `updated`, `web_search`, `skills` (5 curated) | `skills_market.py` | [[Skills]] |
| `config\model-cards.json` | `reasoning_levels`, `top`, `supports_extra` per model ID | `model_reasoning.py` | [[Model Reasoning Levels]] |
| `config\router-fixed-prompts.json` | `version`, `prompts` (10), `extra_checks` (4) | `router.py` | [[Router and Mode Selection]] |
| `config\computer-scope-defaults.json` | `user_folders`, `av_keywords`, `path_rules` (33), `command_rules` (14), `window_rules` (11) | `do_not_touch.py` | [[Do-Not-Touch List]] |
| `config\computer-scope-defaults-linux-macos.json` | `version`, `rules` | `do_not_touch_posix.py` | [[Do-Not-Touch List]] |
| `config\computer-scope.json` | `drives`, `folders`, `paths`, `pathPatterns`, `windows`, `processes`; ships empty | `do_not_touch.py` | [[Do-Not-Touch List]] |

## Local runtime files (gitignored, never print values)

| File | Written by | Notes |
| --- | --- | --- |
| `config\setup.json` | `scripts\first_start.py` | First-start answers: `version`, `first_start_done`, `data_root`, `answers`, `completed`, `step`. See [[First Start Walkthrough]]. |
| `config\serving-auth.json` | `scripts\serving_auth.py` | Serving key switch and key: `format`, `enabled`, `key`, `updated`. Keep the key secret. |
| `config\llama-swap.runtime.yaml` | `scripts\front_door_config.py`, `scripts\serving_auth.py` | Runtime copy of the tracked config with `apiKeys` or mapped model entries. Exists only while needed. See [[Serving Front Door and API Key]]. |
| `config\judge-auth.json` | Optional judge layer | Judge endpoint key store. Never print its values. |
| `config\phase*-snapshots\` | Generator and fix passes | Old config snapshots kept for history. |

## Generated vs hand-written

- **Hand-written:** every JSON file in the table, except the runtime files.
- **Generated:** `config\llama-swap.yaml` only. Edit `config\drafter.json` or `config\ornith.json`, then run `python -B scripts/phase3_slot_config.py`. The generator renders a temp YAML, runs llama-swap `-validate` on it, backs up the old file under `backups\config-history`, and only then replaces the live file. See [[Config Generator and Validation]].
- **Validation:** the same generator checks loopback hosts, port collisions in 8080 to 8090, data paths inside the root, static files, upstreams and that the website chat model IDs match the generated front door.

## Worked example: trace one key

Take `service.port` in `config\website.json`, which is `8089`:

```
config\website.json  service.port = 8089
        |
        v
scripts\website_service.py  reads the file with --config (default config\website.json)
        |
        v
scripts\service_guard.py  PORTS map holds the shared 8080-8090 port numbers
        |
        v
scripts\phase3_slot_config.py  rejects a port clash when it validates the stack
```

To change a safe setting, edit the agreed file (or use Settings in the site), run the generator when the change touches models or ports, and run `python -B scripts\phase3_slot_config.py` to see the validation result. Never edit `config\llama-swap.yaml` by hand.

## Links

- Hub: [[API and Route Reference]]
- Siblings: [[Script Catalog - Model, Server and Services]], [[Script Catalog - Training, Data and Release]], [[Environment Variables and Launch Flags]], [[File and Folder Map]], [[Data Formats and Schemas]]
- Related: [[Decision - Paths and Setup]], [[Paths and Portability]], [[Server and Ports]], [[Config Generator and Validation]], [[Index]]

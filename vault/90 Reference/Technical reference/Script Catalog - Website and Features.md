# Script Catalog - Website and Features

Status: written 2026-12-29 for vault batch 2. Level: Builder and Maintainer. Path: P4.
Folder: `90 Reference\Technical reference\`.

The `scripts\` folder holds the programs that start the stack, serve the website and run each
feature. A **docstring** is the short text at the top of a Python file that says what the script
does. This catalog lists the scripts by job with a plain-word summary of each docstring. Scripts
with tests and proofs are in [[Script Catalog - Tests, QA and Proofs]]. It is a map, not a full
manual: open the file for exact options.

## Start, stop and setup

| Script | Job |
| --- | --- |
| `scripts\first_start.py` | Guided first-start setup: asks for a data folder, offers the pinned packages, writes `config\setup.json`. |
| `scripts\start_bubba.py` | Starts the stack in order, reading folders from `config\paths.json`. |
| `scripts\stop_bubba.py` | Stops only processes recorded by the start script. |
| `scripts\bubba_paths.py` | One root paths loader. Reads `config\paths.json`. |
| `scripts\command_paths.py` | Resolves trainer commands relative to the install folder. |
| `scripts\phase3_slot_config.py` | Config generator: writes `config\llama-swap.yaml` from the drafter and Ornith configs. |
| `scripts\front_door_config.py` | Front-door swap config builder for llama-swap v284. |
| `scripts\serving_auth.py` | Serving API key store and runtime llama-swap config. |
| `scripts\backup.py` | Shared backup tool; enforces the backup rule in code. |

## Website service and pages

| Script | Job |
| --- | --- |
| `scripts\website_service.py` | Main trainer website on `127.0.0.1:8089`: page server and all `/api/...` routes. |
| `scripts\website_settings.py` | Settings catalog, validation, export and import, local server presets. |
| `scripts\theme_store.py` | Theme engine v2: typed theme files, 80 style roles, light and dark sets. |
| `scripts\coding_workspace.py` | Coding workspace backend: projects, file tree, search, read and write. |
| `scripts\coding_mission.py` | Long coding missions owned by the website service: plan, steps, checkpoints, worker. |
| `scripts\service_guard.py` | One shared request guard and port map for every local HTTP service. |
| `scripts\website_data_check.py` | Read-only check of the website data folder. |

## Chat, tools, agents and models

| Script | Job |
| --- | --- |
| `scripts\router.py` | Routing: the slot model labels a request, then fixed server rules can override it. |
| `scripts\modes.py` | Bubba Modes A to D: Quick, Standard, Deep and Max. |
| `scripts\model_sources.py` | Model sources: user GGUF files, endpoints, mapping, fit and errors. |
| `scripts\model_limits.py` | Context limits per model and per Bubba Mode. |
| `scripts\model_reasoning.py` | Reasoning levels that come from the model, never from a fixed five. |
| `scripts\gguf_reader.py` | Small GGUF header reader and folder scan for user models. |
| `scripts\endpoint_bridge.py` | Local bridge between llama-swap and one chat-completions compatible endpoint. |
| `scripts\agent_hub.py` | Agent Hub store with roles and role templates. |
| `scripts\agent_concurrency.py` | Max concurrent agents and the resource guard. |
| `scripts\token_counter.py` | One token counter that every caller reports to. |
| `scripts\token_limits.py` | Token limit catch and saved resume state. |
| `scripts\skills_store.py` | Skills: saved instruction packs. |
| `scripts\skills_market.py` | Skills Marketplace download and list. |
| `scripts\skills_llm_market.py` | SkillsLLM live search source for the marketplace. |
| `scripts\mcp_store.py` | MCP tool-server store and pending approvals. |
| `scripts\mcp_client.py` | MCP client for tool servers (stdio only). |
| `scripts\mcp_market.py` | MCP Marketplace: read-only registry, mcpHQ and a private local list. |
| `scripts\browser_service.py` | Built-in browser: fetch mode and debug-port driving. |
| `scripts\freedive_service.py` | FreeDive bridge service on a guarded loopback port. |
| `scripts\freedive_helper.py` | FreeDive helper: one JSON request and one JSON reply per line. |
| `scripts\freedive_bridge.py` | Website FreeDive state: toggle, consent, deny list and approval. |
| `scripts\freedive_orchestrator.py` | FreeDive as planner, with or without FreeDive. |
| `scripts\do_not_touch.py` | Do-not-touch guard: checks every path, command and window first. |
| `scripts\do_not_touch_posix.py` | Linux and macOS rule engine for the guard. |

## Memory, J-Space and graph services

| Script | Job |
| --- | --- |
| `scripts\memory_service.py` | Memory service on 8084: six tiers, tools, admin routes, child model servers. |
| `scripts\reembed_memory.py` | Re-embed every chunk in the memory database with the active embedder file. |
| `scripts\recall_check.py` | Recall retest after the memory embedder switch. |
| `scripts\jspace_service.py` | J-Space service on 8087: workspaces, steps and tools. |
| `scripts\graph_service.py` | Graph service on 8088: linked notes and Graph RAG search. |

## Fine-tuner and training

| Script | Job |
| --- | --- |
| `scripts\finetune_service.py` | Fine-tuner service: target list, datasets, starts, control, export plans. |
| `scripts\finetune_worker.py` | Fine-tune run worker: runs the trainer command, writes progress and checkpoints. |
| `scripts\trainer_data.py` | Builds datasets from local data and holds the leak guard. |
| `scripts\trainer_common.py` | Shared helpers for the sidecar trainers. |
| `scripts\bubba_trainer.py` | Main trainer: LoRA or QLoRA fine-tuning of a local safetensors base. |
| `scripts\bubba_embed_trainer.py` | Embedder trainer: LoRA contrastive fine-tune of Qwen3-Embedding-0.6B. |
| `scripts\bubba_rerank_trainer.py` | Reranker trainer: LoRA fine-tune of Qwen3-Reranker-0.6B. |
| `scripts\bubba_mtp_trainer.py` | MTP head trainer for Qwen3.5-4B. |
| `scripts\bubba_vision_trainer.py` | Vision projector trainer for Qwen3.5-4B. |
| `scripts\fetch_trainer_bases.py` | Fetches the recorded safetensors bases into `training\base\`. |
| `scripts\export_trainer_target.py` | Export plan and export path for a finished run, by target. |
| `scripts\export_finetune_model.py` | Turns a finished adapter into a GGUF model for the website. |
| `scripts\merge_lora_sharded.py` | Sharded LoRA merge fallback for the 9B base. |
| `scripts\auto_merge.py` | Auto-merge, snapshots and rollback for the Fine-tuner. |

## Benchmarks

| Script | Job |
| --- | --- |
| `scripts\benchmark_service.py` | Benchmark runs for the Benchmarks page. |
| `scripts\diagnostic_bench.py` | Diagnostic suites S1 to S8: registry, item generation, scoring, failure map. |
| `scripts\public_bench.py` | Public benchmarks: official data, official scorers, published reference table. |
| `scripts\public_suites.py` | The three public-style suites. |
| `scripts\public_all_sweep.py` | The "All benchmarks (one after another)" sweep. |
| `scripts\fetch_public_benchmarks.py` | Fetches official public benchmark data into `benchmarks\data\`. |

## How to read a script safely

1. Open the file in an editor. Read the docstring at the top first. It names the port, the routes
   or tools, and the command line.
2. Find the options block with the argument parser and note the flags that only plan or check
   (`--check`, `--plan-only`, `--dry-run`, `--check-only`). These never load a model.
3. Do not run a script that starts a service, loads a model or touches the GPU while you only want
   to read code. The vault passes never start the app, load a model or touch the GPU.
4. Follow a route from [[API and Route Reference]] to the handler method in
   `scripts\website_service.py`, then follow the helper module.

## Example: route to script

```
Browser button "Start run" (06 Fine-tuner)
   -> POST /api/finetune/start           (scripts\website_service.py route table)
      -> scripts\finetune_service.py     (guard, run record, lock)
         -> scripts\finetune_worker.py   (child process)
            -> scripts\bubba_trainer.py  (real run, via config\finetune.json command)
```

## Where the full list lives

`scripts\` holds the Python files plus the Windows and shell helper files. The script docstrings
are the source of truth for each file. When a docstring and a note disagree, report the note and
fix the note.

## Links

- [[API and Route Reference]]
- [[Script Catalog - Tests, QA and Proofs]]
- [[Trainer Engines and Training Data Pipeline]]
- [[Fine-tune Export, Quantize and Publish]]
- [[Benchmarks Guide]]
- [[Launchers and Start Stop Flow]]
- [[Script Catalog - Model, Server and Services]]
- [[Script Catalog - Training, Data and Release]]
- [[Index]]

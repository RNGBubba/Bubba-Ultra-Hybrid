# Script Catalog - Model, Server and Services

Status: written 2026-12-30 for vault batch 3. Level: Builder and Maintainer. Path: P4.
Folder: `90 Reference\Technical reference\`.

The `scripts\` folder holds the programs that start the stack and run the model front door, router, guard and memory, J-Space and graph services. A **docstring** is the short text at the top of a Python file that says what the script does. This catalog lists these scripts by job. The website and feature scripts are in [[Script Catalog - Website and Features]], tests and proofs are in [[Script Catalog - Tests, QA and Proofs]], and training, data and release helpers are in [[Script Catalog - Training, Data and Release]].

## Start, stop, setup and backup

| Script | Job | Config or entry point | Related note |
| --- | --- | --- | --- |
| `scripts\first_start.py` | Guided first-start setup questions; saves each answer in `config\setup.json`; can turn the chosen folder into `paths.json` `data_root`. | `--first-start`, `--models-dir` | [[First Start Walkthrough]] |
| `scripts\start_bubba.py` | Starts memory 8084, J-Space 8087, graph 8088, website 8089, FreeDive 8090, then llama-swap 8080. Writes PIDs to the PID file. | `--no-browser`, `--first-start`, `--models-dir` | [[Launchers and Start Stop Flow]] |
| `scripts\stop_bubba.py` | Stops only processes recorded by the start script, after an ownership check. | PID file written by `start_bubba.py` | [[Launchers and Start Stop Flow]] |
| `scripts\bubba_paths.py` | One root path loader. Reads `config\paths.json`, env `BUBBA_ROOT` and `BUBBA_PATHS`. | `config\paths.json` | [[Paths and Portability]] |
| `scripts\backup.py` | Copies vault, scripts, config and website into a backup slot; verifies counts and tree hashes; keeps main plus 5 rotating slots under 400 GB. | `--label`, `--date`, `--log`, `--record-db-hashes` | [[Backups and Restore]] |
| `scripts\launcher_check.py` | Proof that the normal launcher start and stop works. | test helper | [[Launchers and Start Stop Flow]] |
| `scripts\service_guard.py` | One shared port map and request guard for every local HTTP service: Host, Origin, JSON type, body cap, rejected-body drain. | shared constants and `host_allowed`, `origin_allowed` | [[Server and Ports]], [[Security Model and Threat Model]] |

## Model front door and routing

| Script | Job | Config or entry point | Related note |
| --- | --- | --- | --- |
| `scripts\router.py` | Routing: the slot model labels a request with thinking off, then fixed server rules can override it. Appends decisions to the router log. | `--tag`, `--text`, `--ctx-tokens`, `--flags`, `--prompt-file`, `--no-model`; reads `config\drafter.json` and service configs | [[Router and Mode Selection]] |
| `scripts\modes.py` | Bubba Modes A to D: Quick, Standard, Deep and Max. Plain keyword and shape scoring, no model call. | `MODES`, `MODE_ORDER`, `FALLBACK_ORDER` | [[Bubba Modes and Stop]] |
| `scripts\phase3_slot_config.py` | Config generator: writes `config\llama-swap.yaml` from `drafter.json` and `ornith.json`, validates configs and checks llama-swap `-validate`; backs up the old file. | run `python -B scripts\phase3_slot_config.py` | [[Config Generator and Validation]] |
| `scripts\front_door_config.py` | Builds the runtime llama-swap config from the tracked config plus mapping rows; adds a local model entry or an endpoint bridge entry; never edits the tracked config. | `config\llama-swap.runtime.yaml` | [[Add Model, Model Mapping and Swap]] |
| `scripts\serving_auth.py` | Serving API key store and runtime llama-swap config. A fresh key is `sk-` plus 32 random hex characters. | `config\serving-auth.json` | [[Serving Front Door and API Key]] |
| `scripts\endpoint_bridge.py` | Local bridge between llama-swap and one chat-completions compatible endpoint; adds `Authorization: Bearer` from `BUBBA_ENDPOINT_KEY`. | env `BUBBA_ENDPOINT_KEY` | [[Remote Endpoints and Local Model Servers]] |

## Memory, J-Space and graph services

| Script | Job | Config or entry point | Related note |
| --- | --- | --- | --- |
| `scripts\memory_service.py` | Memory service on 8084: six tiers, 6 tools, admin routes and child model servers on 8085 and 8086. | `--config`, `--host`, `--port`; `config\memory.json` | [[Memory Service API and Tools]] |
| `scripts\reembed_memory.py` | Re-embed every chunk in the memory database with the active embedder file. | called by the embedder switch command in `config\finetune.json` | [[Memory Update Delete and Re-embed]] |
| `scripts\recall_check.py` | Recall retest after the memory embedder switch. | recall command in `config\finetune.json` | [[Memory Update Delete and Re-embed]] |
| `scripts\jspace_service.py` | J-Space service on 8087: workspaces, steps, 4 tools and admin routes; no model weights. | `--config`, `--host`, `--port`, `--data-dir`, `--log-file`; `config\jspace.json` | [[J-Space Tools and Workspace Format]] |
| `scripts\graph_service.py` | Graph service on 8088: linked notes, 8 tools, Graph RAG search and admin routes; no model weights. | `--config`, `--host`, `--port`, `--data-dir`, `--database`, `--log-file`; `config\graph.json` | [[Graph and Graph RAG]] |

Model source and reasoning helpers live with the website scripts: `scripts\model_sources.py`, `scripts\model_limits.py`, `scripts\gguf_reader.py` and `scripts\model_reasoning.py`. See [[Script Catalog - Website and Features]].

## Example: one service row

Read a row like this one:

| Script | Job | Config or entry point | Related note |
| --- | --- | --- | --- |
| `scripts\memory_service.py` | Memory service on 8084 with 6 tools and two child model servers. It reads `config\memory.json` and stores data in `memory\memory.db`. | `python -B scripts\memory_service.py --config config\memory.json` | [[Memory Service API and Tools]] |

Then follow the details in the linked lesson, not in this catalog. Open the script docstring for exact behavior. Never run a service or load a model just to read a catalog row.

## How the services fit together

```
Start-Bubba.cmd / scripts\start_bubba.py
   |
   +--> memory_service.py       127.0.0.1:8084  (children 8085, 8086)
   +--> jspace_service.py       127.0.0.1:8087
   +--> graph_service.py        127.0.0.1:8088
   +--> website_service.py      127.0.0.1:8089
   +--> freedive_service.py     127.0.0.1:8090  (optional switch)
   +--> llama-swap v284         127.0.0.1:8080  (generated config\llama-swap.yaml)
             |
             +--> 4B 8081, slot 8082, Ornith 8083 (load on demand)
```

## Links

- Glossary: [[Words - Models and Engine]]

- Hub: [[API and Route Reference]]
- Siblings: [[Script Catalog - Website and Features]], [[Script Catalog - Tests, QA and Proofs]], [[Script Catalog - Training, Data and Release]], [[Config Reference]]
- Related: [[Server and Ports]], [[Launchers and Start Stop Flow]], [[Paths and Portability]], [[Engine]], [[Memory Service API and Tools]], [[J-Space Tools and Workspace Format]], [[Graph and Graph RAG]], [[Index]]

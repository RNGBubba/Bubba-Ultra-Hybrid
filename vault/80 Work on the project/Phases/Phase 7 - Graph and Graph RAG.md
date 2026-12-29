# Phase 7 - Graph and Graph RAG

Status: done (2026-12-18; machine log times 10:35–11:08, including the post-audit fixes and rerun). Phase 7 of GamePlan draft 4: Graph.
Part: Work on the project. Folder: `80 Work on the project\Phases\`.

## Goal

Run a knowledge graph with Graph RAG as a local tool service, keep its data on the local drive, copy the Phase 5/6 pattern (one config file, generator validation, service script, router service object, client-side tools), prove 3 linked notes with a two-hop question whose answer shows the linked path, record the attach way and tool-call count, check memory recall and J-Space still pass with the graph live, and check VRAM and RAM in Modes A–D.

## Plan item → result

| Plan item (Phase 7) | Result |
| --- | --- |
| Graph service and Graph RAG run in the new build; data on the local drive | **Done:** `scripts\graph_service.py` on `127.0.0.1:8088`, Python standard library, SQLite `<project folder>\graph\graph.db`; no model weights, no llama-server child; tools `graph_add_note`, `graph_add_link`, `graph_search`, `graph_get`. Graph RAG = lexical seed search + link walk up to 3 hops + readable paths + context. See [[Graph and Graph RAG]]. |
| Port 8088 or reuse memory 8084? | **Chose port 8088 with a separate store.** Memory's graph tables are internal six-tier links, not user-facing notes; a separate service leaves `memory.db` untouched (SHA-256 unchanged) and gives linked notes at `<project folder>\graph\`. Port 8088 was free. |
| One config file and generator check | **Done:** `config\graph.json`; `scripts\phase3_slot_config.py` validates loopback, port collision, limits, hops, data paths inside the project folder and tools; lists `graph` in its JSON summary and in the generated `config\llama-swap.yaml` header; adds 0 models. Regenerated: `config is valid: 7 model(s), 0 peer(s)` (`logs\phase7-config-gen.txt`). Snapshots `config\phase7-snapshots\`. |
| Router wiring | **Done:** `scripts\router.py` adds `graph_service` to every decision; rule 3 `flags.graph_tool` → `http://127.0.0.1:8088`, `available: true`. Precedence memory > J-Space > graph. Real-slot checks: 15/15 PASS (`logs\phase7-router.txt`). |
| Add 3 linked notes | **Done:** Orchid Room → Hidden store (`keeps`) → Cabinet 9 (`located_in`), added through the HTTP tools; DB counts 3 notes, 2 links. |
| Ask a two-hop question; answer shows the path | **Done, 3/3 PASS:** real `bubba-4b` in Mode A, client-side tools through llama-swap; 1 `graph_search` call per run, 2 rounds, 2.17 / 1.93 / 1.98 s; answers gave Cabinet 9 on the west wall and the exact path `Orchid Room -[keeps]-> Hidden store -[located_in]-> Cabinet 9`. Direct `hops=1` misses Cabinet 9; `hops=2` reaches it. Post-audit rerun also passed 3/3. |
| Record attach way and tool-call count | **Client-side tools** over `/v1/chat/completions` through llama-swap 8080; graph service at `127.0.0.1:8088`; **1 tool call per run** (3 runs: 1, 1, 1). |
| Memory recall still passes | **Done:** 18/18 top-1 and top-3 with graph + J-Space live on a temp DB copy; 4B memory tool answered cedar-42; live DB SHA-256 unchanged. |
| J-Space still passes | **Done:** 3 direct cycles (0.048–0.049 s) and a real 4B multi-step task with fresh read-back (5 write calls + 1 read-back, 3.46 s + 0.86 s; Oak Room / 36 seats) with graph live. |
| Fits VRAM and RAM in Modes A–D | **Done, all 4 PASS:** graph delta **0 MiB VRAM, +0.01–0.03 GB RAM**. Peaks with graph + J-Space + one memory search: A 7717 MiB / 13.68 GB; B 10879 MiB / 17.68 GB (371 MiB under 11250 mark, 1409 MiB card free, 1.52 GB RAM left); C 11527 MiB / 14.34 GB (761 MiB card free, pair ephemeral); D 10349 MiB / 13.42 GB. |
| Clean stop | **PASS:** 0 `llama-swap`, 0 `llama-server`, ports 8080–8088 free, GPU 564 MiB, RAM 6.81 GB; graph DB 40,960 bytes (3 notes, 2 links, 5 searches); J-Space 44 files; memory DB unchanged; backups 2936 KB. |

## What changed

| File | Change |
| --- | --- |
| `config\graph.json` | New. Service settings for `bubba-graph` on 127.0.0.1:8088, data `<project folder>\graph\`, database `graph.db`, limits/hops/logs, four tools. |
| `scripts\graph_service.py` | New. Loopback HTTP tool service; SQLite notes/links/searches; lexical Graph RAG + link walk; paths with `best_path`; aliases; health, stats, logs and shutdown. |
| `scripts\phase3_slot_config.py` | Extended: `--graph-config`, `load_graph()`, `graph` summary object, header line, port collision checks; adds 0 models. |
| `config\llama-swap.yaml` | Regenerated (still 7 models, 4 groups, valid). Header lists graph on 8088. |
| `scripts\router.py` | `load_graph_service()`, `select_tool_service()` precedence helper, `graph_service` on every decision, rule 3 `graph_tool` → 8088. |
| `scripts\phase7_common.py`, `phase7_smoke.py`, `phase7_plan.py`, `phase7_recall.py`, `phase7_modes.py`, `phase7_clean_stop.py` | New tests and helpers. |
| `<project folder>\graph\graph.db` | New SQLite database with the 3 plan-test notes, 2 links and 5 search rows (40,960 bytes after stop; reset and rebuilt by the post-audit plan rerun). |
| `backups\slot2\2026-12-18\` | Rotated oldest slot for pre-Phase-7 backup: whole vault (38 files), config (18 files), scripts (42 files), `backups-README.md`; 1236 KB; log `logs\phase7-backup.txt`. No restore needed. |

## Test results (all kept)

| Test | Result | Numbers | Evidence |
| --- | --- | --- | --- |
| Smoke (temp data dir) | **PASS** (after fixing test notes) | health 0.539 s; 3 notes, 2 links, 3 searches; 200/400/404 paths; DB on the local drive; shutdown exit 0; GPU 473 MiB | `logs\phase7-smoke.txt` / `.json` |
| Config generator | **PASS** | 7 models, 0 peers; `graph.json` sha256 `48d14fae…`; `llama-swap.yaml` sha256 `544bc449…` | `logs\phase7-config-gen.txt` |
| Router (real slot, Mode A) | **15/15 PASS** | r03 → 8084; p6-jspace → 8087; p7-graph → 8088; precedence memory > J-Space > graph | `logs\phase7-router.txt`; `logs\router-decisions.jsonl` |
| Two-hop plan test (real 4B, Mode A) | **3/3 PASS** after attempt 1 failed its answer check 0/3 | 1 tool call per run; 2 rounds; wall 2.17 / 1.93 / 1.98 s; peaks GPU 5746–5750 MiB, RAM 12.15–12.41 GB; answer + full path; post-audit rerun also 3/3 | `logs\phase7-plan.txt` / `.json`; attempt 1 `logs\phase7-plan-attempt1.*` |
| Graph selection regression (audit fix) | **PASS 7/7** | best_path from best seed (Alpha, 1 hop) over Gamma's longer 2-hop path; all seeds kept in notes with `max_paths=1`; path cap held; `graph_get` elapsed_ms 0.11 | `logs\phase7-graph-logic-check.txt` / `.json` |
| Graph direct cycles | **PASS** | recall 0.074 / 0.024 / 0.031 s; modes first 0.099–0.293 s, warm 0.022–0.051 s; two-hop path all | `logs\phase7-recall.*`, `logs\phase7-modes.*` |
| Memory recall with graph + J-Space live | **PASS** | 18/18 top-1, 18/18 top-3; warm 0.35–0.44 s; 4B memory tool 2.54 s cedar-42; live DB unchanged | `logs\phase7-recall.txt` / `.json` |
| J-Space with graph live | **PASS** | 3 direct cycles 0.048–0.049 s; 4B task 5 + 1 tool calls, 3.46 s + 0.86 s, Oak Room / 36 seats, file on the local drive | `logs\phase7-recall.*` |
| Mode A budget | **PASS** | baseline 5719 MiB / 11.64 GB; graph 0 MiB / +0.03 GB; peak 7717 MiB / 13.68 GB; margins 3533 MiB to mark, 5.52 GB RAM | `logs\phase7-modes.txt` / `.json` |
| Mode B budget | **PASS** | baseline 10690 MiB / 15.66 GB; graph 0 MiB / +0.03 GB; peak 10879 MiB / 17.68 GB; margins 371 MiB to mark, 1409 MiB card free, 1.52 GB RAM | `logs\phase7-modes.txt` / `.json` |
| Mode C budget | **PASS** | baseline 11339 MiB / 12.33 GB; graph 0 MiB / +0.01 GB; peak 11527 MiB / 14.34 GB; 761 MiB card free; pair ephemeral | `logs\phase7-modes.txt` / `.json` |
| Mode D budget | **PASS** | baseline 10160 MiB / 11.40 GB; graph 0 MiB / +0.01 GB; peak 10349 MiB / 13.42 GB; margins 901 MiB to mark, 5.78 GB RAM | `logs\phase7-modes.txt` / `.json` |
| Clean stop | **PASS** | 0 llama processes, no listeners 8080–8088, GPU 564 MiB, RAM 6.81 GB; graph DB 40,960 bytes (3/2/5); J-Space 44 files 23,904 bytes; memory DB 434,176 bytes unchanged; backups 2936 KB | `logs\phase7-clean-stop.txt` |

## Deviations and choices

- **Port 8088 + separate SQLite store** instead of reusing 8084/memory graph tables: see the decision table in [[Graph and Graph RAG]]. `memory.db` was untouched; recall ran on a temporary copy as in Phase 6.
- **Tool names:** `graph_get` instead of `graph_lookup` to avoid a duplicate name with the memory service tool; endpoint alias `/graph/lookup` exists.
- **Router precedence:** memory > J-Space > graph when multiple tool flags are set (Phase 6 memory > J-Space preserved).
- **Test notes:** first smoke notes let the intermediate note match the query; renamed to `Hidden store` so the two-hop requirement is real (hops=1 misses Cabinet 9).
- **Attempt 1 kept:** all 3 runs gave the path but omitted the leaf fact "west wall"; prompt tightened to use the final note's location fact; rerun 3/3 PASS.
- **No new llama.cpp model or bug pre-flight:** Phase 7 changed no engine flags or models. The plan test and recall used the existing build b13435.
- **No tests skipped for time:** smoke, config, router, plan test, recall, J-Space, Modes A–D and clean stop all ran.

## FAILs and slowdowns

- **No final test FAIL.**
- **Fixed during the pass:** first smoke run failed one check because the test data allowed one-hop retrieval; test notes changed and rerun PASS. That failed smoke output was overwritten by the rerun and is not kept as a separate file (recorded in `Phase 7 - Log`). First plan test run failed its answer check 0/3 (all 3 gave the path but omitted "west wall"); prompt tightened and rerun PASS; attempt 1 files kept.
- **Slow points:** Graph RAG search 0.02–0.05 s warm, 0.07–0.29 s first call; service start 0.51–0.54 s (one first real-DB start 1.01 s). One model turn adds a 2-round tool chat (~2.0 s). CPU memory searches beside B/C/D remain 7.2–7.9 s (memory pair policy).
- **Tight modes:** Mode B 10879 MiB / 17.68 GB (1.52 GB RAM left, 371 MiB under the 11250 mark, 1409 MiB card free); Mode C 11527 MiB (761 MiB card free). Graph itself adds 0 MiB VRAM and 0.01–0.03 GB RAM.
- **Host RAM note:** recall script peak 15.10 GB vs Phase 6 recall 13.88 GB; cause not isolated; under 19.2 GB.
- **Not measured:** model-driven graph add/link calls; graph tool chats in Modes B/C/D; larger graph scale; note update/delete; semantic (embedding) Graph RAG.

## What Phase 8 (Website) needs

- New local website on `127.0.0.1` (free port such as 8089); code/data stay inside the folders from `config/paths.json`.
- Model status API: llama-swap `GET :8080/v1/models` and `/running`; health `:8080/health`.
- Service status: memory `:8084/health` `/stats`; J-Space `:8087/health` `/stats`; graph `:8088/health` `/stats` (notes, links, searches, DB bytes, model_weights none).
- Tool loop: client-side tools over `/v1/chat/completions` on 8080; schemas from each service's `/tools`; precedence memory > J-Space > graph; thinking off for fast tool calls.
- Config/paths: `config\memory.json`, `jspace.json`, `graph.json`; scripts `memory_service.py`, `jspace_service.py`, `graph_service.py`; clean stop must unload models and stop services. See [[Trainer Website]].

## What Phase 9 still needs (short gap list)

- Rerun all required benchmark rows and llama.cpp bug pre-flight on the final build; rerun Phase 7 graph plan test/router/recall/mode budgets on the final config.
- Add graph coverage: model-driven add/link calls, graph chats in Modes B/C/D, larger graph scale, note update/delete if wanted, semantic Graph RAG if wanted.
- Existing gaps: long-context 4B/Ornith short-chat/code-task/tool-call rows; Ornith 256k MTP (does not fit); Mode D with MTP; full 261k prompt with memory pair; memory tool chats in C/D; large retrieval set; open long-context 50 tok/s floor and 4B MTP decision; watch host RAM growth in long tool-chat runs.

## Audit pass and fixes (2026-12-18, after the first full pass)

A read-only audit ran once (`freebuff-auditor`). Scores: SPEC 8/10, DESIGN 6/10, CORRECTNESS 7/10, QUALITY 6/10. Fixes applied:

- **Graph RAG selection fixed** in `scripts/graph_service.py`: `best_path` now ranks by seed order first, then path length (so a lower-ranked seed's longer path cannot win); `_walk` adds every seed hit to `notes` before the `max_paths` cap stops further path walking; `graph_get` stores a measured `elapsed_ms` instead of 0.0. Unused `secrets` import removed.
- **Regression script added:** `scripts/phase7_graph_logic_check.py` — 7/7 PASS (multi-seed `best_path`, `max_paths=1` seed hits, measured get timing). Temp data removed.
- **Test cleanup:** `phase7_smoke.py` puts its temp DB in the `_phase7_smoke` folder under the logs folder instead of inside `<project folder>\graph\`; unused `GRAPH_QUESTION` in `phase7_recall.py` and junk `graph_delta_before_swap` field in `phase7_plan.py` removed.
- **Reruns after fixes:** smoke PASS (14/14 checks, health 0.54 s); plan test with `--reset-db` PASS 3/3 with router 15/15 (wall 2.17 / 1.93 / 1.98 s; DB reset to 3 notes, 2 links, 5 searches); clean stop PASS. Recall and mode budget checks were not rerun because the fix touched only multi-seed path selection, seed hits under a path cap and get timing; their single-seed two-hop cycles and recall results are unchanged from the earlier run.
- **Vault fixes:** corrected router decision line count (107 = 89 + 18), backup slot2 snapshot list (Phases 3–5 only), attempt 1 wording (0/3 runs passed), and this audit record.
- **Not changed (design debt):** graph config parsing is still repeated in the generator, service and router; `phase7_common.LocalService` still mirrors `phase6_common.Service`; some test setup is repeated; alias routes and fuzzy title matching are not all covered by the smoke test. These do not change Phase 7 behaviour.

## Links

- [[Phase 7 - Log]]
- [[Graph and Graph RAG]]
- [[Memory Overview]]
- [[J-Space]]
- [[Benchmarks]]
- [[Server and Ports]]
- [[Engine]]
- [[Phase 6 - J-Space and Tools]]
- [[Phase 6 - Log]]
- [[Open Decision - 32k MTP Trade-off and Plan Fixes]]
- [[Fresh Project - Stack]]
- [[Trainer Website]]
- [[Words List]]
- [[Index]]

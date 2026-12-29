# Phase 7 - Log

Status: done (2026-12-18 vault date; machine log times 10:35–11:08, including the post-audit fixes and rerun). Phase 7 of GamePlan draft 4: Graph.
Folder: `80 Work on the project\Logs\`. Phase note: [[Phase 7 - Graph and Graph RAG]]. Concept note: [[Graph and Graph RAG]].

## 1. What the plan asked and what happened

The plan (`<project folder>\GamePlan\01-gameplan.md` §7 Phase 7) says: Graph service and Graph RAG run in the new build; data on the local drive. Test that proves it: add 3 linked notes; ask a two-hop question; answer shows the path; data on the local drive; record the attach way and tool-call count.

Order followed:

1. **Backup** (2026-12-18 10:35:43 machine clock): `backups\slot2\2026-12-18\` reused as the oldest slot per `backups\README.md`; holds pre-Phase-7 `vault\` (38 files), `config\` (18 files), `scripts\` (42 files) and `backups-README.md`; vault/config/scripts matched live; README SHA-256 matched `4bfd6edb…`; 1236 KB; log `logs\phase7-backup.txt`. No restore needed.
2. **Decision:** port **8088** and a separate graph store `<project folder>\graph\graph.db` (not the memory DB graph tables on 8084). Reasons: memory's `graph_nodes`/`graph_edges` link the six memory tiers and are not user-facing notes; the plan wants linked notes and data on `<project folder>\graph\`; a separate service leaves `memory.db` untouched and needs no model weights. Memory owns 8084 (children 8085/8086), J-Space owns 8087, port 8088 was free.
3. **Build** (10:36–10:40): `config\graph.json`, `scripts\graph_service.py`, generator validation in `scripts\phase3_slot_config.py`, router wiring in `scripts\router.py`, regenerated `config\llama-swap.yaml` (valid 7 models, 0 peers), snapshots `config\phase7-snapshots\`, test helpers and scripts `scripts\phase7_common.py`, `phase7_smoke.py`, `phase7_plan.py`, `phase7_recall.py`, `phase7_modes.py`, `phase7_clean_stop.py`.
4. **Smoke** (10:40:09–10:40:54): first run failed one check because the intermediate test note ("Seed archive") matched the query word "archive" so the answer appeared at one hop. Notes renamed ("Hidden store") so only the first note matches; rerun **PASS**.
5. **Plan test** (10:41:54–10:42:19 attempt 1; 10:42:38–10:43:03 first final; post-audit rerun 11:06:51–11:07:17): attempt 1 answered with the full path in all 3 runs (1 tool call each) but omitted the leaf location fact "west wall" in all 3, so **0/3 runs passed the answer check**. System prompt tightened to ask for the final note's location fact; rerun **3/3 PASS**. Attempt 1 kept in `logs\phase7-plan-attempt1.*`. The post-audit rerun (after the Graph RAG selection fix) also passed **3/3**; the numbers in this log are from that kept rerun.
6. **Router checks**: with the real slot model in Mode A: r03 (memory) → 8084, p6-jspace → 8087, p7-graph → 8088; without the slot model for precedence: memory+graph → 8084, J-Space+graph → 8087, all three → 8084. **15/15 checks PASS**.
7. **Recall + J-Space regression with graph live** (10:44:21–10:45:01): **PASS** — 18/18 top-1 and top-3; J-Space direct cycles + real 4B task with fresh read-back; live memory DB unchanged; combined Mode A peak 7731 MiB / 15.10 GB.
8. **Modes A–D budgets with graph + J-Space + one memory search** (10:45:55–10:47:29): **4/4 PASS**; graph delta 0 MiB VRAM, +0.01–0.03 GB RAM; peaks A 7717 MiB / 13.68 GB; B 10879 MiB / 17.68 GB; C 11527 MiB / 14.34 GB; D 10349 MiB / 13.42 GB.
9. **Clean stop** (11:07:52 after the audit fixes; first pass 10:48:08): 0 llama processes, no listeners 8080–8088, GPU 564 MiB, RAM 6.81 GB; graph DB 40,960 bytes (3 notes, 2 links, 5 searches); J-Space 44 files; memory DB unchanged; backups 2936 KB.
10. **Vault update** after clean stop; audit followed, fixes applied (see section 8).

## 2. Entry in `config\llama-swap.yaml` and router

- Generator source header now lists `config\graph.json` as a fifth settings file. Header line: `8088 Graph service (scripts/graph_service.py): bubba-graph; data <project folder>\graph\graph.db; no model weights (hosted separately from memory on 8084 and J-Space on 8087)`.
- Summary JSON from `python -B scripts\phase3_slot_config.py` (`logs\phase7-config-gen.txt`): `graph` object with service `bubba-graph`, host `127.0.0.1`, port 8088, data_dir `<project folder>\graph`, database `<project folder>\graph\graph.db`, tools four, `models_added: 0`; validate exit 0, `config is valid: 7 model(s), 0 peer(s)`. Generated file 5587 bytes, sha256 `544bc449c1243d122907a6ff45974eddf473d9f8265a6aee9cc8ca1f987ef4f3`; `graph.json` sha256 `48d14fae543821691cb392d71ca2a68b2f7d245fdd9cc96d6dbda0252f0459c3`.
- Router (`scripts\router.py`): `load_graph_service()` reads `config\graph.json`; every decision includes `graph_service` (name, address, health, `available`, tools, data_dir). `select_tool_service(flags)` gives deterministic rule 3 precedence: memory > J-Space > graph. `flags.graph_tool` alone → `http://127.0.0.1:8088`, `available: true`; memory+graph and all three → 8084 with reason `(multiple tool flags set; memory wins)`; J-Space+graph → 8087 with `(both tool flags set; J-Space wins)`.
- Router results (`logs\phase7-router.txt`, post-audit run 11:07:03–04): r03 rule 3 Mode A 8084 `slot_label='chat'`; p6-jspace rule 3 Mode A 8087 `slot_label='chat'`; p7-graph rule 3 Mode A 8088 `slot_label='long_output'` (server rule 3 wins over the slot label); all decisions carry the graph object 8088 available true. All 15 checks true. Decisions are in `logs\router-decisions.jsonl` (107 lines: 89 from Phases 3–6 before Phase 7, plus 6 per plan-test run on attempt 1, the first final run and the post-audit rerun).

## 3. Build details

- **`config\graph.json`:** service fields (name `bubba-graph`, host 127.0.0.1, port 8088, data_dir `<project folder>\graph`, database `<project folder>\graph\graph.db`, ram_limit_gb 19.2, max_notes 2000, max_links 8000, max_title_chars 200, max_text_chars 8000, default_hops 2, max_hops 3, max_paths 40, max_search_seeds 5, request_timeout_s 30, log_file `logs\phase7-graph-service.log`, request_log `logs\phase7-graph-requests.jsonl`) and tools `graph_add_note`, `graph_add_link`, `graph_search`, `graph_get`.
- **`scripts\graph_service.py`** (37,928 bytes after audit fixes): Python standard-library HTTP service; SQLite WAL DB with tables `notes`, `links`, `searches`; lock around writes; slug ids; duplicate title/self-link rejected; note/link caps; path walk in both directions with readable arrows (`-[rel]->` forward, `<-[rel]-` reverse), `best_path` (longest path from the best seed), context block; `/health`, `/tools`, `/stats`, `/`; aliases `/graph/...`; `/admin/shutdown`; service log + JSONL request log. No model weights, no GPU, no child process.
- **Graph RAG:** token overlap seed search (title weight 3, tags 2, text 1; prefix match for tokens 4+), top `k` seeds (default 3), breadth-first link walk up to `hops` (default 2), paths capped at 40, returns reached notes, paths, `best_path`, context. It is lexical, not embedding-based.
- **Generator validation (`load_graph`)**: loopback host, port collision against 8080–8086 plus memory and J-Space ports, positive limits, `default_hops <= max_hops <= 4`, data, database and logs inside the project folder, four required tools. Adds 0 models/groups.
- **Data:** `<project folder>\graph\graph.db` rebuilt by the post-audit plan test; 3 notes, 2 links, 5 searches; 40,960 bytes after stop (WAL/SHM gone). Recall and mode probes before the reset added search rows; the reset cleared them.
- **J-Space files:** Phase 7 added 16 workspace JSON files (3 recall cycles + 1 model task + 12 mode cycles) to the existing 28; total 44 files, 23,904 bytes.

## 4. Plan test: 3 linked notes and two-hop question

Notes (direct HTTP `graph_add_note`, elapsed 0.055 / 0.054 / 0.024 s):
- `Orchid Room` (id `orchid-room`) — "The Orchid Room keeps the seed collection." tags room, collection.
- `Hidden store` (id `hidden-store`) — "The hidden store is behind a locked door." tags store.
- `Cabinet 9` (id `cabinet-9`) — "Cabinet 9 is on the west wall." tags cabinet.

Links (direct HTTP `graph_add_link`): `Orchid Room -[keeps]-> Hidden store`; `Hidden store -[located_in]-> Cabinet 9` (both created true).

Direct Graph RAG check:
- `graph_search` query "Where is the collection that the Orchid Room keeps?" `hops=1`: notes `Orchid Room` (distance 0), `Hidden store` (distance 1); paths `['Orchid Room -[keeps]-> Hidden store']`; **no Cabinet 9**.
- `hops=2`: notes add `Cabinet 9` (distance 2); `best_path = Orchid Room -[keeps]-> Hidden store -[located_in]-> Cabinet 9`; paths list has the 1-hop and 2-hop paths.
- `graph_get` entity `Cabinet 9`, `hops=2`: reverse paths `Cabinet 9 <-[located_in]- Hidden store` and `Cabinet 9 <-[located_in]- Hidden store <-[keeps]- Orchid Room`.

Model test (real `bubba-4b` in Mode A through llama-swap, client-side tools, thinking off, cache off, max_tokens 256, 3 runs, all kept; `logs\phase7-plan.txt` / `.json`):

| Run | Tool sequence | Calls | Rounds | Wall (s) | GPU peak (MiB) | RAM peak (GB) | Answer | Pass |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | `graph_search` | 1 | 2 | 2.17 | 5750 | 12.15 | Cabinet 9 on the west wall + full linked path | PASS |
| 2 | `graph_search` | 1 | 2 | 1.93 | 5746 | 12.41 | same | PASS |
| 3 | `graph_search` | 1 | 2 | 1.98 | 5746 | 12.41 | same | PASS |

Example answer: "The Orchid Room keeps the seed collection, which is located in the Hidden store, which is behind a locked door. The Hidden store is located in Cabinet 9, which is on the west wall." followed by "**Linked Path:** Orchid Room -[keeps]-> Hidden store -[located_in]-> Cabinet 9".

**Attach way:** client-side tools over `/v1/chat/completions` through llama-swap 8080; tool schemas from `GET http://127.0.0.1:8088/tools`; each tool call is a POST to `http://127.0.0.1:8088/tools/<name>`; result sent back as `role: "tool"`. **Tool-call count:** 1 per run (3 total), always `graph_search`.

**Attempt 1 (kept, `logs\phase7-plan-attempt1.txt` / `.json`):** all 3 runs passed path/tool checks but the answer was "…inside Cabinet 9" with no "west wall"; the check `answer_has_west` failed in all 3, so **0/3 runs passed**. Prompt changed from "give the answer in one short sentence" to "give a short answer from the note text for every note on the best_path, including the final note's location fact". Rerun passed 3/3. **Post-audit rerun** after the Graph RAG selection fix also passed 3/3 with the kept table numbers above; it reset the DB so it now holds 5 search rows.

## 5. Router test (real slot, Mode A)

| Tag | Rule | Mode | Address | Available | Slot label | Note |
| --- | --- | --- | --- | --- | --- | --- |
| `r03` (fixed prompt) | 3 | A | `http://127.0.0.1:8084` | true | chat | memory wins; graph object 8088 present |
| `p6-jspace` (`--flags jspace_tool`) | 3 | A | `http://127.0.0.1:8087` | true | chat | J-Space |
| `p7-graph` (`--flags graph_tool`) | 3 | A | `http://127.0.0.1:8088` | true | long_output | server rule 3 wins over slot label |
| `p7-precedence-memory-graph` (`--no-model`) | 3 | A | `http://127.0.0.1:8084` | true | not_called | both flags; memory wins |
| `p7-precedence-jspace-graph` (`--no-model`) | 3 | A | `http://127.0.0.1:8087` | true | not_called | both flags; J-Space wins |
| `p7-precedence-all-three` (`--no-model`) | 3 | A | `http://127.0.0.1:8084` | true | not_called | all flags; memory wins |

All 15 router checks true: rule 3 + Mode A for r03/p6/p7; addresses 8084/8087/8088; graph object on r03 and p7; memory and J-Space objects on p7; p7 targets `[bubba-4b, bubba-slot]`; precedence checks. `logs\phase7-router.txt`.

## 6. Memory recall and J-Space with graph live (Mode A, 10:44:21–10:45:01)

`scripts\phase7_recall.py` → `logs\phase7-recall.txt` / `.json`. Setup: llama-swap Mode A (`bubba-4b` load 5.286 s + `bubba-slot` 2.289 s; baseline 5719 MiB / 11.64 GB), graph service real config on 8088, J-Space service real config on 8087, memory service on 8084 against a temporary copy of `memory.db` under `memory\_phase7_recall\` (removed after).

- Graph start 0.519 s; GPU unchanged 5719 MiB; RAM 11.67 GB (+0.03 GB).
- 3 direct graph search cycles: 0.074 / 0.024 / 0.031 s, 200 each, two-hop path each.
- J-Space start 0.512 s; RAM 11.68 GB (+0.01 GB vs after graph); 3 direct cycles 0.048 / 0.049 / 0.049 s, 2 steps each.
- **4B J-Space task with graph live PASS:** workspace `ws-20261218-104434-d468`, 5 write-session tool calls (open, 3 steps, read), 1 read-back tool call in a fresh session, write 3.46 s, read-back 0.86 s, file saved on the local drive, answers "Final room: Oak Room. Total seats: 36." and "The final room is the Oak Room with a total of 36 seats."
- Memory service start 0.581 s; GPU pair loaded on GPU (Mode A free 6569 MiB ≥ 2400).
- **Recall 18/18 top-1, 18/18 top-3** (6 queries × 3 runs): first search 3.493 s (loads children); warm searches 0.350–0.442 s wall; in-service embed 8–28 ms (28 first), DB+graph 5.44–7.18 ms, rerank 67–95 ms. Device gpu.
- **4B memory tool regression PASS:** one `memory_search` call, final "The launch code is cedar-42.", 2.54 s, peak 7731 MiB / 15.09 GB.
- **Live DB unchanged:** SHA-256 before = after = `6356f90ec758a688c2517d890c98c5faeead7e5a677e60c8c5d04613f1451eac`, 434,176 bytes; temp copy/config removed.
- Combined Mode A peak (graph + J-Space + GPU memory pair + 4B memory tool): **7731 MiB / 15.10 GB** (budget section says peak_ram_gb 15.1; margins 3519 MiB to 11250, 4557 MiB card free, 4.10 GB RAM). Host RAM peak is higher than the Phase 6 recall peak of 13.88 GB; cause not isolated.

## 7. Modes A–D budgets with graph + J-Space + one memory search (10:45:55–10:47:29)

`scripts\phase7_modes.py` → `logs\phase7-modes.txt` / `.json`; swap log `logs\phase7-swap-modes.log`; temp memory copy `memory\_phase7_modes\` (removed; live DB unchanged). Each mode: load through llama-swap; measure baseline; start graph on 8088; 3 direct graph search cycles; start J-Space on 8087; 3 direct J-Space cycles; start memory service on temp config (normal GPU/CPU policy) and run one memory search (`What is the launch code?`), with graph and J-Space live; stop.

| Mode | Load to ready (s) | Baseline GPU / RAM | Graph delta GPU / RAM | J-Space delta GPU / RAM | Peak GPU | GPU margin mark / card | Peak RAM | RAM margin | Memory search | Pass |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 5.318 + 2.268 | 5719 MiB / 11.64 GB | 0 MiB / +0.03 GB | −1 (0) MiB / +0.02 GB | **7717 MiB** | 3533 to 11250 / 4571 | **13.68 GB** | 5.52 GB | gpu, 3.463 s, top-1 | PASS |
| B | 6.664 + 4.321 | 10690 MiB / 15.66 GB | 0 MiB / +0.03 GB | 0 MiB / +0.02 GB | **10879 MiB** | 371 to 11250 / 1409 | **17.68 GB** | 1.52 GB | cpu, 7.395 s, rerank 4454 ms, top-1 | PASS |
| C | 5.829 | 11339 MiB / 12.33 GB | 0 MiB / +0.01 GB | 0 MiB / +0.02 GB | **11527 MiB** | card total mark / 761 | **14.34 GB** | 4.86 GB | cpu, 7.882 s, rerank 4347 ms, ephemeral (pair unloaded after), top-1 | PASS |
| D | 4.827 + 2.287 | 10160 MiB / 11.40 GB | 0 MiB / +0.01 GB | 0 MiB / +0.02 GB | **10349 MiB** | 901 to 11250 / 1939 | **13.42 GB** | 5.78 GB | cpu, 7.155 s, rerank 3970 ms, top-1 | PASS |

- Graph cycles: 3 per mode, all HTTP 200 with the two-hop `best_path`; first call 0.099 s (A) / 0.272 s (B) / 0.290 s (C) / 0.293 s (D), warm 0.022–0.051 s.
- J-Space cycles: 3 per mode, all statuses `[200,200,200,200]`, 2 steps, 0.042–0.051 s.
- Service starts: graph 0.509–0.521 s; J-Space 0.511–0.525 s; memory service not separately timed in this script (started quickly; search includes child load).
- Mode C memory service policy: device cpu, ephemeral true; `after_request_unloaded` returned loaded `[]`, GPU 11339 MiB, RAM 12.38 GB after the request; peak 11527 MiB during the search (761 MiB card free).
- Mode B tightest RAM: peak 17.68 GB of 19.2 GB (1.52 GB left), GPU peak 10879 MiB (371 MiB under the 11250 mark; 1409 MiB free on the card).
- J-Space delta GPU in Mode A shows −1 MiB because the GPU reading moved 5719→5718 MiB between samples (desktop drift); treat as 0 MiB.
- Mode A budget here 7717 MiB / 13.68 GB vs recall script 7731 MiB / 15.10 GB; different test loads (18 recall searches + 4B tool turn) and host RAM drift.

## 8. FAILs, slow points, deviations

- **No final test FAIL.**
- **First smoke run:** one check failed because the intermediate note ("Seed archive") matched the query word "archive" so `hops=1` reached the answer; changed test notes (`Hidden store`) so hops=1 misses Cabinet 9; rerun PASS. The failed smoke log was overwritten by the rerun and is not kept as a separate file (this log is the record).
- **Plan attempt 1:** all 3 runs gave the path but none gave the leaf location fact "west wall"; **0/3 runs passed** the answer check. Tightened system prompt; rerun 3/3 PASS. Attempt 1 kept `logs\phase7-plan-attempt1.txt` / `.json`; router output `logs\phase7-router-attempt1.txt`.
- **Slow points:** Graph RAG is fast (warm 0.02–0.05 s; first 0.07–0.29 s). Model two-hop turn ~2.0 s (post-audit 1.93–2.17 s). CPU memory searches in B/C/D 7.2–7.9 s (memory pair policy, unchanged). Service start 0.51–0.54 s warm; first start after a DB reset took 1.01 s and 1.571 s.
- **Tight margins:** see mode table.
- **Deviations:** port 8088 + separate SQLite store (not 8084 memory graph tables); tool `graph_get` instead of `graph_lookup` to avoid a duplicate name with memory; precedence memory > J-Space > graph; recall/mode searches used a temp copy of `memory.db`.
- **Not measured:** model-driven graph add/link calls; graph tool chats in Modes B/C/D; larger graph scale; note update/delete; semantic embedding Graph RAG; no new llama.cpp bug pre-flight (engine/models unchanged).
- **Cleanup after the audit:** see section 10.

## 9. Evidence files

- Backup: `logs\phase7-backup.txt`; `backups\slot2\2026-12-18\`.
- Config: `config\graph.json`; `config\phase7-snapshots\{graph.json,llama-swap.yaml}`; `logs\phase7-config-gen.txt`; generated `config\llama-swap.yaml`.
- Smoke: `logs\phase7-smoke.txt` / `.json`; `logs\phase7-smoke-service.log`; `logs\phase7-smoke-service.stdout.log` (temp config/DB removed).
- Plan test: `logs\phase7-plan.txt` / `.json` (post-audit rerun; overwrote the first final pass file); attempt 1 `logs\phase7-plan-attempt1.txt` / `.json`; router `logs\phase7-router.txt`; attempt 1 router `logs\phase7-router-attempt1.txt`; logic regression `logs\phase7-graph-logic-check.txt` / `.json`.
- Recall: `logs\phase7-recall.txt` / `.json`; `logs\phase7-swap-recall.log`; `logs\phase7-recall-graph.stdout.log`; `logs\phase7-recall-jspace.stdout.log`; `logs\phase7-recall-memory.stdout.log`.
- Modes: `logs\phase7-modes.txt` / `.json`; `logs\phase7-swap-modes.log`; `logs\phase7-mode-*-graph.stdout.log`, `-jspace.stdout.log`, `-memory.stdout.log`.
- Service logs: `logs\phase7-graph-service.log`; `logs\phase7-graph-requests.jsonl`; smoke service log/stdout `logs\phase7-smoke-service.log`, `logs\phase7-smoke-service.stdout.log`.
- Clean stop: `logs\phase7-clean-stop.txt`.
- Data: `<project folder>\graph\graph.db` (3 notes, 2 links, 5 searches, 40,960 bytes); `<project folder>\jspace\` (44 workspace files, 23,904 bytes; 16 added in Phase 7).

## 10. Audit and fixes

Audit was run once after the build and vault update (read-only `freebuff-auditor`). Scores: SPEC 8/10, DESIGN 6/10, CORRECTNESS 7/10, QUALITY 6/10. Fixes applied:

- **Real behavior bug fixed in `scripts/graph_service.py`:** `best_path` now sorts by seed rank first, then path length (previously a lower-ranked seed's longer path could win); `_walk` adds every seed note to `notes` before `max_paths` stops path walking; `graph_get` records a measured `elapsed_ms` instead of 0.0; unused `secrets` import removed.
- **Regression test added:** `scripts/phase7_graph_logic_check.py` → **7/7 PASS** (`logs\phase7-graph-logic-check.txt` / `.json`): best_path from best seed Alpha (1 hop) over Gamma's 2-hop path; all seeds present in notes with `max_paths=1`; path cap holds; get elapsed_ms 0.11.
- **Cleanup:** `phase7_smoke.py` uses temporary data in the temp folder (`_phase7_smoke`, not inside the graph data folder); removed unused `GRAPH_QUESTION` in `phase7_recall.py` and junk `graph_delta_before_swap` in `phase7_plan.py`.
- **Reruns after the fixes:** smoke PASS 14/14 checks (health 0.54 s; GPU 486 MiB after stop); plan test with `--reset-db` PASS 3/3 with router 15/15 (2.17 / 1.93 / 1.98 s; GPU 5746–5750 MiB; RAM 12.15–12.41 GB; DB 3 notes, 2 links, 5 searches, 40,960 bytes after stop); clean stop PASS (GPU 564 MiB, RAM 6.81 GB, 0 llama processes, ports 8080–8088 free). Recall and mode budget checks were not rerun: the fixes change only multi-seed `best_path` order, seed hits when the path cap is hit, and `graph_get` timing; their single-seed two-hop cycles and recall results are unaffected by those paths.
- **Factual fixes:** router decision count corrected (107 = 89 from Phases 3–6 + 18 from three Phase 7 plan runs); backup slot2 snapshot wording corrected (Phase 3–5 only, no Phase 6 snapshot folder); attempt 1 worded as 0/3 runs passed (path shown, "west wall" missing in all 3); noted that the first failed smoke output was overwritten and not kept as a separate file.
- **Audit findings not changed (design debt, no behavior effect):** graph config parsing remains in three places (generator, service, router); `phase7_common.LocalService` duplicates `phase6_common.Service`; recall/modes scripts repeat temp-DB setup; some extra alias routes and fuzzy `graph_get` fallback are not all covered by smoke. These are recorded for later cleanup, not required for Phase 7 behaviour.
- **No second audit** was run (one audit pass per the ultra rule).

## 11. What Phase 8 (Website) needs

- Local website on `127.0.0.1` only (for example port **8089**, free after 8080 front, 8081–8083 models, 8084 memory, 8085/8086 memory children, 8087 J-Space, 8088 graph); code and data stay inside the folders from `config/paths.json`.
- Model state API: llama-swap `GET http://127.0.0.1:8080/v1/models` (status per model), `GET /running` (loaded models), `GET /health`.
- Service state: memory `GET :8084/health` and `/stats`; J-Space `GET :8087/health` and `/stats`; graph `GET :8088/health` and `/stats` (notes, links, searches, DB bytes, model weights none).
- Tool loop: client-side tools over `/v1/chat/completions` through 8080; `GET /tools` on each service for schemas; run calls against the service port; precedence memory > J-Space > graph if several flags; thinking off is fastest for tool calls.
- Start/stop scripts and config files: `config\memory.json`, `config\jspace.json`, `config\graph.json`; `scripts\memory_service.py`, `jspace_service.py`, `graph_service.py`; clean stop must unload models and stop services.
- Optional page section to show the graph proof: 3 notes and the two-hop path from `<project folder>\graph\graph.db` (read-only via graph `/stats` or `/tools/graph_get`).

## 12. What Phase 9 still needs (short list)

- Rerun all required benchmark rows and the llama.cpp bug pre-flight on the final build.
- Rerun Phase 7 graph plan test, router checks, recall regression, graph logic check and Modes A–D budgets on the final config; keep all runs.
- Graph gaps: model-driven `graph_add_note` / `graph_add_link`; graph tool chats in Modes B/C/D; larger note/link scale; note update/delete if wanted; semantic Graph RAG if wanted.
- Existing gaps: 4B/Ornith short-chat/code-task/tool-call rows at long context; Ornith 256k MTP (does not fit); Mode D with MTP; full 261k prompt with memory pair; memory tool chats in C/D; large retrieval set; open long-context 50 tok/s floor and 4B MTP decision; watch host RAM growth in long tool-chat runs.

## Links

- [[Phase 7 - Graph and Graph RAG]]
- [[Graph and Graph RAG]]
- [[Memory Overview]]
- [[J-Space]]
- [[Benchmarks]]
- [[Server and Ports]]
- [[Engine]]
- [[Phase 6 - Log]]
- [[Phase 6 - J-Space and Tools]]
- [[Open Decision - 32k MTP Trade-off and Plan Fixes]]
- [[Fresh Project - Stack]]
- [[Trainer Website]]
- [[Words List]]
- [[Index]]

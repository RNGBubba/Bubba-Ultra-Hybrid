# Graph and Graph RAG

Status: **done in Phase 7** (2026-12-18; machine log times 10:40–11:08, including the post-audit fixes and rerun). A new graph tool service runs on `127.0.0.1:8088` (`scripts/graph_service.py`, settings `config/graph.json`, SQLite database `<project folder>\graph\graph.db`). It adds no model weights. The plan test passed: 3 linked notes, a two-hop question answered by the real 4B model with the linked path shown, 3/3 runs, one tool call per run, attach way client-side tools. Evidence: `logs/phase7-*`. Details: [[Phase 7 - Log]], [[Phase 7 - Graph and Graph RAG]], [[Benchmarks]]. Phase 8 added a read-only graph explorer and graph tool chat in the local website ([[Trainer Website]]). **Phase 9 Part 2B (2026-12-20, final build b13435):** plan test 3/3 (fresh temp DB, 3 notes, 2 links, 1 `graph_search` per run, 2.03 / 1.99 / 1.99 s), router + precedence **20/20** (memory 8084 > J-Space 8087 > graph 8088, with and without the real slot model), pre-fix model-driven graph pick among 12 attached tools 3/3 (2.69 / 2.37 / 2.53 s), memory pick 3/3, J-Space tool pick 3/3 (saved-value check 0/3 FAIL kept); live graph DB unchanged (3 notes, 2 links, 21 searches, 40,960 bytes). Evidence: `logs/phase9-graph-plan.*`, `logs/phase9-graph-router.json`, `logs/phase9-graph-pick.*`. **J-Space fix and final retest (2026-12-20):** the graph service was not changed. First fix pass 17:10:56–17:19:12: graph 3/3 with `graph_get` (2.37 / 2.25 / 2.25 s), J-Space pick/saved-value 3/3; pick peak 7526 MiB / 11.84 GB; clean stop 17:19:12. After the audit replaced the write-schema example with neutral wording, the fix2 retest (17:42:50–17:48:19) had graph **3/3** with `graph_search` (2.54 / 2.40 / 2.40 s; answer gave Cabinet 9 on the west wall and linked facts 3/3), memory 3/3, J-Space pick/saved-value 3/3 with fresh workspaces; pick peak 7526 MiB / 11.86 GB; live graph DB unchanged; final clean stop PASS at 18:15:19. The plan/router tests were not rerun in either fix pass. Evidence: `logs/phase9-graph-pick-fix.*` (first pass) and `logs/phase9-graph-pick-fix2.*` (final); [[Phase 9 - Log]] sections 11.12–11.23.
Part: Graph. Folder: `50 Graph\`.

## What the graph is

A **knowledge graph** is a set of notes (nodes) joined by links (edges). Here a note has an id, a title, text and optional tags. A link joins a source note to a target note with a short relation word, for example `Orchid Room -[keeps]-> Hidden store`. **Graph RAG** is search that follows those links to gather context for the model. In this build Graph RAG has two steps: find seed notes by word overlap (no model, no GPU), then walk the links up to N hops and return the reached notes, the readable paths and a context block.

The graph service is separate from the memory service's internal graph. Memory keeps its own `graph_nodes` / `graph_edges` tables inside `<project folder>\memory\memory.db` for six-tier linking and `graph_lookup` (see [[Six Linked Tiers]]); the Phase 7 service keeps linked notes in its own database under `<project folder>\graph\`.

## Decision: port 8088 and a separate graph service (2026-12-18)

| Choice | What was decided | Why |
| --- | --- | --- |
| Port | **8088** on `127.0.0.1` only | Memory owns 8084 (children 8085/8086); J-Space owns 8087; the plan allows new tool ports 8087+. 8088 keeps each service independent and loopback-only. |
| Reuse memory DB or new store? | **New store** `<project folder>\graph\graph.db` | Memory's graph tables link its own six tiers (raw, episode, fact, chunk, entity, summary); they are not user-facing linked notes. Phase 7 needs linked notes, a readable two-hop path and data on `<project folder>\graph\`. A separate store leaves the live memory DB untouched (its SHA-256 stayed the same through Phase 7). |
| Model weights | **None** | The plan says graph adds no large weights. Graph search is lexical plus link walking; it does not call the memory pair. Measured cost: **0 MiB VRAM and +0.01–0.03 GB RAM**. |
| Storage | SQLite (`notes`, `links`, `searches`) on the local drive | One file, atomic commits, simple joins; small enough that one 3-note DB is 40,960 bytes. |
| Tool names | `graph_add_note`, `graph_add_link`, `graph_search`, `graph_get`, `graph_update_note`, `graph_update_link`, `graph_delete_note`, `graph_delete_link` (8 tools since fix pass 1) | Avoids a duplicate `graph_lookup` name with the memory service on 8084 in case a client attaches both tool lists. |
| Attach way | **Client-side tools** over `/v1/chat/completions` through llama-swap on 8080 | The plan's base way and the proven Phase 5/6 way. MCP stdio was not used. |
| Multi-flag priority | memory (8084) > J-Space (8087) > graph (8088) | Deterministic; keeps the Phase 6 rule that memory wins when tool flags overlap. |

## Config: `config\graph.json`

One settings file, like `config\memory.json` and `config\jspace.json`. `scripts/graph_service.py` reads it; `scripts/phase3_slot_config.py` validates it.

| Field | Value | Meaning |
| --- | --- | --- |
| `service.name` | `bubba-graph` | Service name in `/health` and `/stats`. |
| `service.host` | `127.0.0.1` | Loopback only. |
| `service.port` | `8088` | Tool-service port after memory 8084 and J-Space 8087. |
| `service.data_dir` | `<project folder>\graph` | Folder for the graph database. |
| `service.database` | `<project folder>\graph\graph.db` | SQLite database file. |
| `service.ram_limit_gb` | `19.2` | Project RAM limit (60% of 32 GB), shown in `/stats`. |
| `service.max_notes` / `max_links` | `2000` / `8000` | Hard caps. |
| `service.max_title_chars` / `max_text_chars` | `200` / `8000` | Input caps. |
| `service.default_hops` / `max_hops` | `2` / `3` | Default link walk depth and hard maximum. |
| `service.max_paths` | `40` | Maximum returned paths per request (stops dense-graph growth). |
| `service.max_search_seeds` | `5` | Maximum seed notes (request `k` defaults to 3). |
| `service.request_timeout_s` | `30` | HTTP handler socket timeout. |
| `service.log_file` | `<project folder>\logs\phase7-graph-service.log` | Service log lines. |
| `service.request_log` | `<project folder>\logs\phase7-graph-requests.jsonl` | One JSON line per HTTP request. |
| `tools` | `graph_add_note`, `graph_add_link`, `graph_search`, `graph_get`, `graph_update_note`, `graph_update_link`, `graph_delete_note`, `graph_delete_link` | Eight tools offered to the model. The first four are the Phase 7 tools; the four update and delete tools were added in fix pass 1 (2026-12-21). |

## Service: `scripts\graph_service.py`

Run:
```
python -B <project folder>\scripts\graph_service.py
```
Optional flags: `--config`, `--host`, `--port`, `--data-dir`, `--database`, `--log-file`. It binds `127.0.0.1:8088`, prints a one-line JSON start summary, and answers JSON.

### Tools and endpoints

`GET /tools` returns the cloud API vendor function schemas.

| Tool | HTTP endpoint | Input | Result |
| --- | --- | --- | --- |
| `graph_add_note` | `POST /tools/graph_add_note` | `{"title","text","tags"?}` | Creates a note; returns `id` (slug), note, database path. Rejects duplicate title (400). |
| `graph_add_link` | `POST /tools/graph_add_link` | `{"source","target","relation"}` (id or exact title) | Adds a typed link (deduplicated); returns edge and `display` path piece. Rejects self-link. |
| `graph_search` | `POST /tools/graph_search` | `{"query","hops"?,"k"?}` | Graph RAG: token seed search, link walk, reached notes, all paths, `best_path`, `context`. |
| `graph_get` | `POST /tools/graph_get` | `{"entity","hops"?}` | Look up a note by id/title (or partial title) and return its linked neighbourhood and paths. |
| `graph_update_note` | `POST /tools/graph_update_note` | `{"id","title"?,"text"?,"tags"?}` | Changes the given fields of one note and its `updated` time; returns the updated note. Rejects an unknown id (404) or a duplicate title (400). |
| `graph_update_link` | `POST /tools/graph_update_link` | `{"id","relation"?,"source"?,"target"?}` | Changes the given fields of one link; returns the updated link. Rejects an unknown id (404), a self-link or a duplicate edge (400). |
| `graph_delete_note` | `POST /tools/graph_delete_note` | `{"id"}` | Deletes one note and every link that touches it; the result reports `links_removed`. Unknown id gives 404. |
| `graph_delete_link` | `POST /tools/graph_delete_link` | `{"id"}` | Deletes one link by id. Unknown id gives 404. |

Aliases: `/graph/add_note`, `/graph/add_link`, `/graph/link`, `/graph/search`, `/graph/get`, `/graph/lookup`; short forms `/add_note`, `/add_link`, `/search`, `/lookup`. Admin: `GET /health`, `GET /stats` (and `/graph/stats`), `GET /` (`/docs`), `POST /admin/shutdown`.

### How Graph RAG works

1. **Tokenize and filter:** lowercase words; common question words are dropped. Query words are compared with note title (weight 3), tags (weight 2) and text (weight 1). Tokens of 4+ letters also match by prefix (for example `keep`/`keeps`).
2. **Seed selection:** top `k` scoring notes (default 3, max 5). If no note matches, return an empty result with a message.
3. **Link walk:** breadth-first walk from each seed up to `hops` links (default 2, max 3), in both directions. A forward step shows `A -[rel]-> B`; a reverse step shows `B <-[rel]- A` so the directed edge stays clear. Each path lists `nodes`, `titles`, `relations`, `edges`, `hops` and `display`. `max_paths` (40) caps the path list; every seed note is still returned even when the cap is reached (audit fix, 11:06).
4. **Return:** `seeds`, reached `notes` (with distance and via_graph), `paths`, `best_path` (the longest path from the best-ranked seed; seed rank is checked before path length — audit fix), and `context` (note texts, `Best path: ...`, then all linked paths). A row is added to `searches`; `graph_search` and `graph_get` both store a measured `elapsed_ms`.

### Storage

SQLite at `<project folder>\graph\graph.db` (WAL mode, foreign keys on):
- `notes(id PK, title UNIQUE NOCASE, text, tags JSON, created, updated)`
- `links(id PK, src FK, dst FK, relation, created, UNIQUE(src,dst,relation))`
- `searches(id PK, ts, kind, query, hops, seed_ids JSON, path_count, elapsed_ms)`

Writes are serialized by a lock in the service. Update and delete tools were added in fix pass 1: `graph_update_note`, `graph_update_link`, `graph_delete_note` and `graph_delete_link`. All eight tools and their input shapes are in the tools table above. The service tests passed 20/20 after the fix (evidence: `logs/phase9-graph-tools-test.json`).

## Wiring

- **Generator (`scripts\phase3_slot_config.py`):** reads `config\graph.json` via `load_graph()` and checks loopback host, the one shared port map in `scripts/service_guard.py` (graph port fixed at 8088; a non-standard port is rejected), positive limits, `default_hops <= max_hops <= 4`, paths relative to the root in `config/paths.json` (every path inside the root), and the required tools (the four original plus the four update/delete tools). Adds a `graph` summary object and header line; adds **0 llama-swap models or groups**. Regenerated: `config is valid: 7 model(s), 0 peer(s)` (2026-12-21; `logs/phase9-config-validate-test.json` 79/79 at fix pass 5, 73/73 at fix pass 4A, 61/61 at fix pass 2; earlier `logs/phase7-config-gen.txt`). Snapshots: `config\phase7-snapshots\`.
- **Router (`scripts\router.py`):** `load_graph_service()` reads `config\graph.json`; every decision includes `graph_service` beside `memory_service` and `jspace_service`. Rule 3 with `flags.graph_tool` sets top-level `address: http://127.0.0.1:8088`, `available: true`. Precedence: memory > J-Space > graph (documented in the reason line).
- **`available`** is config-based (true when the config reads and passes basic checks), not a live HTTP probe.

## Plan test and results (2026-12-18)

**Test notes** (added through the HTTP tool endpoints):
1. `Orchid Room` — "The Orchid Room keeps the seed collection." (tags room, collection)
2. `Hidden store` — "The hidden store is behind a locked door." (tags store)
3. `Cabinet 9` — "Cabinet 9 is on the west wall." (tags cabinet)

**Links:** `Orchid Room -[keeps]-> Hidden store`; `Hidden store -[located_in]-> Cabinet 9`.

**Question:** "Where is the collection that the Orchid Room keeps? Search the graph and show the linked path."
**Two-hop path:** `Orchid Room -[keeps]-> Hidden store -[located_in]-> Cabinet 9`.

Direct check: `graph_search` with `hops=1` returned only `Orchid Room` and `Hidden store`; with `hops=2` it returned `Cabinet 9` and `best_path = Orchid Room -[keeps]-> Hidden store -[located_in]-> Cabinet 9`. So the answer needs two links.

| Test | Result | Numbers | Evidence |
| --- | --- | --- | --- |
| Smoke (temp data dir under logs) | **PASS** after fixing test notes; rerun PASS after audit fixes | health 0.54 s; 3 notes, 2 links, 3 searches; duplicate 400; missing 404; self-link 400; DB on the local drive; shutdown exit 0; GPU 486 MiB after stop; failed first smoke output was overwritten (recorded in Phase 7 - Log) | `logs/phase7-smoke.txt` / `.json` |
| Config generator | **PASS** | valid 7 models, 0 peers; graph adds 0 models; `graph.json` sha256 `48d14fae…`; generated `llama-swap.yaml` sha256 `544bc449…` | `logs/phase7-config-gen.txt` |
| Router (real slot, Mode A) | **15/15 PASS** | r03 → 8084; p6-jspace → 8087; p7-graph → 8088; precedence: memory+graph → 8084, jspace+graph → 8087, all three → 8084; every decision has `graph_service` 8088/available true | `logs/phase7-router.txt`; `logs/router-decisions.jsonl` |
| Two-hop question through real 4B (Mode A, client-side tools) | **3/3 PASS** (post-audit rerun; also 3/3 before audit) | 1 `graph_search` call per run; 2 model rounds; wall 2.17 / 1.93 / 1.98 s; peaks 5746–5750 MiB GPU, RAM 12.15–12.41 GB; answer gave Cabinet 9 on the west wall and the full linked path; attach way client-side tools over `/v1/chat/completions` via llama-swap 8080 | `logs/phase7-plan.txt` / `.json`; attempt 1 kept in `logs/phase7-plan-attempt1.*` |
| Graph selection regression (audit fix) | **7/7 PASS** | best_path came from the best seed Alpha (1 hop) even when Gamma had a 2-hop path; all seeds stayed in `notes` with `max_paths=1`; path cap held; `graph_get` stored elapsed_ms 0.11 | `logs/phase7-graph-logic-check.txt` / `.json` |
| Direct graph service cycles | **PASS** | 3 cycles in recall test: 0.074 / 0.024 / 0.031 s; 3 cycles in each mode: first 0.099–0.293 s, warm 0.022–0.051 s; all returned the two-hop path | `logs/phase7-recall.*`, `logs/phase7-modes.*` |
| Memory recall with graph + J-Space live (Mode A, temp DB copy) | **PASS** | **18/18 top-1, 18/18 top-3**; warm 0.35–0.44 s (first 3.49 s incl. child load); 4B memory tool answered cedar-42 in 2.54 s; live memory DB SHA-256 unchanged | `logs/phase7-recall.txt` / `.json` |
| J-Space with graph live (Mode A, real 4B) | **PASS** | 3 direct cycles 0.048–0.049 s; 4B task: 5 write tool calls + 1 read-back call, write 3.46 s, read-back 0.86 s, saved file on the local drive, answers Oak Room / 36 seats | `logs/phase7-recall.*` |
| Modes A–D budgets with graph + J-Space + one memory search | **4/4 PASS** | Graph delta **0 MiB VRAM, +0.01–0.03 GB RAM**; peaks A 7717 MiB / 13.68 GB; B 10879 MiB / 17.68 GB; C 11527 MiB / 14.34 GB; D 10349 MiB / 13.42 GB | `logs/phase7-modes.txt` / `.json` |
| Clean stop | **PASS** | 0 `llama-swap`, 0 `llama-server`; no listeners 8080–8088; GPU 564 MiB; RAM 6.81 GB; graph DB 40,960 bytes (3 notes, 2 links, 5 searches); J-Space 44 files (23,904 bytes); memory DB unchanged (434,176 bytes) | `logs/phase7-clean-stop.txt` |
| Data on the local drive | **PASS** | `<project folder>\graph\graph.db`, 40,960 bytes after stop; `<project folder>\graph\` holds only `graph.db` | `logs/phase7-clean-stop.txt` |

Budget details (whole-GPU `nvidia-smi`; RAM from Windows; limit 19.2 GB):

| Mode | Baseline GPU / RAM | Graph start delta GPU / RAM | Peak GPU (with add-ons) | GPU margin to mark / card free | Peak RAM | RAM margin | Memory search beside graph + J-Space |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A | 5719 MiB / 11.64 GB | 0 MiB / +0.03 GB | **7717 MiB** | 3533 MiB to 11250 / 4571 | **13.68 GB** | 5.52 GB | gpu, 3.463 s, top-1 |
| B | 10690 MiB / 15.66 GB | 0 MiB / +0.03 GB | **10879 MiB** | 371 MiB to 11250 / 1409 | **17.68 GB** | 1.52 GB | cpu, 7.395 s, rerank 4454 ms, top-1 |
| C | 11339 MiB / 12.33 GB | 0 MiB / +0.01 GB | **11527 MiB** | card total mark / 761 | **14.34 GB** | 4.86 GB | cpu, 7.882 s, ephemeral (pair unloaded after), top-1 |
| D | 10160 MiB / 11.40 GB | 0 MiB / +0.01 GB | **10349 MiB** | 901 MiB to 11250 / 1939 | **13.42 GB** | 5.78 GB | cpu, 7.155 s, rerank 3970 ms, top-1 |

## Failures, slow points and limits (kept)

- **First plan test failed its answer check (0/3 runs).** All 3 runs answered with the right path and made one tool call, but all 3 answers omitted the leaf note fact "on the west wall". The system prompt was tightened to ask for the final note's location fact. Rerun: 3/3 PASS. Attempt 1 is kept in `logs/phase7-plan-attempt1.txt` / `.json`; the router output from it is in `logs/phase7-router-attempt1.txt`.
- **First smoke run failed one check** because the intermediate note ("Seed archive") itself matched the query word "archive", so the answer appeared at one hop. The test notes were renamed (`Hidden store`) so only the first note matches; rerun PASS. The failed smoke output was overwritten by the rerun, so no separate failure file is kept (this record and `Phase 7 - Log` note it).
- **No final test FAIL.** All plan, router, recall, J-Space and budget tests pass.
- **Slow points:** direct Graph RAG search is 0.02–0.05 s warm (0.07–0.29 s first call in a fresh service/mode); graph service start about 0.51–0.54 s warm (first start after a DB reset took 1.01–1.57 s). The model turn adds one 2-round tool chat (~2.0 s for the two-hop question). CPU memory searches beside B/C/D remain 7.2–7.9 s (memory pair policy, not the graph).
- **Tight spots (unchanged plan margins):** Mode B RAM peak 17.68 GB of 19.2 GB (1.52 GB left); Mode B GPU 10879 MiB (371 MiB under the 11250 MiB mark, 1409 MiB free on the card); Mode C 11527 MiB (761 MiB free on the card). Graph itself adds no VRAM and about 0.01–0.03 GB RAM.
- **Host RAM note:** the recall script peak was 15.10 GB (Mode A + graph + J-Space + GPU memory pair + 4B memory tool), higher than the Phase 6 recall peak of 13.88 GB; the mode script Mode A peak was 13.68 GB. Both are under 19.2 GB; the cause of the difference was not isolated.
- **Graph RAG is lexical, not embedding-based.** It finds notes by word overlap and follows links; it has no semantic embedding search, no reranker, and no answer generation inside the service. The model reads the returned context and paths.
- **Limits (Phase 7 record; note update/delete tools were added later in fix pass 1):** no auth; SQLite on a large hard disk drive; path cap 40 and max hops 3; tested with 3 notes only (scale untested at Phase 7); model-driven graph chats tested in Mode A only at Phase 7 (not in B/C/D); the 3-note graph add/link calls were direct HTTP, not model-driven add calls. The update and delete tools now exist (fix pass 1, 16/16 direct checks; see [[Phase 9 - Log]]).
- **No new llama.cpp bug pre-flight** in Phase 7 (no engine or model change).

## Phase 8 (Website) delivery (done — see [[Trainer Website]])

- The local site on `127.0.0.1:8089` shows the graph as a **read-only snapshot**: `GET /api/graph` on the website opens `<project folder>\graph\graph.db` with `mode=ro` and returns 3 notes, 2 links, DB bytes and the two-hop path `Orchid Room -[keeps]-> Hidden store -[located_in]-> Cabinet 9`. It adds no search rows. The page renders a 3-step trail and note cards.
- The website's **Graph** service panel shows online state, notes, links, searches, DB size, health latency, tool tags and path (`<project folder>\graph\graph.db · weights: none`).
- The website chat exposes the four graph tools through client-side tools via llama-swap 8080. Real `bubba-4b` in Mode A answered the two-hop question in the final live plan test (1 `graph_search`, 2 rounds, 2.049 s; loaded-desktop run 12:21 1.955 s; earlier quiet passes 1.712–1.912 s), and the browser Graph quick prompt returned the linked path (9.055 s including reloading the model after Unload; `graph_search` 1.05 s). Priority stays memory > J-Space > graph. Logic check 20/20 includes the graph path check.
- By the final Phase 8 clean stop (12:40:34) the graph DB held 3 notes, 2 links and **14 searches** (5 after Phase 7 + 9 from Phase 8: seven plan runs including one failed attempt and two browser graph chats; 40,960 bytes). The test scripts used the live graph DB for searches (only the memory DB was copied). See [[Phase 8 - Log]].

## Phase 9 Part 2B (2026-12-20, final build): plan, router, precedence and tool pick

Log times 16:41:50–16:45:19 (valid reruns; failed attempts kept, see [[Phase 9 - Log]] section 11). Final config unchanged. Mode A through llama-swap; graph service on 8088 with a fresh temporary DB `graph\_phase9_plan` for the plan test (removed after) and a temp copy of `graph.db` for the pick test; live graph DB hashed before and after.

| Check | Reading | Result |
| --- | --- | --- |
| Fresh temp DB build | 4 tools; 3 notes added (0.020, 0.040, 0.033 s): Orchid Room, Hidden store, Cabinet 9; 2 links added (`created: true`, 0.032 s each) | PASS |
| Direct Graph RAG | `hops=1`: notes Orchid Room, Hidden store (no Cabinet 9); `hops=2`: adds Cabinet 9; `best_path` = `Orchid Room -[keeps]-> Hidden store -[located_in]-> Cabinet 9` (exact) | PASS |
| Model two-hop chat (real `bubba-4b`, 3 runs) | 1 `graph_search` call per run; 2 rounds; wall 2.03 / 1.99 / 1.99 s; answers gave Cabinet 9 on the west wall and the full linked path; peak 5531 MiB / 9.55 GB | **3/3 PASS** |
| Router checks with the real slot model | **20/20**: r03 (`flags.memory_tool`) → 8084 (rule 3, slot `chat`); p6-jspace (`flags.jspace_tool`) → 8087 (`chat`); p7-graph (`flags.graph_tool`, Orchid Room text) → 8088 (`long_output`, server rule wins); all three service objects present in every decision | **20/20 PASS** |
| Tool precedence | memory + graph → 8084 ("memory wins"); J-Space + graph → 8087 ("J-Space wins"); all three → 8084 ("memory wins"); each run with no model and with the real slot (labels `hard_reasoning`, `light_code`, `long_output`) | **PASS both ways; memory > J-Space > graph** |
| Model-driven graph pick with 12 tools attached at once (graph + J-Space + memory) | Pre-fix: picked graph 3/3 (`graph_search` only, 2 rounds, 2.69 / 2.37 / 2.53 s), answer right; memory pick 3/3; J-Space picked its own tools 3/3 (saved-value check failed 0/3; fixed and retested PASS 3/3, see [[J-Space]] and fix note below) | **3/3 PASS (graph)** |
| Data / live DB | Plan data stayed on the local drive`graph\_phase9_plan` (removed after); live graph DB unchanged: 40,960 bytes, sha256 `03143c71…`, 3 notes, 2 links, 21 searches; live memory DB unchanged | PASS |
| Budget | Plan peaks 5531 MiB / 9.55 GB; pick peaks 7525 MiB / 12.12 GB (memory pair loaded on GPU in Mode A; 3725 under the 11250 mark, card free 4763; RAM 7.08 GB under the 19.2 GB limit) | PASS |

- **Tool-call reliability with multiple services at once:** all 12 tools (graph 4, J-Space 4, memory 4) were attached in one request; no name collision (`graph_get` vs memory tools). The model chose the right service and tool for the graph and memory tasks 3/3 and the J-Space tools 3/3.
- **Fix retest (2026-12-20 17:10:56–17:19:12):** graph service and live DB unchanged; 12-tool pick retest graph **3/3 PASS** (`graph_get` only, 2 rounds, 2.37 / 2.25 / 2.25 s; answer gave Cabinet 9 on the west wall and the linked facts 3/3), memory 3/3 (`memory_search`, 5.65 / 2.85 / 2.94 s, `cedar-42`), J-Space **3/3 PASS** with saved-value 3/3 and 3 fresh workspaces; pick peak 7526 MiB / 11.84 GB; live memory and graph DBs unchanged. Plan/router checks were not rerun in the fix pass (graph service unchanged). Evidence: `logs\phase9-graph-pick-fix.*`, `logs\phase9-run-graph-pick-fix.out`, `logs\phase9-graph-pick-fix-*.stdout.log`; [[Phase 9 - Log]] sections 11.12–11.17, [[Benchmarks]] sections 18–22.
- **Final fix2 retest (2026-12-20 17:42:50–17:48:19):** after the audit fix (neutral write schema), graph service and live DB unchanged; 12-tool pick graph **3/3 PASS** (`graph_search` only, 2 rounds, 2.54 / 2.40 / 2.40 s; answer gave Cabinet 9 on the west wall and linked facts 3/3), memory 3/3 (`memory_search`, 5.71 / 3.63 / 3.67 s, `cedar-42`), J-Space **3/3 PASS** with saved-value 3/3 and 3 fresh workspaces; pick peak 7526 MiB / 11.86 GB; live memory and graph DBs unchanged; final clean stop PASS at 18:15:19. Plan/router checks were not rerun (graph service unchanged). Evidence: `logs\phase9-graph-pick-fix2.*`, `logs\phase9-run-graph-pick-fix2.out`, `logs\phase9-graph-pick-fix2-*.stdout.log`; [[Phase 9 - Log]] sections 11.18–11.23, [[Benchmarks]] section 23.
- Evidence: `logs\phase9-graph-plan.txt` / `.json`, `logs\phase9-graph-router.json`, `logs\phase9-graph-pick.txt` / `.json`, `logs\phase9-graph-pick-fix.txt` / `.json`, `logs\phase9-run-graph-plan.out`, `logs\phase9-run-graph-pick.out`, `logs\phase9-run-graph-pick-fix.out`, `logs\phase9-graph-plan-requests.jsonl`, `logs\phase9-graph-pick-requests.jsonl`, `logs\phase9-graph-router-attempt1-tagbug.json`, `logs\phase9-graph-plan-attempt1-tagbug.*`, `logs\phase9-graph-pick-attempt1-workspacereuse.*`; full tables in [[Phase 9 - Log]] section 11 and [[Benchmarks]] sections 14–15 and 18–22.

## Gap list: Phase 9 status (complete 2026-12-20)

- **Done:** Phase 9 Part 1 (2026-12-19) closed the speed-row and pre-flight gaps; Part 2A (2026-12-20) closed the memory items and ran the graph live beside recall (3/3 two-hop cycles, 0.022–0.038 s); Part 2B (2026-12-20) closed the graph plan rerun, router + precedence checks 20/20, and the 12-tool pick check.
- **Part 3 done (2026-12-20):** Modes A–D budgets in one pass (A, C, D PASS; B FAIL on the 11250 MiB GPU mark by 106 MiB, RAM PASS), website live tests 25/25 PASS, live browser checks PASS (including the graph tool chats on the website, 6/6), audit and clean stop PASS; see [[Phase 9 - Log]] section 12.
- **Done since Part 2B:** graph tool chats in Modes B/C/D (Part 2B 9/9; website Part 3 6/6) and note/link update and delete tools (20/20, 2026-12-21; 16 original checks plus 4 hops/k type checks; [[Decision - Paths and Setup]]). **Still not tested (optional graph extras):** model-driven graph `graph_add_note` / `graph_add_link` calls; a larger note/link scale test; optional semantic Graph RAG (not part of the plan's minimum).
- **Open decisions / watch items:** long-context 50 tok/s floor (plan §10) and 4B MTP trade-off ([[Open Decision - 32k MTP Trade-off and Plan Fixes]]); host RAM growth in long Mode A tool-chat runs (15.41 GB peak in the Part 2B J-Space matrix, 3.79 GB under the 19.2 GB limit).

## Earlier state (kept for history)

- **Phase 5** built the memory service's unified graph (`graph_nodes`, `graph_edges`) and one-hop Graph RAG in `memory_search`; `POST /tools/graph_lookup` on 8084 follows edges up to N hops. Recall test: 44 nodes / 81 edges for 6 facts (`logs\phase5-recall.txt`). See [[Memory Overview]], [[Six Linked Tiers]].
- **Phase 6** left the decision to Phase 7: reuse the memory DB graph tables and `graph_lookup` on 8084, or build a fuller graph service for linked notes on port 8088. Phase 7 chose the separate service on 8088; see the decision table above and [[Phase 6 - Log]].

## Fix pass 1 (2026-12-21): paths, guard and update/delete tools

No model was loaded. `config/graph.json` paths are relative to the root in `config/paths.json`; the service checks every path is inside the root. Requests go through `scripts/service_guard.py`: wrong Host 403, Origin other than the website on 8089 403, POST without `Content-Type: application/json` 415, body cap 2,000,000 bytes. New tools (also in `config/graph.json`, `DEFAULT_TOOLS`, generator checks, router graph tool list and `GET /tools`): `graph_update_note` (`{"id", "title"?, "text"?, "tags"?}`), `graph_update_link` (`{"id", "relation"?, "source"?, "target"?}`), `graph_delete_note` (`{"id"}`, removes links that touch the note, reports `links_removed`), `graph_delete_link` (`{"id"}`). Missing note or link returns 404; duplicate title or duplicate link returns 400. Test on a temp copy of `graph.db` on a per-run loopback port: add notes/link, update note and link, read back, update missing 404, delete link, delete note and its link, delete missing 404, row gone; live graph DB unchanged (`logs\phase9-graph-tools-test.json`, PASS 20/20; guard test PASS 43/43, 2026-12-21). The graph service clamps `hops` to its `max_hops` (default 2, max 3) and rejects hops under 1, booleans, strings and other non-integers; fix pass 6 applies the same strict check to `k` and adds 4 HTTP 400 checks. Still open: model-driven calls of the new tools. See [[Decision - Paths and Setup]], [[Phase 9 - Log]].

## Fix pass 7 (2026-12-21): rejected POST body drain and read-only helper opens

No model was loaded. The graph service drains up to 64 KB of a POST body before replying 403 (bad Host or Origin) or 415 (wrong Content-Type), so an unread body cannot make Windows abort the client connection. The guard test repeats that POST shape 400 times across J-Space, graph and memory (`reject_post_large_body_no_abort`, 48/48 at fix pass 7). The clean-stop helpers now read the live graph and memory DBs with `mode=ro&immutable=1` (no `-wal`/`-shm` sidecars); the stop suite adds `clean_stop_helpers_immutable_read_only` (28/28 at fix pass 7). Graph tools suite count is unchanged at 20/20. See [[Phase 9 - Log]] section 26.

## Fix pass 8 (2026-12-21): all-or-nothing prune and failed-run copies

No model was loaded. The guard suite is 49/49 at fix pass 8 with `jspace_overcap_refusal_deletes_nothing`; the graph tools suite stays 20/20 and the stop suite stays 28/28. Every failed suite run keeps a `.fail` copy and a traceback (a real Python traceback for an exception, a failed-check summary otherwise); the vault check gets drift floors and a 10% drop limit. See [[Phase 9 - Log]] section 27.

## Fix pass 9 (2026-12-21): 1 MB drain, clean close and atomic J-Space prune

No model was loaded. The graph service now drains up to 1 MB (1,048,576 bytes) of a rejected POST body before replying 403/413/415, including `Transfer-Encoding: chunked` bodies, and then closes the connection cleanly (`sg.close_after_reply`); the 413 body-over-cap path drains first too. The guard suite adds checks at 70 KB, 1 MB, chunked (~1.12 MB) and a 2.1 MB body that gets 413 (guard 62/62, 2026-12-21). A check-only failure now stores `failure_summary` (not a fake `traceback`); `run_guarded` catches `SystemExit` with its exit code and a real traceback; `.fail` copies get a counter; `.txt` logs get plain text. Graph tools suite stays 20/20. See [[Phase 9 - Log]] section 28.

## Fix pass 10 (2026-12-21): chunked accepted bodies, longer drain, Ctrl+C copies

No model was loaded. The graph service now decodes a `Transfer-Encoding: chunked` POST body on an accepted request under the same 2,000,000 byte cap (a small chunked body is parsed; an over-cap chunked body gets 413). Rejected 403/413/415 replies send `Connection: close`, and `sg.close_after_reply` discards the rest of the body for up to 5 s and at most 16 MB, so a slow overflow client still reads the reply and no worker can hang. `run_guarded` catches `KeyboardInterrupt` with a real traceback, a `.fail` copy and exit code 130, and a failure result without details keeps the previous run's details. The graph tools suite stays 20/20; the guard suite is 74/74. See [[Phase 9 - Log]] section 29.

## Fix pass 11 (2026-12-21): shared guard hardening

No model was loaded. The graph service uses the shared request guard, so it picks up the fix pass 11 changes: an over-cap `Content-Length` or chunk size is refused before the body is read (a header-only over-cap POST gets 413 at once), an incomplete or malformed chunked body gets 400 with `Connection: close`, and `run_guarded` always keeps the `.fail` copy and exits 130 on Ctrl+C even when error text or traceback formatting fails. Test ports now come from an OS-assigned seed held by an exclusive claim file (a small lock file under `tmp/_test_port_claims` with the owner process ID and a token), so two suite copies cannot collide; a stale claim is reclaimed only when its owner is gone. The graph tools suite stays 20/20 and the guard suite is 81/81. See [[Phase 9 - Log]] section 30.

## Links

- [[Phase 7 - Log]]
- [[Phase 7 - Graph and Graph RAG]]
- [[Phase 8 - Log]]
- [[Phase 9 - Log]]
- [[Trainer Website]]
- [[Memory Overview]]
- [[Six Linked Tiers]]
- [[J-Space]]
- [[Server and Ports]]
- [[Engine]]
- [[Benchmarks]]
- [[Phase 6 - Log]]
- [[Phase 6 - J-Space and Tools]]
- [[Open Decision - 32k MTP Trade-off and Plan Fixes]]
- [[Fresh Project - Stack]]
- [[Trainer Website]]
- [[Words List]]
- [[Graph Data Model and Tools]]
- [[Graph RAG Algorithm]]
- [[Graph Tests and Explorer]]
- [[Index]]

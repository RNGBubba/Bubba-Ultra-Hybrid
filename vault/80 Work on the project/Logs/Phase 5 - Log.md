# Phase 5 - Log

Status: done (2026-12-18 vault date; machine log times 2026-12-17 21:26–21:28 for the gate and backup, 2026-12-18 09:39–09:51 for the service build tests and clean stop). Phase 5 of GamePlan draft 4: Memory.
Folder: `80 Work on the project\Logs\`. Phase note: [[Phase 5 - Memory Gate and Service]].

## 1. What the plan asked and what happened

The plan (`<project folder>\GamePlan\01-gameplan.md` §7 Phase 5) says: memory service runs with tools; six tiers plus unified graph and Graph RAG; Bubba Embed 0.6B + Bubba Rerank 0.6B load via llama.cpp `--embedding` and `--rerank`; **real load test confirms the budget first**; recall test passes before any tuning; record embedding speed; data file on the local drive. The gate is a hard stop: if the pair does not fit, stop and report before building.

Order followed:
1. **Backup** (2026-12-17 21:26:30 machine clock): `backups\slot5\2026-12-18\` holds the pre-Phase-5 vault (34 files), the pre-Phase-5 `config\` folder (14 files) and `backups-README.md`; 473 KB; log `logs\phase5-backup.txt`. No restore was needed. `backups\README.md` updated in this pass.
2. **Gate test first** (`scripts\phase5_pair_bench.py`, 21:27:36–21:28:42): embed and rerank alone and together, GPU and CPU, ctx 4096, `q8_0` KV, `-fa on`, 3 runs each, all kept. Result: **PASS for Mode A**.
3. **Then the build** (after the pause, resumed): `config\memory.json`, generator extension, router rules 3/6, `scripts\memory_service.py`, test scripts.
4. **Tests** (09:39–09:50): smoke, recall, router, Mode A + 4B tool path, Mode B Ornith tool path, Mode D 256k budget, Mode C on-demand pair.
5. **Clean stop and vault update** (09:51 onward).

## 2. Gate numbers (kept as the record)

Script `scripts\phase5_pair_bench.py`; evidence `logs\phase5-pair-bench.txt` / `.json`, server logs `logs\phase5-server-pair-*.log`, responses `logs\bench-responses\phase5-pair-*.json`. Build b13435 (0c93da0d7), RTX 3060 12 GB, ctx 4096, `q8_0` KV, `-fa on`, 3 runs each. Whole GPU includes desktop apps (about 500–670 MiB in this run); RAM limit 19.2 GB.

| Point | Load (s) | GPU after load (MiB) | RAM after (GB) | GPU max (MiB) | RAM max (GB) | tok/s runs 1/2/3 | Mean tok/s |
| --- | --- | --- | --- | --- | --- | --- | --- |
| GPU embed alone | 1.361 | 1522 (before 525) | 9.52 (before 8.46) | 1627 | 9.55 | 2169.49 / 3047.62 / 7529.41 | 4248.84 |
| GPU rerank alone | 1.320 | 1521 (before 626) | 9.52 (before 8.45) | 1646 | 9.56 | 8352.94 / 10518.52 / 7573.33 | 8814.93 |
| GPU pair | 1.411 + 1.389 | 2623 (before 673) | 10.55 (before 8.49) | 2626 | 10.56 | embed 2370.37 / 2844.44 / 3121.95; rerank 6454.55 / 7780.82 / 7573.33 | embed 2778.92; rerank 7269.57 |
| CPU embed alone | 1.051 | 643 (before 549) | 9.54 (before 8.48) | 643 | 9.56 | 234.0 / 231.05 / 147.3 | 204.12 |
| CPU rerank alone | 1.055 | 643 (before 549) | 9.55 (before 8.48) | 641 | 9.60 | 189.78 / 193.79 / 228.2 | 203.92 |
| CPU pair | 1.031 + 1.071 | 738 (before 552) | 10.53 (before 8.50) | 738 | 10.57 | embed 234.0 / 233.15 / 154.78; rerank 223.18 / 229.77 / 223.01 | embed 207.31; rerank 225.32 |

- Embed input 128 tokens, dim 1024; rerank 6 docs, 568 tokens; top document index 2 in all 3 runs.
- **GPU pair delta:** +1950 MiB GPU (2623 vs 673), +2.06 GB RAM (10.55 vs 8.49).
- **CPU pair delta:** +2.03 GB RAM after pair load (10.53 vs 8.50; peak 10.57 = +2.07), +186 MiB GPU total (738 vs 552; ~93 MiB per child from the CUDA runtime).
- After each point both children stopped; final state 0 processes, GPU 638 MiB, RAM 8.53 GB.
- Gate verdict: Mode A whole GPU 5810 MiB (Phase 4 final) + ~1950 = ~7760 MiB < 11250 mark → **PASS**. Mode B final 10733 MiB (1555 free) and Mode C 11339 MiB (949 free) have less than 1950 MiB free → the pair does not fit on the GPU there. Mode A got GPU; D/B/C got CPU/RAM; Mode C unloads after each request.
- Full table and notes: [[Embedding and Reranker]], [[Benchmarks]].

## 3. What was built

- **`config\memory.json`:** service block (name `bubba-memory`, host 127.0.0.1, port 8084, data dir `<project folder>\memory`, database `<project folder>\memory\memory.db`, `ram_limit_gb` 19.2, `gpu_min_free_mib` 2400, `cpu_pair_reserve_gb` 2.4, `ram_safety_gb` 0.3, `idle_unload_seconds` 120, `request_timeout_s` 180, `ephemeral_modes` `["bubba-9b-long"]`, `gpu_tight_modes` `["bubba-9b", "bubba-9b-long", "bubba-4b-256k", "bubba-4b-coding"]`, `monitor_poll_s` 0.5, retrieval `candidate_k` 12 / `top_k` 5 / `graph_hops` 1 / `chunk_chars` 800) and model blocks for embed (port 8085, `--embedding`, alias `bubba-embed`) and rerank (port 8086, `--rerank`, alias `bubba-rerank`) with shared flags `--ctx-size 4096 -lv 4 -ctk q8_0 -ctv q8_0 -fa on`, GPU flags `--n-gpu-layers 99`, CPU flags `--device none --n-gpu-layers 0`.
- **Generator (`scripts\phase3_slot_config.py`):** now also reads `config\memory.json`, checks fields, model files and port collisions, prints a memory section, writes the memory lines into the `config\llama-swap.yaml` header, keeps memory models out of groups. Rerun: `config is valid: 7 model(s), 0 peer(s)` (`logs\phase5-config-gen.txt`). Snapshots `config\phase5-snapshots\memory.json` and `llama-swap.yaml`.
- **Service (`scripts\memory_service.py`):** HTTP server on 8084; SQLite tables `raw`, `episodes`, `facts`, `chunks`, `entities`, `summaries`, `graph_nodes`, `graph_edges`, `searches`, `tier_info`; tools `memory_save`, `memory_search`, `memory_get`, `graph_lookup` (`GET /tools` returns their the cloud API vendor schemas); admin `/admin/unload`, `/admin/shutdown`; `/health`, `/stats`; aliases `/memory/*`, `/save`, `/search`, `/graph/lookup`. It starts and stops the two child `llama-server` processes itself, selects GPU or CPU/RAM per request from live free VRAM and used RAM, runs both on CPU when RAM allows, one at a time when not, unloads after each request in ephemeral modes (Mode C), and has a monitor thread (0.5 s) that unloads GPU children when a tight mode starts or free VRAM drops, plus idle unload after 120 s.
- **Router (`scripts\router.py`):** `load_memory_service()` reads `config\memory.json`; every decision includes `memory_service` (`name`, `address`, `health`, `available: true`, `tools`); rules 3 and 6 set top-level `address: "http://127.0.0.1:8084"` and `available: true`; rule reasons mention the service.
- **Tests:** `scripts\phase5_smoke.py`, `scripts\phase5_memory_tests.py` (sections `recall`, `mode_a`, `mode_b`, `mode_d`, `mode_c`), `scripts\phase5_clean_stop.py`.
- **Data:** `<project folder>\memory\memory.db` (SQLite, WAL) created by the service during the recall test; the smoke test used a temporary DB and was removed.

## 4. Test results

### 4.1 Smoke test and bug fixes

First smoke run failed: `embed llama-server exited code=1: error: invalid argument: --ctx-size 4096`. Cause: `common_flags` strings with spaces were passed as one argv item. Fixed with `shlex.split` in `_model_flags`; also added the `memory_get` tool schema. Other fixes before/after the run: request log elapsed time (was recorded after the response was sent), DB connections closed after use, `loaded_phases` added so sequential CPU does not show a misleading union, swap-probe timeout shortened 0.8 → 0.3 s after the recall test (when llama-swap is off the probe waits for the timeout; that added ~0.9 s to recall requests with the old value). Second smoke run: all endpoints HTTP 200, save loaded embed on GPU, search returned the right fact with rerank 0.9996, stats showed 1 raw / 2 facts / 2 chunks / 2 entities / 1 summary / 9 graph nodes / 21 graph edges, shutdown exit code 0, 0 `llama-server`. Evidence `logs\phase5-smoke.txt`.

### 4.2 Recall test (before tuning) — PASS

`scripts\phase5_memory_tests.py recall`, service only (no llama-swap), database fresh. Six planted facts in two sessions (launch code cedar-42; mrbubba's lab key in the blue drawer; backup generator Sunday 06:00; Project Nightingale port 8443; spare GPU RTX 3060 in the server rack; RTX 3060 sends heat readings to the monitoring station), with explicit entities and triples for graph links. Six queries × 3 runs, all kept.

- **18/18 top-1 hits, 18/18 in top 3.** Ranks: all 18 rank 1.
- Six tiers after saves: raw 6, episodes 6, facts 6, chunks 6, entities 14, summaries 6; graph 44 nodes, 81 edges. After the 18 searches: episodes 24 (6 save + 18 search), searches 18; the rest unchanged (`logs\phase5-recall.json` `stats` and `stats_after`).
- `graph_lookup("mrbubba", 2)`: 8 nodes, 16 edges, 7 paths, 1 fact. `graph_lookup("RTX 3060", 2)`: 16 nodes, 10 paths, 2 facts.
- Timings: saves 2.49 s first (loads embed 1.4 s) then 1.03–1.08 s each; searches 1.18–2.65 s wall. In-service `timings_ms`: embed 9–71 ms (one 48/61/71), db+graph 4.4–5.1 ms, rerank 60–247 ms, total 1056–2582 ms (includes the 0.8 s swap-probe timeout; see 4.1). GPU 2486–2501 MiB used in warm searches (first search 1487 MiB at policy check before the reranker loaded), idle 490 MiB; RAM max 8.58 GB. Device gpu, keep_both True.
- All 39 searches from later tests are in the `searches` table; after all tests DB 434,176 bytes with raw 8, episodes 47, facts 8, chunks 8, entities 14, summaries 8, graph nodes 54, graph edges 95.

### 4.3 Router rules 3 and 6 (real slot, Mode A) — PASS

`scripts\router.py --prompt-file config\router-fixed-prompts.json --tag r03` and `--tag x02`, run while Mode A was loaded (slot server on 8082):

| Tag | Rule | Mode | Address | Available | Targets | Slot label | Time |
| --- | --- | --- | --- | --- | --- | --- | --- |
| r03 ("Save this fact to memory: my favourite tea is green tea.", memory_tool flag) | 3 | A | `http://127.0.0.1:8084` | true | `[bubba-4b, bubba-slot]` | chat | 2026-12-18 09:45:20 |
| x02 (hard math puzzle) | 6 | A | `http://127.0.0.1:8084` | true | `[bubba-4b, bubba-slot]` | hard_reasoning | 2026-12-18 09:45:20 |

Decisions appended to `logs\router-decisions.jsonl`; full JSON in `logs\phase5-mode-a.json`. The rest of the fixed suite was not rerun in Phase 5 (Phase 4 suite passed; Phase 9 reruns).

### 4.4 Mode A + GPU pair — PASS

Through llama-swap on 8080 (`logs\phase5-swap-mode-a.log`), warm `bubba-4b` and `bubba-slot`:

- Baseline Mode A: 5688 MiB whole GPU, RAM 11.60 GB, running `[bubba-4b, bubba-slot]`.
- Service started (0.5 s); first search loaded embed (GPU) then rerank (GPU) in 3.32 s wall; pair loaded state 7690 MiB whole GPU, RAM 13.69 GB (+2002 MiB, +2.09 GB).
- 9 searches (3 queries × 3 runs: launch code, Nightingale port, RTX 3060 link): 9/9 top-1. Warm searches 0.38–0.45 s wall; in-service total 255–320 ms (embed 9–27 ms, db 4.3–4.9 ms, rerank 64–77 ms). Device gpu, keep_both True, ephemeral False.
- Peaks during searches/tools: GPU 7690 MiB, RAM 13.94 GB. 4598 MiB free of 12288 at rest.
- **4B memory tool path (client-side tools, thinking off, real model `bubba-4b`):**
  - Session A messages: system prompt with memory tools + user "Remember this fact for later: the greenhouse door code is maple-77." → model called `memory_save` with `{"text": "the greenhouse door code is maple-77", "session": "tool-4b-save"}`; tool ran HTTP 200; final reply "Got it. I've saved the fact that the greenhouse door code is maple-77." Round time 1.56 s, 2 model requests.
  - Session B (new conversation, only the new user message): "What is the greenhouse door code? Search your memory and answer." → model called `memory_search` with `{"query": "greenhouse door code", "session": "tool-4b-search"}`; top results `the greenhouse door code is maple-77`, `The launch code is cedar-42.`, `Project Nightingale uses port 8443…`; final reply "The greenhouse door code is maple-77." Round time 1.75 s. `save_called` true, `search_called` true, `answer_has_code` true → **PASS**.

### 4.5 Mode B (Ornith) tool path — PASS (CPU/RAM policy)

Through llama-swap, warm `bubba-9b` (32k, MTP on) then `bubba-4b-coding` (`logs\phase5-swap-mode-b.log`):

- Baseline Mode B: 10633 MiB whole GPU (free 1655), RAM 15.73 GB (today's idle RAM was lower than Phase 4's: 6.5 vs 8.5 GB), running `[bubba-4b-coding, bubba-9b]`.
- Direct search: device cpu (free 1655 < 2400), keep_both True (15.73 + 2.4 ≤ 18.9), elapsed 7.54 s wall, embed 143 ms, rerank 4274 ms; peaks GPU 10833 MiB, RAM 17.72 GB; pair stayed loaded.
- **Ornith tool path (model `bubba-9b`, same tools, thinking off):**
  - Session A: "Remember this fact for later: the observatory door code is birch-31." → `memory_save` with the exact sentence; tool ran on cpu; `after_request_unloaded` true (at that moment live RAM pushed keep_both to False, so the pair unloaded after the save); final reply "Got it! I've saved the observatory door code (birch-31) to your memory for later." 3.12 s, peak RAM 17.97 GB.
  - Session B new conversation: "What is the observatory door code? Search your memory and answer." → `memory_search` query "observatory door code"; top results birch-31 sentence, maple-77, cedar-42; final reply "The observatory door code is **birch-31**." 9.44 s, 21 sampler samples, peak GPU 10910 MiB, RAM 18.00 GB; `after_request_unloaded` false (pair kept this time). **PASS.**
- After tools: pair resident on CPU (embed load 1.08 s, rerank load 1.397 s), RAM 17.98 GB, GPU 10878 MiB.

### 4.6 Mode D (256k) + CPU/RAM pair budget — PASS

Through llama-swap, warm `bubba-4b-256k` then `bubba-slot-256k` (`logs\phase5-swap-mode-d.log`):

- Baseline Mode D: 10157 MiB whole GPU (free 2131), RAM 11.31 GB, running `[bubba-4b-256k, bubba-slot-256k]`.
- Search: device cpu (free 2131 < 2400), keep_both True, pair resident and not unloaded. 3 runs of "What is the launch code?" plus 2 more queries: **5/5 top-1**.
- Wall 7.09 / 3.96 / 4.84 / 5.08 / 4.44 s (run 1 includes embed + rerank load 1.095 + 1.042 s); rerank 3.58–4.42 s; embed 45–67 ms; db+graph 6.0–6.3 ms.
- **Peaks: GPU 10337 MiB (913 under the 11250 mark); RAM 13.32 GB in the search samples, 13.40 GB after all with both pair servers loaded (under 19.2 GB by 5.8 GB).** After all: 10332 MiB / 13.40 GB; pair loaded on CPU.
- Short chat on `bubba-4b-256k` with the pair loaded: HTTP 200, 0.345 s, content "ready".
- Budget check: gpu_ok true, ram_ok true.

### 4.7 Mode C + on-demand pair — PASS (pair never kept resident)

Through llama-swap (`logs\phase5-swap-mode-c.log`):

- **Transition test:** Mode A + GPU pair loaded through the service (7726 MiB, RAM 13.60 GB) → request `bubba-9b-long` (262144 ctx). Ornith ready in 5.665 s; sampler peak 11317 MiB; after swap only `bubba-9b-long` running, `memory_loaded` `{}` (the monitor unloaded the GPU pair), listeners only 8084. No OOM.
- Mode C baseline: 11344 MiB whole GPU (944 free), RAM 12.30 GB.
- 3 searches ("What is the launch code?" × 3): **3/3 top-1**. Device cpu; `ephemeral` true; `after_request_unloaded` true every time; after each run `memory_loaded` `{}`, listeners only 8084, 1 `llama-server` (Ornith); GPU back to 11326–11327 MiB and RAM 12.29–12.35 GB in every gap.
- Wall 8.24 / 7.54 / 8.49 s; embed 50–64 ms; rerank 3.99–4.33 s.
- Peaks during searches: **GPU 11526 MiB** (762 free of 12288), **RAM 14.30 GB**.
- Short chat on `bubba-9b-long` after the memory requests: HTTP 200, 0.392 s, "Ready."
- Summary: unloaded_after_every_request true; gpu_ok true (≤ 12288); ram_ok true (≤ 19.2); top1_hits 3.

### 4.8 Sequential CPU branch (one child at a time) — PASS

`scripts\phase5_memory_tests.py seq_cpu` (2026-12-18 10:05:21–10:05:40), run after the audit to exercise the "one at a time" CPU path. Temporary config (in `logs\` during the run, removed after): `gpu_min_free_mib` 999999 (force CPU) and `ram_limit_gb` 1.0 (force `keep_both` False); temporary DB under `memory\_seq`, removed after; the test did not use or change the default `config\memory.json` or the real DB. No llama-swap; GPU idle about 486 MiB.

- Save: device cpu, keep_both False, `loaded_phases` `{"embed": {"embed": "cpu"}}` (embed only), embed 57.11 ms, `after_request_unloaded` true; peak GPU 579 MiB, RAM 7.71 GB (insert 6.65 GB).
- 3 searches ("Where is the test bench?"): device cpu, keep_both False, ephemeral False; `loaded_phases` `{"embed": {"embed": "cpu"}}` then `{"rerank": {"rerank": "cpu"}}` (embed stopped before rerank started — never both loaded); `after_request_unloaded` true every time; **3/3 top-1** ("The test bench is on the second floor.").
- Timings: wall 4.17 / 4.48 / 4.56 s; in-service total 3.61 / 3.88 / 3.98 s; embed 48 / 84 / 82 ms; db+graph 1.3–4.0 ms; rerank 433 / 416 / 432 ms (1 candidate fact). Peak GPU 579 MiB, RAM 7.71 GB.
- Summary: `sequential_one_at_a_time_in_all_searches` true, `save_one_at_a_time` true, `top1_hits` 3/3, `all_pass` true. Cleanup: 0 `llama-server`, 0 `llama-swap`, GPU 486 MiB, RAM 6.64 GB; temp files removed. Evidence `logs\phase5-seq-cpu.txt` / `.json`.

### 4.9 Clean stop — PASS

`scripts\phase5_clean_stop.py` → `logs\phase5-clean-stop.txt` (2026-12-18 09:51:10; re-checked 10:07:42 after the audit cleanup — same result: 0 processes, no listeners 8080–8086, GPU 486 MiB, RAM 6.6 GB, DB 434,176 bytes):

- 0 `llama-swap.exe`, 0 `llama-server.exe` (tasklist 0 lines each); no listeners on 8080–8086; `nvidia-smi` compute apps lists only desktop apps (explorer, browser, Discord, Freebuff and other Windows apps), no llama.
- GPU 486 MiB of 12288; RAM 6.6 GB of 31.94 GB.
- `<project folder>\memory\` holds only `memory.db` (434,176 bytes; counts raw 8, episodes 47, facts 8, chunks 8, entities 14, summaries 8, graph_nodes 54, graph_edges 95, searches 39).
- Disk: project drive 261G used / 1.6T free; other drive 56G used / 183G free (not used by Phase 5). Backups total 1386 KB (main 109, slot1 113, slot2 145, slot3 209, slot4 333, slot5 473).
- Router decisions for r03/x02 present with address and available true. Generator output: valid 7 models, 0 peers.
- Note: the clean-stop service shutdown line shows `None` status because the service had already been stopped by each test section; no process or port was left.

## 5. FAILs, slow points, deviations

- **FAILs:** none in the Phase 5 tests. One build bug (flag splitting) failed the first smoke run and was fixed; the recall timings kept the old swap-probe timeout (0.8 s).
- **Slow points:** CPU rerank 4.0–4.3 s (9 facts) vs 60–77 ms GPU; full CPU search 4–8.5 s vs 0.4 s; Ornith Mode B tool round 9.44 s.
- **Tight margins:** Mode C + pair peak 11526 MiB (762 free); swap peak 11317 MiB; Mode B RAM peak 18.00 GB of 19.2; Mode D GPU peak 10337 MiB (913 under 11250).
- **Deviations:** six tiers named here; memory models run as service-owned child processes on 8085/8086 (not llama-swap groups); Mode B RAM policy flipped between unload and keep-both within the test because the check uses live RAM; 256k test is Mode D loaded at 262144 ctx + searches + short chat, not a full 261k-token prompt.
- **Not measured:** memory tool chat in Mode C/D; 261k-token prompt with memory loaded; large-set retrieval; sequential CPU branch with a full 9-fact candidate set (the 4.8 test used 1 fact); optional 4B embed upgrade pair (not downloaded).
- **Cleanup after the audit:** removed unused code from `scripts\memory_service.py` (`RESP_DIR`, `_after_request`, `_graph_paths_from_edges`; rerank is no longer started when there are no candidates), removed the unused `chunk_chars` key from `config\memory.json` and regenerated `config\llama-swap.yaml` (valid 7 models, 0 peers; snapshots refreshed), removed the unused import and fixed the `vram_limit_mib` key name in `scripts\phase5_memory_tests.py`, and removed `scripts\__pycache__` (created by `py_compile`). Service and tests were re-run after the cleanup (`seq_cpu` section PASS; compile OK).

## 6. What Phase 6 (J-Space) needs — hand-off

- Copy the pattern that worked: `config\memory.json` (one settings file), a generator check in `scripts\phase3_slot_config.py`, a small service script (`scripts\jspace_service.py` or similar), and a router service object with address and `available: true`.
- **Port decision:** memory now owns 8084 (the plan's single "tool services" port). Choose path prefixes on 8084, a tool router on 8084, or new ports (8087+), and record the choice; keep `127.0.0.1` only.
- **Data on the local drive:** `<project folder>\jspace\` for saved workspaces/session files (plan §5 table). No large model weights.
- **Attach way:** client-side tools over `/v1/chat/completions` (proven in this phase with 4B and Ornith; `--jinja` on, thinking off for clean tool calls). MCP stdio is experimental here and unused.
- **RAM:** no weights; keep J-Space light because Mode B RAM is 15.7–17.6 GB and the CPU memory pair may be resident (+~2 GB), limit 19.2 GB.
- **Plan tests:** a multi-step task uses J-Space with a few simple tools; the saved workspace is read back; 4B answers from it; record the attach way and tool-call count; test with thinking on and prompt cache on/off.
- **Router:** rule 3 sends J-Space tool requests to Mode A; add J-Space address/available beside `memory_service` in `scripts\router.py`.
- **Phase 9 memory gaps to remember:** full 261k prompt with pair loaded; Mode C/D memory tool chats; full router suite rerun; all benchmark rows rerun on the final build.

## 7. Evidence files

- Gate: `logs\phase5-pair-bench.txt` / `.json`; `logs\phase5-server-pair-*.log`; `logs\bench-responses\phase5-pair-*.json`.
- Backup: `logs\phase5-backup.txt`; `backups\slot5\2026-12-18\`.
- Config: `logs\phase5-config-gen.txt`; `config\phase5-snapshots\memory.json`, `llama-swap.yaml`.
- Smoke: `logs\phase5-smoke.txt`, `logs\phase5-smoke-service.log` (the temporary smoke config and DB were removed after the smoke test).
- Tests: `logs\phase5-recall.txt` / `.json`, `logs\phase5-mode-a.txt` / `.json`, `logs\phase5-mode-b.txt` / `.json`, `logs\phase5-mode-d.txt` / `.json`, `logs\phase5-mode-c.txt` / `.json`; swap logs `logs\phase5-swap-mode-*.log`; service stdout logs `logs\phase5-*-service.stdout.log`; service log `logs\phase5-memory-service.log`; request log `logs\phase5-memory-requests.jsonl`; child server logs `logs\phase5-server-service-*.log`.
- Router: `logs\router-decisions.jsonl` (r03 and x02 at 2026-12-18 09:45:20).
- Sequential CPU test: `logs\phase5-seq-cpu.txt` / `.json`, `logs\phase5-seq-cpu-service.stdout.log`.
- Clean stop: `logs\phase5-clean-stop.txt`.

## Links

- [[Phase 5 - Memory Gate and Service]]
- [[Memory Overview]]
- [[Embedding and Reranker]]
- [[Six Linked Tiers]]
- [[Graph and Graph RAG]]
- [[Benchmarks]]
- [[Server and Ports]]
- [[Engine]]
- [[Phase 4 - Log]]
- [[Phase 4 - Ornith Swap]]
- [[J-Space]]
- [[Fresh Project - Stack]]
- [[Words List]]
- [[Index]]

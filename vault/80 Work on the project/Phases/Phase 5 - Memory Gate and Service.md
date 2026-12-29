# Phase 5 - Memory Gate and Service

Status: done (2026-12-18 vault date; machine log times 2026-12-17 21:26–21:28 for the pair gate and 2026-12-18 09:39–09:51 for the service tests). Phase 5 of GamePlan draft 4: Memory.
Part: Work on the project. Folder: `80 Work on the project\Phases\`.

## Goal

Prove whether the memory pair (Bubba Embed 0.6B + Bubba Rerank 0.6B) fits the VRAM/RAM budget, then build the memory service on port 8084 with tools, six linked tiers, a unified graph and Graph RAG, set router rules 3 and 6 to the service address with `available: true`, and prove recall and tool use with real models and a real 256k mode.

## Plan item → result

| Plan item (Phase 5) | Result |
| --- | --- |
| Load test first: record the VRAM delta of the memory pair at 4k | **Done before any service code.** Pair alone and together, GPU and CPU, 3 runs each, all kept. GPU pair delta **+1950 MiB whole GPU** (2623 vs 673) and **+2.06 GB RAM**; CPU pair **+2.03 GB RAM after load** (peak 10.57) and 186 MiB GPU total runtime overhead (~93 per child) (`logs\phase5-pair-bench.txt` / `.json`). |
| Stay under 11.0 GB (11250 MiB) usable; else move to CPU/RAM or stop | **Gate PASS for Mode A:** 5810 MiB (Mode A final) + about 1950 MiB = about 7760 MiB; measured in the Mode A test: 7690 MiB whole GPU with the pair loaded. Pair does NOT fit beside Mode B (10733 MiB) or Mode C (11339 MiB): it moves to CPU/RAM there (see below). |
| Memory service runs with tools; six tiers + unified graph + Graph RAG | **Done:** `scripts/memory_service.py` on `127.0.0.1:8084`; SQLite `<project folder>\memory\memory.db`; tiers `raw`, `episodes`, `facts`, `chunks`, `entities`, `summaries`; unified graph tables; Graph RAG = vector search → graph expansion → rerank. See [[Six Linked Tiers]], [[Memory Overview]]. |
| One config file (like `drafter.json` / `ornith.json`) and one generator | **Done:** `config\memory.json`; `scripts/phase3_slot_config.py` extended to validate it, list the memory models in the generated header and keep them out of llama-swap groups. Regenerated and validated: `config is valid: 7 model(s), 0 peer(s)` (`logs\phase5-config-gen.txt`). Snapshots in `config\phase5-snapshots\`. |
| At 256k confirm the pair runs on CPU/RAM inside budget | **Done:** Mode D (4B 256k + slot router) 10157 MiB baseline, pair on CPU/RAM resident, GPU peak **10337 MiB** (≤ 11250), RAM **13.32 GB** in searches and **13.40 GB** after all (≤ 19.2), 5/5 searches top-1, short chat on the 256k model 0.345 s (`logs\phase5-mode-d.txt`). |
| Recall test before any tuning: planted facts → new session → search tool → right answer | **Done:** 6 planted facts, 6 queries × 3 runs, **18/18 top-1 hits**; 6 tiers filled; graph 44 nodes / 81 edges (`logs\phase5-recall.txt`). Tool path: 4B saved a new code and a new session searched and answered it (PASS); Ornith did the same in Mode B (PASS). |
| Record embedding speed | **Done:** GPU embed 2169–7529 tok/s alone, 2370–3122 tok/s in the pair (128 tokens); CPU embed 147–234 tok/s; rerank GPU 6455–10519 tok/s, CPU 190–228 tok/s (6 docs, 568 tokens). Service timings: embed 9–71 ms, rerank 60–77 ms GPU / 3.6–4.4 s CPU for 9 facts. |
| Data file on the local drive | **Done:** `<project folder>\memory\memory.db` (434,176 bytes after tests). |
| Router rules 3 and 6 address + `available: true` | **Done:** `scripts/router.py` reads `config\memory.json`; r03 → rule 3, x02 → rule 6, both Mode A, `address: "http://127.0.0.1:8084"`, `available: true` (real slot model, `logs\phase5-mode-a.txt`). |
| On-demand load vs swap beside Mode C; do not keep the pair resident beside Mode C | **Done:** `ephemeral_modes: ["bubba-9b-long"]` in `config\memory.json`; the service loads the pair on CPU for a request and unloads it right after. Measured: unloaded after all 3 searches, pair absent in every gap, listeners only 8084; peak GPU 11526 MiB, RAM 14.30 GB (`logs\phase5-mode-c.txt`). |

## What changed

| File | Change |
| --- | --- |
| `config\memory.json` | New. Service (host, port 8084, data dir, DB path, RAM 19.2 GB limit, GPU min free 2400 MiB, CPU reserve 2.4 GB, RAM safety 0.3 GB, idle unload 120 s, ephemeral modes `bubba-9b-long`, GPU tight modes list, monitor poll 0.5 s, retrieval candidate_k 12 / top_k 5 / graph_hops 1) and the two models (paths, ports 8085/8086, flags). |
| `scripts\phase3_slot_config.py` | Extended: reads and validates `config\memory.json` (service fields, ports not colliding with 8080–8083, model files exist), adds a memory section to its JSON output and the generated `config\llama-swap.yaml` header. |
| `config\llama-swap.yaml` | Regenerated (still 7 models, 4 groups, valid). Memory models are not in groups. Snapshots: `config\phase5-snapshots\`. |
| `scripts\memory_service.py` | New. Port-8084 service: six tiers, graph, Graph RAG, on-demand child llama-server start/stop on 8085/8086, GPU/CPU/RAM policy, monitor thread, tool endpoints, request log `logs\phase5-memory-requests.jsonl`. |
| `scripts\router.py` | `load_memory_service()` reads `config\memory.json`; every decision gets `memory_service`; rules 3 and 6 get `address` and `available: true`; reasons updated. |
| `scripts\phase5_common.py`, `scripts\phase5_pair_bench.py` | New helpers and the gate benchmark (written before the pause). |
| `scripts\phase5_smoke.py`, `scripts\phase5_memory_tests.py`, `scripts\phase5_clean_stop.py` | New tests and clean-stop check. |
| `memory\memory.db` | New SQLite database created by the service (first on the real path during the recall test; the smoke test ran on a temporary DB that was removed). |
| `backups\slot5\2026-12-18\` | Pre-Phase-5 backup: whole vault (34 files), whole config folder (14 files), `backups-README.md`; 473 KB; log `logs\phase5-backup.txt`. No restore was needed. |

## Gate result (order kept: measured first, then built)

- Gate run 2026-12-17 21:27:36–21:28:42 (machine clock): ctx 4096, `q8_0` KV, `-fa on`, 3 runs per point, all kept. Table in [[Embedding and Reranker]] and [[Benchmarks]].
- **PASS for Mode A.** Pair adds +1950 MiB whole GPU; Mode A has 6600 MiB free at baseline in the Phase 5 test (5688 used) and 7690 MiB whole GPU with the pair (4598 free). RAM 11.60 → 13.69 GB (+2.09 GB).
- **Does not fit resident on GPU beside Mode B or Mode C.** Decision (from the measurements): GPU beside Mode A; CPU/RAM beside Mode D (both resident) and Mode B (both resident when RAM allows, one at a time when it does not); **on-demand CPU/RAM beside Mode C, unloaded after each request** (no Ornith swap needed for memory and no GPU residency).

## Test results (all kept)

| Test | Result | Numbers | Evidence |
| --- | --- | --- | --- |
| Smoke (temporary DB) | PASS after one fix | First run failed: `error: invalid argument: --ctx-size 4096` (flags with spaces passed as one argument). Fixed with `shlex.split`; rerun: save, search, graph lookup, stats, get, unload, shutdown all HTTP 200 | `logs\phase5-smoke.txt`, `logs\phase5-smoke-service.log` |
| Recall (GPU pair, no swap) | **PASS** | 18/18 top-1, 18/18 top-3; saves 1.03–2.49 s (first loads embed); warm search 1.18–2.65 s wall, in-service total 1.06–2.23 s (includes 0.8 s swap-probe timeout when llama-swap was off), embed 9–71 ms, rerank 60–247 ms; GPU 2486–2501 MiB used during searches (idle 490) | `logs\phase5-recall.txt` / `.json` |
| Router rules 3 and 6 (Mode A loaded, real slot) | **PASS** | r03: rule 3, Mode A, targets `[bubba-4b, bubba-slot]`, address `http://127.0.0.1:8084`, `available: true`, slot label `chat`; x02: rule 6, same address/available, slot label `hard_reasoning` | `logs\phase5-mode-a.txt`; `logs\router-decisions.jsonl` |
| Mode A + GPU pair | **PASS** | baseline 5688 MiB / 11.60 GB; pair loaded 7690 MiB / 13.69 GB; 9/9 searches top-1; warm search 0.38–0.45 s wall (in-service total 255–320 ms); peaks 7690 MiB / 13.94 GB; device gpu, keep_both True, ephemeral False | `logs\phase5-mode-a.txt` / `.json` |
| 4B memory tool path (Mode A, client-side tools, thinking off) | **PASS** | Session A: `memory_save` with "the greenhouse door code is maple-77" (1.56 s, 2 model rounds); Session B (new messages): `memory_search` query "greenhouse door code", top result maple-77, final answer "The greenhouse door code is maple-77." (1.75 s) | `logs\phase5-mode-a.json` |
| Mode B (Ornith) tool path (CPU/RAM policy) | **PASS** | baseline 10633 MiB / 15.73 GB; device cpu (free 1655 < 2400); direct search 7.54 s, rerank 4.27 s, keep_both True; Ornith Session A save birch-31 (3.12 s; pair unloaded after because live RAM made keep_both False at that moment); Session B search + final answer "The observatory door code is **birch-31**." (9.44 s; keep_both True that time); peaks 10910 MiB / 18.00 GB; after tools pair CPU resident (load 1.08 s + 1.397 s), RAM 17.98 GB | `logs\phase5-mode-b.txt` / `.json` |
| Sequential CPU branch (forced low RAM limit, 1 fact) | **PASS** | device cpu, keep_both False; save loaded embed alone; 3 searches loaded embed alone then rerank alone, unloaded after each; 3/3 top-1; wall 4.17–4.56 s, embed 48–84 ms, rerank 416–433 ms (1 candidate) | `logs\phase5-seq-cpu.txt` / `.json` |
| Mode D (256k) + CPU/RAM pair budget | **PASS** | baseline 10157 MiB / 11.31 GB (running `bubba-4b-256k`, `bubba-slot-256k`); device cpu, keep_both True, not unloaded; 5/5 searches top-1; wall 3.96–7.09 s, rerank 3.58–4.42 s; peaks 10337 MiB / 13.32 GB in searches (13.40 GB after all); short chat 0.345 s "ready" | `logs\phase5-mode-d.txt` / `.json` |
| Mode C + on-demand pair | **PASS** | swap test: Mode A + GPU pair (7726 MiB) → `bubba-9b-long` ready 5.665 s, peak 11317 MiB, monitor unloaded the pair, memory_loaded `{}`; Mode C baseline 11344 MiB / 12.30 GB; 3/3 searches top-1, device cpu, ephemeral True, `after_request_unloaded` True every time, memory_loaded `{}` in every gap, listeners only 8084; wall 7.54–8.49 s, rerank 3.99–4.33 s; peaks 11526 MiB / 14.30 GB; short chat 0.392 s "Ready." | `logs\phase5-mode-c.txt` / `.json` |
| Clean stop | **PASS** | 0 `llama-swap.exe`, 0 `llama-server.exe`; no listeners on 8080–8086; GPU 486 MiB; RAM 6.6 GB; memory DB 434,176 bytes; no restore needed | `logs\phase5-clean-stop.txt` |

## Deviations and choices

- Six tier names were chosen here because the plan does not name them ([[Six Linked Tiers]]).
- Memory models are child processes owned by the service, not llama-swap entries, so the service can pick GPU or CPU/RAM per request and keep the pair off the GPU in tight modes. Ports 8085 and 8086 are used for these children (8085 was the Phase 1 temporary check port; the plan's map only froze 8080–8084).
- CPU memory models use `--device none --n-gpu-layers 0`; the CUDA runtime still adds ~95 MiB GPU per child process (measured in the gate).
- Policy thresholds: `gpu_min_free_mib` 2400 sits between Mode D free (2131) and Mode A free (6600) so Mode A gets GPU and D/B/C get CPU.
- The keep_both RAM test uses live total RAM. Mode B therefore switched between "unload after request" (save) and "keep both" (search) within one test; both stayed inside 19.2 GB. On a day with Phase 4's higher idle RAM (17.60 GB) the same rule chooses one-at-a-time.
- The 256k budget test loaded Mode D at 262144 ctx and ran memory searches plus a short chat; it did not send a full 261k-token prompt (recorded in the gap list for Phase 9).

## FAILs and slowdowns

- **No test FAIL.**
- **Slowdown:** CPU rerank 4.0–4.3 s for 9 facts (2.5 s for 6 in the gate) vs 60–77 ms on GPU (about 32× in the gate, 47–73× for 9 facts); full CPU search 4–8.5 s vs 0.4 s on GPU. In Mode B/C/D a memory tool call adds several seconds to the model turn (Ornith Mode B tool round 9.44 s).
- **Tight margins:** Mode C + on-demand pair peaked at 11526 of 12288 MiB (762 free) and the swap peaked at 11317 MiB; Mode B RAM peaked at 18.00 of 19.2 GB; Mode D + pair 10337 MiB (913 under the 11250 mark).
- **Fixed during the pass:** flag-splitting bug in `memory_service.py` (found by the smoke test; fixed with `shlex.split`); swap-probe timeout shortened 0.8 → 0.3 s after the recall test.
- **Not measured:** full 261k-token prompt with memory loaded; memory tool chats in Mode C/D; large-set retrieval speed; sequential CPU branch with a full 9-fact set (tested with 1 fact).
- **Cleanup after the audit:** dead code removed from `scripts\memory_service.py`, unused `chunk_chars` removed from `config\memory.json` (config regenerated and valid), `scripts\__pycache__` removed, `vram_limit_mib` key typo fixed; the sequential CPU test was added and passed.

## What Phase 9 still needs (short gap list)

- Rerun all required rows and the bug pre-flight on the final build (4B 4k–256k, drafter slot matrix, Ornith 4k–256k, memory pair at 4k and on CPU/RAM at 256k).
- Missing rows: 4B short-chat/code-task/tool-call at 32k–256k; Ornith short-chat/code-task/tool-call rows; Ornith 256k MTP; Mode D with MTP; 4B 128k speed row.
- Memory: full 261k-token prompt in Mode D with the pair loaded; memory tool chat in Mode C and Mode D; larger retrieval test (brute-force vectors in JSON; no FTS/ANN); optional LLM fact/entity/summary extraction; connect memory tools in the website tool loop (Phase 8); auth/loopback check.
- Graph: Phase 7 two-hop test with 3 linked notes; decide whether to reuse the memory DB graph tables/`graph_lookup` or build a fuller graph service.
- Router: full fixed suite rerun with the new memory fields (Phase 5 ran r03 and x02 with the real slot).

## What Phase 6 (J-Space) needs — hand-off

- **Pattern to copy:** `config\memory.json` + `scripts\memory_service.py` + generator validation in `scripts\phase3_slot_config.py`; router address/available wiring like `load_memory_service()`.
- **Port:** the plan's frozen map gives 8084 to "tool services (memory, J-Space, graph, tool router)"; memory now owns 8084. Phase 6 must choose: reuse 8084 with path prefixes (for example `/jspace/...`), a small tool router on 8084, or new ports (8087+) — record the choice in the vault.
- **Data on the local drive:** plan table says `<project folder>\jspace\` for workspaces/session files; no large model weights.
- **Attach way:** client-side tools over `/v1/chat/completions` is the proven way (memory tool loop worked on 4B and Ornith with thinking off; `--jinja` is on). MCP stdio is experimental in this build and was not used.
- **RAM:** J-Space adds no weights; keep it light because Mode B baseline is 15.7–17.6 GB and the CPU memory pair can be resident (+~2 GB), limit 19.2 GB.
- **Tests the plan asks for:** a multi-step task uses J-Space with a few simple tools; the saved workspace is read back; 4B answers from it; record the attach way and tool-call count; test with thinking on and prompt cache on/off.
- **Router:** rule 3 already routes J-Space tool requests to Mode A; add a `jspace_service` address/available object like `memory_service` when J-Space is live.

## Links

- [[Phase 5 - Log]]
- [[Memory Overview]]
- [[Embedding and Reranker]]
- [[Six Linked Tiers]]
- [[Graph and Graph RAG]]
- [[Benchmarks]]
- [[Server and Ports]]
- [[Engine]]
- [[Phase 4 - Ornith Swap]]
- [[Phase 4 - Log]]
- [[J-Space]]
- [[Fresh Project - Stack]]
- [[Words List]]
- [[Index]]

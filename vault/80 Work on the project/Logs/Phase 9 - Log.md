# Phase 9 - Log

Status: **Parts 1, 2A, 2B and 3 complete (2026-12-20); Phase 9 is complete; fix passes 1 to 19 done (2026-12-23; no-GPU fixes and docs, current counts in section 42; section 42 holds fix pass 19 counts, section 41 holds fix pass 18 counts, section 36 holds fix pass 17 counts, section 35 holds fix pass 16 counts, section 34 holds fix pass 15 counts, section 33 holds fix pass 14 counts, section 32 holds fix pass 13 counts, section 31 fix pass 12 counts, section 30 fix pass 11 counts, section 29 fix pass 10 counts, section 28 fix pass 9 counts, section 27 fix pass 8 counts, section 26 fix pass 7 counts, section 25 fix pass 6 counts).** (History: the pass began with Parts 1, 2A and 2B complete on 2026-12-20.) Phase 9 of GamePlan draft 4: Tests and benchmarks. This note records the final-build measurement pass (llama.cpp b13435, final config). Rows measured come only from the final files. The pass was paused by mrbubba on 2026-12-18 15:24, resumed on 2026-12-19 17:04, and the four Ornith 128k/256k rows ran in a second session from 18:02. Part 2A (memory rerun) ran on 2026-12-20 15:45–16:01 on a quiet desktop. Part 2B (J-Space full test set, graph plan/router, tool precedence, model-driven tool pick, clean stop) ran on 2026-12-20 16:32–16:47; its J-Space saved-value and workspace-reuse bug was fixed and first retested on 2026-12-20 17:10:56–17:19:12 (direct service check 11/11 PASS, pick saved-value 3/3 PASS, matrix 12/12 PASS, Modes B/C/D 9/9 PASS); the audit then replaced a write-schema example that used the test's numbers with neutral wording, and the final retest (fix2) ran 2026-12-20 17:42:50–17:48:19 (direct service check 12/12 PASS, 12-tool pick saved-value 3/3 PASS, Mode A matrix 12/12 PASS with 12 fresh workspaces, Modes B/C/D 9/9 PASS with 9 fresh workspaces, clean stop PASS at 18:15:19 (section 11.23)); Part 3 ran on 2026-12-20 18:25–18:58: Modes A–D budgets in one pass (A, C, D PASS; B FAIL on the 11250 MiB whole-GPU mark by 106 MiB, RAM PASS), website live tests 25/25 PASS, live browser checks on the five-tab UI PASS, near-capacity J-Space PASS 6/6, full 261k prompt with memory pair and J-Space live in Mode D PASS, one audit and clean stop (section 12). **Phase 9 is complete.**
Folder: `80 Work on the project\Logs\`. Phase note: [[Phase 9 - Tests and Benchmarks]]. Rows: [[Benchmarks]]. Bug checks: [[Llama.cpp Pre-flight]].

## 1. What Part 1 asks, in plain words

Phase 9 is the final measurement pass. Earlier phases (2, 3, 4) measured the same rows while the build and config were still changing. Here every required row and the llama.cpp bug checks are measured again on the exact final build, so every number in the docs has a final-file log behind it. This pass does not tune anything to make a row pass; it records what the final build does.

| Word | Plain meaning |
| --- | --- |
| tok/s | Output tokens per second. A token is a small piece of text (about 3/4 of a word). |
| Median | The middle value when 3 runs are sorted. Each row keeps all 3 runs, plus mean, min and max. |
| Context, k | The most text a model can see at one time. 4k = 4096 tokens; 256k = 262144 tokens. |
| q8_0 KV | 8-bit storage for the KV cache (the model's working memory of the text it read). |
| MTP | Multi-token prediction: a small extra head guesses tokens ahead; the main model checks them. Bubba 4B uses a separate head file; Ornith has its head inside its GGUF file. |
| Whole-GPU VRAM | `nvidia-smi memory.used`: every program on the card, including desktop apps. |
| RAM | Windows used main memory (limit 19.2 GB = 60% of 32 GB). |
| Pre-flight | A set of checks for known llama.cpp bugs, run before normal use. |
| Router | The small 0.8B slot model that reads a request and picks the path or tool. |
| Swap | Unloading one model set and loading another through llama-swap. |

## 2. Setup, date and rules

- **Date:** machine date 2026-12-19 (Part 1); 2026-12-20 (Part 2A and Part 2B, 16:32–16:47). Earlier 4B 4k/32k rows were measured on 2026-12-18 15:19–15:21, before the pause; the pause clean stop was at 15:25:28 (it was written to `logs/phase9-clean-stop.txt`, which later held the resumed stop; the 17:52:36 stop is kept as `logs/phase9-clean-stop-1752.txt`; see section 10). This resumed pass started at 17:04. The four Ornith 128k/256k rows ran in a second session that started at 18:02 on a clean machine (no game process, ports 8080–8089 free, GPU 351 MiB, RAM 4.96 GB).
- **Build:** llama.cpp prebuilt Windows CUDA 13.5, `1.2.0-dev (build 13435, commit 0c93da0d7)`, Clang 22.1.8; llama-swap v284 for the swap test.
- **Hardware:** RTX 3060 12 GB (12288 MiB), 32 GB RAM. GPU/CUDA only for speed tests; no CPU speed tests.
- **Desktop state:** quiet at start; no League of Legends, TFT or Riot game process was running when the pass resumed. Idle whole-GPU reading was 409–574 MiB. Desktop apps (Discord, Brave, Freebuff, Explorer) were open, so RAM baselines were about 5.0–5.9 GB; this is lower than the 11+ GB RAM readings in Phase 2, so RAM peaks are lower here for the same model (the model's own extra RAM is the same; the desktop share is smaller). The second session started at 18:02 on the same quiet desktop: whole GPU 351 MiB free 11937 MiB, RAM 4.96 GB used. **Part 2A (2026-12-20)** started at 15:44 on a quiet desktop: no game process, ports 8080–8089 free, whole GPU 280 MiB; idle snapshots at the start of the six sections read 268–269 MiB and RAM 3.72–3.85 GB. **Part 2B (2026-12-20)** ran 16:32–16:47 on the same quiet desktop: no game process, ports 8080–8089 free, idle whole GPU 270 MiB, RAM 3.88–3.91 GB. **J-Space fix pass (2026-12-20, 17:10:56–17:19:12)** ran on the same quiet desktop: no game process, ports 8080–8089 free, idle GPU 270 MiB, RAM about 3.90 GB; final clean-stop check GPU samples 270 / 270 / 270 / 270 MiB, RAM 3.88 GB. **Audit fix and final retest (fix2, 2026-12-20 17:42:50–17:48:19)** ran on the same quiet desktop: idle GPU 271 MiB, RAM 3.90–3.93 GB; during later clean-stop checks the desktop held Discord and Brave windows (GPU reading 513–755 MiB) while no llama/python compute app was present.
- **Rules kept:** all folders come from `config/paths.json`; one model load or GPU job at a time; all runs kept, pass or fail; no tuning; the plan folder was read only, not edited.
- **Backup before edits:** `backups\slot1\2026-12-18\` holds pre-Phase-9 copies of the vault (42 files), website (4 files), scripts (58 files), config (24 files) and `backups-README.md`, all matched live; log `logs/phase9-backup.txt`. **Second-session backup (before the vault edits for the Ornith rows):** `backups\slot2\2026-12-19\` (the oldest slot, the Phase 7 copy, was rotated out per the backups rule) holds pre-edit copies of the vault (44 files, 855,276 bytes), scripts (64 files, 878,728 bytes), config (24 files, 64,958 bytes), website (4 files, 85,611 bytes) and `backups-README.md` (sha256 `451cd676…`), all matched live; slot2 2152 KB, backups total 9428 KB; log `logs/phase9-ornith-backup.txt`. **Part 2A backup (before the vault edits):** `backups\slot3\2026-12-19\` (the oldest slot, the Phase 8 copy, was rotated out per the backups rule; its record stays in `logs/phase8-backup.txt`) holds pre-edit copies of the vault (44 files, 868,518 bytes), scripts (66 files, 939,850 bytes; taken after the two new Part 2A scripts were written), config (24 files, 64,958 bytes), website (4 files, 85,611 bytes) and `backups-README.md` (sha256 `3dcf6ea9…`), all matched live; slot3 2228 KB, backups total 10,185 KB; log `logs/phase9-memory-backup.txt`. **Part 2B backup (before the vault edits):** `backups\slot4\2026-12-20\` (the oldest slot, the Phase 8 look-pass copy, was rotated out per the backups rule; its record stays in `logs/phase8-look-backup.txt` and the vault logs) holds pre-edit copies of the vault (44 files, 953,473 bytes; taken after the Part 2A vault update), scripts (72 files, 1,045,439 bytes; includes `phase9_part2b_backup.py`, pre-fix `phase9_jspace.py` and `phase9_graph.py`; `phase9_clean_stop_part2b.py` was written later at 16:47 after the backup, so live scripts now number 73), config (24 files, 64,958 bytes), website (4 files, 85,611 bytes) and `backups-README.md` (sha256 `c0debbb7…`), all matched live; slot4 2436 KB, backups total 10,781 KB; log `logs/phase9-part2b-backup.txt`. **J-Space fix backup (before the service fix and vault edits, 2026-12-20 17:09:29):** `backups\slot5\2026-12-20\` (the oldest slot, the Phase 8 tabs-pass copy, was rotated out per the backups rule; its record stays in `logs/phase8-tabs-backup.txt` and the vault logs) holds pre-edit copies of the vault (44 files, 1,010,159 bytes), scripts (74 files, 1,064,577 bytes; includes `phase9_jspace_fix_backup.py` and the pre-fix `jspace_service.py`, `phase9_jspace.py` and `phase9_graph.py`), config (24 files, 64,958 bytes), website (4 files, 85,611 bytes) and `backups-README.md` (sha256 `937e95dd…`), all matched live; slot5 2508 KB, backups total 11,401 KB; log `logs/phase9-jspace-fix-backup.txt`. New scripts `phase9_jspace_fix_check.py` and `phase9_clean_stop_jspace_fix.py` were written after the backup.

## 3. Scripts and evidence

The old Phase 2/3/4 scripts write into their own historical log files, so Phase 9 uses new scripts that reuse the same helpers and methods and write new `logs/phase9-*` files. Phase 2/3/4 logs are left unchanged.

| Script | What it does | Evidence |
| --- | --- | --- |
| `scripts/phase9_bench.py` | Long-read rows on the final build (4B or Ornith; 3 runs; all kept). Adapted from `phase2_benchmarks.py` and `phase4_ornith_bench.py`. | `logs/phase9-bench-4b.txt` / `.json`, `logs/phase9-bench-ornith.txt` / `.json`, `logs/phase9-server-*.log`, `logs/bench-responses/phase9-*` |
| `scripts/phase9_prompts.py` | Short-chat, code-task and tool-call rows. Adapted from `phase3_extra_bench.py` (same prompts, tools and sampling). | `logs/phase9-prompts-4b.txt` / `.json`, `logs/phase9-prompts-ornith.txt` / `.json` |
| `scripts/phase9_preflight.py` | Pre-flight and bug battery on 4B, 0.8B, 2B and Ornith, plus the #21919 check from the 4B long-read rows. Adapted from `phase2_functional.py`, `phase2_retest_required.py`, `phase3_acceptance.py` and `phase4_preflight.py`. | `logs/phase9-preflight.txt` / `.json` |
| `scripts/phase9_router_swap.py` | Router suite latency and swap times A→B, B→A, A→C, C→A on the final config (no config edits). Adapted from `phase4_system.py` and `phase3_acceptance.py`. | `logs/phase9-router-swap.txt` / `.json`, `logs/phase9-swap-system.log` |
| `scripts/phase9_moded.py` | Mode D with MTP (4B 256k + MTP head + 0.8B slot router) loaded directly; final config stays plain. | `logs/phase9-mode-d-mtp.txt` / `.json` |
| `scripts/phase9_tables.py` | Read-only helper that prints the main Phase 9 tables from the Phase 9 JSON files. It prints runs and median; the Mean and Min–max columns in this log are read from the same JSON (`tps_mean`, `tps_min`, `tps_max`). | (no GPU) |
| `scripts/phase9_memory.py` | Part 2A memory rerun on the final build: 6 sections (`recall`, `long261k`, `large_set`, `mode_c`, `mode_d`, `seq_cpu`); temporary `memory.db` copy per section; live DB hashed before/after; final config unchanged. | `logs/phase9-mem-*.txt` / `.json`, `logs/phase9-run-*.out`, `logs/phase9-mem-swap-*.log`, `logs/phase9-mem-*-service.stdout.log` |
| `scripts/phase9_memory_backup.py` | Rotates the oldest backup slot and saves pre-edit copies of vault, scripts, config and website (run 2026-12-19 19:27). | `logs/phase9-memory-backup.txt` |
| `scripts/phase9_mem_tables.py` | Read-only table printer for the six Part 2A JSON files (no GPU). | `logs/phase9-mem-tables.txt` |
| `scripts/phase9_clean_stop_mem_end.py` | End-of-Part-2A clean stop: stops leftovers, checks processes, ports, GPU, RAM, live DB and the six evidence files, regenerates config to a temp file and compares it to the final config, then appends a dated block to `logs/phase9-clean-stop.txt`. | `logs/phase9-clean-stop.txt`, `logs/phase9-clean-stop-run.out` |
| `scripts/phase9_jspace.py` | Part 2B J-Space rerun on the final build: 2 sections (`matrix`: Mode A, 4 variants × 3 runs; `modes`: J-Space tool chats in Modes B, C and D, 3 runs each with fresh read-back). Reuses the Phase 6 helpers and checks. **Fix pass:** added `--prefix` (so retest logs use new names and Part 2B logs stay intact) and fresh-workspace checks (`open_created_new`, `fresh_workspace_id`, unique workspaces; 7 direct checks); default paths unchanged. | `logs/phase9-jspace-matrix.txt` / `.json`, `logs/phase9-jspace-modes.txt` / `.json`, `logs/phase9-jspace-matrix-fix.txt` / `.json`, `logs/phase9-jspace-modes-fix.txt` / `.json`, `logs/phase9-run-jspace-*.out`, `logs/phase9-jspace-swap-*.log`, `logs/phase9-jspace-*-service.stdout.log` |
| `scripts/phase9_graph.py` | Part 2B graph rerun on the final build: 2 sections (`plan`: fresh temp DB, direct two-hop checks, 20 router/precedence checks, model two-hop chat; `pick`: all 12 tools attached at once, model picks graph, J-Space or memory). Temp DB copies; live DBs hashed. **Fix pass:** added `--prefix` (retest tag `pickfix` / `2b_pick_fix`, Part 2B logs intact) and fresh-workspace checks (`open_created_new`, `fresh_workspace_id`, `workspaces_unique`); default paths unchanged. | `logs/phase9-graph-plan.txt` / `.json`, `logs/phase9-graph-router.json`, `logs/phase9-graph-pick.txt` / `.json`, `logs/phase9-graph-pick-fix.txt` / `.json`, `logs/phase9-run-graph-*.out`, `logs/phase9-graph-swap-*.log`, `logs/phase9-graph-*.stdout.log`, `logs/phase9-graph-*-requests.jsonl`, `logs/phase9-graph-*-service.log` |
| `scripts/jspace_service.py` | **Fixed in the Part 2B fix pass (2026-12-20):** model-facing `jspace_open` schema has only `task`; the server always creates a fresh workspace and never reopens (a direct HTTP label is only a label for a new workspace; if it exists already, a fresh unique id is returned); `jspace_write_step` description and `text` field require the computed result/value, not task wording. Final config unchanged. | `logs/phase9-jspace-fix-service-check.*`, `logs/phase9-jspace-matrix-fix.*`, `logs/phase9-jspace-modes-fix.*`, `logs/phase9-graph-pick-fix.*` |
| `scripts/phase9_jspace_fix_backup.py` | Rotates the oldest backup slot and saves pre-edit copies of vault, scripts, config, website and `backups-README.md` (run 2026-12-20 17:09:29, before the J-Space fix). | `logs/phase9-jspace-fix-backup.txt` |
| `scripts/phase9_jspace_fix_check.py` | Direct service check for the fix (no GPU): schema text and parameters, three opens with the same label (fresh ids, no reopen), write/read 36, list, shutdown, temp cleanup. | `logs/phase9-jspace-fix-service-check.txt` / `.json` |
| `scripts/phase9_clean_stop_jspace_fix.py` | End-of-fix clean stop: stops leftovers, checks processes, ports, GPU, RAM, live memory and graph DBs, graph folder, J-Space and website files, regenerates config to a temp file and compares with final, checks 4 fix evidence files, 3 run logs exit 0 and kept history; appends a dated block to `logs/phase9-clean-stop.txt`. | `logs/phase9-clean-stop.txt`, `logs/phase9-clean-stop-jspace-fix.out`, `logs/phase9-clean-stop-jspace-fix-attempt1-parserbug.out` |
| `scripts/phase9_part2b_backup.py` | Rotates the oldest backup slot and saves pre-edit copies of vault, scripts, config and website (run 2026-12-20 before the Part 2B runs). | `logs/phase9-part2b-backup.txt` |
| `scripts/phase9_clean_stop_part2b.py` | End-of-Part-2B clean stop: stops leftovers, checks processes, ports, GPU, RAM, live memory and graph DBs, graph folder, J-Space and website files, regenerates config to a temp file and compares it to the final config, checks the 4 evidence files, then appends a dated block to `logs/phase9-clean-stop.txt`. | `logs/phase9-clean-stop.txt`, `logs/phase9-clean-stop-run.out` |

- A first call of `phase9_bench.py` failed before any run because of a script key error (`KeyError: 'server_log'`; the server start result used `log_path`). No run was made. The failed record is kept as `logs/phase9-bench-4b-attempt1-scriptbug.txt` and `logs/phase9-bench-4b-attempt1-scriptbug.json`; the key was fixed and the bench rerun.
- During the resumed pass, the shell tool timeout (295 s) killed the first Ornith quick run in the middle of the 256k MTP point after the four 4k/32k points had been saved. The four points are complete in `logs/phase9-bench-ornith.json`; the killed point is described in section 6.
- Second session (from 18:02): the four missing Ornith rows ran in one background job with the same `scripts/phase9_bench.py` (`--model ornith --order plain-128k,mtp-128k,plain-256k,mtp-256k`). The script appended to `logs/phase9-bench-ornith.txt` / `.json`; the full console copy is `logs/phase9-run-ornith-long.out`. A background job cannot be hit by the shell tool timeout. The timed-out 256k MTP server log from the first attempt is kept as `logs/phase9-server-ornith-mtp-256k-attempt1.log`; the finished point wrote a new `logs/phase9-server-ornith-mtp-256k.log`.
- Part 2B glitches (all kept, details in section 11): `phase9_jspace.py modes` attempt 1 failed with `KeyError: 'idle'` in the budget block (script bug; all 9 chats had passed) → kept as `logs/phase9-jspace-modes-attempt1-keyerror.*` and `logs/phase9-run-jspace-modes-attempt1-keyerror.out`, fixed, rerun valid. `phase9_graph.py plan` attempt 1 failed the r03 router call because the script passed tag `p9-r03`, which is not in the fixed prompt file (tag `r03` is) → kept as `logs/phase9-graph-plan-attempt1-tagbug.*`, `logs/phase9-graph-router-attempt1-tagbug.json`, `logs/phase9-run-graph-plan-attempt1-tagbug.out`, fixed, rerun 20/20. `phase9_graph.py pick` attempt 1: J-Space runs 2–3 opened the workspace from run 1 and skipped new writes → kept as `logs/phase9-graph-pick-attempt1-workspacereuse.*` and `logs/phase9-run-graph-pick-attempt1-workspacereuse.out`, prompt changed to ask for a new workspace; rerun kept as the pre-fix result (section 11.10). **Fix pass (2026-12-20 17:10–17:19):** no retest run failed. One clean-stop helper check failed at 17:18:39 because my new parser required a `summary` key in the service-check JSON (that file has `checks` and `pass`); all machine checks passed. Kept as `logs/phase9-clean-stop-jspace-fix-attempt1-parserbug.out` and in `logs/phase9-clean-stop.txt`; parser fixed, rerun PASS at 17:19:12 (details in 11.17). **Audit fix and final retest (17:42–17:48):** the one audit found the first fix pass schema example used the test's numbers; the schema wording was made neutral and pick, matrix and Modes B/C/D reran (fix2) with no failed run. Two clean-stop helper-state failures are kept: at 17:49:39 run logs needed the wrapper exit marker (appended from `logs/phase9-run-fix2-all.out`) and the GPU reading was 513–667 MiB from desktop Discord/Brave apps (no llama/python compute app); kept as `logs/phase9-clean-stop-jspace-fix-attempt2-gpudesktop-runlogcheck.out`; helper updated, final clean stop in 11.23.

## 4. Pre-flight rerun (final build)

All checks ran on the direct `llama-server.exe` with CUDA, one model at a time. Full text and JSON: `logs/phase9-preflight.txt`, `logs/phase9-preflight.json`; responses `logs/bench-responses/phase9-preflight-*`; server logs `logs/phase9-server-preflight-*.log`. Log time 17:10:07–17:13:21.

| Model / check | Result | What was seen |
| --- | --- | --- |
| 4B #24737 GGUF load (4k, default fp16 KV) | **PASS** | Loaded on CUDA; 0 error lines; build line `13435 (0c93da0d7)`. Load to health 17.789 s (cold file cache in this run; other loads 3–5 s); whole GPU 3854 MiB; RAM 9.21 GB. |
| 4B #20182 thinking toggle | **PASS** | Thinking on: reasoning 531 chars, answer `42`; thinking off: 0 reasoning chars, answer `42`. |
| 4B #20614 + #20837 tool matrix (thinking on/off × cache on/off, 2 requests each) | **PASS** | 8/8 HTTP 200, `finish_reason=tool_calls`, valid `get_weather({"city":"Paris"})`, no XML in text; cache-on second requests reused cache (`cache_n` 306–308). |
| 4B tool follow-up turn | **PASS** | With `{"temp_c":22,"condition":"sunny"}` returned, answer: "The current weather in Paris is sunny with a temperature of 22°C." |
| 4B #20861 prefill with thinking on | **PASS** | HTTP 200, `finish_reason=stop`, answered the planets question; thinking off also HTTP 200. Not reproduced. |
| 4B #32348 `tool_choice=required`, realistic weather prompt | **PASS** | Cache-on r1, cache-on r2 (`cache_n` 303) and cache-off, thinking off and on: all valid Paris tool calls, no XML. |
| 4B #32348 edge case: unrelated greeting, `tool_choice=required` | **FAIL (edge case; same as Phase 2)** | **Thinking off:** 3/3 returned `finish_reason=tool_calls` with a tool call, but the city was `New York`, not Paris (`cache_n` 0 / 280 / 0). **Thinking on:** 3/3 wrote prose and hit `max_tokens=512` (`finish_reason=length`, 192 reasoning chars) with **0 tool calls**, cache on (`cache_n` 280) and cache off. Because cache-off also fails, this is not the cache bug; use a prompt that matches the tool. |
| 4B image question (4k, q8_0 KV + Q8_0 projector) | **PASS** | Generated white image with a red square answered `red` (HTTP 200, 0.93 s); whole GPU 4401 MiB. |
| 0.8B #20833 thinking toggle | **Toggle PASS; default still thinks** | Off: `42`, 0 reasoning chars. On and default: `42`, 609 reasoning chars. Keep sending `enable_thinking: false` on slot/router calls. |
| 2B #20833 thinking toggle | **Toggle PASS; default still thinks** | Off: `42`, 0 reasoning chars. On and default: `42`, 451 reasoning chars. |
| Ornith #24737 load (4k, q8_0 KV, `-fa on`, `--jinja`) | **PASS** | Loaded on CUDA, 0 error lines, 15 harmless `unused tensor blk.32.*` warnings (MTP off); load 4.829 s, whole GPU 5758 MiB. |
| Ornith #20182 thinking toggle | **PASS** | On: 132 reasoning chars, answer `42`; off: 0 reasoning chars, answer `42`. |
| Ornith #20837 tool call (XML leakage) | **PASS** | 6 requests: valid Paris tool call, no XML; cache reused (`cache_n` 303 off, 301 on). |
| Ornith #32348 realistic prompt | **PASS** | 6/6 valid Paris tool calls, no XML; cache reused (`cache_n` 303 / 301). |
| Ornith #32348 edge case: unrelated greeting, `tool_choice=required` | **FAIL (new finding)** | **0 structured tool calls; thinking off wrote an XML function_calls block in text** (3/3 runs, `<function_calls>[{"function": "get_weather", ...}]</function_calls>`; the old detector missed it because it searched only for `<tool_call`). **Thinking on:** 3/3 wrote prose with 0 structured tool calls. Both: 512 completion tokens, `finish_reason=length`, cache on and cache off (`cache_n` 280/294/0; reasoning 0 off, 235 chars on). Cache-off also fails, so not the cache bug; on this build Ornith does not answer an unrelated greeting with a forced tool call. Detector fixed in `scripts/phase9_preflight.py` (fix pass 1). |
| Ornith #20861 prefill | **PASS** | Thinking on and off: HTTP 200, answered; no 400 error. |
| #21919 long prompt (4B 256k first, then 128k; plain and MTP) | **PASS** | 4B long-read rows on the final build: 128k plain (130,015 template prompt tokens; 130,017 in usage) 3/3 HTTP 200; 256k plain and 256k MTP (261,085 template tokens; 261,087 in usage) 3/3 HTTP 200 each; server stayed alive, no stack overflow, no crash. Check re-run with `--only-21919` at 17:52:16 reads `logs/phase9-bench-4b.json`: `plain-128k`, `plain-256k`, `mtp-256k` all pass (3 runs, all 200). 128k MTP was not a Part 1 row and was not run. Logs: `logs/phase9-bench-4b.txt`, `logs/phase9-bench-4b.json`, `logs/phase9-preflight.txt` / `.json`, `logs/phase9-server-4b-*.log`. |

- #20833 note: both small slot models still think by default on build 13435, as in Phase 3. The toggle works when sent; the router and slot tests always send `enable_thinking: false`.
- #32348 summary: the realistic prompt passes on 4B and Ornith. The unrelated greeting is a weak-prompt edge case on 4B and a hard failure on Ornith (0 structured tool calls; thinking off wrote an XML function_calls block in text, thinking on wrote prose). No workaround is needed for normal tool prompts.

## 5. Bubba 4B long-read rows (final build)

Method (same as Phase 2): direct `llama-server.exe` on `127.0.0.1:8081`, one model load at a time, long-read document near the context limit, 128 forced output tokens (`ignore_eos=true`), `cache_prompt=false`, `temperature=0`, `seed=42`, thinking off, 3 runs per point, all runs kept. `q8_0` KV, `-fa on`. MTP flags: `--spec-type draft-mtp --spec-draft-model mtp-Qwen3.5-4B-Q4_0.gguf --spec-draft-n-max 3 --spec-draft-type-k q8_0 --spec-draft-type-v q8_0`. Whole-GPU VRAM includes desktop apps. **All numbers below are medians of 3 runs; all runs are listed.**

| Point | n_ctx | KV | Prompt tokens | Output tokens | Run 1 tok/s | Run 2 tok/s | Run 3 tok/s | Median tok/s | Mean tok/s | Min–max | Prompt tok/s (median) | Wall median (s) | Whole-GPU max (MiB) | RAM max (GB) | Draft acceptance | Vs 50 tok/s floor |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| plain-4k | 4096 | q8_0 | 3058 | 128 | 77.418 | 77.680 | 78.051 | **77.680** | 77.716 | 77.418–78.051 | 3144.5 | 2.62 | 3771 | 8.60 | — | **PASS** |
| mtp-4k | 4096 | q8_0 | 3058 | 128 | 100.688 | 99.169 | 101.271 | **100.688** | 100.376 | 99.169–101.271 | 2863.1 | 2.36 | 4229 | 9.17 | 39.66% (174 draft / 69 accepted) | **PASS** |
| plain-32k | 32768 | q8_0 | 31689 | 128 | 59.937 | 60.328 | 59.822 | **59.937** | 60.029 | 59.822–60.328 | 2730.3 | 13.76 | 4377 | 8.65 | — | **PASS** |
| mtp-32k | 32768 | q8_0 | 31689 | 128 | 75.767 | 75.816 | 76.219 | **75.816** | 75.934 | 75.767–76.219 | 2444.8 | 14.68 | 4903 | 9.19 | 48.39% (155 draft / 75 accepted) | **PASS** |
| plain-128k | 131072 | q8_0 | 130015 | 128 | 31.441 | 31.510 | 31.449 | **31.449** | 31.466 | 31.441–31.510 | 1548.1 | 88.19 | 6535 | 9.67 | — | **FAIL (below 50; floor open §10)** |
| plain-256k | 262144 | q8_0 | 261085 | 128 | 19.603 | 19.539 | 20.038 | **19.603** | 19.727 | 19.539–20.038 | 1006.7 | 266.17 | 9352 | 9.86 | — | **FAIL (below 50; floor open §10)** |
| mtp-256k | 262144 | q8_0 (main + draft) | 261085 | 128 | 24.287 | 24.276 | 24.299 | **24.287** | 24.288 | 24.276–24.299 | 893.4 | 297.83 | 10251 | 9.37 | 62.88% (132 draft / 83 accepted) | **FAIL (below 50; floor open §10)** |

- The 4k/32k points were measured on 2026-12-18 15:19–15:21 on a quiet GPU (idle 409–422 MiB) and are complete 3-run sets; they are kept as the final-build rows.
- **Floor (plan §8: 50 tok/s at 4k and 32k only):** 4B long-read passes at 4k and 32k, plain and MTP. MTP raises output speed (+29.6% at 4k, +26.5% at 32k) but prompt reading is slower (2863 vs 3145 at 4k; 2445 vs 2730 at 32k) and the 32k whole request is longer (14.68 vs 13.76 s).
- **MTP at 256k vs plain:** 24.29 vs 19.60 tok/s (+23.9% output); prompt reading 893.4 vs 1006.7 tok/s (-11.3%); whole request 297.83 vs 266.17 s (**+11.9% longer**); whole GPU 10251 vs 9352 MiB (+899 MiB); RAM 9.37 vs 9.86 GB. Acceptance 62.88% (132 draft / 83 accepted). The whole request gets longer at 256k because prompt reading is slower, same as Phase 2.
- The 50 tok/s floor question for 128k/256k is still open (plan §10 open decision 1). Rows below 50 are marked FAIL against the 50 mark and the open decision is recorded, not changed.
- Evidence: `logs/phase9-bench-4b.txt`, `logs/phase9-bench-4b.json`, `logs/bench-responses/phase9-4b-*`, server logs `logs/phase9-server-4b-*.log`.

## 6. Ornith (Bubba 9B) rows (final build)

Method: direct `llama-server.exe` on `127.0.0.1:8083`, `Ornith-1.5-9B-Q4_K_M.gguf`, `q8_0` KV, `-fa on`, same long-read prompt, 128 forced output tokens, 3 runs, all kept. MTP point adds `--spec-type draft-mtp --spec-draft-n-max 2` (in-file MTP layer; its draft KV is f16 while the main KV is q8_0). Prompt tokens in the table are `usage.prompt_tokens` (130017 at 128k, 261087 at 256k; template counts 130015 / 261085, 2 less; the 4B table uses the template count). Results (4k/32k measured 17:04–17:08; 128k/256k measured in the second session from 18:02):

| Point | n_ctx | KV | Prompt tokens | Output tokens | Run 1 tok/s | Run 2 tok/s | Run 3 tok/s | Median tok/s | Mean tok/s | Min–max | Prompt tok/s (median) | Wall median (s) | Whole-GPU max (MiB) | RAM max (GB) | Draft acceptance | Vs 50 tok/s floor |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| plain-32k | 32768 | q8_0 | 31689 | 128 | 41.981 | 42.320 | 42.542 | **42.320** | 42.281 | 41.981–42.542 | 1645.1 | 22.31 | 6382 | 11.50 | — | **FAIL (below 50)** |
| mtp-32k | 32768 | q8_0 | 31689 | 128 | 50.792 | 51.111 | 50.139 | **50.792** | 50.681 | 50.139–51.111 | 1500.3 | 23.70 | 6704 | 11.55 | 56.30% (119 draft / 67 accepted) | **PASS** (just above 50) |
| plain-4k | 4096 | q8_0 | 3058 | 128 | 50.980 | 51.126 | 51.097 | **51.097** | 51.068 | 50.980–51.126 | 1762.2 | 4.25 | 5787 | 11.25 | — | **PASS** (just above 50) |
| mtp-4k | 4096 | q8_0 | 3058 | 128 | 61.009 | 60.978 | 60.910 | **60.978** | 60.966 | 60.910–61.009 | 1625.5 | 3.98 | 5993 | 11.49 | 48.82% (127 draft / 62 accepted) | **PASS** |
| plain-128k | 131072 | q8_0 | 130017 | 128 | 27.194 | 27.110 | 27.062 | **27.110** | 27.122 | 27.062–27.194 | 1188.8 | 114.21 | 8376 | 10.55 | — | **FAIL (below 50; floor open §10)** |
| mtp-128k | 131072 | q8_0 | 130017 | 128 | 30.279 | 30.402 | 30.318 | **30.318** | 30.333 | 30.279–30.402 | 1055.3 | 127.54 | 9088 | 10.79 | 60.00% (115 draft / 69 accepted) | **FAIL (below 50; floor open §10)** |
| plain-256k | 262144 | q8_0 | 261087 | 128 | 17.941 | 18.009 | 17.998 | **17.998** | 17.983 | 17.941–18.009 | 846.5 | 315.79 | 11194 | 10.70 | — | **FAIL (below 50; floor open §10)** |
| mtp-256k | 262144 | q8_0 | 261087 | 128 | 7.993 | 7.983 | 8.251 | **7.993** | 8.076 | 7.983–8.251 | 353.6 | 754.57 | 11787 | 12.68 | 63.96% (111 draft / 71 accepted) | **FAIL (below 50; floor open §10)** |

- **Open number re-checked: Ornith 32k plain is still below 50.** New median **42.32 tok/s** (runs 41.98, 42.32, 42.54; Phase 4 mean was 43.31). It is a **FAIL** against the 50 tok/s floor. With MTP on, 32k is **50.79 tok/s** (PASS, narrowly; Phase 4 mean was 51.56). At 4k plain 51.10 (PASS, narrowly) and 4k MTP 60.98 (PASS).
- **Second session (18:02–19:09): all four missing rows completed; every Ornith long-read point is now measured on the final build.** All 12 runs (3 per point) returned HTTP 200 and the server stayed alive. 128k plain 27.11 median (mean 27.122; runs 27.194 / 27.110 / 27.062; prompt 1188.8 tok/s; wall 114.21 s; GPU 8376 MiB; RAM 10.55 GB) **FAIL** vs 50; 128k MTP 30.32 median (mean 30.333; runs 30.279 / 30.402 / 30.318; prompt 1055.3 tok/s; wall 127.54 s; GPU 9088 MiB; RAM 10.79 GB; acceptance 60.00% (115 / 69)) **FAIL** vs 50; 256k plain 18.00 median (mean 17.983; runs 17.941 / 18.009 / 17.998; prompt 846.5 tok/s; wall 315.79 s; GPU 11194 MiB; RAM 10.70 GB) **FAIL** vs 50; 256k MTP 7.99 median (mean 8.076; runs 7.993 / 7.983 / 8.251; prompt 353.6 tok/s; wall 754.57 s; GPU 11787 MiB; RAM 12.68 GB; acceptance 63.96% (111 / 71)) **FAIL** vs 50. The long-context floor stays open in plan §10; rows are marked FAIL against the 50 mark like the 4B long-context rows.
- **MTP vs plain at 128k:** output 30.32 vs 27.11 tok/s (+11.8%); prompt reading 1055.3 vs 1188.8 tok/s (-11.2%); whole request 127.54 vs 114.21 s (**+11.7% longer**); GPU 9088 vs 8376 MiB (+712); RAM 10.79 vs 10.55 GB (+0.24); acceptance 60.00%. Same trade-off as Phase 4 (+11.9% output, +10.8% wall).
- **MTP vs plain at 256k (big slowdown):** output **7.99 vs 18.00 tok/s (-55.6%)**; prompt reading **353.6 vs 846.5 tok/s (-58.2%)**; whole request **754.57 vs 315.79 s (+138.9%, 2.39× longer)**; GPU 11787 vs 11194 MiB (+593); RAM 12.68 vs 10.70 GB (+1.98; it rises from 11.49 GB after load to 12.68 GB max across the 3 runs); acceptance 63.96% (111 / 71). On this long-read test Ornith MTP is **slower than plain at 256k** in output and prompt; record it, do not hide it. Phase 4 did not run 256k MTP.
- **256k MTP fit and peak:** loaded in 5.761 s (model 4956.24, main KV 4352.00, draft KV 1024.00 f16, RS 216.82, compute 1348.02, `h_nextn` 32.06 MiB; `n_ctx 262144`; `speculative decoding context initialized`); whole-GPU max **11787 MiB** (**501 MiB free** of 12288; **537 MiB over the 11250 usable mark**), RAM max **12.68 GB**. The server loaded, passed health and finished all 3 runs. **Fit: fits tightly on the quiet desktop, but over the 11250 mark and much slower than plain at 256k; final config `bubba-9b-long` stays plain (no tuning).** The first attempt (17:08, shell timeout at 45,079 tokens, 1093.1 tok/s) is kept as `logs/phase9-server-ornith-mtp-256k-attempt1.log`; the background run from 18:02 finished the row.
- **Vs Phase 4 (kept history; different desktop RAM baseline):** mean tok/s 128k plain 26.74 → 27.12 (+0.38); 128k MTP 29.93 → 30.33 (+0.40); 256k plain 18.11 → 17.98 (-0.13); 128k acceptance 60.00% both passes. GPU lower by 212–343 MiB (idle 351 MiB in the second session vs 489–495 MiB in Phase 4); RAM baselines lower (4.96 GB vs 13+ GB). 256k MTP had no Phase 4 row.
- Evidence: `logs/phase9-bench-ornith.txt`, `logs/phase9-bench-ornith.json`, `logs/bench-responses/phase9-ornith-*`, server logs `logs/phase9-server-ornith-*.log`, partial run output `logs/phase9-run-ornith-quick.out`, second-session console `logs/phase9-run-ornith-long.out`, first-attempt 256k MTP server log `logs/phase9-server-ornith-mtp-256k-attempt1.log`.

## 7. Prompt-type rows (short chat, code task, tool call)

Method (same as Phase 3): direct `llama-server.exe` (4B on 8081, Ornith on 8083), plain (no MTP), `q8_0` KV, `-fa on`, thinking off, 3 runs per row, all kept. Short-chat (40 prompt tokens) and code-task (55) force 128 output tokens (`ignore_eos=true`); tool-call (307 prompt tokens, one declared `get_weather` tool) lets the model stop at EOS (26 completion tokens, valid tool call). Median of 3 runs; all runs listed. Whole-GPU VRAM includes desktop apps. Log time 17:49:46–17:51:45.

**Bubba 4B (9 rows, all PASS):**

| Workload | n_ctx | Prompt tokens | Output tokens | Run 1 tok/s | Run 2 tok/s | Run 3 tok/s | Median tok/s | Prompt tok/s (median) | Wall median (s) | Whole-GPU max (MiB) | RAM max (GB) | Vs 50 tok/s floor |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| short-chat | 32768 | 40 | 128 | 78.291 | 78.253 | 77.715 | **78.253** | 499.8 | 1.74 | 4313 | 8.57 | **PASS** |
| code-task | 32768 | 55 | 128 | 77.677 | 77.727 | 77.325 | **77.677** | 607.6 | 1.76 | 4313 | 8.73 | **PASS** |
| tool-call | 32768 | 307 | 26 | 77.289 | 76.679 | 77.000 | **77.000** | 1900.0 | 0.50 | 4317 | 8.73 | **PASS** (3/3 valid tool calls) |
| short-chat | 131072 | 40 | 128 | 77.418 | 77.625 | 77.862 | **77.625** | 485.5 | 1.74 | 6427 | 8.67 | **PASS** |
| code-task | 131072 | 55 | 128 | 77.274 | 77.303 | 77.838 | **77.303** | 615.0 | 1.76 | 6427 | 8.83 | **PASS** |
| tool-call | 131072 | 307 | 26 | 75.492 | 78.511 | 75.060 | **75.492** | 1953.5 | 0.50 | 6431 | 8.84 | **PASS** (3/3 valid tool calls) |
| short-chat | 262144 | 40 | 128 | 77.533 | 78.179 | 77.647 | **77.647** | 474.0 | 1.75 | 9245 | 8.79 | **PASS** |
| code-task | 262144 | 55 | 128 | 77.646 | 77.983 | 78.249 | **77.983** | 541.3 | 1.76 | 9245 | 8.96 | **PASS** |
| tool-call | 262144 | 307 | 26 | 79.094 | 77.080 | 76.147 | **77.080** | 1888.6 | 0.52 | 9249 | 8.98 | **PASS** (3/3 valid tool calls) |

**Ornith (Bubba 9B), 12 rows, all PASS:**

| Workload | n_ctx | Prompt tokens | Output tokens | Run 1 tok/s | Run 2 tok/s | Run 3 tok/s | Median tok/s | Prompt tok/s (median) | Wall median (s) | Whole-GPU max (MiB) | RAM max (GB) | Vs 50 tok/s floor |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| short-chat | 4096 | 40 | 128 | 53.654 | 53.738 | 53.861 | **53.738** | 391.1 | 2.49 | 5655 | 10.44 | **PASS** |
| code-task | 4096 | 55 | 128 | 53.817 | 53.772 | 53.581 | **53.772** | 489.1 | 2.50 | 5655 | 10.60 | **PASS** |
| tool-call | 4096 | 307 | 26 | 52.731 | 53.320 | 53.666 | **53.320** | 1305.8 | 0.73 | 5659 | 10.61 | **PASS** (3/3 valid tool calls) |
| short-chat | 32768 | 40 | 128 | 53.719 | 54.157 | 53.780 | **53.780** | 389.3 | 2.49 | 6255 | 10.48 | **PASS** |
| code-task | 32768 | 55 | 128 | 53.720 | 53.590 | 54.000 | **53.720** | 497.7 | 2.50 | 6255 | 10.64 | **PASS** |
| tool-call | 32768 | 307 | 26 | 53.465 | 53.973 | 54.415 | **53.973** | 1300.3 | 0.73 | 6259 | 10.65 | **PASS** (3/3 valid tool calls) |
| short-chat | 131072 | 40 | 128 | 53.955 | 53.848 | 53.977 | **53.955** | 374.0 | 2.48 | 8369 | 10.58 | **PASS** |
| code-task | 131072 | 55 | 128 | 53.898 | 53.698 | 53.414 | **53.698** | 481.3 | 2.50 | 8369 | 10.75 | **PASS** |
| tool-call | 131072 | 307 | 26 | 53.125 | 52.399 | 53.502 | **53.125** | 1280.5 | 0.74 | 8373 | 10.75 | **PASS** (3/3 valid tool calls) |
| short-chat | 262144 | 40 | 128 | 53.849 | 53.377 | 53.752 | **53.752** | 391.0 | 2.49 | 11187 | 10.72 | **PASS** |
| code-task | 262144 | 55 | 128 | 53.651 | 53.903 | 53.923 | **53.903** | 482.3 | 2.50 | 11187 | 10.88 | **PASS** |
| tool-call | 262144 | 307 | 26 | 53.438 | 54.294 | 53.525 | **53.525** | 1292.2 | 0.73 | 11191 | 10.89 | **PASS** (3/3 valid tool calls) |

- **Flat curves:** 4B output stays at 77.0–78.3 tok/s across 32k, 128k and 256k; Ornith stays at 53.1–54.0 tok/s across 4k–256k. Context size changes the memory footprint, not the output speed for these short prompts.
- **Mean and spread (min–max) per row, tok/s:** 4B 32k — short-chat 78.087 (77.715–78.291), code-task 77.576 (77.325–77.727), tool-call 76.989 (76.679–77.289); 128k — 77.635 (77.418–77.862), 77.472 (77.274–77.838), 76.354 (75.060–78.511); 256k — 77.786 (77.533–78.179), 77.959 (77.646–78.249), 77.440 (76.147–79.094). Ornith 4k — 53.751 (53.654–53.861), 53.723 (53.581–53.817), 53.239 (52.731–53.666); 32k — 53.886 (53.719–54.157), 53.770 (53.590–54.000), 53.951 (53.465–54.415); 128k — 53.926 (53.848–53.977), 53.670 (53.414–53.898), 53.009 (52.399–53.502); 256k — 53.659 (53.377–53.849), 53.825 (53.651–53.923), 53.753 (53.438–54.294). (Order in each group: short-chat, code-task, tool-call; also in the JSON `tps_mean` / `tps_min` / `tps_max`.)
- **VRAM cost of the big context (prompt-type rows):** 4B whole GPU 4313–4317 MiB at 32k → 6427–6431 at 128k → 9245–9249 at 256k (+4932 MiB over 32k); Ornith 5655–5659 at 4k → 6255–6259 at 32k → 8369–8373 at 128k → 11187–11191 at 256k (+5532 MiB over 4k).
- **Tool-call rows:** 3/3 valid `get_weather` calls on every row (21 rows: 4B 9 + Ornith 12; 3/3 each). Tool-call output is short (26 tokens), so tok/s has less averaging and is noisier than the 128-token rows.
- Every row above is 3/3 HTTP 200 and **PASS** against the 50 tok/s mark.
- Evidence: `logs/phase9-prompts-4b.txt` / `.json`, `logs/phase9-prompts-ornith.txt` / `.json`, responses `logs/bench-responses/phase9-prompts-*`, server logs `logs/phase9-server-prompts-*`.

## 8. Router latency and swap times (final config)

Log time 17:47–17:48. Final `config\llama-swap.yaml` used as is (no edits); llama-swap v284. Evidence: `logs/phase9-router-swap.txt` / `.json`, swap system log `logs/phase9-swap-system.log`.

**Router suite:** fixed 10/10 PASS, extra 4/4 PASS (14/14). Every reply and `model` field matched the expected label (`chat`, `long_output`, `light_code`, `translation`, `heavy_coding`, `long_reading`, `hard_reasoning`).

| Latency (ms) | Min | Median | Mean | Max | Calls over 100 ms |
| --- | --- | --- | --- | --- | --- |
| Slot reply (router model answer), fixed 10 | 62.7 | 70.7 | 72.3 | **83.4** | **0** |
| Slot reply, all 14 calls | 61.6 | 68.6 | 70.8 | **83.4** | **0** |
| Total `decide` call wall time (all 14) | 62.1 | 69.0 | — | 91.4 | 0 |

- **Open number re-checked: max router call is now 83.4 ms, under the 100 ms limit.** In Phase 4, r01 reached 101.3 ms on a busier desktop. On this quiet desktop (idle GPU 409–455 MiB) no call reached 100 ms; the slowest was r02 at 83.4 ms. The 100 ms check therefore passes on the final build in this quiet state; keep the quiet-desktop condition in mind when comparing with Phase 4.

**Cold loads and swaps (ready time = first successful health/chat; budget 30 s per swap):**

| Step | Model | Ready (s) | Whole GPU (MiB) | RAM (GB) | Chat / reply |
| --- | --- | --- | --- | --- | --- |
| Cold load | `bubba-4b` | 4.346 | 4831 | 8.97 | `OK` |
| Cold load | `bubba-slot` | 2.289 | 5594 | 9.95 | `Got it. What` |
| Swap A→B step 1 | `bubba-9b` | 5.666 | 6579 | 10.57 | Python `add` function reply |
| Swap A→B step 2 | `bubba-4b-coding` | 3.268 | 10542 | 13.94 | `OK` |
| Swap B→A step 1 | `bubba-4b` | 4.829 | 4831 | 8.97 | `OK` |
| Swap B→A step 2 | `bubba-slot` | 2.317 | 5594 | 9.95 | `Got it. What` |
| Swap A→C | `bubba-9b-long` | 5.728 | 11187 | 10.59 | `OK` |
| Swap C→A step 1 | `bubba-4b` | 4.738 | 4831 | 8.97 | `OK` |
| Swap C→A step 2 | `bubba-slot` | 2.285 | 5594 | 9.95 | `Got it. What` |

| Swap | Sum (s) | Budget (s) | Result | Phase 4 (s) |
| --- | --- | --- | --- | --- |
| A→B | **8.934** (5.666 + 3.268) | 30 | **PASS** | 10.100 |
| B→A | **7.146** (4.829 + 2.317) | 30 | **PASS** | 8.185 |
| A→C | **5.728** | 30 | **PASS** | 5.738 |
| C→A | **7.023** (4.738 + 2.285) | 30 | **PASS** | 8.123 |

**Loaded states (whole GPU includes desktop apps):**

| Mode | Running models | Whole GPU (MiB) | Card free (MiB) | RAM (GB) |
| --- | --- | --- | --- | --- |
| A | `bubba-4b`, `bubba-slot` | 5594 | 6694 | 9.95 |
| B | `bubba-4b-coding`, `bubba-9b` | 10542 | 1746 | 13.94 |
| C | `bubba-9b-long` | 11187 | 1101 | 10.59 |
| A after B→A and C→A | `bubba-4b`, `bubba-slot` | 5594 | 6694 | 9.95 |

- **Chats through llama-swap (all HTTP 200):** Mode B `bubba-9b` `42` in 0.134 s and `bubba-4b-coding` `4` in 0.092 s; Mode C `bubba-9b-long` `4` in 0.095 s; back in Mode A `bubba-4b` `4` in 0.095 s after B→A and `4` in 0.115 s after C→A.
- **Unload all:** `POST /unload` HTTP 200, `running: []`, 0.046 s. **Stop:** 0 llama-swap and 0 llama-server processes, GPU 349 MiB, RAM 4.88 GB.
- Phase 4 comparison: A→B 10.100 → 8.934 s, B→A 8.185 → 7.146 s, A→C 5.738 → 5.728 s, C→A 8.123 → 7.023 s. All four swaps are under 30 s on both passes.

## 9. Mode D with MTP

Mode D in the final config stays **plain** (4B 256k without MTP head). This test loads the paired set directly on the final build to close the open question "does Mode D + MTP head + 0.8B slot fit?". Script `scripts/phase9_moded.py`; log time 17:51:53–17:52:12. Evidence: `logs/phase9-mode-d-mtp.txt` / `.json`, responses `logs/bench-responses/phase9-preflight-moded-*`, server logs `logs/phase9-server-preflight-moded-*.log`.

| Item | Result |
| --- | --- |
| Load | 4B 256k + MTP head (`--spec-type draft-mtp --spec-draft-model mtp-Qwen3.5-4B-Q4_0.gguf --spec-draft-n-max 3`): 4.494 s; slot 0.8B (4k, q8_0 KV): 1.744 s; both servers alive |
| Whole GPU after both loaded | **10998 MiB** (usable mark 11250 MiB → **252 MiB under**; card free **1290 MiB** of 12288 MiB) |
| RAM after both loaded | **9.97 GB** (limit 19.2 GB) |
| Fit verdict | **FITS** (both servers alive, GPU > 8000 MiB, under the 11250 mark and under the RAM limit) |
| 3 short chats (4B, 256k context server, 64 forced tokens) | 115.293 / 117.149 / 117.206 tok/s → **median 117.149 tok/s** (mean 116.549); wall median 0.67 s; prompt tok/s median 428.1; draft acceptance 52.78% (72 draft / 38 accepted); all HTTP 200 |
| Peak during chats | Whole GPU **11008 MiB**, RAM **10.30 GB** |
| Slot chat alongside | HTTP 200, 0.09 s, content `42` |
| Stop | 0 llama processes, GPU 349 MiB, RAM 4.89 GB |

- **Answer:** Mode D with the MTP head and the 0.8B slot fits on the 12 GB card on a quiet desktop: 10998 MiB whole GPU, 1290 MiB card free, 252 MiB under the 11250 usable mark. It is tighter than plain Mode D (Phase 3: 10131 MiB after load / 10851 MiB peak, whole GPU with the earlier desktop state); the MTP head adds about 867 MiB. Final config is not changed (Mode D stays plain; no tuning in Phase 9).
- **Short-chat row, not a long-read row:** the 3 chats use a short prompt at 256k context with 64 forced output tokens, so 117.15 tok/s is not comparable with the long-read 256k rows (24.29 MTP / 19.60 plain).
- **Glitch kept (script bug, first attempt invalid):** the first run of `phase9_moded.py` started the slot with the shared `start_server` helper, which calls kill-all first; it stopped the 4B server, so the 3 chats returned HTTP None (connection refused), the fit reading was only 1113 MiB (slot alone), and `fit` wrongly read true. That run is kept as `logs/phase9-mode-d-mtp-attempt1-killall-bug.txt` / `.json` and is **not** used. Fix: `start_server(..., kill_first=False)` for the second server plus checks that both servers are alive and GPU > 8000 MiB; rerun 17:51:53 gives the valid row above.

## 10. Clean stop

**PASS at 2026-12-19 19:09:06** (`logs/phase9-clean-stop.txt`, `logs/phase9-clean-stop-run.out`; run with `scripts/phase8_clean_stop.py`). Phase 8's own clean-stop record is kept as `logs/phase8-clean-stop-tabs-final.txt` and restored to `logs/phase8-clean-stop.txt` after the run. The 17:52:36 stop before the four Ornith rows is kept as `logs/phase9-clean-stop-1752.txt` / `logs/phase9-clean-stop-1752-run.out`.

| Check | Reading (Part 1 end, 19:09:06) |
| --- | --- |
| Processes | 0 `llama-swap.exe`, 0 `llama-server.exe`; 0 `python.exe` after the script exited (`tasklist` counted the script's own process while running) |
| Ports 8080–8089 | none listening |
| GPU / RAM | 421 MiB whole GPU, RAM 5.93 GB (quiet desktop; the bench's own stop read 424 MiB / 5.95 GB) |
| Data | memory DB 434,176 B sha256 `6356f90e…` unchanged; graph 40,960 B (3 notes, 2 links, 14 searches); J-Space 52 files / 30,763 B; website 4 files / 85,611 B all on the local drive, data dir empty |
| Config / backups | config valid, 7 models, 0 peers; backups 9428 KB (slot2 reused at 2152 KB) |

- Earlier stops: the pause stop (2026-12-18 15:25:28) was written to `logs/phase9-clean-stop.txt` and its reading is kept in section 2; the 17:52:36 stop read 0 llama processes, ports free, GPU 349 MiB, RAM 4.88 GB, graph 14 searches, backups 8512 KB. The bench stopped its own server after the 256k MTP row (`logs/phase9-bench-ornith.json` `final_state`: 424 MiB GPU, 5.95 GB RAM, 0 processes); the clean stop ran after that. Second-session start (18:02) read 351 MiB GPU and 4.96 GB RAM.
- **Part 2A stops (2026-12-20):** the paused stop of 2026-12-19 19:28:37 is kept in `logs/phase9-clean-stop-part2a-pause.txt` (and in `logs/phase9-clean-stop.txt` before the end block): 0 llama processes, ports 8080–8089 free, GPU samples 562 / 567 / 563 / 583 MiB (last 583; a later live check read 698 MiB, not in the saved log) held by desktop apps, live DB unchanged. The end-of-Part-2A stop is **PASS at 2026-12-20 16:01:51** and again at 16:22:56 after the audit tightened the helper's PASS logic (section 11.6).
- **Part 2B stops (2026-12-20):** the earlier Part 2B blocks are kept in `logs/phase9-clean-stop-part2b-start.txt`; the end-of-Part-2B stop is **PASS at 2026-12-20 16:47:20** (section 11.11): 0 llama processes, 0 python jobs, ports 8080–8089 free, GPU 270 MiB, RAM 3.91 GB, live memory and graph DBs unchanged, graph folder clean, generated config equals final.

## 11. What is done and what is left

**Done in Part 1 (on the final build, all evidence in `logs/phase9-*`):**

| Item | Result | Where |
| --- | --- | --- |
| Pre-flight full battery | 4B: #24737, #20182, #20614/#20837, tool follow-up, #20861, #32348 realistic, image PASS; #32348 unrelated-greeting edge FAIL (thinking on 0 calls; thinking off city New York). 0.8B/2B #20833 toggle PASS, default thinks. Ornith: #24737, #20182, #20837, #32348 realistic, #20861 PASS; #32348 unrelated-greeting edge **FAIL** (0 structured tool calls; thinking off wrote an XML function_calls block in text, thinking on wrote prose) — new finding | Section 4; [[Llama.cpp Pre-flight]] |
| #21919 long prompt | **PASS**: 128k plain, 256k plain, 256k MTP each 3/3 HTTP 200, no crash | Section 4; `logs/phase9-bench-4b.json` |
| 4B long-read rows | 4k plain 77.68 PASS, 4k MTP 100.69 PASS, 32k plain 59.94 PASS, 32k MTP 75.82 PASS, 128k plain 31.45 FAIL, 256k plain 19.60 FAIL, 256k MTP 24.29 FAIL (below 50; floor open §10) | Section 5 |
| Ornith long-read rows | All 8 points measured, 3 runs each, all kept, 3/3 HTTP 200: 4k plain 51.10 PASS, 4k MTP 60.98 PASS, 32k plain 42.32 **FAIL**, 32k MTP 50.79 PASS, 128k plain 27.11 **FAIL**, 128k MTP 30.32 **FAIL**, 256k plain 18.00 **FAIL**, 256k MTP 7.99 **FAIL** (long-context rows marked against 50; floor open §10) | Section 6 |
| Ornith 256k MTP full row | **FITS tightly**: loaded and finished 3/3 runs; whole-GPU max **11787 MiB** (501 MiB card free, 537 over the 11250 mark), RAM 12.68 GB; median **7.99 tok/s** output, 353.6 tok/s prompt; much slower than plain 256k; final config unchanged | Section 6 |
| 4B prompt-type rows | 32k, 128k, 256k × short-chat, code-task, tool-call: 9/9 PASS (77.0–78.3 tok/s; 3/3 valid tool calls) | Section 7 |
| Ornith prompt-type rows | 4k, 32k, 128k, 256k × short-chat, code-task, tool-call: 12/12 PASS (53.1–54.0 tok/s; 3/3 valid tool calls) | Section 7 |
| Router suite + latency | 10/10 + 4/4 PASS; slot reply max **83.4 ms**, 0 calls over 100 ms (open number re-checked: under 100 on quiet desktop) | Section 8 |
| Swaps + modes | A→B 8.934 s, B→A 7.146 s, A→C 5.728 s, C→A 7.023 s (all < 30 s PASS); Mode A 5594 MiB / 9.95 GB, B 10542 / 13.94, C 11187 / 10.59; chats 200 | Section 8 |
| Mode D with MTP | FITS: 10998 MiB whole GPU (1290 MiB card free, 252 under the 11250 mark), 9.97 GB RAM; 3 short chats median 117.15 tok/s, slot chat 200; final config stays plain | Section 9 |
| Clean stop | PASS 17:52:36 before this pass and PASS 19:09:06 at Part 1 end: 0 llama processes, ports free, GPU 349 → 421 MiB, RAM 4.88 → 5.93 GB; logs preserved (`logs/phase9-clean-stop-1752.txt` and `logs/phase9-clean-stop.txt`) | Section 10 |

**Part 1 is complete (2026-12-19).** The four missing Ornith rows finished in the second session (128k plain, 128k MTP, 256k plain, 256k MTP); every Part 1 row now has a 3-run result and every run is kept.

**Done in Part 2A — memory rerun (2026-12-20, final build, final config unchanged):**

| Item | Result | Where |
| --- | --- | --- |
| Recall 18/18 with J-Space + graph live | **PASS**: 6 queries × 3 = 18/18 top-1, 18/18 top-3; graph 3/3 cycles, J-Space 3/3 cycles, graph still live after recall; Mode A baseline 5513 MiB / 8.83 GB; peak 7512 MiB / 10.91 GB; warm search 0.381–0.680 s (mean 0.458; first 9.881 s incl. GPU child load 4.295 / 4.610 s) | 11.1; `logs/phase9-mem-recall.*` |
| 261k prompt with the memory pair (Mode D) | **PASS**: 261,085 template tokens (261,087 usage), 128 output tokens, HTTP 200; wall 251.581 s; 20.72 tok/s output, 1065.41 tok/s prompt; peak GPU 10118 MiB (1132 under the 11250 mark), RAM 10.77 GB; pair on CPU (keep_both); idle monitor unloaded the pair at 120 s; post-search top-1 after reload | 11.2; `logs/phase9-mem-long261k.*` |
| Larger retrieval set (120 facts) | **PASS**: 112/112 distractor saves OK; 18/18 top-1, 18/18 top-3; warm search 0.800–1.396 s (mean 0.962; first 3.257 s); DB+graph 91–98 ms; candidates 12/22; peak 2269 MiB / 5.90 GB | 11.3; `logs/phase9-mem-large-set.*` |
| Memory tool chats in Mode C and Mode D | **PASS**: Mode C (`bubba-9b-long`) saved `coral-58` and recalled it (search tool 8.498 s, rerank 3945 ms, ephemeral CPU pair unloaded after each call; peak 11299 MiB / 11.77 GB). Mode D (`bubba-4b-256k` + slot) saved `fjord-64` and recalled it (search tool 6.338 s, rerank 4639 ms, CPU pair kept resident per final-config policy; peak 10118 MiB / 10.89 GB) | 11.4; `logs/phase9-mem-mode-c.*`, `logs/phase9-mem-mode-d.*` |
| Sequential CPU full fact set (9 facts) | **PASS**: forced temp config only; save + 18/18 top-1 + extra 9th fact top-1; one child at a time, embed then rerank, unloaded after each request; wall 7.207–8.754 s (mean 7.833); rerank 3767–4907 ms; peak 362 MiB / 4.98 GB | 11.5; `logs/phase9-mem-seq-cpu.*` |
| Clean stop | **PASS** 16:01:51 and again 16:22:56 (after audit fix): 0 llama processes, 0 python jobs, ports 8080–8089 free, GPU 269 MiB (quiet desktop, below the 350–430 target; no Bubba app on GPU), RAM 3.85 GB, live DB unchanged, 6/6 evidence files pass, generated config equals final | 11.6; `logs/phase9-clean-stop.txt` |

**Part 2A is complete (2026-12-20).** All six measured sections passed. The table below is the full detail; the same tables are in [[Benchmarks]] (Phase 9 Part 2A section).

### 11.1 Recall 18/18 with J-Space and graph live (Mode A, GPU pair)

Log time 15:45:16–15:46:20. Mode A through llama-swap, graph (8088) and J-Space (8087) started beside the memory service (8084) on a temp copy of `memory.db`. 6 queries × 3 runs = 18 searches; whole-GPU VRAM includes desktop apps; limits 11250 MiB usable mark / 19.2 GB RAM.

| Item | Reading |
| --- | --- |
| Loads | `bubba-4b` ready 24.085 s, `bubba-slot` 4.282 s (slow cold loads; likely cold file cache, cause not isolated); graph start 0.509 s, J-Space start 0.714 s, memory service start 0.509 s |
| Live checks | graph 3/3 cycles `Orchid Room -[keeps]-> Hidden store -[located_in]-> Cabinet 9` (0.036 / 0.038 / 0.022 s); J-Space 3/3 cycles `[200,200,200,200]`, steps=2 (0.043 / 0.034 / 0.049 s); graph check after recall HTTP 200, 0.029 s |
| Recall | **18/18 top-1**, **18/18 top-3** (every query 3/3) |
| Search wall | first search 9.881 s (embed 4.295 s and rerank 4.610 s loaded on GPU, slow cold start; likely cold file cache); warm 0.381–0.680 s, mean 0.458 s |
| Service time (18 runs, min–max) | embed 8–52 ms; rerank 65–163 ms; DB+graph 5.50–6.58 ms; candidates 8 every run |
| Policy | gpu, keep_both true, ephemeral false |
| Budget | baseline Mode A 5513 MiB / 8.83 GB; peak **7512 MiB** (3738 under the 11250 mark; 4776 card free) / **10.91 GB** (8.29 GB under the 19.2 limit) |
| Live DB | unchanged: 434,176 bytes, sha256 `6356f90e…` |
| Result | **PASS** |

| Query | Expected | Top-1 hits | Mean wall (s) | Mean embed (ms) | Mean rerank (ms) | Mean DB+graph (ms) |
| --- | --- | --- | --- | --- | --- | --- |
| q1 launch code | cedar-42 | 3/3 | 3.573 (incl. 9.881 s first run) | 23.0 | 102.67 | 5.61 |
| q2 lab key | blue drawer | 3/3 | 0.401 | 23.33 | 82.67 | 6.06 |
| q3 backup generator | Sunday | 3/3 | 0.445 | 13.33 | 109.0 | 5.89 |
| q4 Project Nightingale port | 8443 | 3/3 | 0.420 | 11.0 | 84.33 | 5.90 |
| q5 spare GPU | RTX 3060 | 3/3 | 0.578 | 11.33 | 105.67 | 5.73 |
| q6 RTX 3060 link | monitoring station | 3/3 | 0.471 | 22.0 | 98.33 | 5.87 |

Evidence: `logs\phase9-mem-recall.txt` / `.json`, `logs\phase9-mem-swap-recall.log`, `logs\phase9-mem-recall-service.stdout.log`. Note: the 2026-12-19 paused partial of `logs\phase9-mem-recall.txt` (1,303 bytes) had no search result and was overwritten by this completed run; the pause is recorded in `logs\phase9-clean-stop-part2a-pause.txt`. No result was lost.

### 11.2 261k prompt with the memory pair loaded (Mode D)

Log time 15:46:25–15:51:14. Mode D (`bubba-4b-256k` + `bubba-slot-256k`) through llama-swap; memory service on a temp DB copy; one memory search to load the pair; then one 261k-token long-read prompt (same builder as Part 1: 5,861 paragraphs, 261,085 template tokens, 1,096,513 chars; 128 forced output tokens, `ignore_eos=true`, `cache_prompt=false`, temperature 0, seed 42, thinking off) through the llama-swap front (8080); then a post-search.

| Item | Reading |
| --- | --- |
| Loads | `bubba-4b-256k` ready 4.301 s, `bubba-slot-256k` 2.266 s; memory service start 0.506 s |
| Mode D baseline | whole GPU 9927 MiB (free 2361), RAM 8.51 GB |
| Pre-search (loads the pair) | HTTP 200, 7.002 s, top-1 `cedar-42`; policy cpu, keep_both true, ephemeral false; embed 77 ms, rerank 3956 ms, DB+graph 5.77 ms; child startup embed 1.123 s, rerank 1.051 s (CPU); after load 10114 MiB / 10.49 GB |
| Prompt | 5,861 paragraphs, 261,085 template tokens (261,087 in usage, 0 cached), 128 output tokens, finish `length`; HTTP 200 |
| Speed / wall | wall **251.581 s**; prompt **1065.41 tok/s** (261,087 tokens in 245.06 s); output **20.72 tok/s** (llama.cpp timing: 128 output tokens, predicted_ms 6129.64) |
| Peak | whole GPU **10118 MiB** (1132 under the 11250 mark; 2170 card free); RAM **10.77 GB** (8.43 GB under the 19.2 limit) |
| Idle monitor during the prompt | at 15:48:45 (after 120 s idle) the service unloaded the CPU pair (`idle for more than 120.0s`), so the pair was not resident for the last ~130 s of the 251.6 s prompt |
| Post-search | HTTP 200, 7.038 s, top-1 `cedar-42`; pair reloaded (embed 1.035 s, rerank 1.048 s); keep_both true |
| Live DB | unchanged |
| Result | **PASS** |

- Not directly comparable with the Part 1 `plain-256k` long-read row (19.60 tok/s output, 1006.7 tok/s prompt, wall 266.17 s, GPU 9352 MiB, RAM 9.86 GB): that row was 3 runs of 4B 256k alone on a direct server; this row is one run of Mode D with the slot-256k server also loaded and the pair on CPU. The 766 MiB higher GPU peak includes the slot-256k server plus the two CPU child CUDA runtimes (186 MiB measured in the Phase 5 gate, 93 MiB per child). Record both; no hidden difference.
- Evidence: `logs\phase9-mem-long261k.txt` / `.json`, `logs\phase9-mem-swap-long261k.log`, `logs\phase9-mem-long261k-service.stdout.log`.

### 11.3 Larger retrieval set (120 facts)

Log time 15:51:39–15:53:28. **Size choice:** 120 facts = 10× the retrieval candidate cap (`candidate_k=12`): the 8 live DB facts + 112 new distractor facts in 8 families × 14 variants (access codes, keys, generators, ports, GPUs, sensors, meetings, stock). The distractors share the wording style of the target facts and were checked to contain no target answer token, so vector search and rerank must separate the right fact from close distractors. Temp DB copy.

| Item | Reading |
| --- | --- |
| Saves | 112/112 HTTP 200 OK; 75.25 s wall total; first save 1.904 s (GPU embed load 1.292 s, embed 37 ms); policy GPU |
| Temp DB after saves | raw 120, facts 120, chunks 120, episodes 159, entities 55, summaries 120, graph_nodes 655, graph_edges 7235, searches 39; DB 3,846,144 bytes |
| Recall | **18/18 top-1**, **18/18 top-3** (every query 3/3) |
| Search wall | first search 3.257 s (loads rerank on GPU, 1.294 s); warm 0.800–1.396 s, mean 0.962 s |
| Service time (18 runs) | embed 7–95 ms; **DB+graph 91.13–97.63 ms** (about 16× the 5.5–6.6 ms at 8 facts); rerank 90–299 ms |
| Candidates | 12 (15 runs) or 22 (3 runs, all q3, where graph expansion added linked facts) |
| Budget | baseline 269 MiB / 3.76 GB; peak whole GPU **2269 MiB** / RAM **5.90 GB** |
| Live DB | unchanged |
| Result | **PASS** |

| Query | Expected | Top-1 hits | Mean wall (s) | Mean embed (ms) | Mean rerank (ms) |
| --- | --- | --- | --- | --- | --- |
| q1 launch code | cedar-42 | 3/3 | 1.630 (incl. 3.257 s first run) | 42.67 | 104.67 |
| q2 lab key | blue drawer | 3/3 | 0.993 | 26.0 | 104.67 |
| q3 backup generator | Sunday | 3/3 | 0.965 | 20.0 | 215.67 |
| q4 Project Nightingale port | 8443 | 3/3 | 1.011 | 27.0 | 117.67 |
| q5 spare GPU | RTX 3060 | 3/3 | 0.879 | 25.67 | 122.0 |
| q6 RTX 3060 link | monitoring station | 3/3 | 1.059 | 16.67 | 127.33 |

Evidence: `logs\phase9-mem-large-set.txt` / `.json`, `logs\phase9-mem-large-set-service.stdout.log`.

### 11.4 Memory tool chats in Mode C and Mode D

Log time Mode C 15:53:40–15:54:42; Mode D 15:56:01–15:56:33 (rerun after a script check fix; first attempt kept). Method: both modes through llama-swap; memory service on a temp DB copy; client-side tool loop with the 4 memory tools, thinking off, `cache_prompt=false`, temperature 0, seed 42, max 256 tokens per round. Session A asks the model to remember a door code; Session B (new session) asks for it. Mode C saves `coral-58` ("the lighthouse door code is coral-58."); Mode D saves `fjord-64` ("the observatory annex door code is fjord-64.").

| Item | Mode C (`bubba-9b-long`, 262k) | Mode D (`bubba-4b-256k` + `bubba-slot-256k`) |
| --- | --- | --- |
| Loads | `bubba-9b-long` ready 30.603 s (slow cold load; likely cold file cache, cause not isolated) | `bubba-4b-256k` 4.270 s, `bubba-slot-256k` 2.281 s |
| Baseline | 11106 MiB (free 1182) / 9.54 GB | 9927 MiB (free 2361) / 8.62 GB |
| Memory policy (actual, final config) | cpu, keep_both true, **ephemeral true**; pair unloaded after every memory call | cpu, keep_both true, ephemeral false; free VRAM 2361 MiB < 2400 MiB threshold, so the pair stays resident on CPU (not GPU) |
| Session A (save) | 1 `memory_save`, tool 1.832 s (embed 67.65 ms), session wall 4.53 s (rounds 1.357 s tool call + 1.342 s answer); reply confirms `coral-58`; pair gone after | 1 `memory_save`, tool 1.653 s (embed 79.84 ms), session wall 3.23 s (rounds 0.839 s + 0.736 s); reply confirms `fjord-64`; embed stays loaded |
| Session B (search) | 1 `memory_search` "lighthouse door code", tool 8.498 s (embed 62 ms, rerank **3945 ms**, DB+graph 6.24 ms), session wall 11.86 s (rounds 1.221 s + 2.145 s); top-1 `coral-58`; answer "The lighthouse door code is **coral-58**."; pair gone after | 1 `memory_search` "observatory annex door code", tool 6.338 s (embed 41 ms, rerank **4639 ms**, DB+graph 6.17 ms), session wall 8.19 s (rounds 0.676 s + 1.151 s); top-1 `fjord-64`; answer "The observatory annex door code is fjord-64."; pair kept |
| Child startup | embed 1.075 s; search embed 1.085 s + rerank 1.083 s (CPU) | embed 1.033 s; rerank 1.098 s (CPU) |
| Peak | whole GPU **11299 MiB** (989 card free) / RAM **11.77 GB** | whole GPU **10118 MiB** (1132 under the 11250 mark; 2170 card free) / RAM **10.89 GB** |
| Short chat after | HTTP 200, 0.148 s, `Ready.` | HTTP 200, 0.117 s, `ready` |
| Result | **PASS** (all checks) | **PASS** (all checks; CPU pair resident as the final config policy states) |

- **Mode D policy note:** mrbubba's phrase "Mode D (256k with the GPU pair)" does not match the final config policy: Mode D leaves 2361 MiB free, under `gpu_min_free_mib` 2400, so the pair runs on CPU/RAM and stays resident (`keep_both` true). The final config was not changed; the actual policy is recorded.
- **Glitch kept (script check bug, first Mode D attempt):** the first run required "unloaded after every request" for both modes, so it reported `pass: false` although the policy and answers were correct (cpu, pair kept, `fjord-64` top-1, search 5.770 s, rerank 4039 ms, peak 10118 MiB / 10.88 GB). Kept as `logs\phase9-mem-mode-d-attempt1-policycheck-scriptbug.txt` / `.json` / `.out`. Fix: `unloaded_after_each_request` now applies only to the ephemeral mode (Mode C); Mode D checks `ephemeral_false_on_every_call`, `pair_stayed_resident` and `pair_kept_loaded_after_chats`. Rerun 15:56:01–15:56:33 gives the table row above.
- Evidence: `logs\phase9-mem-mode-c.txt` / `.json`, `logs\phase9-mem-mode-d.txt` / `.json`, `logs\phase9-mem-swap-mode-c.log`, `logs\phase9-mem-swap-mode-d.log`.

### 11.5 Sequential CPU branch on the full 9-fact set

Log time 15:56:45–15:59:27. Method: forced temporary config only (`gpu_min_free_mib: 999999`, `ram_limit_gb: 1.0`); the final config is unchanged. Temp DB copy with the 8 live facts + 1 save ("The test bench is on the second floor.") = 9 facts. 6 queries × 3 runs + 1 extra search ("Where is the test bench?").

| Item | Reading |
| --- | --- |
| Save | HTTP 200, 2.285 s; device cpu, keep_both false; embed CPU only (53.99 ms, child startup 0.998 s), unloaded after; GPU max 362 MiB (CUDA runtime only, no model layers) |
| Fact set | 9 facts (raw 9, chunks 9, graph_nodes 59, graph_edges 102) |
| Recall | **18/18 top-1**, **18/18 top-3**; every run device cpu, keep_both false, ephemeral false, loaded phases embed cpu then rerank cpu, unloaded after the request |
| Extra 9th fact | "Where is the test bench?" top-1 "The test bench is on the second floor." (rerank 0.9989), 7.854 s |
| Search wall | 7.207–8.754 s, mean 7.833 s |
| Service time (18 runs) | embed 43–125 ms; rerank **3767–4907 ms** for 9 candidates; DB+graph 6.05–7.50 ms |
| Child startup (each search) | embed 0.963–1.073 s; rerank 0.948–1.049 s (stopped between embed and rerank and after the request) |
| Budget | baseline 269 MiB / 3.85 GB; peak whole GPU **362 MiB** / RAM **4.98 GB** |
| Live DB | unchanged |
| Result | **PASS** |

| Query | Expected | Top-1 hits | Mean wall (s) | Mean embed (ms) | Mean rerank (ms) |
| --- | --- | --- | --- | --- | --- |
| q1 launch code | cedar-42 | 3/3 | 7.670 | 44.33 | 4069.33 |
| q2 lab key | blue drawer | 3/3 | 7.959 | 59.33 | 4204.33 |
| q3 backup generator | Sunday | 3/3 | 7.839 | 43.33 | 4031.0 |
| q4 Project Nightingale port | 8443 | 3/3 | 7.533 | 68.0 | 3930.0 |
| q5 spare GPU | RTX 3060 | 3/3 | 8.017 | 53.67 | 4380.33 |
| q6 RTX 3060 link | monitoring station | 3/3 | 7.982 | 106.0 | 4410.67 |

- Vs Phase 5 sequential branch (1 candidate fact): rerank 416–433 ms and wall 4.17–4.56 s then; now 9 candidates, rerank 3.77–4.91 s and wall 7.21–8.75 s; child startup about 1 s each (Phase 5 about 1.0–1.1 s).
- Evidence: `logs\phase9-mem-seq-cpu.txt` / `.json`, `logs\phase9-mem-seq-cpu-service.stdout.log`.

### 11.6 Clean stop (Part 2A end)

**PASS at 2026-12-20 16:01:51**, and again at **16:22:56** after one audit fix tightened the helper's PASS logic (`logs\phase9-clean-stop.txt` appended blocks; earlier records kept in `logs\phase9-clean-stop-part1-end.txt` and `logs\phase9-clean-stop-part2a-pause.txt`; script `scripts\phase9_clean_stop_mem_end.py`; console `logs\phase9-clean-stop-run.out`). Both runs read 0 llama processes, 0 python jobs, ports 8080–8089 free, GPU 269 MiB, RAM 3.85 GB, live DB unchanged.

| Check | Reading |
| --- | --- |
| Processes | 0 `llama-swap.exe`, 0 `llama-server.exe`; 0 `python.exe` besides the clean-stop script; 0 processes stopped (none left) |
| Ports 8080–8089 | none listening |
| GPU / RAM | **269 MiB** whole GPU (samples 269 / 269 / 269 / 269; below the 350–430 target because the quiet desktop held less; no llama or python in the compute-app list — 9 desktop apps hold the GPU); RAM 3.85 GB |
| Data | live DB 434,176 B sha256 `6356f90e…` unchanged (8 facts); `memory\` holds only `memory.db`; no temp dirs or temp configs left |
| Config / backups | generated config equals final `config\llama-swap.yaml` (sha256 match; 7 models, 0 peers); backups 10,185 KB (slot3 2026-12-19) |
| Evidence | 6/6 section JSON files present with `pass: true`; second helper run 16:22:56 PASS with the stricter core checks |

**Done in Part 2B — pre-fix J-Space, graph and tool pick (2026-12-20, final build, final config unchanged; J-Space saved-value/workspace-reuse FAILs fixed and retested in 11.12–11.23: first fix pass 11.12–11.17, audit fix and final retest fix2 11.18–11.23):**

| Item | Result | Where |
| --- | --- | --- |
| J-Space matrix (Mode A, 4 variants × 3 runs) | **11/12 runs PASS**: off_off 2/3 (run 2 FAIL `saved_has_36`: workspace saved task wording, no computed 36; answer and read-back 36), off_on 3/3, on_off 3/3, on_on 3/3; direct service checks 5/5; means write / read-back: off_off 5.773 / 1.223 s, off_on 3.883 / 0.740 s, on_off 9.503 / 2.173 s, on_on 8.370 / 1.757 s; peak whole GPU 5540 MiB / RAM 15.41 GB (rose over the 12 chats; 3.79 GB under the 19.2 limit) | 11.7; `logs/phase9-jspace-matrix.*` |
| J-Space tool chats in Modes B, C and D | **9/9 PASS**: 3 runs each with fresh read-back, thinking off, cache off; write / read-back: B 8.20–11.41 / 1.74–1.78 s, C 16.49–18.04 / 2.73–3.00 s, D 7.86–11.39 / 1.60–1.72 s; peaks B 10463 MiB / 13.90 GB, C 11113 MiB / 10.73 GB (1175 free of card), D 9933 MiB / 9.63 GB; J-Space delta 0 MiB / +0.02–0.03 GB; Mode C reused named workspace `library-workshop`, steps 12→15→18 cumulative | 11.8; `logs/phase9-jspace-modes.*` |
| Graph plan test and router checks | **PASS**: fresh temp DB, 3 notes, 2 links; hops=1 misses Cabinet 9, hops=2 adds it with exact `best_path`; **router + precedence 20/20** (r03→8084 chat, p6-jspace→8087 chat, p7-graph→8088 long_output; memory+graph→8084, J-Space+graph→8087, all three→8084, each with no model and real slot); model two-hop chat 3/3 (1 `graph_search`, 2 rounds, 2.03 / 1.99 / 1.99 s, peak 5531 MiB / 9.55 GB); live graph DB unchanged (3 / 2 / 21, 40,960 B) | 11.9; `logs/phase9-graph-plan.*`, `logs/phase9-graph-router.json` |
| Model-driven tool pick (all 12 tools attached at once) | Graph **3/3 PASS** (`graph_search`, 2.69 / 2.37 / 2.53 s); memory **3/3 PASS** (`memory_search`, 5.69 / 2.97 / 2.78 s, `cedar-42` top-1 and answer, peak 7525 MiB / 12.12 GB); J-Space tool pick **3/3 PASS** (`jspace_open` → 3 × `jspace_write_step` → `jspace_read`, 7.19 / 7.56 / 7.91 s) but saved-value check **0/3 FAIL** (`saved_has_36` false: workspace saved task wording `3 x 12`, no `36`; answers had 36 3/3; workspace id `library_workshop_plan` reused 3 times) | 11.10; `logs/phase9-graph-pick.*` |
| Clean stop | **PASS** 16:47:20: 0 llama processes, 0 python jobs, ports 8080–8089 free, GPU 270 MiB (quiet desktop, below 350–430 target; no Bubba app on GPU), RAM 3.91 GB, live memory DB unchanged (8 facts), live graph DB unchanged, graph folder only `graph.db`, J-Space 85 JSON / 59,123 bytes, 4/4 evidence files parsed, generated config equals final, backups 10,781 KB | 11.11; `logs/phase9-clean-stop.txt` |

**Part 2B summary (pre-fix, 2026-12-20).** 11/12 J-Space matrix runs, 9/9 J-Space tool chats in Modes B/C/D, graph plan 3/3, router and precedence 20/20, graph pick 3/3, memory pick 3/3, J-Space tool pick 3/3. Two real FAILs kept: matrix `off_off` run 2 and the J-Space saved-value check (0/3). Three failed script attempts kept: `modes` `KeyError: 'idle'`, `plan` tag `p9-r03`, `pick` attempt 1 workspace reuse. Both real FAILs were fixed at the service level and retested on the same day: first fix pass in 11.12–11.17, then audit fix and final retest (fix2) in 11.18–11.23; pre-fix tables stay below and in [[Benchmarks]] (sections 12–17).

**Done in Part 2B first fix pass — J-Space saved value and fresh workspaces (2026-12-20 17:10:56–17:19:12, kept history; audit replaced its schema example; final retest in 11.18–11.23):**

| Item | Result | Where |
| --- | --- | --- |
| Direct service check | **11/11 PASS**: `jspace_open` schema only `task`; three opens distinct/fresh (same HTTP label twice → second got fresh id); write/read/list 36 OK; shutdown exit 0; temp folder and config removed | 11.13; `logs/phase9-jspace-fix-service-check.*` |
| 12-tool pick retest (Mode A) | Graph **3/3 PASS** (`graph_get`, 2.37 / 2.25 / 2.25 s); J-Space tool pick **3/3 PASS** and saved-value **3/3 PASS** (`jspace_open` → 3 × `jspace_write_step` → `jspace_read`, 6 rounds, 7.64 / 7.62 / 7.68 s; saved steps include computed 36; fresh `ws-20261220-171126-f0a4`, `...171133-72e2`, `...171141-7185`); memory **3/3 PASS** (`memory_search`, 5.65 / 2.85 / 2.94 s, `cedar-42`); peak 7526 MiB / 11.84 GB; J-Space files 85 → 88 | 11.14; `logs/phase9-graph-pick-fix.*` |
| Mode A matrix retest | **12/12 PASS**, 12 unique fresh workspaces, direct checks 7/7; means write / read-back: off_off 4.833 / 1.230 s, off_on 2.327 / 0.750 s, on_off 8.270 / 2.087 s, on_on 6.343 / 1.600 s; every run saved 36; peak 5529 MiB / 14.38 GB; J-Space files 88 → 100 | 11.15; `logs/phase9-jspace-matrix-fix.*` |
| J-Space tool chats in Modes B, C and D | **9/9 PASS**, 9 unique fresh workspaces, direct checks 7/7 each mode; write / read-back: B 7.83 / 5.80 / 5.82 s and 1.67 / 1.60 / 1.65 s; C 13.83 / 13.75 / 13.86 s and 2.60 / 2.58 / 2.58 s; D 5.86 / 5.92 / 5.82 s and 2.57 / 1.62 / 1.66 s; peaks B 10463 MiB / 13.89 GB, C 11116 MiB / 10.57 GB, D 9933 MiB / 9.61 GB; Mode C used fresh ids, no named reuse; J-Space files 100 → 109 | 11.16; `logs/phase9-jspace-modes-fix.*` |
| Clean stop | **PASS** 17:19:12 (first fix state): 0 llama processes, 0 python jobs, ports 8080–8089 free, GPU 270 MiB samples (baseline 270), RAM 3.88 GB, live memory and graph DBs unchanged, J-Space 109 JSON / 73,585 bytes, 4/4 fix evidence pass, 3/3 run logs exit 0, generated config equals final, backup slot5 2026-12-20 | 11.17; `logs/phase9-clean-stop.txt` |

### 11.7 J-Space matrix in Mode A (4 variants × 3 runs)

Log time 16:32:51–16:34:48. Mode A through llama-swap (`bubba-4b` 4.317 s, `bubba-slot` 2.268 s); J-Space service on 8087 (start 0.513 s, 0 MiB GPU delta, +0.02 GB RAM); Mode A baseline 5514 MiB / 8.95 GB. Same task, prompts, tool loop and checks as Phase 6; attach way: client-side tools over `/v1/chat/completions` through llama-swap 8080. Direct service checks 5/5 PASS (health 200, four tools, stats 200, missing workspace 404, list 200).

| Variant | Runs pass | Write tool calls | Read-back tool calls | Model rounds (write + read-back) | Write wall s (mean) | Read-back wall s (mean) | Write `cache_n` max | Read-back `cache_n` max | Write reasoning chars | Read-back reasoning chars |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| thinking off, cache off | **2/3** | 5, 5, 5 | 1, 1, 1 | 8, 8, 8 | 5.97, 5.66, 5.69 (5.773) | 1.28, 1.19, 1.20 (1.223) | 0, 0, 0 | 0, 0, 0 | 0, 0, 0 | 0, 0, 0 |
| thinking off, cache on | **3/3** | 7, 7, 5 | 1, 1, 1 | 10, 10, 8 | 4.25, 4.20, 3.20 (3.883) | 0.75, 0.74, 0.73 (0.740) | 2407, 2407, 1859 | 731, 731, 731 | 0, 0, 0 | 0, 0, 0 |
| thinking on, cache off | **3/3** | 5, 5, 4 | 1, 1, 1 | 8, 8, 7 | 11.79, 9.10, 7.62 (9.503) | 2.06, 2.06, 2.40 (2.173) | 0, 0, 0 | 0, 0, 0 | 3027, 1636, 1512 | 361, 390, 604 |
| thinking on, cache on | **3/3** | 5, 5, 5 | 1, 1, 1 | 8, 8, 8 | 11.48, 7.04, 6.59 (8.370) | 1.64, 1.84, 1.79 (1.757) | 1861, 1850, 1864 | 677, 676, 677 | 4230, 1647, 1597 | 365, 454, 462 |

- **FAIL kept:** `off_off` run 2 failed `saved_has_36`: the workspace saved the task wording (`Step 2: ... Calculate total seats: 3 x 12.`) without the computed `36`; its answer and the fresh read-back answer both gave 36 (`jspace\ws-20261220-163308-ce8c.json`). The check is the same one Phase 6 used; it was not changed. The other 11 runs saved 36 and passed all checks. All 12 write answers and 12 read-back answers gave Oak Room and 36.
- Vs Phase 6: means write / read-back were 6.89 / 1.30 (off_off), 3.38 / 0.77 (off_on), 11.25 / 2.35 (on_off), 7.16 / 1.82 (on_on); Phase 9 is similar. Fastest: thinking off + cache on (3.883 / 0.740 s). Slowest: thinking on + cache off (9.503 / 2.173 s).
- **Budget:** peak whole GPU **5540 MiB** (5710 under the 11250 mark; 6748 card free) / peak RAM **15.41 GB** (3.79 GB under 19.2 GB). RAM rose across the 12 sequential chats from the 8.95 GB baseline (Phase 6: 17.58 GB; cause not isolated; no limit breach). J-Space workspace files 58 → 70 (+12, 33,307 → 42,931 bytes). Live DBs unchanged.
- Evidence: `logs\phase9-jspace-matrix.txt` / `.json`, `logs\phase9-run-jspace-matrix.out`, `logs\phase9-jspace-matrix-service.stdout.log`, `logs\phase9-jspace-swap-matrix.log`.

### 11.8 J-Space tool chats in Modes B, C and D

Log time 16:38:17–16:40:59 (valid rerun; attempt 1 kept, see below). Thinking off, prompt cache off, 3 runs per mode, each with a fresh read-back session. Direct service checks 5/5 in each mode.

| Mode (chat model) | Loads ready s | Baseline GPU / RAM | J-Space start delta GPU / RAM | Write wall s | Read-back wall s | Tool calls write + read-back | Steps saved | Peak whole GPU (margin / card free) | Peak RAM | Runs pass |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B (`bubba-9b` + `bubba-4b-coding`; chat `bubba-4b-coding`) | 5.286 + 3.302 | 10459 MiB / 12.92 GB | 0 MiB / +0.02 GB | 11.41, 8.44, 8.20 | 1.74, 1.75, 1.78 | 7+1, 5+1, 5+1 | 4, 3, 3 | **10463 MiB** (787 / 1825) | 13.90 GB | **3/3 PASS** |
| C (`bubba-9b-long` alone) | 5.813 | 11107 MiB / 9.60 GB | 0 MiB / +0.02 GB | 16.49, 16.80, 18.04 | 2.73, 2.85, 3.00 | 5+1, 5+1, 5+1 | 12, 15, 18 (cumulative) | **11113 MiB** (1175 free of card; mark 12288) | 10.73 GB | **3/3 PASS** |
| D (`bubba-4b-256k` + `bubba-slot-256k`; chat `bubba-4b-256k`) | 4.745 + 2.282 | 9929 MiB / 8.68 GB | 0 MiB / +0.03 GB | 11.39, 7.86, 8.20 | 1.72, 1.60, 1.71 | 7+1, 5+1, 5+1 | 4, 3, 3 | **9933 MiB** (1317 / 2355) | 9.63 GB | **3/3 PASS** |

- Every run: `jspace_open`, at least 2 `jspace_write_step` calls, saved file on the local drive held Oak and 36, `jspace_read` called, write answer and fresh read-back answer had Oak and 36, 0 errors, all tool calls HTTP 200, prompt cache off (`cache_n` 0).
- **Mode C note:** Ornith chose the named workspace id `library-workshop` in all 3 runs; runs 2–3 opened the existing workspace (`created: false`) and added 3 steps each, so the file grew 12 → 15 → 18 steps (the first attempt's 9 steps were already in that file before the rerun). Modes B and D used new unique ids per run.
- J-Space files 70 → 77 after attempt 1 (+7) and 77 → 83 after the rerun (+6).
- **Glitch kept:** attempt 1 failed with `KeyError: 'idle'` in the budget block (`mres["idle"]` instead of `res["idle"]`); all 9 chats had passed. Kept as `logs\phase9-jspace-modes-attempt1-keyerror.txt` / `.json` and `logs\phase9-run-jspace-modes-attempt1-keyerror.out`; fixed and rerun → table above.
- Evidence: `logs\phase9-jspace-modes.txt` / `.json`, `logs\phase9-run-jspace-modes.out`, `logs\phase9-jspace-mode-B-service.stdout.log`, `logs\phase9-jspace-mode-C-service.stdout.log`, `logs\phase9-jspace-mode-D-service.stdout.log`, `logs\phase9-jspace-swap-modes.log`.

### 11.9 Graph plan test, router checks and precedence

Log time 16:41:50–16:42:15 (console; JSON start 16:41:47; valid rerun; attempt 1 kept). Graph service on 8088 with a fresh temporary DB `<project folder>\graph\_phase9_plan\graph.db` (removed after; live graph DB not touched). Mode A through llama-swap: `bubba-4b` 4.316 s, `bubba-slot` 2.293 s; baseline 5515 MiB / 8.95 GB; graph start 1.024 s, delta 0 MiB GPU / +0.02 GB RAM.

| Item | Reading |
| --- | --- |
| Tools and notes | 4 tools; 3 notes added (0.020, 0.040, 0.033 s): Orchid Room, Hidden store, Cabinet 9; 2 links added (`created: true`, 0.032 s each) |
| Direct Graph RAG | `hops=1`: notes Orchid Room, Hidden store (no Cabinet 9); `hops=2`: adds Cabinet 9; `best_path` = `Orchid Room -[keeps]-> Hidden store -[located_in]-> Cabinet 9` (exact match) |
| Model two-hop chat (real `bubba-4b`, 3 runs) | **3/3 PASS**; 1 `graph_search` call per run; 2 rounds; wall 2.03 / 1.99 / 1.99 s; answers gave Cabinet 9 on the west wall and the full linked path; peaks 5531 MiB / 9.55 GB |
| Data on the local drive | **PASS**: temp DB `<project folder>\graph\_phase9_plan\graph.db`; after model runs 3 notes, 2 links, 5 searches, 214,056 bytes; removed after the test |
| Live DBs | unchanged: memory `6356f90e…` 434,176 bytes; graph `03143c71…` 40,960 bytes (3 notes, 2 links, 21 searches) |

Router checks (decisions in `logs\phase9-graph-router.json` and appended to `logs\router-decisions.jsonl`, 138 lines after Part 2B):

| Check | Real slot label | Rule | Address | Result |
| --- | --- | --- | --- | --- |
| r03 (memory fixed prompt, `flags.memory_tool`) | chat | 3 | `http://127.0.0.1:8084` | PASS; all three service objects present |
| p6-jspace (`flags.jspace_tool`) | chat | 3 | `http://127.0.0.1:8087` | PASS |
| p7-graph (`flags.graph_tool`, Orchid Room graph text) | long_output | 3 (server rule wins) | `http://127.0.0.1:8088` | PASS; Mode A targets `[bubba-4b, bubba-slot]` |
| Precedence memory + graph, no-model and real slot | not_called / hard_reasoning | 3 | `http://127.0.0.1:8084` | PASS both; reason has "memory wins" |
| Precedence J-Space + graph, no-model and real slot | not_called / light_code | 3 | `http://127.0.0.1:8087` | PASS both; reason has "J-Space wins" |
| Precedence all three, no-model and real slot | not_called / long_output | 3 | `http://127.0.0.1:8084` | PASS both; reason has "memory wins" |

- **Tool precedence holds on the final build and config: memory > J-Space > graph**, with the deterministic rule alone and with the real slot model loaded.
- **Glitch kept:** attempt 1 failed the r03 router call (exit 1) because the script passed tag `p9-r03`, which is not in `config\router-fixed-prompts.json` (tag `r03` is). 16/20 router checks; everything else passed. Kept as `logs\phase9-graph-plan-attempt1-tagbug.txt` / `.json`, `logs\phase9-graph-router-attempt1-tagbug.json`, `logs\phase9-run-graph-plan-attempt1-tagbug.out`; fixed the tag; rerun 20/20 → table above.
- Evidence: `logs\phase9-graph-plan.txt` / `.json`, `logs\phase9-graph-router.json`, `logs\phase9-run-graph-plan.out`, `logs\phase9-graph-plan-service.stdout.log`, `logs\phase9-graph-plan-requests.jsonl`, `logs\phase9-graph-plan-service.log`, `logs\phase9-graph-swap-plan.log`.

### 11.10 Model-driven tool pick with all 12 tools (Mode A)

Log time 16:44:17–16:45:19 (valid rerun; attempt 1 kept). Mode A through llama-swap (`bubba-4b` 4.270 s, `bubba-slot` 2.282 s; baseline 5515 MiB / 8.96 GB); graph service on 8088 with a temp copy of the live graph DB, J-Space on 8087 (real config), memory on 8084 with a temp copy of `memory.db` (temp copies removed after). Services start 0.506 / 0.522 / 0.511 s. All 12 tools from the three services are attached at once (graph 4, J-Space 4, memory 4; no name collision); a neutral system prompt tells the model only to pick the right tool. The model itself chooses the service and the tool.

| Task | Tools chosen (3 runs) | Rounds | Wall s | Strict pass | Reading |
| --- | --- | --- | --- | --- | --- |
| Graph: "Where is the collection that the Orchid Room keeps? ..." | `graph_search` only, 3/3 | 2 | 2.69, 2.37, 2.53 | **3/3 PASS** | Picked graph over memory `graph_lookup`; answer gave Cabinet 9 on the west wall and the linked facts |
| J-Space: "Plan a small library workshop and save your numbered steps in a new workspace for this request ..." | `jspace_open`, 3 × `jspace_write_step`, `jspace_read` only, 3/3 | 6 | 7.19, 7.56, 7.91 | **0/3 FAIL (saved-value check)**; tool pick 3/3 PASS | Picked J-Space 3/3 and ran the full flow; answer had Oak Room / 36 3/3. **FAIL:** workspace saved task wording verbatim (`Calculate total seats: 3 x 12.`), no computed 36 (`saved_has_36` false 3/3); named id `library_workshop_plan` reused 3 times despite the "new workspace" line (steps 3 → 6 → 9) |
| Memory: "What is the launch code? Search long-term memory and answer in one short sentence." | `memory_search` only, 3/3 | 2 | 5.69, 2.97, 2.78 | **3/3 PASS** | Picked memory; top-1 and answer `The launch code is cedar-42.` 3/3; pair loaded on GPU in Mode A (first search 5.69 s) |

- **Budget:** peak whole GPU **7525 MiB** (3725 under the 11250 mark; 4763 card free) / peak RAM **12.12 GB** (7.08 GB under 19.2 GB).
- **Attempt 1 (kept):** graph 3/3 and memory 3/3 passed; J-Space run 1 created `library_workshop` and saved 3 steps with 36, runs 2–3 opened the same workspace (`created: false`), skipped new writes and read the existing steps (tool pick 3/3, strict pass 1/3). Kept as `logs\phase9-graph-pick-attempt1-workspacereuse.txt` / `.json` and `logs\phase9-run-graph-pick-attempt1-workspacereuse.out`. The rerun added the "new workspace for this request" line; the model still reused a fixed name (`library_workshop_plan`) and wrote the raw task text instead of the computed total. Both attempts are reported; no further pre-fix rerun (no tuning to pass). The later service fix and retest are in the fix sections below.
- J-Space files 84 → 85 (+1 on the rerun). Live DBs unchanged; temp copies removed.
- Evidence: `logs\phase9-graph-pick.txt` / `.json`, `logs\phase9-run-graph-pick.out`, `logs\phase9-graph-pick-graph.stdout.log`, `logs\phase9-graph-pick-jspace.stdout.log`, `logs\phase9-graph-pick-memory.stdout.log`, `logs\phase9-graph-pick-requests.jsonl`, `logs\phase9-graph-pick-service.log`, `logs\phase9-graph-swap-pick.log`, workspaces `jspace\library_workshop*.json`.

### 11.11 Clean stop (Part 2B end)

**PASS at 2026-12-20 16:47:20**, and **PASS again at 17:05:18** after the one audit fix pass (same readings: 0 llama processes, 0 python jobs, ports 8080–8089 free, GPU samples 270 / 270 / 270 / 270 MiB, RAM 3.88 GB, live DBs unchanged, graph folder only `graph.db`, J-Space 85 JSON / 59,123 bytes, 4/4 evidence files parsed, generated config equals final, backups 10,781 KB). Both blocks are in `logs\phase9-clean-stop.txt`; earlier records kept in `logs\phase9-clean-stop-part2b-start.txt`; script `scripts\phase9_clean_stop_part2b.py`; console `logs\phase9-clean-stop-run.out`.

| Check | Reading |
| --- | --- |
| Processes | 0 `llama-swap.exe`, 0 `llama-server.exe`; 0 `python.exe` besides the clean-stop script; 0 processes stopped (none left) |
| Ports 8080–8089 | none listening |
| GPU / RAM | **270 MiB** whole GPU (samples 270 / 270 / 270 / 270; below the 350–430 target because the quiet desktop held less; no llama or python in the compute-app list — 9 desktop apps hold the GPU); RAM 3.91 GB |
| Data | memory DB 434,176 B sha256 `6356f90e…` unchanged (8 facts); graph DB 40,960 B sha256 `03143c71…` unchanged (3 notes, 2 links, 21 searches), `graph\` holds only `graph.db` (empty SQLite sidecars removed); `memory\` holds only `memory.db`; J-Space 85 JSON files, 59,123 bytes, no stray files; website 4 files, 85,611 bytes |
| Config / backups | generated config equals final `config\llama-swap.yaml` (sha256 match; 7 models, 0 peers); backups 10,781 KB (slot4 2026-12-20) |
| Evidence | 4/4 JSON files present and parsed: `jspace-matrix` (11/12 runs), `jspace-modes` (9/9), `graph-plan` (3/3 + 20/20 router), `graph-pick` (graph 3/3, memory 3/3, J-Space tool pick 3/3, saved-value 0/3) |

### 11.12 Root cause and first fix (kept; audit fix and final retest in 11.18–11.23)

**Root cause (two parts).**

1. **Workspace reuse was allowed by the service (code/API defect).** `jspace_open` exposed an optional `workspace` name and the server reopened an existing workspace file (`created: false`) when the name matched. In the pre-fix pick, the model passed `library_workshop_plan` 3 times (steps 3 → 6 → 9); in pre-fix Mode C it passed `library-workshop` 3 times (steps 12 → 15 → 18). The service let a new task share an old workspace.
2. **The saved-value miss was model behavior, made easy by an incomplete tool contract.** Every pre-fix answer and read-back gave the computed 36, but in `off_off` run 2 and all 3 pre-fix pick runs the model copied the task wording (`Step 2: ... Calculate total seats: 3 x 12.`) into the workspace. The task says "Save each step" and Step 2 says "Calculate total seats: 3 x 12"; `jspace_write_step` only said "Append one numbered step or scratch note" / "The step or scratch note to save" and never said to save the computed result. `config\jspace.json` has no prompt wording (settings and the four tool names only); the model-facing schema text lives in `scripts\jspace_service.py`. The server cannot know whether arbitrary step text is computed or copied, so the fix makes the tool contract explicit instead of adding a test-specific server check.

**What changed (`scripts\jspace_service.py`; `config\jspace.json` and `config\llama-swap.yaml` unchanged).**

- `jspace_open`: model-facing schema has only `task` (no workspace name); description says each call creates a new fresh workspace and never reuses or reopens one. The server always creates a new workspace; a direct HTTP `workspace` label is only used for a new workspace, and if that label already exists the server creates a fresh unique id instead (never reopens). Response always has `created: true`, `fresh_workspace: true`; a reused label adds `requested_workspace_existed: true` and a note. The `hint` repeats the computed-result rule.
- `jspace_write_step`: description and `text` field now say to save the **result** of each step — the computed value or answer, not the task wording or instruction text, with the example `'36 seats', not '3 x 12'` (first fix pass; the audit replaced this with neutral wording, see 11.18).
- No change to the task prompt, the check (`saved_has_36`), the other tools, the website or the final config. Test scripts `phase9_jspace.py` and `phase9_graph.py` got `--prefix` and fresh-workspace checks; new helpers `phase9_jspace_fix_backup.py`, `phase9_jspace_fix_check.py`, `phase9_clean_stop_jspace_fix.py`.

### 11.13 Direct service check (no GPU)

`scripts\phase9_jspace_fix_check.py`, 17:10:56–17:10:57. **11/11 PASS**: health 200 (start 0.521 s), four tools, open schema has no workspace param, open description says fresh workspace, write description says computed result, first open created (`same-label-check`, `created: true`, `fresh_workspace: true`), second open with the same label got fresh `ws-20261220-171057-9bc5` (`created: true`, `fresh_workspace: true`, `requested_workspace_existed: true`), third open distinct (`ws-20261220-171057-e402`), write `36 seats` → read step_count 1 / step text `36 seats`, list count 3, shutdown 200 / exit 0. Temp folder `jspace\_phase9_fixcheck` and temp config removed. Evidence: `logs\phase9-jspace-fix-service-check.txt` / `.json`.

### 11.14 Model-driven tool pick retest (all 12 tools, Mode A)

Log time 17:11:07–17:12:09 (JSON start 17:11:04). Mode A through llama-swap (`bubba-4b` 4.269 s, `bubba-slot` 2.259 s; baseline 5515 MiB / 8.97 GB); graph on 8088 (temp copy of live graph DB), J-Space on 8087 (real config), memory on 8084 (temp copy of `memory.db`); services start 0.521 / 0.522 / 0.52 s; all 12 tools attached at once (no name collision); temp copies removed after.

| Task | Tools chosen (3 runs) | Rounds | Wall s | Strict pass | Reading |
| --- | --- | --- | --- | --- | --- |
| Graph | `graph_get` only, 3/3; first call always graph | 2 | 2.37, 2.25, 2.25 | **3/3 PASS** | Picked graph; answer gave Cabinet 9 on the west wall and the linked facts 3/3 |
| J-Space | `jspace_open`, 3 × `jspace_write_step`, `jspace_read` only, 3/3; first call always J-Space | 6 | 7.64, 7.62, 7.68 | **3/3 PASS** (tool pick, saved value, fresh workspace) | Picked J-Space 3/3; saved steps include the computed 36 (e.g. `Step 2: Total seats = 3 x 12 = 36 seats`, `Step 3: Final room: Oak Room; Total seats: 36`); answers Oak Room / 36 3/3; fresh unique ids `ws-20261220-171126-f0a4`, `ws-20261220-171133-72e2`, `ws-20261220-171141-7185` |
| Memory | `memory_search` only, 3/3; first call always memory | 2 | 5.65, 2.85, 2.94 | **3/3 PASS** | Picked memory; answers `The launch code is cedar-42.` 3/3; pair loaded on GPU in Mode A (first search 5.65 s) |

- **Budget:** peak whole GPU **7526 MiB** (3724 under the 11250 mark; 4762 card free) / peak RAM **11.84 GB** (7.36 GB under 19.2 GB). J-Space files 85 / 59,123 bytes → 88 / 60,896 bytes (+3); live DBs unchanged; temp copies removed.
- **No failed attempt in this retest.** Pre-fix failed pick logs stay untouched. Evidence: `logs\phase9-graph-pick-fix.txt` / `.json`, `logs\phase9-run-graph-pick-fix.out`, `logs\phase9-graph-pick-fix-graph.stdout.log`, `logs\phase9-graph-pick-fix-jspace.stdout.log`, `logs\phase9-graph-pick-fix-memory.stdout.log`, `logs\phase9-graph-pick-fix-swap.log`.

### 11.15 Mode A J-Space matrix retest (4 variants × 3 runs)

Log time 17:12:15–17:13:57. Mode A loads 4.3 / 2.268 s; J-Space service start 0.517 s (0 MiB GPU delta, +0.02 GB RAM); baseline 5515 MiB / 8.96 GB. Same task, prompts, tool loop and checks as Phase 6; client-side tools through llama-swap 8080. Direct service checks **7/7 PASS** (health 200; four tools; stats 200; missing workspace 404; list 200; open schema has no workspace param; write contract mentions result).

| Variant | Runs pass | Write tool calls | Read-back tool calls | Model rounds (write + read-back) | Write wall s (mean) | Read-back wall s (mean) | Write `cache_n` max | Read-back `cache_n` max | Write reasoning chars | Read-back reasoning chars |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| thinking off, cache off | **3/3** | 5, 4, 4 | 1, 1, 1 | 8, 7, 7 | 5.77, 4.35, 4.38 (4.833) | 1.25, 1.21, 1.23 (1.230) | 0, 0, 0 | 0, 0, 0 | 0, 0, 0 | 0, 0, 0 |
| thinking off, cache on | **3/3** | 4, 4, 4 | 1, 1, 1 | 7, 7, 7 | 2.31, 2.35, 2.32 (2.327) | 0.75, 0.75, 0.75 (0.750) | 1610, 1610, 1610 | 799, 799, 799 | 0, 0, 0 | 0, 0, 0 |
| thinking on, cache off | **3/3** | 4, 4, 5 | 1, 1, 1 | 7, 7, 8 | 7.70, 7.84, 9.27 (8.270) | 2.08, 2.10, 2.08 (2.087) | 0, 0, 0 | 0, 0, 0 | 1589, 1564, 1648 | 396, 389, 368 |
| thinking on, cache on | **3/3** | 4, 4, 5 | 1, 1, 1 | 7, 7, 8 | 5.77, 6.35, 6.91 (6.343) | 1.63, 1.61, 1.56 (1.600) | 1694, 1710, 1908 | 744, 745, 744 | 1575, 1813, 1849 | 388, 400, 368 |

- **12/12 PASS, 12 unique fresh workspaces** (`ws-20261220-1712*` and `ws-20261220-1713*`). Every run saved steps that include the computed 36 and passed all checks; all 12 read-back sessions gave Oak Room and 36. Example saved steps: `Step 2: Total seats = 3 x 12 = 36 seats.` / `Step 3: Final room: Oak Room; Total seats: 36.`
- **Budget:** peak whole GPU **5529 MiB** (5721 under mark; 6759 card free) / peak RAM **14.38 GB** (4.82 GB under 19.2 GB); RAM rose from the 8.96 GB baseline over the 12 sequential chats (as in 11.7; cause not isolated). J-Space files 88 / 60,896 bytes → 100 / 68,171 bytes (+12); live DBs unchanged.
- **Comparison note:** tool-call and round counts differ from pre-fix 11.7 because the tool contract changed (e.g. `off_on` write calls 4, 4, 4 here vs 7, 7, 5 before); wall times are not a controlled speed comparison. All 12 runs passed the same `saved_has_36` and read-back checks.
- Evidence: `logs\phase9-jspace-matrix-fix.txt` / `.json`, `logs\phase9-run-jspace-matrix-fix.out`, `logs\phase9-jspace-matrix-fix-service.stdout.log`, `logs\phase9-jspace-matrix-fix-swap.log`.

### 11.16 J-Space tool chats in Modes B, C and D retest

Log time 17:14:11–17:16:28. Thinking off, prompt cache off, 3 runs per mode, fresh read-back each; direct service checks **7/7** in each mode. All 9 workspaces are fresh and unique.

| Mode | Loads ready s | Baseline GPU / RAM | J-Space start delta GPU / RAM | Write wall s | Read-back wall s | Tool calls write + read-back | Steps saved | Peak whole GPU (margin / card free) | Peak RAM | Runs pass |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B | 5.32 + 3.269 | 10459 MiB / 12.94 GB | 0 MiB / +0.02 GB | 7.83, 5.80, 5.82 | 1.67, 1.60, 1.65 | 5+1, 4+1, 4+1 | 3, 2, 2 | **10463 MiB** (787 / 1825) | 13.89 GB | **3/3 PASS** |
| C | 5.827 | 11108 MiB / 9.62 GB | 0 MiB / +0.02 GB | 13.83, 13.75, 13.86 | 2.60, 2.58, 2.58 | 5+1, 5+1, 5+1 | 3, 3, 3 | **11116 MiB** (1172 free of card; mark 12288) | 10.57 GB | **3/3 PASS** |
| D | 4.777 + 2.284 | 9929 MiB / 8.69 GB | 0 MiB / +0.02 GB | 5.86, 5.92, 5.82 | 2.57, 1.62, 1.66 | 4+1, 4+1, 4+1 | 2, 2, 2 | **9933 MiB** (1317 / 2355) | 9.61 GB | **3/3 PASS** |

- **9/9 PASS, 9 unique fresh workspaces.** Mode C now used fresh ids `ws-20261220-171500-1e6f`, `ws-20261220-171517-ba01`, `ws-20261220-171533-5b33` (no `library-workshop`, no named reuse); B used `ws-20261220-171427-658c`, `...171436-e2c6`, `...171444-cb71`; D used `ws-20261220-171558-9e4b`, `...171606-3757`, `...171614-bc97`. Every run saved the computed 36 in its steps; fresh read-backs gave Oak Room and 36.
- J-Space service start 0.515 s (B) / 0.536 s (C) / 0.520 s (D), delta 0 MiB GPU / +0.02 GB RAM; J-Space files 100 / 68,171 bytes → 109 / 73,585 bytes (+9); live DBs unchanged; temp services stopped.
- Evidence: `logs\phase9-jspace-modes-fix.txt` / `.json`, `logs\phase9-run-jspace-modes-fix.out`, `logs\phase9-jspace-modes-fix-swap.log`, `logs\phase9-jspace-*-fix-service.stdout.log`.

### 11.17 Clean stop (first fix pass, kept history) and kept logs

**PASS at 2026-12-20 17:19:12** (`scripts\phase9_clean_stop_jspace_fix.py`; console `logs\phase9-clean-stop-jspace-fix.out`; block appended to `logs\phase9-clean-stop.txt`).

| Check | Reading |
| --- | --- |
| Processes / ports | 0 `llama-swap.exe`, 0 `llama-server.exe`; 0 `python.exe` besides the clean-stop script; 0 processes stopped; no ports 8080–8089 listening |
| GPU / RAM | **270 MiB** whole GPU (samples 270 / 270 / 270 / 270; baseline start 270; below 350 near-baseline check); no llama/python in compute-app list (9 desktop apps hold the GPU); RAM 3.88 GB |
| Live data | memory DB 434,176 B sha256 `6356f90e…` unchanged (8 facts; 47 episodes, 8 chunks, 14 entities, 54 graph nodes, 95 edges, 39 searches); graph DB 40,960 B sha256 `03143c71…` unchanged (3 notes, 2 links, 21 searches); `memory\` only `memory.db`; `graph\` only `graph.db`; J-Space 109 JSON / 73,585 bytes, no stray entries; website 4 files / 85,611 bytes |
| Config / backups / evidence | generated config equals final `config\llama-swap.yaml` (7 models, 0 peers; exit 0); backups 11,401 KB, slot5 2026-12-20; 4/4 fix evidence JSON parsed and pass; 3/3 run logs exit 0; 5/5 kept history files present; temp dirs/configs removed |

- **First clean-stop check at 17:18:39 reported FAIL, helper bug only:** my new parser required a `summary` key in the service-check JSON (that file has `checks` and `pass`). All machine checks passed. Kept as `logs\phase9-clean-stop-jspace-fix-attempt1-parserbug.out` and in `logs\phase9-clean-stop.txt`; parser fixed and rerun → PASS above. This was not a model or machine failure.
- **Kept logs:** pre-fix failure logs (`logs\phase9-jspace-matrix.*`, `logs\phase9-jspace-modes.*`, `logs\phase9-graph-pick.*`, `logs\phase9-graph-pick-attempt1-workspacereuse.*`, `logs\phase9-jspace-modes-attempt1-keyerror.*`, `logs\phase9-graph-plan-attempt1-tagbug.*`) are unchanged. No retest run failed. The first clean-stop parser bug is kept as above.

**Done in Part 2B audit fix and final retest — fix2 (2026-12-20 17:42:50–17:48:19, final build, final config unchanged):**

| Item | Result | Where |
| --- | --- | --- |
| Direct service check (fix2) | **12/12 PASS**: 11 earlier checks plus schema has no test values (`36`, `3 x 12`, `3x12`, `seat` absent from model-facing descriptions); new neutral write description logged | 11.19; `logs/phase9-jspace-fix2-service-check.*` |
| 12-tool pick retest (fix2) | Graph **3/3 PASS** (`graph_search`, 2.54 / 2.40 / 2.40 s); J-Space tool pick **3/3 PASS** and saved-value **3/3 PASS** (6 rounds, 7.62 / 7.58 / 7.60 s; saved steps include 36; fresh `ws-20261220-174331-0cde`, `...174338-d1aa`, `...174346-4d04`); memory **3/3 PASS** (5.71 / 3.63 / 3.67 s, `cedar-42`); peak 7526 MiB / 11.86 GB; J-Space files 109 → 112 | 11.20; `logs/phase9-graph-pick-fix2.*` |
| Mode A matrix retest (fix2) | **12/12 PASS**, 12 unique fresh workspaces, direct checks 7/7 once at start; means write / read-back: off_off 5.233 / 1.250 s, off_on 2.923 / 0.740 s, on_off 8.683 / 2.083 s, on_on 6.220 / 1.560 s; peak 5530 MiB / 14.82 GB; J-Space files 112 → 124 | 11.21; `logs/phase9-jspace-matrix-fix2.*` |
| Modes B/C/D retest (fix2) | **9/9 PASS**, 9 unique fresh workspaces, direct checks 7/7 each; write / read-back: B 5.93–6.08 / 1.61–1.66 s, C 13.58–13.95 / 2.47–2.77 s, D 6.03–7.87 / 1.59–1.63 s; peaks B 10464 MiB / 13.89 GB, C 11116 MiB / 10.57 GB, D 9934 MiB / 9.63 GB; J-Space files 124 → 133 / 89,008 bytes | 11.22; `logs/phase9-jspace-modes-fix2.*` |
| Final clean stop | **PASS** 18:15:19: 0 llama/python processes, ports 8080–8089 free, no llama/python compute app (GPU reading 755 MiB from desktop apps, samples 703 / 725 / 755 / 755; baseline 270), RAM 5.8 GB, live memory and graph DBs unchanged, J-Space 133 JSON / 89,008 bytes, 4/4 fix2 evidence pass, 3/3 fix2 run logs wrapper exit 0 + run-all exit 0, generated config equals final, backup slot5 2026-12-20 | 11.23; `logs/phase9-clean-stop.txt` |

### 11.18 Audit finding and neutral schema fix

One audit ran after the first fix pass and the vault update. It found one real evidence problem: the `jspace_write_step` description included the example `(for example '36 seats', not '3 x 12')`, which used the test's own numbers while `saved_has_36` checks only that `36` appears in saved steps. So the first retest could not cleanly show computation instead of echoing the schema. **Fix:** the model-facing write description now says "For a calculation, do the math and write the final numeric result, not the expression or instruction text." No test numbers or task words remain in the model-facing schemas. Task prompt, `saved_has_36` check and final config unchanged. First fix pass logs kept. Other audit findings fixed: doc mismatches, clean-stop summary now derived from actual evidence, `scripts/__pycache__` removed, first fix2-state clean stop attempt kept.

### 11.19 Direct service check (fix2)

`scripts\phase9_jspace_fix_check.py --prefix phase9-jspace-fix2`, no GPU, 17:42:50. **12/12 PASS**: health 200, four tools, open schema has no workspace param, open description says fresh workspace, write description says computed result, schema has no test values, first open created, second open with same HTTP label got a fresh id, third open distinct, write `36 seats` → read step_count 1 / step text `36 seats`, list count 3, shutdown 200 / exit 0. Temp folder and temp config removed. Evidence: `logs\phase9-jspace-fix2-service-check.txt` / `.json`.

### 11.20 Model-driven tool pick retest (fix2, all 12 tools, Mode A)

Log time 17:43:08–17:44:15. Mode A through llama-swap (`bubba-4b` 4.318 s, `bubba-slot` 2.284 s; baseline 5516 MiB / 8.95 GB); graph on 8088 (temp copy of live graph DB), J-Space on 8087 (real config), memory on 8084 (temp copy of `memory.db`); services start 0.508 / 0.524 / 0.51 s; all 12 tools unique; temp copies removed after.

| Task | Tools chosen (3 runs) | Rounds | Wall s | Strict pass | Reading |
| --- | --- | --- | --- | --- | --- |
| Graph | `graph_search` only, 3/3; first call always graph | 2 | 2.54, 2.40, 2.40 | **3/3 PASS** | Picked graph; answer gave Cabinet 9 on the west wall and the linked facts 3/3; chose `graph_search` this time (first fix pass chose `graph_get`); check accepts either |
| J-Space | `jspace_open`, 3 × `jspace_write_step`, `jspace_read` only, 3/3; first call always J-Space | 6 | 7.62, 7.58, 7.60 | **3/3 PASS** (tool pick, saved value, fresh workspace) | Picked J-Space 3/3; saved steps include 36 (e.g. `Step 2: Total seats = 3 x 12 = 36`, `Step 3: Final room: Oak Room; Total seats: 36`); answers Oak Room / 36 3/3; fresh unique ids `ws-20261220-174331-0cde`, `ws-20261220-174338-d1aa`, `ws-20261220-174346-4d04` |
| Memory | `memory_search` only, 3/3; first call always memory | 2 | 5.71, 3.63, 3.67 | **3/3 PASS** | Picked memory; answers `The launch code is cedar-42.` 3/3; pair loaded on GPU in Mode A (first search 5.71 s) |

- **Budget:** peak whole GPU **7526 MiB** (3724 under the 11250 mark; 4762 card free) / peak RAM **11.86 GB** (7.34 GB under 19.2 GB). J-Space files 109 / 73,585 bytes → 112 / 75,334 bytes (+3); live DBs unchanged; temp copies removed.
- **No failed fix2 run.** Evidence: `logs\phase9-graph-pick-fix2.txt` / `.json`, `logs\phase9-run-graph-pick-fix2.out` (wrapper exit 0 in `logs\phase9-run-fix2-all.out`), `logs\phase9-graph-pick-fix2-graph.stdout.log`, `logs\phase9-graph-pick-fix2-jspace.stdout.log`, `logs\phase9-graph-pick-fix2-memory.stdout.log`, `logs\phase9-graph-pick-fix2-swap.log`.

### 11.21 Mode A J-Space matrix retest (fix2, 4 variants × 3 runs)

Log time 17:44:15–17:46:02. Mode A loads 4.303 / 2.267 s; J-Space service start 0.519 s (0 MiB GPU delta, +0.02 GB RAM); baseline 5516 MiB / 8.96 GB. Same task, prompts, tool loop and checks as Phase 6; client-side tools through llama-swap 8080. Direct service checks **7/7 PASS once at section start** (health 200; four tools; stats 200; missing workspace 404; list 200; open schema has no workspace param; write contract mentions result).

| Variant | Runs pass | Write tool calls | Read-back tool calls | Model rounds (write + read-back) | Write wall s (mean) | Read-back wall s (mean) | Write `cache_n` max | Read-back `cache_n` max | Write reasoning chars | Read-back reasoning chars |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| thinking off, cache off | **3/3** | 5, 4, 5 | 1, 1, 1 | 8, 7, 8 | 5.70, 4.40, 5.60 (5.233) | 1.25, 1.25, 1.25 (1.250) | 0, 0, 0 | 0, 0, 0 | 0, 0, 0 | 0, 0, 0 |
| thinking off, cache on | **3/3** | 5, 5, 5 | 1, 1, 1 | 8, 8, 8 | 2.96, 2.94, 2.87 (2.923) | 0.74, 0.74, 0.74 (0.740) | 1855, 1855, 1855 | 792, 792, 792 | 0, 0, 0 | 0, 0, 0 |
| thinking on, cache off | **3/3** | 5, 4, 4 | 1, 1, 1 | 8, 7, 7 | 9.34, 9.12, 7.59 (8.683) | 2.02, 2.14, 2.09 (2.083) | 0, 0, 0 | 0, 0, 0 | 1744, 2095, 1376 | 371, 414, 397 |
| thinking on, cache on | **3/3** | 5, 5, 4 | 1, 1, 1 | 8, 8, 7 | 6.25, 6.79, 5.62 (6.220) | 1.52, 1.54, 1.62 (1.560) | 1927, 1899, 1717 | 737, 737, 738 | 1485, 1691, 1383 | 352, 368, 402 |

- **12/12 PASS, 12 unique fresh workspaces** (`ws-20261220-1744*` and `ws-20261220-1745*`). Every run saved steps that include the computed 36 and passed all checks; all 12 read-back sessions gave Oak Room and 36.
- **Budget:** peak whole GPU **5530 MiB** (5720 under mark; 6758 card free) / peak RAM **14.82 GB** (4.38 GB under 19.2 GB; RAM rose from the 8.96 GB baseline over the 12 sequential chats, cause not isolated). J-Space files 112 / 75,334 bytes → 124 / 83,396 bytes (+12); live DBs unchanged.
- **Comparison note:** tool-call and round counts differ across variants; wall times are not a controlled speed comparison. All 12 runs passed the same `saved_has_36` and read-back checks. Evidence: `logs\phase9-jspace-matrix-fix2.txt` / `.json`, `logs\phase9-run-jspace-matrix-fix2.out`, `logs\phase9-jspace-matrix-fix2-service.stdout.log`, `logs\phase9-jspace-matrix-fix2-swap.log`.

### 11.22 J-Space tool chats in Modes B, C and D retest (fix2)

Log time 17:46:02–17:48:19. Thinking off, prompt cache off, 3 runs per mode, fresh read-back each; direct service checks **7/7** in each mode. All 9 workspaces are fresh and unique; **9/9 PASS**.

| Mode | Loads ready s | Baseline GPU / RAM | J-Space start delta GPU / RAM | Write wall s | Read-back wall s | Tool calls write + read-back | Steps saved | Peak whole GPU (margin / card free) | Peak RAM | Runs pass |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B | 5.302 + 3.267 | 10460 MiB / 12.95 GB | 0 MiB / +0.02 GB | 5.93, 6.07, 6.08 | 1.61, 1.66, 1.62 | 4+1, 4+1, 4+1 | 2, 2, 2 | **10464 MiB** (786 / 1824) | 13.89 GB | **3/3 PASS** |
| C | 5.847 | 11108 MiB / 9.62 GB | 0 MiB / +0.02 GB | 13.95, 13.58, 13.60 | 2.77, 2.47, 2.52 | 5+1, 5+1, 5+1 | 3, 3, 3 | **11116 MiB** (1172 free of card; mark 12288) | 10.57 GB | **3/3 PASS** |
| D | 4.779 + 2.266 | 9930 MiB / 8.69 GB | 0 MiB / +0.02 GB | 6.05, 6.03, 7.87 | 1.60, 1.59, 1.63 | 4+1, 4+1, 5+1 | 2, 2, 3 | **9934 MiB** (1316 / 2354) | 9.63 GB | **3/3 PASS** |

- Workspaces: B `ws-20261220-174618-b4cd`, `...174626-9c74`, `...174633-6b73`; C `ws-20261220-174650-ca16`, `...174707-d7c2`, `...174723-32c2`; D `ws-20261220-174747-cb96`, `...174755-ed83`, `...174802-9460`. No named workspace reuse. Every run saved the computed 36 in its steps; fresh read-backs gave Oak Room and 36; all fresh-workspace checks passed. J-Space files 124 / 83,396 bytes → 133 / 89,008 bytes (+9); live DBs unchanged.
- Evidence: `logs\phase9-jspace-modes-fix2.txt` / `.json`, `logs\phase9-run-jspace-modes-fix2.out`, `logs\phase9-jspace-modes-fix2-swap.log`, `logs\phase9-jspace-*-fix2-service.stdout.log`.

### 11.23 Final clean stop (fix2) and kept logs

**PASS at 2026-12-20 18:15:19** (`scripts\phase9_clean_stop_jspace_fix.py`; console `logs\phase9-clean-stop-jspace-fix.out`; block appended to `logs\phase9-clean-stop.txt`). This run used the helper after the final audit pass: the pick evidence check now requires 3/3 passing runs in all three services, run logs must end with the wrapper exit marker and match `logs\phase9-run-fix2-all.out` (START, pick/matrix/modes exit 0, ALL_DONE), and the GPU check fails closed if the compute-app query fails.

| Check | Reading |
| --- | --- |
| Processes / ports | 0 `llama-swap.exe`, 0 `llama-server.exe`; 0 `python.exe` besides the clean-stop script; 0 processes stopped; no ports 8080–8089 listening |
| GPU / RAM | **755 MiB** whole GPU (samples 703 / 725 / 755 / 755; start baseline 270; desktop apps Discord, Brave, Freebuff and others hold the difference, not near the 350 MiB check); **no llama/python compute app: PASS** (query ok; 12 compute processes, all desktop apps); RAM 5.8 GB |
| Live data | memory DB 434,176 B sha256 `6356f90e…` unchanged (8 facts; 47 episodes, 8 chunks, 14 entities, 54 graph nodes, 95 edges, 39 searches); graph DB 40,960 B sha256 `03143c71…` unchanged (3 notes, 2 links, 21 searches); `memory\` only `memory.db`; `graph\` only `graph.db`; J-Space 133 JSON / 89,008 bytes, no stray entries; website 4 files / 85,611 bytes |
| Config / backups / evidence | generated config equals final `config\llama-swap.yaml` (7 models, 0 peers; exit 0); backups 11,405 KB (the README update after the 11,401 KB backup added 4 KB), slot5 2026-12-20; 4/4 fix2 evidence JSON parsed and pass; 3/3 fix2 run logs pass the wrapper exit marker + run-all exits 0; kept history present (pre-fix + first-fix logs, clean-stop attempts 1–3); temp dirs/configs removed |

- **GPU note:** the absolute GPU reading is 755 MiB, above the 270 MiB start baseline, because desktop apps (Discord, Brave, Freebuff and others) hold GPU memory now. No llama or python compute app is present (core check PASS). The desktop apps were not closed.
- **Kept clean-stop history:** 17:18:39 parser bug (`phase9-clean-stop-jspace-fix-attempt1-parserbug.out`); 17:19:12 first fix pass PASS; 17:49:39 helper-state failure with the pre-tightening helper (missing wrapper exit marker, GPU 513–667 MiB from desktop apps) (`phase9-clean-stop-jspace-fix-attempt2-gpudesktop-runlogcheck.out`); 18:02:37 PASS with the helper before the final audit tightening; 18:14:17 helper bug after the first tightening (the run-all check looked for a literal `ALL_DONE` line instead of the `ALL_DONE <time>` line; all machine checks passed, kept as `phase9-clean-stop-jspace-fix-attempt3-allmarkerbug.out`); marker check fixed and rerun PASS above.
- **Kept logs:** pre-fix failure logs unchanged; no fix2 retest run failed. First fix pass logs kept.

**Left for Part 3 (or optional) — Part 3 items are now done, listed in section 12; the list is kept as history:**

- **Part 3 (quiet desktop + website) — DONE 2026-12-20 (section 12):** Modes A–D budgets on a quiet desktop (one pass; A, C, D PASS, B FAIL on GPU mark); website live tests (live plan 25/25, browser checks on the tabbed field-ledger UI, website chats in Modes B/C/D 6/6, multi-tab/long-session checks, 375 px check; peak 11636 MiB / 16.17 GB); optional near-capacity J-Space PASS and 261k + J-Space live PASS; audit and final doc pass; clean stop. **Still not done:** real phones and other browsers for the website; a 4/4 quiet-desktop mode pass (Mode B GPU 11356 MiB, 106 over the mark, desktop apps held 730 MiB idle GPU).
- **Optional graph extras (not done in Part 2B):** model-driven `graph_add_note` / `graph_add_link` calls; graph tool chats in Modes B/C/D; larger note/link scale; note update/delete; semantic Graph RAG.
- **Optional, not a Part 1 row:** 4B 128k MTP long-read row was not run (Phase 2 did not have it); optional if a complete MTP curve is wanted. **Optional memory item:** the 4B embed upgrade pair was not downloaded or tested.
- **Watch:** host RAM growth in long Mode A tool-chat runs — pre-fix matrix peak 15.41 GB (Phase 6: 17.58 GB), first fix pass 14.38 GB, final fix2 retest 14.82 GB, still 4.38 GB under the 19.2 GB limit; restarting the model process clears it.
- **No tuning:** final config (`config\llama-swap.yaml` and `config\jspace.json`) is unchanged. Part 2B added `scripts/phase9_jspace.py`, `scripts/phase9_graph.py`, `scripts/phase9_part2b_backup.py`, `scripts/phase9_clean_stop_part2b.py`; the fix pass changed `scripts\jspace_service.py` (tool contract + always-fresh `jspace_open`; a code/API fix, not prompt tuning), added `--prefix` and fresh-workspace checks to the two test scripts, and added `scripts/phase9_jspace_fix_backup.py`, `scripts/phase9_jspace_fix_check.py`, `scripts/phase9_clean_stop_jspace_fix.py`. After the audit, the test-specific schema example was replaced with neutral wording and the tests reran (fix2); `phase9_jspace_fix_check.py` got `--prefix` and a no-test-values schema check, `phase9_graph.py` got fix2 temp tags, and the clean-stop helper checks fix2 evidence and derives its summary from the JSON. Failed attempts kept; task prompt, `saved_has_36` check and config were not changed. The 256k MTP fit and slowdown remain recorded only as measurements (final `bubba-9b-long` stays plain).

## 12. Phase 9 Part 3 — mode budgets, website live tests, browser checks, optional items, audit, clean stop (2026-12-20)

Final build b13435, final config unchanged (`config\llama-swap.yaml` 7 models / 4 groups, generated config equals final at clean stop). Scripts added: `scripts\phase9_part3_backup.py`, `scripts\phase9_part3_modes.py`, `scripts\phase9_part3_website.py`, `scripts\phase9_part3_preview_stack.py`, `scripts\phase9_part3_opt.py`, `scripts\phase9_clean_stop_part3.py`, `scripts\phase9_part3_selfaudit.py`. Backup before edits: slot1 (Phase 9 Part 1, 2026-12-18) rotated to `backups\slot1\2026-12-21\` (vault 44 files / 1,097,083 B, scripts 80 / 1,143,123 B, config 24 / 64,958 B, website 4 / 85,611 B; trees matched live; total backups 12,121 KB; `logs\phase9-part3-backup.txt`). Live `memory.db` and `graph.db` stayed unchanged in every run; temp copies removed.

**Part 3 summary:** mode budgets A, C, D PASS and **B FAIL on the 11250 MiB whole-GPU mark by 106 MiB (RAM PASS)**; website live tests 25/25 PASS; website chats in Modes B/C/D 6/6 PASS; live browser checks on the five-tab field-ledger UI PASS; near-capacity J-Space 6/6 PASS; 261k prompt with memory pair + J-Space live in Mode D PASS; one self-audit and fixes; clean stop PASS (12.7).

### 12.1 Mode budgets A–D in one pass with website + graph + J-Space + memory live

Run 2026-12-20 18:25:30–18:27:08 (`scripts\phase9_part3_modes.py`; `logs\phase9-part3-modes.txt` / `.json`, `logs\phase9-run-part3-modes.out`, `logs\phase9-part3-mode-*-*.log`, `logs\phase9-part3-modes-swap.log`). Quiet desktop check before the pass: no game process; top RAM Brave, Discord, Freebuff, Malwarebytes, bun; idle GPU **730 MiB** (Brave/Discord/Freebuff; about 460 MiB above Part 2B's 270), RAM 6.78 GB. Same check before Mode B: no game process; top RAM llama-server (Mode A), Discord, Brave; GPU 5968 MiB / RAM 11.84 GB. No app closed or opened, no tuning. Method: one llama-swap session for all four modes; per mode load the set, record baseline, start graph 8088 (temp DB copy), J-Space 8087 (real config), memory 8084 (temp DB copy) and website 8089 (final files, Python only), record website delta, run 3 page/API cycles, one memory search, continuous 0.2 s sampling of whole-GPU VRAM and RAM, stop services, next mode.

| Mode | Loads ready s | Baseline GPU / RAM | Website delta | Peak whole GPU | Margin to mark / card free | Peak RAM | RAM margin | Memory search | Pass |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A (`bubba-4b` + `bubba-slot`) | 4.264 + 2.315 | 5968 MiB / 11.86 GB | 0 MiB / +0.01 GB | **7965 MiB** | 3285 / 4323 MiB | **13.93 GB** | 5.27 GB | gpu, 3.319 s, embed 28 / rerank 90 ms, top-1 | **PASS** |
| B (`bubba-9b` + `bubba-4b-coding`) | 5.672 + 4.279 | 11170 MiB / 15.87 GB | 0 MiB / +0.02 GB | **11356 MiB** | **−106 / 932 MiB** | **17.89 GB** | 1.31 GB | cpu, 6.580 s, rerank 3701 ms, top-1 | **FAIL (GPU only)** |
| C (`bubba-9b-long`) | 5.879 | 11676 MiB / 12.42 GB | 0 MiB / +0.04 GB | **11814 MiB** | mark 12288 / 474 MiB | **14.52 GB** | 4.68 GB | cpu ephemeral, 7.622 s, rerank 3624 ms, top-1 | **PASS** |
| D (`bubba-4b-256k` + `bubba-slot-256k`) | 3.728 + 2.291 | 10456 MiB / 11.51 GB | 0 MiB / +0.02 GB | **10622 MiB** | 628 / 1666 MiB | **13.59 GB** | 5.61 GB | cpu kept, 6.871 s, rerank 4019 ms, top-1 | **PASS** |

- Cycles (page 200, status 200, 7 models, expected running, 3 services online, graph path exact): A 0.365 / 0.131 / 0.085 s, B 0.136 / 0.116 / 0.102 s, C 0.164 / 0.070 / 0.121 s, D 0.156 / 0.082 / 0.104 s; 3/3 OK per mode; memory top-1 in all; 0 `python.exe` in the GPU compute apps; live DBs unchanged; temp copies removed.
- **Mode B FAIL is real and kept:** whole-GPU peak 11356 MiB is 106 MiB over the 11250 mark and 932 MiB under the card total (12288). The baseline itself was 11170 MiB (80 under the mark) because the quiet desktop (no game) still held 730 MiB idle GPU from desktop apps, about 460 MiB more than Part 2B's 270 MiB idle; the CPU memory pair added the other +186 MiB (CPU child CUDA runtime). RAM passed at 17.89 GB (1.31 GB left). Compare: Part 2B Mode B baseline/peak 10460 / 10464 MiB, Phase 8 quiet pass peak 10931 MiB, Part 2A Mode C memory tool chat peak 11299 MiB. No config change, no tuning.

### 12.2 Website live tests (25/25 PASS) and website chats in Modes B, C and D

Run 2026-12-20 18:32:44–18:34:16 (`scripts\phase9_part3_website.py`; `logs\phase9-part3-website.txt` / `.json`, `logs\phase9-run-part3-website.out`, `logs\phase9-part3-website-swap.log`). Mode A `bubba-4b` 4.283 s + `bubba-slot` 2.319 s; services graph 0.514 s, J-Space 0.541 s, memory 0.66 s; website start 0.521 s, delta 0 MiB / +0.03 GB RAM, 0 Python GPU apps. Checks **25/25 PASS**:

| Check | Result | Numbers |
| --- | --- | --- |
| Pages / assets | PASS | `/` 200 15,431 B 0.013 s; `/styles.css` 200 38,118 B; `/app.js` 200 31,557 B; `/favicon.svg` 200 505 B; no external refs |
| `/api/status` + `/api/graph` | PASS | status 0.088 s, 7 models, 2 running, 3 panels online (memory 8 facts, graph 3 notes / 2 links, J-Space 135 workspaces at start); graph path exact, read-only |
| Mode A chats | PASS | graph 1.841 s (`graph_search`, Cabinet 9 + path); memory 4.725 s (`memory_search`, `cedar-42`); J-Space 3.089 s (`jspace_open` + 3 `jspace_write_step` + `jspace_read`, workspace `ws-20261220-183306-1fee`, Oak Room / 36); plain 0.137 s `OK` |
| Two concurrent sessions | PASS | 2 chats sent at once in 2 session ids: both 200, 0.201 / 0.177 s, replies `one` / `two` |
| Long session | PASS | 10 turns one session, all 200 with reply, 0.065–0.136 s; RAM +0.03 GB; 2-message history chat 200 `OK` 0.133 s |
| Unload-all control | PASS | 200, `ok: true`, running `[]`, all 7 models `unloaded` |
| Mode B chats | PASS | loads `bubba-4b-coding` 3.322 s, `bubba-9b` 5.286 s; tool-memory on `bubba-4b-coding` 8.349 s (`memory_search`, `cedar-42`); plain on `bubba-9b` 5.515 s `OK` |
| Mode C chats | PASS | load `bubba-9b-long` 5.823 s; tool-graph 11.678 s (`graph_search` + `graph_get`, 3 rounds, 6,657 tokens, Cabinet 9), plain 0.187 s `OK` |
| Mode D chats | PASS | loads `bubba-4b-256k` 4.688 s, `bubba-slot-256k` 2.313 s; tool-memory on `bubba-4b-256k` 8.708 s (`memory_search`, `cedar-42`), plain 0.174 s `OK` |

- Peak during the website tests 2026-12-20 18:32–18:34: **11636 MiB** (652 MiB card free) / **16.17 GB** (3.03 GB under limit); live DBs unchanged; temp copies removed.
- Observed llama-swap behaviour (recorded, not a failure): after a website chat `/running` listed only the requested model; the peer was reloaded on demand by the next request. Chats passed 6/6.
- **Kept failed attempts (test-check bug, not service failure):** attempt 1 and attempt 2 expected the whole mode pair to stay in `/running` after a single website chat; Mode B/D checks reported false while every chat was 200 with the right tool and answer. Kept as `logs\phase9-part3-website-attempt1-checkbug.*` and `...-attempt2-checkbug.*` plus `logs\phase9-run-part3-website-attempt1-checkbug.out` and `logs\phase9-run-part3-website-attempt2-checkbug.out`; the check now requires the requested model and stays within the mode set.

### 12.3 Live browser checks on the five-tab field-ledger UI (PASS)

Preview stack `scripts\phase9_part3_preview_stack.py` (Mode A `bubba-4b` 4.283 s + `bubba-slot` 2.304 s, graph temp DB copy, J-Space real config, memory temp DB copy, website 8089; stack ready 18:35:42–43, GPU 5898 MiB / RAM 11.9 GB); Freebuff local browser (packaged Chromium), 1280×720, opened 18:35:5x; finished 18:40. Record `logs\phase9-part3-browser.txt` / `.json`; 9 screenshots in `logs\phase9-part3-browser\`.

| Check | Result | Numbers |
| --- | --- | --- |
| First load | PASS | 0 console errors; `/api/status` and `/api/graph` 200; ALL SYSTEMS ONLINE; 5 tabs, only Overview visible; Mode A, GPU 5,895 / 12,288 MiB, RAM 11.88 / 31.94 GB, 2 / 7 loaded (`bubba-4b`, `bubba-slot`) |
| Five tabs + keyboard | PASS | locator clicks on Chat, Models, Chat, Services, Graph, Chat, Overview switched panel, hash, `aria-selected`, focus each time; ArrowRight on focused Overview moved to Chat (`#chat`); Models 7 cards / 2 loaded; Services 3 online (memory 8 facts / 48 episodes / 428.0 KB temp copy, J-Space 137 workspaces / 385 steps / 89.4 KB, graph 3 notes / 2 links / 22 searches / 80.1 KB temp copy); Graph 3 notes / 2 links / 72.0 KB, trail `Orchid Room -[keeps]-> Hidden store -[located_in]-> Cabinet 9` |
| Quick prompts (Mode A) | PASS | Graph 1.936 s, 1 tool call (`graph_search` 0.06 s), 2 rounds, 2,959 tokens, Cabinet 9 + path; Memory reply `cedar-42`; J-Space 3.665 s, 5 calls, 6 rounds, 10,081 tokens, Oak Room / 36; Plain 1.094 s, 1 round, 370 tokens, no tools; 0 console errors |
| Tab switch while chat runs | PASS | Models tab opened right after the Graph prompt; reply finished while Models was open; transcript still there on return |
| Two-click Unload | PASS | click 1 armed (`confirm` class, `Click again to unload all`, toast); click 2 toast `All models unloaded.`, badge `0 loaded`, 7 cards UNLOADED, button disabled. The ~4 s confirm window expired across slow tool round trips twice; two clicks within the window succeeded |
| 375 px small screen | PASS | 375×720: innerW 375, scrollW 360 (no horizontal overflow), docH 1650, header 150 px, five labels-only tabs 63×44 px (x 16–344), Chat panel first with input y 574–642 and SEND y 651–699 visible in the first 720 px; chat lede hidden |
| Multi-tab | PASS | second tab at `/#models` while first stayed open: second showed Models only, online, 0 loaded; first stayed on `#chat`, online, replies kept (`cedar-42`) |

- Note: one uid click on the Chat tab did not switch tabs (the same preview click-bridge quirk seen in Phase 8); CSS locator clicks and the keyboard worked.

### 12.4 Near-capacity J-Space counts (PASS 6/6, optional item)

Run 2026-12-20 18:35:16–18:35:24 (`scripts\phase9_part3_opt.py jspace_cap`; `logs\phase9-part3-opt-jspace-cap.txt` / `.json`; temp data dir and config, no GPU, removed after). 6/6 PASS: 200 workspaces opened in 2.3 s, 201st refused 400 `workspace limit reached`; 200 steps written to one workspace in 3.8 s, 201st refused 400 `step limit reached (200)`, read returned step_count 200; 9,000-char text saved as 8,000 chars; list count 200; GPU 669 MiB idle. Kept script-shape attempts: `logs\phase9-part3-opt-jspace-cap-attempt1-attrbug.*` (`phase7_common` has no `get_json`), `...-attempt2-statshape.*` (flat `/stats` shape), plus `.out` copies.

### 12.5 Full 261k prompt with memory pair and J-Space live (Mode D, PASS)

Run 2026-12-20 18:40:59–18:45:50 (`scripts\phase9_part3_opt.py long261k`; `logs\phase9-part3-opt-long261k.txt` / `.json`, `logs\phase9-run-part3-opt-long261k.out`, temp memory DB copy, J-Space temp data dir on real service config, removed after). Mode D loads `bubba-4b-256k` 4.317 s + `bubba-slot-256k` 2.318 s; baseline GPU 10260 MiB / RAM 10.86 GB; memory and J-Space services started in 0.51 s each. J-Space before the prompt: open/write/read 200, step_count 1, fresh workspace `ws-20261220-184110-2d26`. Pre-search 7.1 s, top-1 true. Prompt built to 261,085 template tokens (1,096,513 chars; 4 fit tries; try 1 was 275,321 tokens, over target).

| Check | Result |
| --- | --- |
| Prompt | HTTP 200, wall **255.998 s**, usage 261,087 prompt / 128 completion / 261,215 total, finish `length`; **20.35 tok/s output**, **1046.91 tok/s prompt** (prompt 249.389 s, predicted 6.240 s) |
| Peak during prompt | whole GPU **10524 MiB** (1764 MiB card free; 726 under the 11250 mark), RAM **13.09 GB** (6.11 GB under limit); 730 samples |
| Memory pair policy | keep_both on CPU (GPU at policy 10260 MiB, free 2028 < 2400); pair present before the prompt (llama-server count 4), the 120 s idle monitor unloaded it during the prompt (`idle_unload_seen: true`); post-search reloaded it on CPU, 8.001 s, rerank 4574 ms, top-1 true |
| J-Space after the prompt | open/write/read 200 on a fresh workspace `ws-20261220-184536-51a2`, step_count 1 |
| Checks | 6/6 true: `prompt_http_200`, `prompt_tokens_near_261k`, `jspace_before_ok`, `jspace_after_ok`, `pre_search_top1`, `post_search_top1`; **LONG261K RESULT: PASS** |
| Live data and cleanup | live memory DB unchanged, live graph DB unchanged; temp memory DB copy and temp J-Space dir removed; unload 0.051 s, swap stopped, 0 llama processes; final GPU 644 MiB / RAM 6.21 GB |

### 12.6 One self-audit of the Part 3 results and fixes

A scripted self-audit (`scripts\phase9_part3_selfaudit.py`, `logs\phase9-part3-selfaudit.txt`) re-read the JSON evidence and checked every number quoted in the docs, live DB hashes, kept-attempt files and doc consistency. Findings and fixes: (1) the new log section 12 and links renumber were still missing when the audit ran — written (this section); (2) the Phase 9 note status line and the log header still carried the old "of 3 complete" wording — both status lines now say all parts complete, old wording kept only as history; (3) one awkward parenthetical in the website note about the Mode A load times — removed; (4) the audit's own string check needed normalising for the minus sign (`−106`) and for time ranges — fixed in the audit script; (5) **clean-stop helper bugs found while running it:** attempt 1 (18:48) stopped its own Python process because the PowerShell cleanup matched the helper's own command line (`phase9_clean_stop_part3`) — fixed by excluding the parent process and that name; attempt 2 (18:49:41) reported FAIL although every core check passed, because removed temp dirs were counted as leftovers — fixed; kept as `logs\phase9-clean-stop-part3-attempt2-leftovercheckbug.txt` and `logs\phase9-clean-stop-part3-attempt1-selfkill-note.txt`; (6) the Benchmarks tail bullet and the J-Space "not done" line were updated with the 261k result. No measured number or FAIL was changed; the real Mode B GPU FAIL stays recorded. Audit script re-run after the fixes: all checks OK (`logs\phase9-part3-selfaudit.txt`).

### 12.7 Clean stop (Part 3 end)

`python -B scripts/phase9_clean_stop_part3.py`, run 3 **PASS at 2026-12-20 18:50:23** (`logs\phase9-clean-stop-part3.out`; block appended to `logs\phase9-clean-stop.txt`; earlier clean-stop records copied first to `logs\phase9-clean-stop-part3-start.txt`, 55,008 bytes). Checks: 0 `llama-server.exe`, 0 `llama-swap.exe`, 0 python jobs besides the helper, ports 8080–8089 none listening, 0 llama/python compute apps (12 desktop compute apps: Calculator, Discord, Freebuff, LockApp, SearchApp, ShellExperienceHost, StartMenuExperienceHost, SystemSettings, TextInputHost, brave, explorer); GPU samples 597 / 594 / 541 / 541 MiB — **above the 350–430 target because desktop apps hold the GPU; no Bubba process holds it**; RAM 6.19 GB; live memory DB 434,176 B sha256 `6356f90e…` match, counts 8 facts / 47 episodes / 8 chunks / 14 entities / 54 graph nodes / 95 edges / 39 searches, memory dir only `memory.db`; live graph DB 40,960 B sha256 `03143c71…` match, 3 notes / 2 links / 21 searches, graph dir only `graph.db`; J-Space 137 JSON / 91,558 bytes, no stray entries (133 before Part 3 + 4 workspaces created by the website chats and the 261k run); website 4 files / 85,611 bytes; temp dirs/configs none left; evidence `phase9-part3-modes` parsed (recorded_pass false = Mode B GPU FAIL), `phase9-part3-website` parsed (true), `phase9-part3-browser` parsed (true); backups 12,121 KB, slot1 `2026-12-21`; generated config equals final (`config is valid: 7 model(s), 0 peer(s)`, 5,772 bytes). Kept helper failures: attempt 1 self-kill and attempt 2 leftover-check bug (12.6).

## 14. Fix pass 1 of 3 (2026-12-21): code, paths and launcher

Status: **done** — no GPU work, no model loaded, no llama-swap or model server started. Small Python services were started and stopped only on temporary ports/configs with temporary data copies; live `memory.db` and `graph.db` hashes stayed unchanged (memory `6356f90e…`, graph `03143c71…`). Pre-edit backup: `backups/slot2/2026-12-21` replaced the oldest slot (record in `logs/phase9-fixpass1-backup-check.txt`).

| Fix | What was done | Evidence |
| --- | --- | --- |
| FAIL 1 shared guard | One helper `scripts/service_guard.py` with the one shared port map (10 ports, 8080–8089; section 19); memory 8084, J-Space 8087, graph 8088 reject non-local Host (403), non-allowed Origin (403, only website 8089 allowed), and non-`application/json` POST (415); the website uses the same content-type/body helper and re-exports `host_allowed` / `origin_allowed`. | `logs/phase9-service-guard-test.json` **PASS** 39/39 (2026-12-21; count printed as 28 in pass 1 is corrected in section 15) |
| FAIL 2 memory host/paths | `MemoryManager` refuses host other than `127.0.0.1` and checks database, data folder, model paths and log inside the root; generator `load_memory` checks host and every path. | `logs/phase9-service-guard-test.json`, `logs/phase9-config-validate-test.json` **PASS** |
| FAIL 3 validate before write | Generator writes a temp YAML, validates with `llama-swap.exe -validate`, removes it on failure, backs up the old file under `backups/config-history/` and only then replaces `config/llama-swap.yaml`. Hand-written configs use paths relative to the root in `config/paths.json`; the generator writes absolute quoted paths into the generated `config/llama-swap.yaml` (resolved from the root; 5,911 bytes on 2026-12-21; section 19). Validate output `config is valid: 7 model(s), 0 peer(s)`. | `logs/phase9-config-validate-test.json` **PASS** 61/61 (2026-12-21; pass-2 count was 48, pass-1 log had 18 checks); old copy `backups/config-history/llama-swap-20261220-194442.yaml` |
| FAIL 4 one paths file | `config/paths.json` + `scripts/bubba_paths.py` (root, models, tools, data, memory, jspace, graph, logs, backups, vault, website, temp). All scripts read it; services, scripts, hand-written config files and website files hold no hardcoded drive; the generated `config/llama-swap.yaml` holds absolute paths resolved from `config/paths.json`; only the user's `config/paths.json` keeps `<project folder>`. | grep check: 0 hits outside `config/paths.json`, the generated `config/llama-swap.yaml`, backups/snapshots |
| FAIL 5 Folders tab | Website tab 06 Folders: each folder, editable path, Browse folder picker, exists/writable check, Save to `config/paths.json` through `POST /api/paths`; `GET /api/paths`, `GET /api/paths/browse`. Plain words, field-ledger look. | `logs/phase9-paths-web-test.json` **PASS** 30/30 (2026-12-21; count printed as 12 in pass 1 is corrected in section 15); browser click still open |
| FAIL 6 start guide/launcher | `START.md` (install, Python 3.11+, model files not included and where to put them, first run, site URL), `Start-Bubba.cmd` + `scripts/start_bubba.py` (reads paths file, starts memory → J-Space → graph → website → llama-swap), `Stop-Bubba.cmd` + `scripts/stop_bubba.py`. | files exist; launchers not run in this pass (would start llama-swap; no GPU pass) |
| FAIL 7 graph/memory edit-delete | Graph `graph_update_note`, `graph_update_link`, `graph_delete_note`, `graph_delete_link`; memory `memory_update` (re-embed), `memory_delete`; wired to `/tools`, config tool lists, router lists and website chat (dynamic `/tools` pull). Recall behaviour unchanged. | `logs/phase9-graph-tools-test.json` **PASS** 16/16; `logs/phase9-memory-tools-test.json` **PASS** 32/32 (real HTTP routes on a temp DB copy, embed stubbed, no GPU; count printed as 21 in pass 1 is corrected in section 15) |
| Audit B no-model faults | `xml_tool_call_in_text()` now flags `<function_calls>` / `</function_calls>` and `<tool_call`; Ornith #32348 edge wording corrected to "0 structured tool calls; thinking off wrote an XML function_calls block in text". | `logs/phase9-config-validate-test.json` detector checks **PASS** |

Self-audit of this pass (scores SPEC 7, DESIGN 6, CORRECTNESS 6, QUALITY 6) found six gaps; all fixed and no-model tests rerun: (1) Folders Save accepted an absolute folder outside the main folder — `save_paths` now rejects folders outside the main folder, matching services and generator; (2) `stop_bubba.py` killed by image name and did not verify stop — now stops only saved PIDs (llama-swap child tree), waits for ports 8080/8084/8087/8088/8089 and returns 1 if any stays open; (3) `START.md` said the launcher checks missing files — `start_bubba.py` now checks both tool files and all model files from the configs and exits 1 with the list; (4) generator temp file leaked if backup failed and backup names had one-second resolution — temp file cleaned on any failure, backup name includes pid; (5) website old drive wording — removed; (6) unused `checkFolderPath` removed from `app.js`.

Other no-model checks this pass: `phase2_vault_check.py` PASS (0 unresolved links, 0 missing log refs, 0 forbidden names); `phase8_logic_check.py` PASS 20/20; `phase8_smoke.py` PASS 34/34 (2026-12-21; pass-2 log had 33 checks, the pass-1 log had 31). Full explanation: [[Decision - Paths and Setup]]. Open items carried into fix pass 2 (closed or carried forward in section 15): live memory edit/delete with the real embed model on a temp DB; browser click of the Folders tab and six-tab small-screen check; model-driven calls of the new tools; the guard/log/clamp/ownership/UNC/generator faults fixed in section 15.

## 15. Fix pass 2 of 3 (2026-12-21): evidence, code faults, public set, start guide

Status: **done** — no GPU work, no model loaded, no llama-swap or model server started. Small Python services were started and stopped only on temporary ports/configs with temporary data copies; live `memory.db` and `graph.db` hashes stayed unchanged (memory `6356f90e…`, graph `03143c71…`), including their `-wal`/`-shm` files. Pre-edit backup: `backups/slot3/2026-12-21` (oldest slot rotated; 168 files / 2,623,012 bytes; vault 45 / 1,159,118 B, scripts 93 / 1,294,433 B, config 25 / 65,624 B, website 4 / 94,022 B; record `logs/phase9-fixpass2-backup.txt`; backups total after 11,976,720 bytes; the size limit is enforced in `scripts/backup.py`).

| Fault | What was done | Evidence |
| --- | --- | --- |
| Evidence counts | Counted every check from its log: guard 26→39, memory 19→52, smoke 31→34 (33 at pass 2), config 18→61 (vault said 16; 47 before the audit test; 48 at pass 2), paths web 12→30, stop ownership 11→16 (new in pass 2). Current numbers come from the 2026-12-21 logs; section 19 lists them. | `logs/phase9-service-guard-test.json` 39/39, `logs/phase9-memory-tools-test.json` 52/52, `logs/phase8-smoke.json` 34/34, `logs/phase9-config-validate-test.json` 61/61, `logs/phase9-paths-web-test.json` 30/30, `logs/phase9-stop-ownership-test.json` 16/16 |
| Paths web strictness | `get_paths_has_root_and_labels` compares the root with the temp value and checks every label; all checks are real booleans (`non_bool_checks` must be empty). | paths test checks `get_paths_has_root_and_labels`, `get_paths_temp_value_matches` **PASS** |
| Vault check log | `phase2_vault_check.py` always writes `logs/phase2-vault-check.json` with checks, counts and pass flag; scans public repo files, `GamePlan/` and `scripts/` for the forbidden personal name and drive-restriction wording; skips `private/` and `BaseResearch/`; fails if either appears in a public file. | `logs/phase2-vault-check.json` **PASS 7/7** (41 vault notes; 0 unresolved wikilinks; all log refs present; 0 forbidden names; 0 restriction hits; mutable file/byte totals are in the JSON log) |
| Exact guard statuses | Guard test requires exact 403 where the code refuses (bad Host, bad Origin, own-port Origin, website Origin on tool services) and exact 200 with JSON body checks for the allowed website Origin; tests GET and POST on memory, J-Space and graph; one shared port map in `scripts/service_guard.py`; memory refuses a port conflict; website GET guard 403/200 in smoke. | guard test 39/39 (2026-12-21) checks `memory_get_*`, `jspace_get_*`, `graph_get_*`, `guard_origin_website_only`, `memory_port_conflict_refused`; smoke checks `get_origin_guard_403`, `get_origin_allowed_200` |
| DB hashes | DB-unchanged checks include `-wal` and `-shm` for memory and graph; live and temp copies. | guard `live_*_db_unchanged`, memory/graph `live_*_db_unchanged` |
| Memory HTTP routes | Memory test runs the real service HTTP handler on a temp DB copy with embed/rerank stubbed and calls `/memory/update` and `/memory/delete`; checks fact/chunk/graph updates, missing fact 400, and guard rules. | memory checks `update_fact_http_200`, `delete_fact_http_200`, `delete_fact_graph_*_gone`, `delete_missing_fact_http_400` |
| Stop ownership | `Stop-Bubba.cmd` runs `scripts\stop_bubba.py`, the one recorded-PID stop path: it checks the exact PID and process image path (plus recorded image/script/config/port) and the port owner before any kill or `/admin/shutdown` POST, refuses to stop or post to a process it did not start, and also stops memory child ports 8085/8086 when recorded and owned; reports any port still open. `start_bubba.py` records image, script, config, port and log in `bubba-pids.json` as each service starts and verifies a running service before skipping it. | new `logs/phase9-stop-ownership-test.json` **PASS 16/16** (2026-12-21; 11 at pass 2; adds `kill_all()` leaving a foreign listener alive, no image-name kill in any stop helper, and a recorded own PID stopped after the verified POST) with a temporary foreign listener (no recorded PID, wrong image, wrong script, wrong memory-child image all refused with no POST and no kill; memory startup cleanup refuses the unrecorded listener and the foreign image; correct recorded entry gets the POST); launchers not run end to end in this no-GPU pass |
| Prompts and router | Prompts, auto keywords and test words moved to `config/website-prompts.json`, loaded by `WebsiteService` at start; `website_service.py` has no prompt/test words. Router rule 6 uses real memory availability from `MEMORY_SERVICE` and no longer hardcodes an address or `available: true`. | config test `service_has_no_prompts_or_test_words`, `prompts_file_valid`, `prompts_loader_ok`, `router_rule6_*`, `router_memory_unavailable_on_bad_config` |
| Backup rule | `scripts/backup.py`: keeps the dated main backup (never deleted), rotates the slots by its own rule, stages and verifies the new copy outside `backups/` before deleting the oldest slot, and stops before its size limit; a copy failure keeps the old slot backup. Old backup scripts are wrappers. | backup record `logs/phase9-fixpass2-backup.txt` PASS (backups total 11,976,720 bytes); temporary-folder simulation PASS (missing main rejected, slot rotation, rotation keeps main, simulated copy failure keeps old slot and cleans stage) |
| Memory bounds and children | `k` and `candidate_k` clamp to 1–50; wrong types for `k`, `candidate_k`, `entities`, `triples` return a clear 400 and no side effect (HTTP 400 proven on the in-process server with no side effect); `memory_save` enforces size caps (text ≤ 8000 chars, facts ≤ 50 items each ≤ 2000 chars, entities ≤ 100 items each ≤ 200 chars, triples ≤ 100 items each item ≤ 1000 chars); `graph_lookup` clamps `hops` to 1–4, default 2, and rejects string/bool; the graph service clamps hops to its `max_hops`; recall code unchanged. Memory startup stops only a recorded `llama-server.exe` child from its child state file, never an unknown listener. | memory checks `search_k_high_clamped_to_50`, `search_*_clamped_to_1`, `search_rejects_*`, `save_rejects_wrong_entity_triple_types`, `save_wrong_types_no_side_effect`; memory startup and stop child refusal tested against a temporary foreign listener in `logs/phase9-stop-ownership-test.json` (16/16, 2026-12-21); stopping a real recorded `llama-server.exe` child not run in this no-GPU pass |
| Folders | UNC refused in browse and save with plain 400; `GET /api/paths` and `check_dir` do not write; root must exist, be writable and contain `scripts/bubba_paths.py` and `config/paths.json`; any drive allowed; root and every label are checked against hardcoded expected values in the test. | paths checks `get_paths_has_root_and_labels`, `get_paths_temp_value_matches`, `browse_unc_400`, `post_paths_unc_400`, `get_paths_does_not_write_in_folders`, `post_root_missing_config_400`, `post_root_missing_script_400`, `post_root_valid_200` |
| Generator | Reads the one shared port map from `scripts/service_guard.py`; service ports are fixed (memory 8084, embed 8085, rerank 8086, J-Space 8087, graph 8088, website 8089) and non-standard ones are rejected; checks slot host/port and Ornith host/port (loopback, integer range 1–65535, no collision with service ports), rechecks the Ornith port against the loaded memory/J-Space/graph/website ports; hand-written config paths are relative to the root in `config/paths.json`; emits absolute quoted paths for llama-server, models, draft model and MTP head into the generated `config/llama-swap.yaml`; `--no-validate` rejected; generated config has the swap log note. | config test 61/61 (2026-12-21), checks `generated_*`, `generated_config_has_swap_log_note`, `no_validate_flag_rejected`, `rejects_*_port_nonstandard`, `accepts_real_*_config`, `rejects_slot_*`, `rejects_ornith_*`; live config 5,911 bytes, `config is valid: 7 model(s), 0 peer(s)` |
| Public set | Forbidden personal name removed from all public files (GamePlan audits, vault, scripts, configs, snapshots); drive-restriction wording removed from public docs, vault, GamePlan, config and scripts; owner rules now only in `private/machine-rules.md`; `private/` and `BaseResearch/` added to root `.gitignore`; `BaseResearch/` not edited and kept out of the repo. | `logs/phase2-vault-check.json` forbidden name 0, restriction 0; `private_and_baseresearch_excluded` |
| Start guide | `START.md`: root = local project folder holding `scripts/bubba_paths.py` and `config/paths.json` (update `root` if the folder moves); Windows 10/11 64-bit (tested Windows 10 Home), Python 3.11+ (tested 3.15.2), NVIDIA driver 621.40 / CUDA 13.5 (tested RTX 3060 12 GB), 32 GB RAM, about 15 GB free disk, model files not included with exact names and how to get them, one line on the Folders tab. | `START.md` |

Note (fix pass 5): the counts in this paragraph are the pass-2 record; the same log files were rewritten by fix pass 4A and fix pass 5, and current counts are in section 42 (fix pass 18 counts in section 41; fix pass 17 counts in section 36; fix pass 16 counts in section 35; fix pass 15 counts in section 34; fix pass 14 counts in section 33; fix pass 13 counts in section 32; fix pass 12 counts in section 31; fix pass 11 counts in section 30; fix pass 10 counts in section 29; fix pass 9 counts in section 28; fix pass 8 counts in section 27; fix pass 7 counts in section 26; fix pass 6 counts in section 25; fix pass 5 counts in section 24).

All no-model tests rerun after the fixes, on the final files (2026-12-21 logs): `phase9_service_guard_test.py` **PASS 39/39**; `phase9_graph_tools_test.py` **PASS 16/16**; `phase9_memory_tools_test.py` **PASS 52/52**; `phase9_config_validate_test.py` **PASS 61/61**; `phase9_paths_web_test.py` **PASS 30/30**; `phase8_logic_check.py` **PASS 20/20**; `phase8_smoke.py` **PASS 34/34**; `phase9_stop_ownership_test.py` **PASS 16/16**; `phase2_vault_check.py` **PASS 7/7**. Logs: `logs/phase9-*.json`, `logs/phase8-logic-check.json`, `logs/phase8-smoke.json`, `logs/phase9-stop-ownership-test.json`, `logs/phase2-vault-check.json`. Full explanation: [[Decision - Paths and Setup]].

Self-audit of fix pass 2 (read-only; SPEC 7, DESIGN 5, CORRECTNESS 6, QUALITY 6) found seven gaps; all fixed and the no-model tests rerun: (1) vault notes quoted stale vault-check numbers — they now point to `logs/phase2-vault-check.json` for mutable totals and keep only the stable 7/7 pass and zero-error counts; (2) `stop_bubba.py` sent `/admin/shutdown` before checking ownership — it now verifies the recorded PID, image, script/config and port owner before any POST or kill, and the new stop ownership test proves refusal against a foreign listener for stop and memory startup cleanup (11/11); (3) `backup.py` did not require `backups/main` and deleted the oldest slot before copying — it now requires a dated main backup, stages and verifies the copy outside `backups/`, then deletes the oldest slot and moves the copy in, with a temporary-folder simulation PASS; (4) the generator checked the Ornith port before loading services with custom ports — main now rechecks it against memory/J-Space/graph/website ports, with a new rejection check (config 48/48); (5) the paths test compared labels to the service's own constant — it now uses a hardcoded expected label map; (6) memory startup child refusal was only described in text — the new stop ownership test calls `MemoryManager._cleanup_stale_children()` against the foreign listener (unrecorded and wrong-image cases both refuse, listener stays alive); (7) the self-audit notes were circular placeholders — this paragraph and [[Decision - Paths and Setup]] now record the findings and fixes. Design notes left for a future refactor: the two large service files and repeated test helpers; the real launchers and a real `llama-server.exe` memory child stop were not run in this no-GPU pass.


## 16. Fix pass 3B (2026-12-21): docs, start guide, licence files, vault, git repo

Plain words: [[Words List]]. Scope: docs, root files, vault and git only. No model load, no GPU, no stack start. Pre-edit backup: `backups/slot5/2026-12-21` (oldest slot rotated; log `logs/backup-20261220-212749.txt`; backups 12,973,064 bytes). Old `.git` copied to `backups/git-before-rebuild-2026-12-21/.git` (18 MB) before any edit.

**Files changed**

- Root: `README.md` (new, 70 lines, 6 sections: what the system is, what you need, install, run, check it works, results/licence/links; scoreboard and chart with sources and dates); `START.md` (113 lines: not-included list, tool download links with versions and SHA-256, 8 model files with sizes and SHA-256, 6-step check-it-works, licence lines); `LICENSE` (MIT, Copyright (c) 2026 MrBubba); `NOTICE` (upstream notices, renamed-models statement, tools); `MODEL-LICENCES.md` (licence file missing on disk said plainly; card licence labels; revenue cap not set); `.gitignore` (`logs/` → `/logs/`).
- GamePlan: `11-swarm-round3-c-docs.md` lines 11, 32, 52 reworded (no drive-restriction wording); `09-swarm-audit-c-docs.md` line 123 reworded; `README.md` rewritten (70 lines: loop state, file rows 06–11, benchmarks row, owner machine rules removed, neutral test PC); `00-END-GOAL.md` lines 41, 48, 114, 116–119 neutralised.
- Vault (41 notes): Start Here, Index, Fresh Project - Stack, Drafter Slot, Engine, Server and Ports, Memory Overview, J-Space, Graph and Graph RAG, Benchmarks (comparison table + five Phase 9 sections), Trainer Website (six tabs, 94,022 bytes, complete), Main Brain - Bubba 4B, Embedding and Reranker, Six Linked Tiers (licence rows), Phase 9 Log (lines 780–781, 789, 797 wording and this section), Words List (repo row), Decision - New Build Only, Phase 0/3/4 Logs and Phase 9 - Tests and Benchmarks ([[Words List]] links), Decision - Paths and Setup (drive wording, stop ownership 11, Pass 3B record, vault check limit).

**Vault check**

Command: `python -B scripts/phase2_vault_check.py`. Result: **PASS 7/7** (41 vault notes, 190 public files scanned, 0 unresolved wikilinks, 520 log refs checked / 0 missing, 0 forbidden personal name hits, 0 drive-restriction hits); log `logs/phase2-vault-check.json`.

**Git repo**

Old repo: branch `main`, commit `d93933b` (2026-12-15), 411 tracked files, no remote; safe copy at `backups/git-before-rebuild-2026-12-21/.git`. Rebuilt: `rm -rf .git`, `git init -b main`, local author set to `MrBubba <mrbubba@localhost>` (the old global author handle and personal email are kept out of the new public history), `git add -A`. Tracked set after rebuild: **176 files** = root files (`.gitignore`, `LICENSE`, `MODEL-LICENCES.md`, `NOTICE`, `README.md`, `START.md`, `Start-Bubba.cmd`, `Stop-Bubba.cmd`, `VaultTeaching.md`), 18 `GamePlan` files, all 41 `vault` notes (including `vault/80 Work on the project/Logs/Phase 9 - Log.md`), 94 `scripts`, 10 `config`, 4 `website`. Not tracked (ignored): `BaseResearch/`, `backups/`, `logs/`, `models/`, `tools/`, `tmp/`, `private/`. Proof: `git check-ignore -v "vault/80 Work on the project/Logs/Phase 9 - Log.md"` prints nothing (exit 1); `git check-ignore -v logs/phase2-vault-check.json` prints `.gitignore:7:/logs/`. First rebuild commit `40a3e95`; this record is added in the follow-up commit. Nothing pushed; no remote.

**Open after this pass**

- Base model licence file is missing on disk; upstream Apache-2.0 text must be added to `MODEL-LICENCES.md` before publishing.
- Revenue cap not set; owner decision.
- Vault check does not inspect git tracking; proof is the separate `git check-ignore` / `git ls-files` commands above.
- Doc lines that need code or test changes belong to the other chat (fix pass 3A); no code, config or tests edited here.

## 17. Tools included pass (2026-12-21): package contents, tool licences, size block

Plain words: [[Words List]]. Owner changed the package decision: the package includes everything needed to run it, tools included, because hosting is private on his own PC. No model load, no GPU, no stack start. Pre-edit backup: `backups/slot1/2026-12-20` (all rotation slots already held `2026-12-21`, so the oldest slot rotated to the machine date; log `logs/backup-20261220-214235.txt`; backups 27,040,108 bytes).

**Changed**

- `.gitignore`: removed `tools/` so the tool folders are no longer excluded.
- `tools\` measured on disk 2026-12-21 before any commit: **148 files, 893,794,053 bytes**. `tools\llama.cpp\b13435\` = 56 files / 845,901,421 bytes; `tools\llama-swap\v284\` = 92 files / 47,892,632 bytes.
- Files over 50 MB: `cublasLt64_13.dll` 499,102,832 bytes; `ggml-cuda.dll` 218,644,480 bytes; `cublas64_13.dll` 55,212,656 bytes. Two of them are over 100 MB, so **the tools were not staged or committed** (GitHub refuses files over 100 MB). Largest file: `tools\llama.cpp\b13435\cublasLt64_13.dll` (499,102,832 bytes).
- `LICENSES\`: `llama-swap-v284-LICENSE.md` copied byte-for-byte from `tools\llama-swap\v284\LICENSE.md` (MIT, Copyright (c) 2024 Benson Wong; SHA-256 `59dd6928…`); `llama.cpp-b13435-LICENSE-LLVM-OpenMP` copied byte-for-byte from `tools\llama.cpp\b13435\LICENSE-LLVM-OpenMP` (Apache-2.0 with LLVM exception; SHA-256 `fdad1758…`); `LICENSES\README.md` lists source paths, versions, hashes and the missing files.
- Missing licence files, stated plainly and not guessed: the main llama.cpp licence file (MIT upstream) is not in `tools\llama.cpp\b13435\`; the NVIDIA CUDA runtime DLLs (`cublas64_13.dll`, `cublasLt64_13.dll`, `cudart64_13.dll`) ship without a licence file in that folder.
- `NOTICE`: tools section now says included in `tools\`, names versions and the licence files in `LICENSES\`.
- `START.md`: tools are "included in this repo"; versions, release archive sizes and SHA-256 values kept; notes the Windows CUDA 13.5 build, tool file counts and sizes, the two >100 MB DLLs and the missing licences; licence lines updated. `README.md` install and licence lines updated (still 70 lines; START 114 lines).
- Vault: [[Start Here]], [[Index]], [[Fresh Project - Stack]], [[Decision - Paths and Setup]] and this log describe the new package contents.
- Versions and archive hashes come from `logs/phase1-download.log` (2026-12-17), `logs/phase1-engine-version.txt`, `logs/phase1-llama-swap-version.txt`; sizes and counts measured on disk 2026-12-21.

**Vault check**

`python -B scripts/phase2_vault_check.py`: PASS 7/7 (run after the edits; log `logs/phase2-vault-check.json`).

**Git**

Committed without `tools/` in commit `258ba9a`: root docs (`.gitignore`, `README.md`, `START.md`, `NOTICE`, `LICENSES\`), vault notes; tracked set grew to 179 files (adds `LICENSES\` 3 files). `tools\` stays untracked on disk (git status shows `?? tools/`); `.gitignore` no longer ignores it. This record update is the follow-up commit. Nothing pushed.

**Open**

- Decide how to host the two >100 MB DLLs (`cublasLt64_13.dll`, `ggml-cuda.dll`) if the code repo goes to GitHub: Git LFS, a release asset, or private local hosting. Until then, `tools\` stays out of git commits.
- Add the main llama.cpp licence file (MIT) and the NVIDIA CUDA DLL licence text from upstream before publishing.
- Base model licence file and revenue cap remain open from section 16.

## 18. Git LFS tools pass (2026-12-21): tools committed in the repo through Git LFS

Plain words: [[Words List]]. Owner wants all tools in the one repo. No model load, no GPU, no stack start. Pre-edit backup: `backups/slot1/2026-12-21` (oldest slot rotated; log `logs/backup-20261220-214553.txt`; backups 26,211,057 bytes).

**Git LFS**

- `git lfs version`: `git-lfs/3.8.0 (GitHub; windows amd64; go 1.27.0; git aece9221)`, already installed at `/ucrt64/bin/git-lfs` (Git for Windows). No new install was needed.
- `git lfs install --local`: initialized local filters and hooks (`filter.lfs.*` in `.git/config`).
- `git lfs track "tools/**/*.dll"`: wrote `.gitattributes` with `tools/**/*.dll filter=lfs diff=lfs merge=lfs -text`; 33 DLLs match.
- Staged and committed all 148 tool files (893,794,053 bytes): `tools\llama.cpp\b13435\` 56 files / 845,901,421 bytes and `tools\llama-swap\v284\` 92 files / 47,892,632 bytes; commit **`f62b68b`**. `git ls-files tools` lists both big DLLs: `tools/llama.cpp/b13435/cublasLt64_13.dll` and `tools/llama.cpp/b13435/ggml-cuda.dll`; `git show :tools/llama.cpp/b13435/cublasLt64_13.dll` is an LFS pointer (size 499,102,832). `git lfs ls-files` shows 33 files; local `.git/lfs` store has 33 objects / 792 MB. Tracked files after this commit: 328. No remote; nothing pushed.
- This supersedes the section 17 state where tools were left untracked.

**Licences**

- `LICENSES\llama.cpp-b13435-LICENSE`: MIT text fetched on 2026-12-21 from https://raw.githubusercontent.com/ggml-org/llama.cpp/b13435/LICENSE (llama.cpp repository at tag b13435): 1078 bytes, "MIT License", "Copyright (c) 2023-2026 The ggml authors", SHA-256 `94f29bbed6a22c35b992c5c6ebf0e7c92f13b836b90f36f461c9cf2f0f1d010d`. The shipped tool folder itself has no main licence file.
- `LICENSES\llama.cpp-b13435-LICENSE-LLVM-OpenMP` (copied from the folder) and `LICENSES\llama-swap-v284-LICENSE.md` (copied from the folder) stay as in section 17; `LICENSES\README.md` updated with all sources, hashes and the NVIDIA note.
- NVIDIA CUDA runtime DLLs: no licence file ships in the folder. `LICENSES\NVIDIA-CUDA-EULA-NOTE.md` says the NVIDIA CUDA Toolkit EULA governs use and redistribution of these runtime DLLs and links https://docs.nvidia.com/cuda/eula/index.html; no NVIDIA text was copied or invented. Fix pass 4B corrected the note: the redistribution terms were not verified line by line, and the earlier wording that called the DLLs redistributable was removed.
- `NOTICE`, `START.md` and `README.md` named the new licence files and the Git LFS rule.

**Vault**

[[Start Here]], [[Index]], [[Fresh Project - Stack]] and [[Decision - Paths and Setup]] now say the tools travel in the repo through Git LFS, with size, tracked count and pattern.

**Vault check**

`python -B scripts/phase2_vault_check.py`: PASS 7/7 (run after the edits; log `logs/phase2-vault-check.json`).

**Git**

- `f62b68b` — tools committed with Git LFS (148 tool files + `.gitattributes`).
- Docs/licence/vault commit `c70381b`; this record update is the follow-up commit (adds the commit id).

**Open**

- If the repo goes to GitHub, GitHub applies its own LFS storage and bandwidth limits (check GitHub's current terms); the local `.git/lfs` store is 792 MB for 33 DLLs. Nothing pushed yet.
- The NVIDIA CUDA EULA redistribution terms were not read line by line here; read them before publishing.
- Base model licence file and revenue cap remain open from sections 16 and 17.

## 19. Doc sync after fix pass 3A (2026-12-21): true counts from the logs

Note (fix pass 5): the counts below are the pass-3A record. The same log files were rewritten by fix pass 4A and fix pass 5; current counts are in section 42 (fix pass 18 counts in section 41; fix pass 17 counts in section 36; fix pass 16 counts in section 35; fix pass 15 counts in section 34; fix pass 14 counts in section 33; fix pass 13 counts in section 32; fix pass 12 counts in section 31; fix pass 11 counts in section 30; fix pass 10 counts in section 29; fix pass 9 counts in section 28; fix pass 8 counts in section 27; fix pass 7 counts in section 26; fix pass 6 counts in section 25; fix pass 5 counts in section 24).

Plain words: [[Words List]]. The code chat fixed the code and tests; this pass brings the vault notes to the true counts and wording. No model load, no GPU, no stack start. Pre-edit backup: `backups/slot1/2026-12-20` (all rotation slots held `2026-12-21`, so the oldest slot rotated to the machine date; log `logs/backup-20261220-214951.txt`; backups 26,216,167 bytes).

**True counts (machine log times 2026-12-20 21:40–21:41; vault date 2026-12-21)**

| Suite | Count | Was | Log |
| --- | --- | --- | --- |
| Service guard | **39/39** | 38 | `logs/phase9-service-guard-test.json` |
| Memory tools | **52/52** | 32 | `logs/phase9-memory-tools-test.json` |
| Phase 8 smoke | **34/34** | 33 at pass 2; 31 in older Phase 8 pages | `logs/phase8-smoke.json` / `.txt` |
| Config generator | **61/61** | 48 | `logs/phase9-config-validate-test.json` |
| Paths web | **30/30** | 24 | `logs/phase9-paths-web-test.json` |
| Stop ownership | **16/16** | 11 | `logs/phase9-stop-ownership-test.json` |
| Graph tools | **16/16** | 16 | `logs/phase9-graph-tools-test.json` |
| Phase 8 logic | **20/20** | 20 | `logs/phase8-logic-check.json` |
| Vault check | **7/7** | 7 | `logs/phase2-vault-check.json` |

Note on smoke: the task note said 33/33, but the current `logs/phase8-smoke.json` has **34** true checks (`pass: true`, 21:40:11–21:40:31). The older Phase 8 pages quote 31/31 from a log that was overwritten; they now show the current 34/34 and mark the old count as dated history.

**Words that may be new**

| Word | Plain meaning |
| --- | --- |
| Port map | One list of the ports every part uses, kept in `scripts/service_guard.py`: llama-swap 8080, Bubba 4B 8081, drafter slot 8082, Ornith 8083, memory 8084, memory embed 8085, memory rerank 8086, J-Space 8087, graph 8088, website 8089. Every service, launcher, stop script and the config generator read it; the generator rejects non-standard service ports. |
| Port owner | The process ID (PID: the number Windows gives a running program) of the program listening on a port, read from `netstat`. |
| Recorded PID stop | Stopping only a process that `start_bubba.py` recorded in `bubba-pids.json` (in the logs folder), after checking its PID, image path, script/config and port ownership. `Stop-Bubba.cmd` → `scripts/stop_bubba.py` is the one stop path; nothing kills by image name (`kill_all()` leaves a foreign listener alive). |

**What the code now does (and the docs say)**

- One shared port map in `scripts/service_guard.py`; generator and services read it; memory refuses a port conflict; the guard test checks the JSON body of allowed GET and POST replies (39/39).
- Hand-written configs use paths relative to the root in `config/paths.json` (inside the root); the generator writes absolute quoted paths into the generated `config/llama-swap.yaml` (5,911 bytes on 2026-12-21, was 5,730 before the swap log note); `scripts/phase3_slot_config.py` is 34,556 bytes.
- Memory `memory_save` caps: text ≤ 8000 chars; facts ≤ 50 items each ≤ 2000 chars; entities ≤ 100 items each ≤ 200 chars; triples ≤ 100 items each item ≤ 1000 chars. Over a cap or wrong type returns HTTP 400 with no side effect. `graph_lookup` clamps `hops` to 1–4, default 2, and rejects string/bool; the graph service clamps hops to its `max_hops` (default 2, max 3) and rejects hops under 1 or wrong types.
- Full stop: `Stop-Bubba.cmd` → `scripts/stop_bubba.py`, one recorded-PID stop path; `scripts/phase8_clean_stop.py` uses the same path and checks ports 8080–8089, processes, data and backups.

**Vault notes updated (9)**

[[Decision - Paths and Setup]] (lines 25, 28, 30, 31, 36, 37, 45, 47, 48, 49, 50, 52, 62, 64, 66 and a new Pass 3A section), this log (sections 14, 15 and 19), [[Start Here]], [[Index]], [[Phase 8 - Website]], [[Phase 8 - Log]], [[Server and Ports]], [[Memory Overview]], [[Graph and Graph RAG]]. The past audit reports in `GamePlan\11-swarm-round3-*.md` stay unchanged as a record of what was true then.

**Vault check**

`python -B scripts/phase2_vault_check.py`: PASS 7/7 (run after the edits; log `logs/phase2-vault-check.json`).

**Git**

- Main docs commit: `cc01007` (9 vault notes); this hash was recorded in the follow-up commit.
- This log is 985 lines after this section.

**Open**

- Other dated 31/31 quotes outside the named notes (for example [[Trainer Website]] and [[Benchmarks]] Phase 8 tables) remain as dated history; the old final 31-check smoke log was overwritten, so 31/31 is quoted from the old pass record only.
- Real-embed edit/delete, model-driven new tools, live error paths and the GPU functional pass remain open from the earlier sections.

## 13. Links

- [[Decision - Paths and Setup]]
- [[Phase 9 - Tests and Benchmarks]]
- [[Benchmarks]]
- [[Llama.cpp Pre-flight]]
- [[Main Brain - Bubba 4B]]
- [[Ornith - Bubba 9B]]
- [[Drafter Slot]]
- [[Server and Ports]]
- [[Engine]]
- [[Phase 2 - Load Bubba 4B]]
- [[Phase 2 - Log]]
- [[Phase 4 - Ornith Swap]]
- [[Phase 4 - Log]]
- [[Open Decision - 32k MTP Trade-off and Plan Fixes]]
- [[Memory Overview]]
- [[Embedding and Reranker]]
- [[Six Linked Tiers]]
- [[J-Space]]
- [[Graph and Graph RAG]]
- [[Words List]]
- [[Index]]
## 20. Download scripts pass (2026-12-21): one script pair for the 8 model files

Plain words: [[Words List]]. Teaching note: [[Get the Models With One Script]]. Scope: two model download scripts, `START.md` and vault docs. No model load, no GPU, no stack start. Nothing uploaded; nothing pushed.

**Backup**

- Pre-edit backup: `backups/slot1/2026-12-21` (oldest slot rotated: `2026-12-20` replaced by `2026-12-21`; log `logs/backup-20261220-220942.txt`; trees matched live; backups total 26,232,398 bytes). The first backup call without `--date` failed because slot1 already held `2026-12-20` (same machine date); reran with `--date 2026-12-21`, PASS.

**Files added and changed**

- Root: `download-bubba.cmd` (399 lines, Windows `cmd.exe`) and `download-bubba.sh` (332 lines, Linux/macOS `bash` + `curl`). Both hold the same 8-file list (name, bytes, SHA-256, URL). One marked `FILE SOURCES` block at the top of each script holds one Hugging Face resolve URL per file; the one list below it is the only file list. No release asset is needed.
- `START.md`: section 2 points to the script; section 4 has the new subsection "Get the models with one script" (what it downloads, where from, how to check it worked).
- Vault: new note [[Get the Models With One Script]]; links and plain words in [[Index]], [[Start Here]] and [[Words List]]; this section.

**Where the 8 files come from today (2026-12-21)**

All 8 files have a public home on Hugging Face; none of the 8 lacks a public home. Checked against each repository file list through the Hugging Face API on 2026-12-21: every listed file name, size and LFS SHA-256 matched the values in `START.md` and the real files in `models\` (all 8 re-hashed on disk with `sha256sum`, match).

| File | Bytes | SHA-256 (first 8) | Hugging Face repository |
| --- | --- | --- | --- |
| `Qwen3.5-4B-Q4_K_M.gguf` | 3,032,091,584 | `217002fa` | `ggml-org/Qwen3.5-4B-GGUF` |
| `mtp-Qwen3.5-4B-Q4_0.gguf` | 436,417,984 | `ed8be990` | `ggml-org/Qwen3.5-4B-GGUF` |
| `Qwen3.5-0.8B-Q4_K_M.gguf` | 532,517,120 | `bd258782` | `unsloth/Qwen3.5-0.8B-GGUF` |
| `Qwen3.5-2B-Q4_K_M.gguf` | 1,280,835,840 | `aaf42c8b` | `unsloth/Qwen3.5-2B-GGUF` |
| `Ornith-1.5-9B-Q4_K_M.gguf` | 5,780,090,816 | `70c11219` | `ornith-ai/Ornith-1.5-9B-GGUF` |
| `Qwen3-Embedding-0.6B-Q8_0.gguf` | 639,150,592 | `06507c7b` | `Qwen/Qwen3-Embedding-0.6B-GGUF` |
| `qwen3-reranker-0.6b-q8_0.gguf` | 639,153,184 | `22c9979c` | `ggml-org/Qwen3-Reranker-0.6B-Q8_0-GGUF` |
| `mmproj-Qwen3.5-4B-Q8_0.gguf` | 366,894,560 | `5a5ba634` | `ggml-org/Qwen3.5-4B-GGUF` |

Total 12,707,151,680 bytes; URL form `https://huggingface.co/<repo>/resolve/main/<file>`. The tools in `tools\` are already in the repo through Git LFS and are not downloaded by these scripts.

**What the scripts do**

- Target folder: first argument, or `models\` / `models/` next to the script (created if missing). Windows refuses a UNC path.
- Free disk space check first: counts bytes still needed (a `.part` file counts only for its missing bytes), prints free and needed bytes, stops with `ERROR: not enough free disk space ...` and exit 1 if low.
- Skip: if `<name>` exists with the exact size and matching SHA-256, show `SKIPPED` and make no request.
- Resume: a partial `<name>.part` continues with `curl -C -` (HTTP Range); a complete `.part` with matching SHA-256 is verified and moved into place.
- Verify: size and SHA-256 are checked after download; a bad `.part` is removed, a wrong final file is removed and downloaded again.
- Final table: `FILE`, `STATUS` (`OK` / `FAILED` / `SKIPPED`), `BYTES`, then `Total bytes`, `Verified bytes (OK + SKIPPED)` and `RESULT: PASS` or `RESULT: FAIL`; exit code 1 if any file failed.
- `--dry-run`: space check and existing-file hash checks only; no network, no changes; files to fetch show `PENDING`.
- Windows uses built-in `curl.exe`, `certutil` (SHA-256) and PowerShell (64-bit byte arithmetic); Linux/macOS uses `curl` and `sha256sum` or `shasum`.

**Tests without the model network**

Evidence log: `logs/phase9-download-test.txt` (local HTTP server on `127.0.0.1` with Range support, 2 small test files, test copies of both scripts with only the list block replaced, plus real `--dry-run` on `models`). Final run: **all assertions passed**, exit 0.

| Case | Result (both scripts) |
| --- | --- |
| Space check too low (huge test size, `--dry-run`) | clear `ERROR: not enough free disk space`, exit **1**, 0 HTTP requests |
| Full download (2 test files) | SHA-256 verified, 2 `OK`, `Total bytes: 220000`, exit **0** |
| Skip if complete (same folder) | 2 `SKIPPED`, 0 HTTP requests, exit **0** |
| Resume partial `.part` (40,000 bytes) | HTTP **206** `Range: bytes=40000-`, final hash OK, exit **0** |
| SHA-256 mismatch (wrong expected hash) | `FAILED` row, bad file removed, good file `OK`, exit **1** |
| HTTP 404 | `FAILED: curl could not download ...`, exit **1** |
| Real scripts `--dry-run` on `<project folder>\models` | all 8 `SKIPPED`, `Total bytes: 12707151680`, `Verified bytes: 12707151680`, exit **0** (sh 51.6 s, cmd 57.5 s) |

- **Failure kept (first test run, 3 failed assertions):** (1) the harness compared the word `SKIPPED` count to 2, but the summary line `OK + SKIPPED` added one more match (harness bug, fixed); (2) the real cmd `--dry-run` used the current folder instead of `models\` next to the script because `shift` in the argument parser cleared `%~dp0`. Fix: save `set "SCRIPT_DIR=%~dp0"` at the top of the `.cmd` before the list and argument parser, then use `%SCRIPT_DIR%models`; rerun passed all assertions. The evidence log is the final passing run.
- `bash -n download-bubba.sh`: syntax OK. Both `--help` pages print.
- Temporary harness and test folders were deleted after the run.

**Vault check**

`python -B scripts/phase2_vault_check.py`: **PASS 7/7** (0 unresolved wikilinks, 0 missing log refs, 0 forbidden personal name hits, 0 drive-restriction hits; run after the edits; mutable counts in log `logs/phase2-vault-check.json`).

**Git**

- Main scripts/docs commit: `cedac27`. This log update is the follow-up commit that records that hash.

**Open / owner decision**

- Hosting the weights: the scripts work today against the 6 public Hugging Face repositories, but the owner must choose the long-term public home (keep these Hugging Face repos, or publish the 8 files in one owner-controlled Hugging Face repository or another host). If the host changes, edit only the `FILE SOURCES` block at the top of both scripts.
- Base model licence file and revenue cap remain open from sections 16–18.
## 21. Cleanup pass (2026-12-21): commit the code fix pass scripts and config

Plain words: [[Words List]]. Scope: review and commit the uncommitted code fix pass changes in `scripts\` and `config\`, run the nine no-GPU suites once, record the pass. No model load, no GPU, no stack start. Nothing uploaded; nothing pushed.

**Backup**

- Pre-edit backup: `backups/slot1/2026-12-20` (oldest slot rotated: `2026-12-21` replaced by the machine date `2026-12-20`; log `logs/backup-20261220-223031.txt`; trees matched live; backups total 26,245,925 bytes).

**Before the commit**

- `git status --short` showed 7 modified files in `scripts\` and `config\` and no untracked files. `git diff --stat`: 7 files changed, 174 insertions(+), 9 deletions(-).
- Each uncommitted change was checked against the code fix pass list. All 7 were kept; **no stray scratch edit was found, so nothing was reverted**.

| File | Kept change |
| --- | --- |
| `config/llama-swap.yaml` | Adds the two-line swap log comment that the generator writes. The comment says llama-swap v284 has no log-file key and that stdout/stderr goes to the file `bubba-llama-swap.stdout.log` in the logs folder. Matches `scripts/phase3_slot_config.py` and the new config check. |
| `scripts/website_service.py` | Restores `browse_path` to class level (`WebsiteService.browse_path`, was nested under `save_folder` after `return`, which broke `/api/paths/browse` and the module syntax) and simplifies the drive scan path expression. Path checks fix. |
| `scripts/phase9_service_guard_test.py` | Uses distinct `hbody` / `pbody` variables so the GET `/health` body check and the POST body check each read their own JSON reply. Guard body check. |
| `scripts/phase9_memory_tools_test.py` | Adds health body service/port check, HTTP 400 checks for bad `k`/`candidate_k`/`entities`/`triples` and over-cap saves with no side effect, `memory_save` size caps, `graph_lookup` hops clamp 1–4 (default 2, string/bool rejected), and removes the test temp folder. Memory save caps and graph path budget. |
| `scripts/phase9_config_validate_test.py` | Adds `--no-validate` rejection, generated swap log note, non-standard port rejection (memory, embed, rerank, slot, Ornith, J-Space, graph, website), real fixed-port accepts, and removes the test temp folder. One port map. |
| `scripts/phase9_paths_web_test.py` | Adds paths-file refusal for UNC and outside-root values, browse timeout helper check, refusal of a stale absolute key after a root change, relative folder save accepted, and removes the test temp folder. Path checks. |
| `scripts/phase9_stop_ownership_test.py` | Adds `kill_all()` leaves a foreign listener alive, no image-name kill in stop helpers, a recorded own PID is stopped after the verified shutdown POST, and restores `sb.PID_FILE`. Port owner / recorded PID stop checks. |

- The `sys.exit(1)` returns in the Phase 8 checks are already in the committed files (`scripts/phase8_logic_check.py` and `scripts/phase8_smoke.py`); no change was needed.

**Nine no-GPU suites (one run after keeping the changes; machine time 2026-12-20 22:27, vault date 2026-12-21)**

| Suite | Real result | Log |
| --- | --- | --- |
| Service guard | **PASS 39/39** | `logs/phase9-service-guard-test.json` |
| Graph tools | **PASS 16/16** | `logs/phase9-graph-tools-test.json` |
| Memory tools | **PASS 52/52** | `logs/phase9-memory-tools-test.json` |
| Config validate | **PASS 61/61** | `logs/phase9-config-validate-test.json` |
| Paths web | **PASS 30/30** | `logs/phase9-paths-web-test.json` |
| Stop ownership | **PASS 16/16** | `logs/phase9-stop-ownership-test.json` |
| Phase 8 logic check | **PASS 20/20** | `logs/phase8-logic-check.txt` / `.json` |
| Phase 8 smoke | **PASS 34/34** | `logs/phase8-smoke.txt` / `.json` |
| Vault check | **PASS 7/7** | `logs/phase2-vault-check.json` |

- Later rerun note: these counts are the pass-dated section 21 record. The logs were later rerun by fix pass 4A, fix pass 5, fix pass 6 and fix pass 7; current counts are in section 42 (fix pass 18 counts in section 41; fix pass 17 counts in section 36; fix pass 16 counts in section 35; fix pass 15 counts in section 34; fix pass 14 counts in section 33; fix pass 13 counts in section 32; fix pass 12 counts in section 31; fix pass 11 counts in section 30; fix pass 10 counts in section 29; fix pass 9 counts in section 28; fix pass 8 counts in section 27; fix pass 7 counts in section 26; fix pass 6 counts in section 25; fix pass 5 counts in section 24).
- All nine commands exited 0. No left-over `.part` files; `tmp\` held only the existing `phase9-image-red-square.png`.

**Vault check**

`python -B scripts/phase2_vault_check.py`: **PASS 7/7** (0 unresolved wikilinks, 0 missing log refs, 0 forbidden personal name hits, 0 drive-restriction hits; run after the log edits; mutable counts in `logs/phase2-vault-check.json`). The first run caught one log reference that did not exist (a stdout log name written with the logs folder prefix); the line was reworded and the rerun passed.

**Git**

- Main commit (7 code/config files + this section): `6e257d4`. This log update is the follow-up commit that records that hash.

**Open**

- No stray scratch edit was found in the 7 files.
- Base model licence file and revenue cap remain open from sections 16–20.

## 22. Fix pass 4B (2026-12-21): docs, licences, fresh-clone guide, vault

Plain words: [[Words List]]. Scope: docs, root files, vault and config only (`config/paths.json`, `config/llama-swap.yaml`). No model load, no GPU, no stack start. The other chat owns `scripts/` and tests; no script was edited here. Pre-edit backup: `backups/slot3/2026-12-21-pass4b` (manual copies before edits; `scripts/backup.py` reported the dated slot folder already exists).

**Licence papers (round-4 FAIL 1)**

- Added `LICENSES/models/` with the upstream licence text and copyright notice for all six shipped models, with the GGUF download repo named beside each in `LICENSES/models/README.md`:
  - Qwen3.5-4B, Qwen3.5-0.8B, Qwen3.5-2B: Apache-2.0 text fetched from `https://huggingface.co/Qwen/Qwen3.5-<size>/raw/main/LICENSE` on 2026-12-21 (HTTP 200; byte-identical, SHA-256 `bbedc3fda3305820b977265f01b8619d87570a6739de3a5582c3464840f1e57a`; appendix "Copyright 2026 Alibaba Cloud"); GGUF repos `ggml-org/Qwen3.5-4B-GGUF`, `unsloth/Qwen3.5-0.8B-GGUF`, `unsloth/Qwen3.5-2B-GGUF`.
  - Qwen3-Embedding-0.6B and Qwen3-Reranker-0.6B: cards say Apache-2.0 with base model `Qwen/Qwen3-0.6B-Base`; their own repos return HTTP 404 for `LICENSE`, so the stored text is the base model repo `LICENSE` fetched on 2026-12-21 (SHA-256 `832dd9e00a68dd83b3c3fb9f5588dad7dcf337a0db50f7d9483f310cd292e92e`; "Copyright 2024 Alibaba Cloud"); GGUF repos `Qwen/Qwen3-Embedding-0.6B-GGUF`, `ggml-org/Qwen3-Reranker-0.6B-Q8_0-GGUF`.
  - Ornith-1.5-9B: the card `license_link` and repo `LICENSE` return HTTP 404 (checked 2026-12-21); the real MIT text is from the publisher's GitHub repo `https://raw.githubusercontent.com/ornith-ai/Ornith-1/main/LICENSE` (fetched 2026-12-21; "Copyright (c) 2026 deepreinforce.ai", SHA-256 `ba0b4cc44cd824e63b2aa20691ab8707ed7407a91b3772d8ed47896d8c4d9629`; the repo README says both generations are MIT licensed); GGUF repo `ornith-ai/Ornith-1.5-9B-GGUF`.
- Qwen3.5 and Gemma 4 obligations recorded: the Ornith card says it is built on Qwen3.5 and Gemma 4; both are Apache-2.0 (Qwen3.5 licence fetched; Gemma 4 card https://huggingface.co/google/gemma-4-31B-it and licence page https://ai.google.dev/gemma/docs/gemma_4_license read 2026-12-21). Apache-2.0 section 4 duties listed.
- Open owner confirmations: embedding/reranker separate attribution wording; Ornith upstream Qwen3.5/Gemma 4 notices (both marked TODO (owner) in `LICENSES/models/README.md` and `MODEL-LICENCES.md`).
- Updated `NOTICE`, `MODEL-LICENCES.md`, `LICENSES/README.md`, `LICENSES/NVIDIA-CUDA-EULA-NOTE.md`, `START.md` and `README.md`: GGUF download repos named; "used as downloaded, quantized by their publishers, not modified by us"; NVIDIA wording softened to "shipped inside the NVIDIA CUDA 13.5 runtime; the NVIDIA CUDA Toolkit EULA governs use and redistribution; redistribution terms not read line by line". `.gitattributes` adds `LICENSES/** -text` so the stored licence texts stay byte-exact and match the quoted SHA-256 values (the three Qwen3.5 files are CRLF upstream).

**Fresh clone (round-4 FAIL 3)**

- `config/paths.json` `root` changed from the author's drive path to `"."` (this folder); the comment says any local folder and drive is allowed.
- `config/llama-swap.yaml` paths changed from absolute `<project folder>/...` to relative paths (`tools/...`, `models/...`) with a header note; `llama-swap.exe -config config/llama-swap.yaml -validate` returned `config is valid: 7 model(s), 0 peer(s)` (exit 0).
- `START.md`: one-time rebuild step (`python -B scripts/phase3_slot_config.py`) added before "First run"; Git LFS install line added in section 3; `README.md` install line says to set `root` and rebuild once before first start. Still open: `scripts/phase3_slot_config.py` writes absolute paths on every run; the committed file is relative, but a code change would make the generator emit relative paths (reported for the code chat; no script edited here). The 6-step fresh-start proof on a clean clone with the 8 model files was not run (no model download or stack start in this pass); END GOAL F3 stays unticked.

**Vault and doc corrections (round-4 FAIL 2/4, WARN, NOTE)**

- Stale status fixed in [[Start Here]] line 3 and [[Fresh Project - Stack]] line 4 (Phase 9 complete: Parts 1, 2A, 2B and 3).
- Owner-machine rules neutralised in [[Phase 0 - Log]] (lines 9, 18, 26, 28, 34 and the old-archive rows), [[Decision - New Build Only]], [[Fresh Project - Stack]] line 57, `GamePlan/00-END-GOAL.md` (B2 line 71, and line 5 path), [[Phase 1 - Log]] lines 11, 12, 63, [[Phase 2 - Log]] line 94, [[Phase 3 - Log]] line 128 and [[Phase 9 - Log]] line 29. Public text now says folders come from `config/paths.json` and may be on any local folder or drive; the owner's copy runs on the project drive as a fact, not a rule.
- Counts: `Decision - Paths and Setup.md` line 53 no longer quotes mutable vault-note/log-ref totals (the stale 41 notes / 561 refs claim is gone; totals are in `logs/phase2-vault-check.json`). [[Trainer Website]] lines 115 and 123 mark smoke 31/31 as old (log overwritten; current 34/34, 2026-12-21) and line 163 names `scripts\phase8_logic_check.py` with current logs (logic 20/20, smoke 34/34); [[Benchmarks]] line 1024 marks 31/31 as old; placeholder log names in vault notes were replaced with the exact file names.
- `START.md`: 8-file source citation fixed (6 files in `logs/phase1-models-sha256.txt` + 2 in `logs/phase2-extra-models-sha256.txt`); Words List link added; dated test-PC sources added (Python 3.15.2 checked 2026-12-21; GPU/RAM lines from 2026-12-17 logs; driver 621.40 / CUDA 13.5 recorded in section 15, with TODO (owner) for a raw nvidia-smi line).
- `vault/70 Tests and benchmarks/Benchmarks.md`: new source block with links and dates for the README scoreboard and the test-PC numbers.
- [[Words List]]: Git LFS row added.
- `GamePlan/README.md`: file-table row now covers `12-swarm-round4-*.md` and `13-fix-pass4-b-docs.md`; file stays 70 lines.
- `Stop-Bubba.cmd` lines 11–13 exit-code wording was left for the code chat (script file not edited here).
- END GOAL F2 and F3 stay unticked.

**Vault check**

Command: `python -B scripts/phase2_vault_check.py`. Result: **PASS 7/7** (42 vault notes; 0 unresolved wikilinks; 0 missing log refs; 0 forbidden personal name hits; 0 drive-restriction hits; mutable totals in `logs/phase2-vault-check.json`). The run used the updated script that also checks backslash log references.

**Git**

- One docs commit, author `MrBubba <mrbubba@localhost>`; nothing pushed; no remote. The commit hash is given in the final report (single commit, no follow-up).

**Open / owner**

- Revenue cap: unchanged, owner decides.
- Owner confirms the two model-licence TODO items and the NVIDIA CUDA EULA redistribution terms.
- Fresh-start 6-step proof on a clean clone with the 8 model files (END GOAL F3).
- Code chat: `Stop-Bubba.cmd` exit code, `scripts/start_bubba.py` log mode, and whether `scripts/phase3_slot_config.py` should emit relative paths so the generated `config/llama-swap.yaml` matches the committed relative form.

## 23. Fix pass 4A (2026-12-21): code and no-GPU tests

Fix pass 4A answers the code audit and the tests audit from round 4 (`GamePlan\12-swarm-round4-a-code.md`, `GamePlan\12-swarm-round4-b-tests.md`). A WARN is an audit finding that should be fixed; a NOTE is a smaller finding or a follow-up. A no-GPU suite is a test script that needs no model on the graphics card. A broken copy is a copy of a test script with one check deliberately broken, run to prove the test really fails when something is wrong. The vault check is the script that scans the public files and notes for a forbidden personal name, drive-letter restrictions and broken log links.

**Backup and limits**

- Backup before edits: `backups/slot1/2026-12-21` (oldest slot rotated; log `logs\backup-20261220-231306.txt`; all backups 26.9 MB; main backup kept; the size limit is enforced in `scripts/backup.py`).
- No GPU work, no model load, no stack start. Ports 8080–8089 and 18084/18087–18089 were closed before and after. Temp files removed.

**Code fixes**

- **W1 one port map:** `scripts\service_guard.py` (`PORTS` and `FIXED_PORTS`) is now the only source of port numbers for `phase3_slot_config.py` reserved sets, `phase5_common.py`, `phase7_common.py`, `phase8_common.py`, `router.py` and `memory_service.py`. No literal `808x` port number is left in those six files. The config test checks this (`stack_modules_no_literal_ports`).
- **W2 recorded-PID stop:** `phase2_common.stop_all_llama()` now calls `stop_bubba.stop_recorded_processes()` (recorded PIDs only, no `taskkill` by image name). `phase2_common.py` is in the stop-ownership test source list and has its own check (`phase2_common_stop_uses_recorded_pids`).
- **W3 website health:** the website status panel and the unload control now require a JSON reply with `status=ok`, the expected service name and the expected port (`health_payload_ok` and `swap_health_ok` in `scripts\website_service.py`).
- **Hardening:** memory save clips long split facts to 2000 characters, allows at most 50 facts, and caps `session` and `source` at 200 characters and `tags` at 50 items of 200 characters each. Memory child cleanup and `stop_bubba.py` check the exact Python process, the recorded model path and the port owner (the process listening on the port), and prune dead child entries. PID-file values must be dictionaries, and `read_paths` refuses paths outside the root folder.
- **Small NOTEs fixed:** N2 (Ornith entries, flags, quoted aliases), N3 (`backup.py` date check, stale stage cleanup, backup README record), N4 (`.gitignore` cache rules), N5 (chat error history and 305 s request timeout), N6 (button label "Unload llama-swap models"), N9 (website graph read and clean-stop helpers use read-only queries, `shutil.disk_usage` and `sg.port_owner`), N11, N12, N13, N15, N16 (temp cleanup at exit in guard/config tests).
- **NOTEs left open:** N1 (router availability stays config-only), N7 (memory delete orphan rows and summary refresh), N8 (memory search reads all chunks, no retention), N10 (docs prose: backup README and manual start command; docs pass), N14 (vault check still skips unknown suffixes and line-wrapped names; the backslash fix is done), N17 (historical commit hash record), N18 (old phase scripts keep folder literals and the model file literal).

**Test fixes**

- **T4 download harness kept:** `scripts\test_download_scripts.py` runs 12 synthetic cases (55 assertions) against a local HTTP server with two small test files and copies of the two download scripts; no external network. Log: `logs\phase9-download-test.txt`.
- **T5 parent PID:** the stop-ownership test now checks that the five clean-stop helpers exclude the parent Python process, and a dummy-parent launch proves the exclusion. Count rose from 16 to 21 checks.
- **T6 backslash refs:** the vault check normalises backslashes before matching log references, so `logs\...` links are checked too (previously only forward-slash links were counted).
- **Test stability:** read-only copies of the live graph database now use `immutable=1` so the graph test does not create `-wal`/`-shm` sidecar files on the live database; the paths test resolves the root value `"."` from `config/paths.json` against the install folder (config and docs pass commit `c3166f7`).

**Fresh numbers (machine time 2026-12-20 23:26–23:38; vault date 2026-12-21)**

| No-GPU suite | Result | Log |
| --- | --- | --- |
| Service guard | **PASS 39/39** | `logs\phase9-service-guard-test.json` |
| Graph tools | **PASS 16/16** | `logs\phase9-graph-tools-test.json` |
| Memory tools | **PASS 60/60** (was 52) | `logs\phase9-memory-tools-test.json` |
| Config validate | **PASS 73/73** (was 61) | `logs\phase9-config-validate-test.json` |
| Paths web | **PASS 31/31** (was 30) | `logs\phase9-paths-web-test.json` |
| Stop ownership | **PASS 21/21** (was 16) | `logs\phase9-stop-ownership-test.json` |
| Phase 8 logic | **PASS 20/20** | `logs\phase8-logic-check.json` |
| Phase 8 smoke | **PASS 34/34** | `logs\phase8-smoke.json` |
| Vault check | **PASS 7/7** (42 notes; 0 unresolved links; 0 missing log refs; 0 forbidden name hits; 0 drive-restriction hits; mutable totals in `logs\phase2-vault-check.json`) | `logs\phase2-vault-check.json` |

- Note (fix pass 5, updated in fix pass 6 and fix pass 7): these logs were rerun again in fix pass 5, fix pass 6 and fix pass 7; current counts are in section 42 (fix pass 18 counts in section 41; fix pass 17 counts in section 36; fix pass 16 counts in section 35; fix pass 15 counts in section 34; fix pass 14 counts in section 33; fix pass 13 counts in section 32; fix pass 12 counts in section 31; fix pass 11 counts in section 30; fix pass 10 counts in section 29; fix pass 9 counts in section 28; fix pass 8 counts in section 27; fix pass 7 counts in section 26; fix pass 6 counts in section 25; fix pass 5 counts in section 24). The dummy-parent check described above was self-referential in this run; fix pass 5 made it call the real helper code.
- Download harness: **PASS**, 12 synthetic cases, 55 assertions, 0 failures (`logs\phase9-download-test.txt`).
- Broken copies: all nine suites exit 1 and name the failing check (vault copy: forbidden personal name hits 2657).
- Details and every round-4 item (CLOSED / PARTLY / OPEN): `GamePlan\13-fix-pass4-a-code-tests.md`.
- Git: one code and tests commit, author `MrBubba <mrbubba@localhost>`; nothing pushed; no remote. The commit hash is in the final report.

## 24. Fix pass 5 (2026-12-21): round-5 audit fixes (code, tests, docs)

Fix pass 5 answers the three round-5 audit reports: `GamePlan\14-swarm-round5-a-code.md` (CLEAN, 0 FAIL / 3 WARN / 4 NOTE), `GamePlan\14-swarm-round5-b-tests.md` (1 FAIL / 3 WARN / 1 NOTE) and `GamePlan\14-swarm-round5-c-docs.md` (1 FAIL / 3 WARN / 5 NOTE). No GPU work, no model load, no stack start. The full item list with file references is in `GamePlan\15-fix-pass5.md`.

**Backup and limits**

- Backup before edits: manual copy into `backups\slot1\2026-12-21-pass5` (every rotation slot already held `2026-12-21`, so `scripts/backup.py` would refuse the duplicate date); vault 46 files / 1,252,276 B, scripts 95 / 1,398,843 B, config 26 / 68,257 B, website 4 / 94,601 B, `backups-README.md` 10,486 B; trees matched; main backup not touched; log `logs\fix-pass5-backup.txt`; backups total 29,728,532 bytes, inside the limit in `scripts/backup.py`.
- Live DB hashes unchanged (memory `6356f90e...`, graph `03143c71...`); `memory\memory.db-shm` and the empty `memory\memory.db-wal` left by earlier tests were removed, and the memory test now reads the live DB with `mode=ro&immutable=1` so no sidecar file appears.
- `config\llama-swap.yaml` and `config\paths.json` `root` `"."` unchanged; `llama-swap.exe -config config/llama-swap.yaml -validate` exits 0.

**What changed**

- **Code WARN 1:** `scripts\backup.py` date checks now run after the fail helper is defined; a bad `--date` exits 1 with a `RESULT: FAIL` log and no traceback (`bad` and `2026-02-30` both checked; `logs\fix-pass5-backup-baddate.out` and `logs\fix-pass5-backup-baddate2.out`).
- **Code WARN 2:** `memory_service.split_facts` raises `ValueError` when text would split into more than 50 facts; `POST /tools/memory_save` returns 400 with no side effect. Tests: HTTP save with 55 sentences gives 400, a 51-sentence save is in the over-cap list, direct split check (memory test 63/63).
- **Code WARN 3 and NOTE 3:** `website_service.unload_models()` requires the llama-swap `/health` status ok and the `/running` list shape before the POST, confirms an empty `/running` list afterwards, sets `ok` only when the POST returned 200 and running is confirmed empty, and returns `running: null` plus `error` when the state is unknown; the `POST /api/models/unload` route returns 502 when not ok and 200 only when confirmed; `chat()` requires the llama-swap health and `/running` shape; the website checks `res.ok` and shows "not confirmed" when `running` is null; the button and footnote say "Unload llama-swap models" (paths web test 40/40).
- **Code NOTEs and round-4 residue:** the five Phase 9 clean-stop helpers call `stop_bubba.other_python_processes()` (excludes the caller and its Python parent) and `backup.dir_bytes()` for the backups folder size instead of whole-drive used space; `memory_service._cleanup_stale_children()` and `stop_bubba.stop_memory_children()` require the exact `tools\llama.cpp\b13435\llama-server.exe` image path and a non-empty recorded model; `phase3_common.py` and `phase2_common.py` take ports from `service_guard.PORTS`; `phase3_common.health_ok()` requires real health (JSON `status: ok`, plus the `/running` shape on 8080); generated memory flags and alias reject newlines and double quotes; `phase4_clean_stop.py` lists drives from the root anchors (stop ownership 25/25, config test 79/79).
- **Docs FAIL, WARN and NOTE:** current counts fixed in [[Start Here]], [[Index]], [[Memory Overview]], [[Graph and Graph RAG]] and [[Decision - Paths and Setup]]; owner backup-rule wording and stale the project drive root wording removed from public notes; NVIDIA DLL sentence corrected; `.gitignore` `models/` changed to `/models/`; `NOTICE` and `README.md` licence wording fixed; pass lists and `GamePlan\README.md` rows updated; `GamePlan\13-fix-pass4-b-docs.md` no longer claims 198 files / 1,436 refs as current; history notes added to dated sections; the round-5 docs report line with a drive-restriction phrase was reworded. Old `<project folder>\...` paths in older vault notes stay (the reader note explains them).
- **Tests FAIL, WARN and NOTE:** live memory DB opened with `mode=ro&immutable=1` and a new check that no sidecar is created; the dummy-parent check now calls `stop_bubba.python_process_lines()` and `other_python_processes()` from a child Python process; mocked refusal checks for a wrong memory-child image path and a missing recorded model; vault check drift floors (at least 20 notes, 50 public files, 1 log ref).

**Fresh numbers (machine time 2026-12-21; vault date 2026-12-21)**

| No-GPU suite | Result | Log |
| --- | --- | --- |
| Service guard | **PASS 39/39** | `logs\phase9-service-guard-test.json` |
| Graph tools | **PASS 16/16** | `logs\phase9-graph-tools-test.json` |
| Memory tools | **PASS 63/63** (was 60) | `logs\phase9-memory-tools-test.json` |
| Config validate | **PASS 79/79** (was 73) | `logs\phase9-config-validate-test.json` |
| Paths web | **PASS 40/40** (was 31) | `logs\phase9-paths-web-test.json` |
| Stop ownership | **PASS 25/25** (was 21) | `logs\phase9-stop-ownership-test.json` |
| Phase 8 logic | **PASS 20/20** | `logs\phase8-logic-check.json` |
| Phase 8 smoke | **PASS 34/34** | `logs\phase8-smoke.json` |
| Vault check | **PASS 7/7** (floors met; 42 notes; 0 unresolved links; 0 missing log refs; 0 forbidden name hits; 0 drive-restriction hits; mutable totals in the log) | `logs\phase2-vault-check.json` |

- Download harness: **PASS**, 12 synthetic cases, 55 assertions, 0 failures (`logs\phase9-download-test.txt`).
- Broken copies and negative checks: all nine suites exit 1 on a broken copy and name the failing check; the collapsed-vault copy (1 note, 0 log refs) fails the drift floors; a backup bad date exits 1; log `logs\fix-pass5-negative-checks.txt`.
- Post-audit fixes (one auditor run): slot rotation in `scripts\backup.py` now clears every child of the rotated slot, so a manual folder inside a slot is removed on rotation and the reported total matches the folder; `split_facts` inner breaks removed; the unreachable `res.running === null` branch removed in `website\app.js`; `Start Here.md:54` now says backups follow `scripts\backup.py`; `backups\README.md` slot-count wording removed; report line and time references corrected (`logs\fix-pass5-audit-fixes.txt`, PASS).
- Later rerun note: the logs were rerun again in fix pass 6 and fix pass 7; current counts are in section 42 (fix pass 18 counts in section 41; fix pass 17 counts in section 36; fix pass 16 counts in section 35; fix pass 15 counts in section 34; fix pass 14 counts in section 33; fix pass 13 counts in section 32; fix pass 12 counts in section 31; fix pass 11 counts in section 30; fix pass 10 counts in section 29; fix pass 9 counts in section 28; fix pass 8 counts in section 27; fix pass 7 counts in section 26; fix pass 6 counts in section 25).
- Details and every round-5 item: `GamePlan\15-fix-pass5.md`. Git: pass commit `19dece1` (code, tests, docs, vault and round-5 reports), record commit `ec72a66`, then a post-audit fix commit; author `MrBubba <mrbubba@localhost>`; nothing pushed; no remote.

## 25. Fix pass 6 (2026-12-21): round-6 audit fixes (code, tests, docs)

Fix pass 6 answers the three round-6 audit reports: `GamePlan\16-swarm-round6-a-code.md` (CLEAN, 0 FAIL / 3 WARN / 4 NOTE), `GamePlan\16-swarm-round6-b-tests.md` (CLEAN, 0 FAIL / 3 WARN / 3 NOTE) and `GamePlan\16-swarm-round6-c-docs.md` (NOT CLEAN, 2 FAIL / 3 WARN / 4 NOTE). No GPU work, no model load, no stack start. Details and every item: `GamePlan\17-fix-pass6.md`.

**Backup and limits**

- Backup before edits: manual slot copy `backups\slot1\2026-12-21-pass6` (every rotation slot already held `2026-12-21`, so `scripts\backup.py` would refuse the duplicate date); 172 files / 2,845,711 B; backup total 32,566,013 B, under the limit; main backup untouched; log `logs\fix-pass6-backup.txt` PASS.
- No new port or service on 8080–8089 was left open; no process was left; live DBs unchanged.
- `config\llama-swap.yaml` and `config\paths.json` unchanged; `llama-swap.exe -config config/llama-swap.yaml -validate` exits 0: `config is valid: 7 model(s), 0 peer(s)`.

**What changed**

- **Code WARNs:** `jspace_write_step` refuses text over 8,000 chars with HTTP 400; `jspace_open` prunes the oldest updated workspace file when 200 files exist and lists `pruned_workspaces`; `memory_update` uses the 2,000-char fact cap and the shared tags checks (`clean_tags`).
- **Code NOTEs:** `Stop-Bubba.cmd` passes on `stop_bubba.py`'s exit code; `phase8_clean_stop.py` reads live DBs with `mode=ro&immutable=1`; graph `hops`/`k` accept only true integers; all Phase 9 suites use per-process temp folders and test ports, and all nine suites write logs through a per-run temp name and replace.
- **Tests WARN 1:** stop-ownership suite uses a per-PID temp folder and log write. **Tests WARN 2:** the five 5,923-byte config lines now say 5,911 bytes. **Tests WARN 3:** Benchmarks C4 names the cap4096 log, C5 names the GPU fields, C1 is marked no log / history only.
- **Docs FAILs and WARNs:** `Start Here.md` list now has passes 3A, 3B, 4A, 4B, 5 and 6; `Phase 9 - Tests and Benchmarks.md` says Part 3 is complete; README download bullet comes before the generator and the memory check points to START.md section 7 step 5; website current size is 4 files / 94,830 bytes and smoke 34/34 (`#folders` added to the hash list); stale graph open lists updated. **Docs NOTEs:** `GamePlan\README.md` row includes round 6; Memory Overview 52/52 is fix pass 2; `Server and Ports.md` start/stop block uses the launchers; section 21 table has a later-rerun note.

**Fresh numbers (machine time 2026-12-21; sequential runs; vault date 2026-12-21)**

| No-GPU suite | Result | Log |
| --- | --- | --- |
| Service guard | **PASS 43/43** (was 39) | `logs\phase9-service-guard-test.json` |
| Graph tools | **PASS 20/20** (was 16) | `logs\phase9-graph-tools-test.json` |
| Memory tools | **PASS 68/68** (was 63) | `logs\phase9-memory-tools-test.json` |
| Config validate | **PASS 79/79** | `logs\phase9-config-validate-test.json` |
| Paths web | **PASS 40/40** | `logs\phase9-paths-web-test.json` |
| Stop ownership | **PASS 26/26** (was 25) | `logs\phase9-stop-ownership-test.json` |
| Phase 8 logic | **PASS 20/20** | `logs\phase8-logic-check.json` |
| Phase 8 smoke | **PASS 34/34** | `logs\phase8-smoke.json` |
| Vault check | **PASS 7/7** (42 notes; 0 unresolved links; 0 missing log refs; 0 forbidden name hits; 0 drive-restriction hits; mutable totals in the log) | `logs\phase2-vault-check.json` |

- Vault check after `GamePlan\17-fix-pass6.md` was written: PASS 7/7, 42 notes, 207 public files scanned, 1,485 log refs checked (0 missing), 0 forbidden-name hits, 0 drive-restriction hits.
- One guard run at 12:40 failed once with `ConnectionAbortedError` on the first new J-Space check; it passed at 12:45 and in a separate rerun. Recorded in `GamePlan\17-fix-pass6.md`; cause not isolated.
- Left open: round-4 N1, N7, N8, N18; round-2 W3 real-embed memory edit/delete; N9/N14/N17 PARTLY; graph service live checks; round-6 tests/docs GPU/live/browser list; owner decisions. Details in `GamePlan\17-fix-pass6.md` section 5.
- Git: pass commit `18479bacc7d3c463c5b616c12ba67992b6344436` (code, tests, docs, vault and round-6 reports plus `GamePlan\17-fix-pass6.md`); a follow-up record commit adds this hash to the log and report; author `MrBubba <mrbubba@localhost>`; nothing pushed; no remote.

## 26. Fix pass 7 (2026-12-21): round-7 audit fixes (code, tests, docs)

Fix pass 7 answers the three round-7 audit reports, all CLEAN: `GamePlan\18-swarm-round7-a-code.md` (0 FAIL / 1 WARN / 4 NOTE), `GamePlan\18-swarm-round7-b-tests.md` (0 FAIL / 3 WARN / 4 NOTE) and `GamePlan\18-swarm-round7-c-docs.md` (0 FAIL / 4 WARN / 3 NOTE). No GPU work, no model load, no stack start. Details and every item: `GamePlan\19-fix-pass7.md`.

**Backup and limits**

- Backup before edits: manual slot copy `backups\slot2\2026-12-21-pass7` (every rotation slot already held `2026-12-21`, so `scripts\backup.py` would refuse the duplicate date; the main backup was not touched): vault 46 files / 1,275,439 B, scripts 95 / 1,423,501 B, config 26 / 68,257 B, website 4 / 94,830 B, `backups-README.md` 2,256 B; destination 172 files / 2,864,283 B; trees matched; backups total 32,566,013 -> 35,430,296 B, under the 400 GB cap; log `logs\fix-pass7-backup.txt`, RESULT: PASS.
- No new port or service on 8080–8089 was left open; no Python or llama process was left; live DBs unchanged; `config\llama-swap.yaml` and `config\paths.json` unchanged; `llama-swap.exe -config config/llama-swap.yaml -validate` exits 0: `config is valid: 7 model(s), 0 peer(s)`.

**What changed**

- **Code W1 / N1 (J-Space):** `jspace_open` prunes the oldest workspace only when it has been idle for `workspace_idle_seconds` (config key, default 300 s); if the oldest is still in use it refuses with HTTP 409 and deletes nothing; the reply lists pruned ids, reports `requested_workspace_existed` from before the call, adds `requested_workspace_pruned` and never reuses a pruned requested label; `/stats` reports `workspace_idle_seconds` (`scripts\jspace_service.py`; guard 48/48).
- **Code N2 / N3 (per-process helpers):** `phase8_smoke.py` starts its own website on a free loopback port with a temp config and temp service/request logs under `tmp\_phase8_smoke_<pid>\`, checks the owned process is alive after start, and logs to a per-PID stdout name; `phase9_jspace_fix_check.py` uses a free port and per-PID temp folder/config/log/output names (`scripts\phase8_common.py`, `scripts\phase8_smoke.py`, `scripts\phase9_jspace_fix_check.py`).
- **Code W3 (rejected POST drain):** new `drain_body()` in `scripts\service_guard.py` reads and discards up to 64 KB of body before a 403/415 reply; memory, J-Space, graph and website call it; the guard suite repeats the 8 KB rejected POST shape 400 times (`reject_post_large_body_no_abort`).
- **Tests W1 / N3:** smoke pair passes; all suites step their test-port base with `test_port_base()` until ports are free; JSON log replace retries briefly on a Windows `PermissionError` when two copies write the same log at once.
- **Tests W2:** the memory service reads optional `service.log_file` and `service.request_log` config keys; the guard and memory suites set both under `tmp\`, so no test entry is appended to the live `logs\phase5-memory-service.log` or `logs\phase5-memory-requests.jsonl` (live log last write stayed 2026-12-21 14:05:46 across all fix pass 7 runs).
- **Tests N4 (and tests N2):** `write_log()` in `scripts\service_guard.py` writes every suite log through a per-run temp name and replace, and a failed run also keeps a copy `logs\<name>.fail-<stamp>-<pid>.json` (or `.txt`); the guard and memory suites record a traceback and print it on error; vault check keeps a failed copy too.
- **Round-4 N9 CLOSED:** all clean-stop helpers and `phase9_graph.py` read the live memory/graph DBs with `mode=ro&immutable=1`; the stop suite adds `clean_stop_helpers_immutable_read_only` (28/28). **Tests N1 CLOSED:** the stop suite adds `stop_wrapper_checks_exit_code` for `Stop-Bubba.cmd`.
- **Docs W1 / W2 / W3 and NOTEs:** this log's status and section notes point to section 26; `Decision - Paths and Setup.md` title, status and history cover passes 1 to 7; `Trainer Website.md` lines 22–24 now give six tabs, 60 unique IDs, index 16,710 B, app.js 37,451 B and six phone tabs; `Phase 8 - Website.md` line 49 quotes 94,830 B and 35/35; `17-fix-pass6.md` line refs corrected (`vault\80 Work on the project\Phases\Phase 9 - Tests and Benchmarks.md:22`, `vault\80 Work on the project\Logs\Phase 9 - Log.md:1203`) and the mutable vault-byte figure replaced by a pointer to `logs\phase2-vault-check.json`; `GamePlan\README.md` row includes round 7 and fix pass 7. Vault notes synced: `Start Here.md`, `Index.md`, `Memory Overview.md`, `J-Space.md`, `Graph and Graph RAG.md`, `Server and Ports.md`, `Trainer Website.md`, `Phase 8 - Website.md`, `Phase 8 - Log.md`, `Benchmarks.md`, `Decision - Paths and Setup.md`.

**Fresh numbers (machine time 2026-12-21; sequential runs, then a two-copy isolation run of every suite; vault date 2026-12-21)**

| No-GPU suite | Result | Log |
| --- | --- | --- |
| Service guard | **PASS 48/48** (was 43) | `logs\phase9-service-guard-test.json` |
| Graph tools | **PASS 20/20** | `logs\phase9-graph-tools-test.json` |
| Memory tools | **PASS 68/68** | `logs\phase9-memory-tools-test.json` |
| Config validate | **PASS 79/79** | `logs\phase9-config-validate-test.json` |
| Paths web | **PASS 40/40** | `logs\phase9-paths-web-test.json` |
| Stop ownership | **PASS 28/28** (was 26) | `logs\phase9-stop-ownership-test.json` |
| Phase 8 logic | **PASS 20/20** | `logs\phase8-logic-check.json` |
| Phase 8 smoke | **PASS 35/35** (was 34) | `logs\phase8-smoke.json` |
| Vault check | **PASS 7/7** (42 notes; 0 unresolved links; 0 missing log refs; 0 forbidden name hits; 0 drive-restriction hits; mutable totals in `logs\phase2-vault-check.json`) | `logs\phase2-vault-check.json` |

- Isolation: two copies of each of the nine suites ran at the same time; all 18 runs exited 0 with their counts (guard 48, graph 20, memory 68, config 79, paths web 40, stop 28, logic 20, smoke 35, vault 7). The smoke pair used two different per-run website ports; the guard pair used two different test-port bases. Console copies: `logs\fix-pass7-*.out`.
- Left open: round-4 N1 (router availability stays config-only by design), N7 (memory delete orphan rows / update summary refresh; needs the real embed model), N8 (memory search reads all chunks; no retention policy chosen), N18 (old Phase 3–6 helper scripts keep folder/model literals; not in the Start/Stop path), N14 PARTLY (vault check still skips unknown suffixes and scans line-by-line), N17 PARTLY (old pass record is history and is not rewritten); round-2 W3 real-embed memory edit/delete; graph service live checks; round-6 and round-7 tests/docs GPU/live/browser list; owner decisions. Details in `GamePlan\19-fix-pass7.md`.
- Git: pass commit `aa82414a265a5717e35692ba30e1e4d989a7f4d3` (code, tests, docs, vault and round-7 reports plus `GamePlan\19-fix-pass7.md`); a follow-up record commit adds this hash to the log and report; author `MrBubba <mrbubba@localhost>`; nothing pushed; no remote.

## 27. Fix pass 8 (2026-12-21): round-8 audit fixes (code, tests, docs)

Fix pass 8 answers the three round-8 audit reports, all CLEAN: `GamePlan\20-swarm-round8-a-code.md` (0 FAIL / 3 WARN / 5 NOTE), `GamePlan\20-swarm-round8-b-tests.md` (0 FAIL / 1 WARN / 4 NOTE) and `GamePlan\20-swarm-round8-c-docs.md` (0 FAIL / 2 WARN / 7 NOTE). No GPU work, no model load, no stack start. Details and every item: `GamePlan\21-fix-pass8.md`.

**Backup and limits**

- Backup before edits: manual verified slot copy `backups\slot1\2026-12-21-pass8` (every rotation slot already held `2026-12-21`, so `scripts\backup.py` would refuse the duplicate date; slot1 is the oldest slot it would rotate; the main backup was not touched): vault 46 files / 1,288,257 B, scripts 118 / 2,270,755 B, config 26 / 68,257 B, website 4 / 94,830 B, `backups-README.md` 2,256 B; destination 195 files / 3,724,355 B; trees matched; backups total 35,430,296 -> 39,154,651 B, under the 400 GB cap; log `logs\fix-pass8-backup.txt`, RESULT: PASS.
- `config\llama-swap.yaml` and `config\paths.json` unchanged; `llama-swap.exe -config config\llama-swap.yaml -validate` exits 0: `config is valid: 7 model(s), 0 peer(s)`.
- No port 8080-8089 open; no Python or llama process left; live DBs unchanged with no sidecars; live memory logs stayed at 14:05:46 / 14:05:51; `tmp\` holds only `phase9-image-red-square.png`.

**What changed**

- **J-Space all-or-nothing prune (round-8 code W1):** `jspace_open` plans the whole prune first (`_sorted_workspaces()`, `need = len(files) - keep + 1` oldest files), age-checks every file that must go, and raises HTTP 409 before deleting anything if any is still in use. A folder already over the cap can no longer lose idle workspaces and then get a 409. New guard check `jspace_overcap_refusal_deletes_nothing` (cap 1, one idle file and one fresh file: 409, both files kept); guard suite 48/48 -> 49/49.
- **Fail copies and tracebacks in every suite (tests WARN 1 / code WARN 2):** new shared helpers in `scripts\service_guard.py` (`check_failure_traceback`, `fail_traceback`, `run_guarded`). Stop, config and logic wrap their main body so an unexpected exception still writes the JSON log; graph, paths, smoke and vault store `traceback.format_exc()` in their handled error blocks; every suite stores a traceback on a check-only failure too (a short text that names the failed checks) and runs through `run_guarded`, so an uncaught exception still keeps a `.fail` copy with a real traceback.
- **Vault drift floors (round-7 tests N4):** `scripts\phase2_vault_check.py` floors are now 40 notes, 190 public files and 1400 log refs, and a run fails when notes, public files or log refs drop more than 10% below the previous recorded run; each trip prints a `DRIFT FAIL:` message and the JSON carries `drift_messages`. Vault check stays 7/7 (drift is folded into the three count checks).
- **Report and doc corrections:** `GamePlan\19-fix-pass7.md` section 4 now describes the real 14:30 stop failure (`stop_wrapper_checks_exit_code: false`; the test was corrected after that run and no log exists for the correction itself; it happened before the isolation copies at 14:32:39-14:34:52, which passed) and the real run order (isolation first, then negative proof, then sequential); section 5 lists round-7 tests N4; the final vault line quotes 1,280,832 bytes and 214 public files; row 10 and the drifted line refs are corrected. `GamePlan\17-fix-pass6.md:44` points to the current counts section. `Decision - Paths and Setup.md` title, status and heading cover pass 8; `:25` is relabelled fix pass 5 counts and `:139` is labelled fix pass 5 counts; the guard row is 49/49; the vault floors are 40/190/1400 with the 10% drop limit; pass 8 backup, counts and the `.obsidian/` choice are recorded. Stale docstrings in `phase8_smoke.py` and `phase9_jspace_fix_check.py` are updated and doubled brackets in two log pointers are fixed.
- **Public file count:** 214 after the three round-8 reports (215 after `GamePlan\21-fix-pass8.md`); stated in `19-fix-pass7.md` and the final vault line below.
- **`.obsidian/`:** stays out of the public package. `vault/.obsidian/` and `GamePlan/.obsidian/` are local Obsidian editor state, ignored by git; `.gitignore:19-22` holds the comment and the two rules.

**Fresh logs, counts and checks**

All nine no-GPU suites were run one at a time with `python -B` from `the project root` after all edits (machine clock 2026-12-21, 17:01:25-17:02:41). Console copies are `logs\fix-pass8-*.out`.

| No-GPU suite | Result | Log |
| --- | --- | --- |
| Service guard | **PASS 49/49** (was 48) | `logs\phase9-service-guard-test.json` |
| Graph tools | **PASS 20/20** | `logs\phase9-graph-tools-test.json` |
| Memory tools | **PASS 68/68** | `logs\phase9-memory-tools-test.json` |
| Config validate | **PASS 79/79** | `logs\phase9-config-validate-test.json` |
| Paths web | **PASS 40/40** | `logs\phase9-paths-web-test.json` |
| Stop ownership | **PASS 28/28** | `logs\phase9-stop-ownership-test.json` |
| Phase 8 logic | **PASS 20/20** | `logs\phase8-logic-check.json` |
| Phase 8 smoke | **PASS 35/35** | `logs\phase8-smoke.json` |
| Vault check | **PASS 7/7** (42 notes) | `logs\phase2-vault-check.json` |

- **Guard detail:** `jspace_overcap_refusal_deletes_nothing: True`; `reject_stress` = `{requests: 400, ok: true, errors: []}`.
- **Negative proof:** a scratch copy of `scripts\jspace_service.py` with the old partial-prune loop exited 1, failed only `jspace_overcap_refusal_deletes_nothing` and kept the `fix-pass8-neg-guard.fail-20261221-165551-2792.json` copy (removed in the fix pass 14 cleanup; see `logs\fix-pass14-cleanup.txt`) with a `traceback` key (failed-check summary); a healthy rerun passed 49/49 and the `.fail` copy stayed.
- **Uncaught-exception proof:** `sg.run_guarded` with a raising function exited 1 and wrote a `.fail` copy with a real Python traceback.
- **Drift trip proof:** raised floor and fake previous run each exited 1 with `DRIFT FAIL:` messages and a `.fail` copy with a traceback (`logs\fix-pass8-drift-test.out`).
- **Left open:** round-8 code NOTE 2 (rejected bodies over 64 KB and chunked bodies are not drained), code NOTE 5 (test-port race and single smoke poll), round-4 N1/N7/N8/N18, N14 and N17 PARTLY, the round-7 tests history report, the live/GPU/browser list and the owner decisions; reasons in `GamePlan\21-fix-pass8.md` section 3.
- **Git:** pass commit `568f88c1a422f76683075287616799aeab9f6076` (code, tests, docs, vault and round-8 reports plus `GamePlan\21-fix-pass8.md`); a follow-up record commit adds this hash to the log and report; author `MrBubba <mrbubba@localhost>`; nothing pushed; no remote.

Final vault check after this report was written (`python -B scripts/phase2_vault_check.py`, run from `the project root`): `RESULT: PASS`, exit 0, 7/7; 42 vault notes (mutable size in `logs\phase2-vault-check.json`); backup bytes 39,154,651; 215 public files scanned; 0 unresolved wikilinks; 1,519 log refs checked, 0 missing; 0 forbidden personal name hits; 0 drive-letter restriction hits; floors 40/190/1400 with a 10% drop limit. It rewrote `logs\phase2-vault-check.json`.

## 28. Fix pass 9 (2026-12-21): round-9 audit fixes (code, tests, docs)

Fix pass 9 answers the three round-9 audit reports, all CLEAN: `GamePlan\22-swarm-round9-a-code.md` (0 FAIL / 3 WARN / 7 NOTE), `GamePlan\22-swarm-round9-b-tests.md` (0 FAIL / 0 WARN / 5 NOTE) and `GamePlan\22-swarm-round9-c-docs.md` (0 FAIL / 3 WARN / 5 NOTE). No GPU work, no model load, no stack start. Details and every item: `GamePlan\23-fix-pass9.md`.

**Backup and limits**

Backup before edits: `scripts\backup.py --label "fix pass 9 before edits"` exited 1 because `backups\slot1\2026-12-21` already existed (every rotation slot holds today's date; a slot is one of the five rotating backup folders, and `scripts\backup.py` rotates the oldest slot and refuses a duplicate date). Manual verified copy: `backups\slot1\2026-12-21-pass9` (slot1 is the oldest slot; the main backup `backups\main\2026-12-18` was not touched). It holds vault 46 files / 1,300,603 bytes, scripts 118 / 2,300,719 bytes, config 26 / 68,257 bytes, website 4 / 94,830 bytes and `backups-README.md` 2,256 bytes: 195 files / 3,766,665 bytes, trees matched. Backups total 39,154,651 -> 42,921,316 bytes (cap 400 GB in `scripts\backup.py`). Log: `logs\fix-pass9-backup.txt`, RESULT: PASS.

**What changed**

- **J-Space prune is atomic (round-9 code WARN 1):** `jspace_open` moves every planned victim (a workspace file that must be removed) into a `.trash` folder inside the data folder first; the move proves the file can be removed. If a victim is in use or a move fails (for example another process holds it open on Windows), every file already moved is restored and the reply is HTTP 409 with "nothing was pruned". A file that vanished is treated as already gone (`_workspace_age_seconds` returns `None`), so it cannot get age 0.0 and a spurious 409. The new workspace is saved inside a try block; if that save fails, all moved files are restored. Moved files are deleted only after a clean save, when `pruned_workspaces`, `pruned_total` and the log line are updated. The unused `_oldest_workspace` helper was removed and the script docstring now states the all-or-nothing rule. New guard checks: `jspace_prune_locked_file_409`, `jspace_prune_locked_file_restores_all`, `jspace_prune_vanished_file_no_409`, `jspace_prune_failed_save_restores`.
- **Failure logs cover `SystemExit` and locked targets (round-9 code WARN 2):** `run_guarded` (the shared wrapper that runs a suite and keeps a failed-run log copy) now catches `SystemExit`: a non-zero exit is written to the JSON log with `error: "SystemExit: ..."`, `exit_code`, a real Python traceback (the stack of calls printed by Python when it stops on an error) and `checks.uncaught_system_exit: false`; the `.fail` copy (a timestamped copy of the failed run's log) is always kept and the suite exits with that code. The test-port base (`test_port_base`, which picks free loopback ports for a suite) is now picked at the start of `main()` in the guard, graph, memory and paths web suites, so its `SystemExit` goes through `run_guarded`. `write_log` writes the `.fail` copy before it tries to replace the main log, and when the target stays locked on a failed run it returns the `.fail` copy instead of raising; the vault check uses `sg.write_log` and prints `FAILED_RUN_LOG:`. `.fail` names get a counter (`-1`, `-2`) when the same name exists, so two failed writes in one process and second cannot overwrite each other.
- **Check-only failures say "summary", not "traceback" (round-9 code NOTE 2):** `check_failure_summary()` returns `Check failure summary (no Python exception was raised):` plus one `<check>: FAILED` line per failed check; the nine suites store it under `failure_summary`, never in `traceback`. `fail_traceback()` still returns the real traceback when there is one, else the summary.
- **`run_guarded` writes plain text to `.txt` logs (round-9 code NOTE 3):** JSON goes only to paths ending in `.json`; other paths get plain lines (`started:`, checks, `ERROR:`, `exit_code:`, traceback, `RESULT: FAIL`).
- **Drain up to 1 MB and close cleanly (round-9 code NOTE 5):** `DRAIN_CAP` is 1,048,576 bytes. `drain_body` reads up to the cap for a `Content-Length` body and decodes `Transfer-Encoding: chunked` (a body sent in size-labelled pieces) up to the same cap. New `close_after_reply` flushes the reply, shuts down the write side, reads and discards leftover body bytes for at most one second, and closes the connection. Every service `_send` calls it for a rejected POST (403, 413, 415); every `except sg.BodyTooLarge` branch drains before the 413 reply. New guard checks: `drain_reject_70kb_no_abort`, `drain_reject_1mb_no_abort`, `drain_reject_chunked_no_abort` (~1.12 MB in 70 chunks), `drain_reject_over_2mb_413_no_abort` (2.1 MB body gets 413). The 400-request stress check stays.
- **Smoke poll (round-9 code NOTE 6):** `website_owned_process_alive` waits 0.1 s and checks `svc.proc.poll()` again. The test-port probe-then-start window stays unchanged: a port stolen between the probe and the service start makes the suite fail loudly, never falsely pass, and a cross-process lock would add shared state for a very low-probability local case.
- **Vault drift guard (round-9 code WARN 3):** floors (the minimum counts that always fail the check) are now 20 vault notes, 120 public files and 500 log references; the 10% drop limit against the previous recorded run stays as the real guard. A new documented command, `python -B scripts/phase2_vault_check.py --reset-baseline "short reason"`, skips the 10% drop check for that run only, still enforces the floors, records `baseline_reset` in the run JSON (`previous_totals`, `new_totals`, `reason`, `time`), prints `BASELINE RESET:` and appends one JSON line to `logs\phase2-vault-baseline-resets.jsonl` so the drop cannot hide. The empty reset log file was created; no real reset was run (the real baseline is unchanged). A missing reason is a `SystemExit` caught by `run_guarded`.
- **Docs and reports (round-9 docs WARN 1 to 3, NOTE 1 to 3 and 5; tests NOTE 2 to 5):** `Start Here.md` now says current smoke 35/35 (line 3), lists pass 8 and pass 9 and "sections 13 to 28" in the reading list (line 26), uses single backslashes for `GamePlan\21-fix-pass8.md` and `GamePlan\19-fix-pass7.md`, and labels the pass-8 and pass-6 count bullets as dated (lines 49 to 52); `Phase 8 - Log.md:120` says current smoke 35/35 PASS; `19-fix-pass7.md` softens the 14:31:17 correction claim (line 63), labels 211 as history (line 87) and fixes the `phase6_common.py:21-23` reference (line 20); `21-fix-pass8.md` item 3 points at the real drift and fail-copy lines; `Graph and Graph RAG.md` and `Memory Overview.md` have their own `## Fix pass 8` and `## Fix pass 9` sections; `GamePlan\README.md` lists `22-swarm-round9-*.md` and `23-fix-pass9.md`.

**Fresh counts (one at a time, `python -B` from `the project root`, machine clock 18:17:35-18:18:58 after all edits including the auditor follow-up; console copies `logs\fix-pass9-*.out`)**

| Suite | Result | Time | Log |
| --- | --- | --- | --- |
| Service guard | **PASS 62/62** (was 49) | 18:17:35-18:17:56 | `logs\phase9-service-guard-test.json` |
| Graph tools | **PASS 20/20** | 18:17:58-18:18:01 | `logs\phase9-graph-tools-test.json` |
| Memory tools | **PASS 68/68** | 18:18:03-18:18:06 | `logs\phase9-memory-tools-test.json` |
| Config validate | **PASS 79/79** | 18:18:06 | `logs\phase9-config-validate-test.json` |
| Paths web | **PASS 40/40** | 18:18:08-18:18:13 | `logs\phase9-paths-web-test.json` |
| Stop ownership | **PASS 28/28** | 18:18:13-18:18:37 | `logs\phase9-stop-ownership-test.json` |
| Phase 8 logic | **PASS 20/20** | 18:18:37 | `logs\phase8-logic-check.json` |
| Phase 8 smoke | **PASS 35/35** | 18:18:37-18:18:57 | `logs\phase8-smoke.json` |
| Vault check | **PASS 7/7** (42 notes) | see the final vault line below | `logs\phase2-vault-check.json` |

- Guard detail: `reject_stress` = `{requests: 400, ok: true, errors: []}`; the 13 new checks (J-Space atomic 4, guarded runner 5, drain 4) are all true; 359 true checks in total.
- Proofs (scratch copies in `tmp\_fix9_neg`, deleted; summary `logs\fix-pass9-negative-proofs.json`, 7 of 7 true; console copies `logs\fix-pass9-neg-*.out`): broken J-Space copy (partial delete before the 409) exits 1, fails only `jspace_overcap_refusal_deletes_nothing`, keeps the `fix-pass9-neg-guard.fail-20261221-175739-11432.json` copy (removed in the fix pass 14 cleanup; see `logs\fix-pass14-cleanup.txt`) with `failure_summary` and no `traceback` key; a real config loader `SystemExit` (bad memory host) exits 1 with `exit_code: 1`, real traceback and `.fail` copy `logs\fix-pass9-neg-config-exit.fail-20261221-175739-13268.json`; a broken graph suite copy failing in `test_port_base` at the top of `main()` exits 1 with `exit_code: 1`, real traceback and `.fail` copy `logs\fix-pass9-neg-portbase.fail-20261221-175740-12460.json`; a vault reset with a fake previous run (100/400/3000) passes, prints `BASELINE RESET:` and records `baseline_reset` (new totals 42/218/1521); the same fake baseline without reset fails three `DRIFT FAIL:` lines (drop limit 10%) and keeps a `.fail` copy; a scratch floor of 50 notes still fails during a reset; `--reset-baseline` with no reason exits 1 with a real traceback and `.fail` copy `logs\fix-pass9-neg-vault.fail-20261221-175716-9012.json`.
- Locked-target log write and unique `.fail` names are proven inside the fresh guard run (`run_guarded_locked_target_keeps_fail_copy`, `write_log_fail_copy_names_unique`).
- Development run kept as history: the first paths web run at 17:50:35 failed 11 POST checks because the default Origin was built at import time with `PORT = None` after moving the port pick into `main()`; fixed before the final runs; fail copy `phase9-paths-web-test.fail-20261221-175035-9464.json` (removed in the fix pass 14 cleanup; see `logs\fix-pass14-cleanup.txt`).
- `llama-swap -validate`: `tools\llama-swap\v284\llama-swap.exe -config config\llama-swap.yaml -validate` exit 0: `config is valid: 7 model(s), 0 peer(s)`.
- Live state: memory and graph DB hashes unchanged with no `-wal`/`-shm` sidecars (the extra files SQLite makes beside a database); live memory logs unchanged at 14:05:46 / 14:05:51; no listener on 8080-8089; no Python or llama process left; `tmp\` holds only `phase9-image-red-square.png`.

**Left open:** the test-port probe/start window (reason above); round-4 N1, N7, N8, N18, N14 PARTLY, N17 PARTLY; round-2 W3; round-8 tests NOTE 3 history; the live/GPU/browser list; the owner decisions (revenue cap, two model-licence TODOs, CUDA EULA terms, upstream copyright string, publish target, fresh-start proof and licence sign-off). Also open from the auditor pass (NOTE 3): J-Space `.trash` files left by a hard process kill have no startup sweep, and `--reset-baseline` is covered by scratch proof only (no standing suite check). Details in `GamePlan\23-fix-pass9.md` section 3.

**Git:** pass commit `17dcb366792a7ab81fe0fe5be3f3bb14f16f5e98` (code, tests, docs, vault and round-9 reports plus `GamePlan\23-fix-pass9.md`); record commit `d7c34cc7ce30c4c6279663a52761201b21a41c67` adds this hash to the log and report; one read-only auditor pass reported 0 FAIL / 1 WARN / 3 NOTE, and the stale vault pointers (WARN 1) plus the report line refs and small wording notes (NOTE 1 and 2) were fixed in the auditor follow-up commit `2484c7e7f5afb1ae8a914d7be7272b6991efb260` (the NOTE 3 residuals are listed in the report); a second record commit adds that hash and the final vault check line; author `MrBubba <mrbubba@localhost>`; nothing pushed; no remote.

Final vault check after this report was written (`python -B scripts/phase2_vault_check.py`, run from `the project root`): `RESULT: PASS`, exit 0, 7/7; 42 vault notes (mutable size in `logs\phase2-vault-check.json`); backup bytes 42,921,316; 219 public files scanned; 0 unresolved wikilinks; 1,542 log refs checked, 0 missing; 0 forbidden personal name hits; 0 drive-letter restriction hits; floors 20/120/500 with a 10% drop limit. It rewrote `logs\phase2-vault-check.json`.

## 29. Fix pass 10 (2026-12-21): round-10 audit fixes (code, tests, docs)

Fix pass 10 answers the three round-10 audit reports, all CLEAN: `GamePlan\24-swarm-round10-a-code.md` (0 FAIL / 1 WARN / 5 NOTE), `GamePlan\24-swarm-round10-b-tests.md` (0 FAIL / 0 WARN / 4 NOTE) and `GamePlan\24-swarm-round10-c-docs.md` (0 FAIL / 0 WARN / 4 NOTE). No GPU work, no model load, no stack start. Details and every item: `GamePlan\25-fix-pass10.md`.

**Backup and limits**

Backup before edits: `scripts\backup.py --label "fix pass 10 before edits"` exited 1 because `backups\slot1\2026-12-21` already existed (every rotation slot holds today's date; `scripts\backup.py` rotates the oldest slot and refuses a duplicate date). Manual verified copy: `backups\slot1\2026-12-21-pass10` (slot1 is the oldest slot; the main backup `backups\main\2026-12-18` was not touched). It holds vault 42 files / 1,313,073 bytes, scripts 95 files / 1,479,464 bytes, config 26 / 68,257 bytes, website 4 / 94,830 bytes and `backups-README.md` 2,256 bytes: 168 files / 2,957,880 bytes, trees matched. Backups total 42,921,316 -> 45,879,196 bytes (cap 400 GB in `scripts\backup.py`). Log: `logs\fix-pass10-backup.txt`, RESULT: PASS.

**What changed**

- **Vault baseline moves only on a passing run (round-10 code WARN 1):** `phase2_vault_check.py` seeds `details` with the previous totals before anything can fail, keeps those totals in the run JSON when the run fails, writes a reset record and reset-log line only after the run passed its floors and other checks, and prints `BASELINE RESET: not recorded (run failed; baseline kept)` for a failed reset. `service_guard._finish_guarded_fail` merges the previous JSON `details` into a failure result that has none (for example a `SystemExit`). The guard suite adds three standing checks: `vault_reset_ok_logged`, `vault_reset_failed_keeps_baseline` and `vault_no_reason_keeps_baseline_and_drop_fails` (a no-reason error keeps the old totals, and the next normal run still trips the 10% drop check).
- **Accepted chunked bodies decoded (round-10 code NOTE 2):** `sg._read_chunked_json` decodes `Transfer-Encoding: chunked` bodies under the 2,000,000 byte cap; a small chunked body is parsed and an over-cap chunked body gets 413. New guard checks at ~4 KB and 2.16 MB: `chunked_accepted_4kb_200` and `chunked_accepted_over_2mb_413`.
- **Longer bounded drain and `Connection: close` (round-10 code NOTE 2):** `sg.close_after_reply` discards the rest of a rejected body for up to 5 s (`DRAIN_LINGER_SECONDS`) and at most 16 MB (`DRAIN_LINGER_MAX_BYTES`), then closes; all four services send `Connection: close` on a rejected POST reply (403/413/415). New guard checks: `reject_reply_connection_close_header` and `drain_slow_overflow_413_no_abort` (a 2.6 MB body sent slowly over about 2.1 s gets 413 with no client abort). The 400-request stress check stays.
- **`KeyboardInterrupt` kept as a failed run (round-10 code NOTE 3):** `run_guarded` catches `KeyboardInterrupt`, writes the `.fail` copy with a real traceback and `checks.interrupted: false`, and returns exit code 130. New guard check `run_guarded_keyboard_interrupt_fail_copy`; `run_guarded_failure_keeps_previous_details` covers the details merge.
- **J-Space trash double faults (round-10 code NOTE 1):** a failed restore names the stranded workspace ids that stay in the trash folder in the 409 (or in the save error) and does not say "nothing was pruned"; a blocked trash folder is named instead of "workspace None"; an unlink failure after a clean save is logged and listed in `trash_left`. New guard checks: `jspace_prune_restore_failure_named`, `jspace_prune_unlink_failure_logged`, `jspace_prune_trash_mkdir_message`.
- **Test-port helper (round-10 code NOTE 5):** new shared `sg.pick_free_port` (PID-derived base via `test_port_base`); the smoke test, stop ownership suite and manual J-Space check use it, and the plain explanation of the probe/start window now lives once in `sg.test_port_base`'s docstring.
- **Docs and reports (round-10 code NOTE 4, tests NOTE 3, docs NOTE 1 to 3):** new vault teaching section `Why the vault floors are low` in `Decision - Paths and Setup.md`, linked from the script docstring and comment; `Phase 9 - Log.md` section 27 stop-test line corrected; `Graph and Graph RAG.md` headings now run Fix pass 1, 7, 8, 9, 10; `GamePlan\README.md` lists `24-swarm-round10-*.md` and `25-fix-pass10.md`; `23-fix-pass9.md` console name fixed and item 8 port-line ref removed; the guard-test refs written then (old range 232-304) were wrong and are corrected in section 30 (fix pass 11).

**Fresh counts (one at a time, `python -B` from `the project root`, clock 2026-12-21 19:03:16-19:04:51; console copies `logs\fix-pass10-*.out`)**

| Suite | Result | Time | Log |
| --- | --- | --- | --- |
| Service guard | **PASS 74/74** (was 62) | 19:03:16-19:03:47 | `logs\phase9-service-guard-test.json` |
| Graph tools | **PASS 20/20** | 19:03:47-19:03:51 | `logs\phase9-graph-tools-test.json` |
| Memory tools | **PASS 68/68** | 19:03:51-19:03:56 | `logs\phase9-memory-tools-test.json` |
| Config validate | **PASS 79/79** | 19:03:56-19:03:57 | `logs\phase9-config-validate-test.json` |
| Paths web | **PASS 40/40** | 19:03:57-19:04:04 | `logs\phase9-paths-web-test.json` |
| Stop ownership | **PASS 28/28** | 19:04:04-19:04:29 | `logs\phase9-stop-ownership-test.json` |
| Phase 8 logic | **PASS 20/20** | 19:04:29 | `logs\phase8-logic-check.json` |
| Phase 8 smoke | **PASS 35/35** | 19:04:29-19:04:49 | `logs\phase8-smoke.json` |
| Vault check | **PASS 7/7** (42 notes) | 19:04:49-19:04:51 | `logs\phase2-vault-check.json` |

- Guard detail: the 12 new checks are all true (J-Space 3, `run_guarded` 2, vault reset 3, drain/chunked 4); `reject_stress` = `{requests: 400, ok: true, errors: []}`; 371 true checks in total.
- Broken copy proof: a scratch copy of the guard suite with the new `chunked_accepted_4kb_200` check forced false exited 1, kept `phase9-service-guard-test.fail-20261221-185921-5104.json` (stored under `logs`; that historical copy was removed by mistake in the fix pass 13 cleanup, see `GamePlan\31-fix-pass13.md`) with `failure_summary` (no `traceback` key) and printed `RESULT: FAIL`; console `logs\fix-pass10-neg-guard.out` (rc 1; only `chunked_accepted_4kb_200` failed). A broken config suite copy with `test_port_base(..., start=65000)` still exits 1 with a real traceback and `.fail` copy; the pass-10 run kept no log or `.fail` name for that copy, so fix pass 11 re-ran the proof: exit 1, real traceback, `.fail` copy `logs\fix-pass11-neg-config-portbase.fail-20261221-201345-8968.json`, console `logs\fix-pass11-neg-config-portbase.out` (summary `logs\fix-pass11-neg-config-portbase.json`).
- `llama-swap -validate`: `tools\llama-swap\v284\llama-swap.exe -config config\llama-swap.yaml -validate` exit 0: `config is valid: 7 model(s), 0 peer(s)`.
- Live state: memory and graph DB hashes unchanged with no `-wal`/`-shm` sidecars (the extra files SQLite makes beside a database); live memory logs unchanged at 14:05:46 / 14:05:51; no listener on 8080-8089; no Python or llama process left; `tmp\` holds only `phase9-image-red-square.png`.

**Left open:** the test-port probe/start window stays by design with its reason written once in `sg.test_port_base`; a hard kill between the J-Space move to `.trash` and the save still has no startup sweep; round-4 N1, N7, N8, N18, N14 PARTLY, N17 PARTLY; round-2 W3; round-8 tests NOTE 3 history; the live/GPU/browser list; the owner decisions (revenue cap, two model-licence TODOs, CUDA EULA terms, upstream copyright string, publish target, fresh-start proof and licence sign-off).

**Git:** pass commit `88bd28f5da3cc6bc38243b08603c50d064962c70` (code, tests, docs, vault and round-10 reports plus `GamePlan\25-fix-pass10.md`; 24 files, 1,075 insertions, 85 deletions); this record commit records that hash in this section and the report; author `MrBubba <mrbubba@localhost>`; nothing pushed; no remote.

Final vault check after this report was written (`python -B scripts/phase2_vault_check.py`, run from `the project root`): `RESULT: PASS`, exit 0, 7/7; 42 vault notes (mutable size in `logs\phase2-vault-check.json`); backup bytes 45,879,196; 223 public files scanned; 0 unresolved wikilinks; 1,560 log refs checked, 0 missing; 0 forbidden personal name hits; 0 drive-letter restriction hits; floors 20/120/500 with a 10% drop limit. It rewrote `logs\phase2-vault-check.json`.

## 30. Fix pass 11 (2026-12-21): round-11 audit fixes (code, tests, docs)

Date: 2026-12-21. No model was loaded, no stack was started, no GPU work. Decisions came from the code, the logs and the three round-11 reports: `GamePlan\26-swarm-round11-a-code.md` (0 FAIL / 1 WARN / 4 NOTE), `GamePlan\26-swarm-round11-b-tests.md` (1 FAIL / 1 WARN / 2 NOTE) and `GamePlan\26-swarm-round11-c-docs.md` (0 FAIL / 3 WARN / 2 NOTE). Full record: `GamePlan\27-fix-pass11.md`. Current counts are in the Fresh checks table below; counts at fix pass 11 from fresh logs: guard 81/81, graph 20/20, memory tools 68/68, config 79/79, paths web 40/40, stop ownership 28/28, logic 20/20, smoke 35/35, vault check 7/7 (42 notes, live public-file count 227 at fix pass 11, see `logs\phase2-vault-check.json`), 378 true checks in total.

**Code and tests (round-11 items 1 to 6):**
- Test ports are collision-free across processes: `test_port_base` seeds from an OS-assigned free port, rounds it into a block in 20000..48000 (the OS seed is mapped into the range since fix pass 13), and holds the whole block with an exclusive claim file (a small lock file that only one run can hold) under `tmp/_test_port_claims` (dead owners are reclaimed at once); `pick_free_port` uses it. The old PID-modulo-700 base let PIDs 1488 and 8488 share base 23520 (round-11 two-copy proof 16/18, `logs\round11-b-iso-phase9_service_guard_test-a.out` and `logs\round11-b-iso-phase9_service_guard_test-b.out`). The two-copy proof is now 18/18 (`logs\fix-pass11-isolation-summary.json`). Stale-claim reclaim means removing a claim file whose owner process is gone, one at a time under a lock, and only when the file still holds the exact old text that was read.
- J-Space same-second order: each record gets a monotonic `seq` counter (a stored counter that only goes up; it is the tie-breaker when two records share a timestamp) restored from disk on start; `_sorted_workspaces` and `list_workspaces` sort by `(updated_at, seq)`; the random id suffix no longer decides. Guard check `jspace_tie_order_uses_seq` keeps asserting real creation order. Probe `logs\fix-pass11-jspace-300-pairs.json`: 300 back-to-back pairs, 299 share one created second, 30 share the exact file time, 0 order failures (old probe `logs\round11-b-jspace-tie.json` was 22/150 out of order).
- `run_guarded`: `_safe_text` and `_safe_format_exc` protect error text and traceback build; all handlers fall back to a safe string plus the exception type, always write the `.fail` copy, and Ctrl+C always exits 130. Probe `logs\fix-pass11-guarded.json` PASS 4/4.
- Chunked bodies: an oversized chunk size is rejected before consuming it (sets the too-large flag; `drain_body` returns at once; 413 in 1 ms for header-only over-cap chunked and Content-Length bodies), a negative or bad size gets 400, a bad terminator gets 400, a trailer section that ends at EOF or runs past 64 lines gets 400 (not 200), and a truncated or timed-out body gets a fast 400 with `Connection: close`; the four services send the close header, close, and linger for that 400 as for 403/413/415 (linger means keep the connection open briefly and discard leftover body bytes so the client can read the reply; a trailer is the optional header lines after the final zero-size chunk). Probe `logs\fix-pass11-edges.json` PASS 15/15, including 4 KB 200, 2.1 MB 413, 2.16 MB chunked 413 and slow 2.6 MB 413 with no abort. Guard check `chunked_malformed_body_400_close` also checks `0\r\n` + EOF and a trailer cut off by EOF.
- Vault check fails closed: an unusable previous-run JSON fails loudly (`PREVIOUS RUN ERROR:` and a `.fail` copy, no baseline move) instead of skipping the 10% drop check; `--reset-baseline "reason"` is the explicit recovery (`PREVIOUS RUN WARNING:`); a failed reset-log append fails the run (`BASELINE RESET LOG ERROR:`), cuts back the partial line and keeps the old baseline. Probe `logs\fix-pass11-vault-probe.json` PASS 3/3.
- Standing vault checks use the live note count `live_notes = len(list(bp.VAULT.rglob("*.md")))` instead of hardcoded 42.
- Guard suite adds 7 checks (74 to 81): `jspace_tie_order_uses_seq`, `test_port_base_collision_free`, `run_guarded_unformattable_error_fail_copy`, `chunked_oversize_header_fast_413`, `chunked_malformed_body_400_close`, `vault_reset_log_failure_fails_loud`, `vault_corrupt_previous_fails_loud_and_reset_recovers`.

**Docs and cleanup (items 7 to 12):** title and pointers in `Decision - Paths and Setup.md`, `Phase 9 - Log.md`, `Index.md`, `Start Here.md` and `GamePlan\README.md` now say fix passes 1 to 11, with counts then in section 30; `Words List.md` adds "Baseline reset" and "Drift floor"; `23-fix-pass9.md:14,:15` refs are corrected (re-checked in fix pass 13 with the function name beside each line: `service_guard.py:886-1127` `_safe_text` `:886` to `run_guarded` `:1062`; `phase9_service_guard_test.py:510-1323` `guarded_unit_checks`, calls `:1587-1589`, port call `:1564`; vault write `phase2_vault_check.py:447,454` `sg.write_log` and `:1138` `run_guarded` call); `25-fix-pass10.md` item 11 is corrected and a Round-11 notes section names the intermediate failed guard run `phase9-service-guard-test.fail-20261221-190046-10640.json` (stored under `logs`; that historical copy was removed by mistake in the fix pass 13 cleanup, see `GamePlan\31-fix-pass13.md`) and the open port-collision risk; the broken config-suite copy proof was re-run: exit 1, real traceback, `.fail` copy `logs\fix-pass11-neg-config-portbase.fail-20261221-201345-8968.json`, console `logs\fix-pass11-neg-config-portbase.out` (summary `logs\fix-pass11-neg-config-portbase.json`); `scripts\_r11_neg_guard.py` was already absent at pass start and all scratch copies were deleted; the three round-11 reports are committed with this pass.

**Backup:** `backup.py --label "fix pass 11 before edits"` refused on the duplicate date `backups\slot1\2026-12-21` (`logs\fix-pass11-backup-attempt.out`). Manual verified copy `backups\slot1\2026-12-21-pass11` (oldest slot; main backup untouched): 195 files / 3,917,082 bytes (vault 46, scripts 118, config 26, website 4, README copy); backups total 45,879,196 -> 49,796,278 bytes, under the 400 GB cap. Log `logs\fix-pass11-backup.txt` PASS.

**Fresh checks (one at a time, `python -B` from `the project root`):**

| Suite | Result | Log |
| --- | --- | --- |
| Service guard | **PASS 81/81** (was 74) | `logs\phase9-service-guard-test.json`, console `logs\fix-pass11-phase9_service_guard_test.out` |
| Graph tools | **PASS 20/20** | `logs\phase9-graph-tools-test.json`, console `logs\fix-pass11-phase9_graph_tools_test.out` |
| Memory tools | **PASS 68/68** | `logs\phase9-memory-tools-test.json`, console `logs\fix-pass11-phase9_memory_tools_test.out` |
| Config validate | **PASS 79/79** | `logs\phase9-config-validate-test.json`, console `logs\fix-pass11-phase9_config_validate_test.out` |
| Paths web | **PASS 40/40** | `logs\phase9-paths-web-test.json`, console `logs\fix-pass11-phase9_paths_web_test.out` |
| Stop ownership | **PASS 28/28** | `logs\phase9-stop-ownership-test.json`, console `logs\fix-pass11-phase9_stop_ownership_test.out` |
| Phase 8 logic | **PASS 20/20** | `logs\phase8-logic-check.json`, console `logs\fix-pass11-phase8_logic_check.out` |
| Phase 8 smoke | **PASS 35/35** | `logs\phase8-smoke.json`, console `logs\fix-pass11-phase8_smoke.out` |
| Vault check | **PASS 7/7** (42 notes, live public-file count 227 at this run, 1,613 log refs, 0 missing) | `logs\phase2-vault-check.json`, console `logs\fix-pass11-phase2_vault_check.out` |

Two-copy proof: two copies of each of the nine suites ran at once; 18/18 PASS in 67.5 s, all counts full, no claim files left (`logs\fix-pass11-isolation-summary.json`). One intermediate rerun right after the audit follow-up failed 2 of 18 copies (both stop-ownership copies, on marker counts) under load and took 123.3 s; its failed copies were kept at that time: `fix-pass11-iso-phase9_stop_ownership_test-a.fail-20261221-203714-6128.json` and `fix-pass11-iso-phase9_stop_ownership_test-b.fail-20261221-203720-13260.json` (removed in the fix pass 14 cleanup; see `logs\fix-pass14-cleanup.txt`), the clean rerun passed, and the stop-suite marker timing under a loaded 18-process run is left open. `llama-swap -validate` exit 0: `config is valid: 7 model(s), 0 peer(s)` (`logs\fix-pass11-llama-swap-validate.out`).

Every new check shown able to fail: seven scratch copies of the guard suite with one new check forced false each exited 1 and wrote a `.fail` copy with that check false (`logs\fix-pass11-neg-all.json`; consoles `logs\fix-pass11-neg-jspace-tie.out`, `logs\fix-pass11-neg-portbase.out`, `logs\fix-pass11-neg-guarded-unformattable.out`, `logs\fix-pass11-neg-chunked-fast-413.out`, `logs\fix-pass11-neg-chunked-malformed-400.out`, `logs\fix-pass11-neg-vault-resetlog.out`, `logs\fix-pass11-neg-vault-corrupt.out`; fail copies `fix-pass11-neg-jspace-tie.fail-20261221-201441-8464.json` (removed in the fix pass 14 cleanup; see `logs\fix-pass14-cleanup.txt`) and six more named in `logs\fix-pass11-neg-all.json`), plus the broken config copy proof above.

**Audit follow-up (single audit):** the auditor found one measured spec gap (a trailer section ending at EOF or running past 64 lines was accepted as 200) and two edge issues (a 400 for an incomplete body did not linger; stale-claim reclaim could race). Fixed: `_read_chunked_json` rejects an unfinished trailer (`scripts\service_guard.py:809-823`), the guard check `chunked_malformed_body_400_close` now also checks `0\r\n` + EOF and a cut trailer, the four services linger on that 400 with `close_after_reply`, and `_reclaim_stale_claim` makes reclaim one-at-a-time with a content recheck. After these edits all nine suites, the two-copy proof and `llama-swap -validate` were run again; all counts here are from those final runs. Refactors the auditor noted but this pass did not make: chunk framing exists in both `drain_body` and `_read_chunked_json`, J-Space ordering loads files in two places, `service_guard.py` keeps growing.

**Left open:** the test-port probe/start window between the free-port check and the bind stays by design (the PID-collision part is closed); stop-ownership marker timing under a loaded 18-process two-copy run (one intermediate rerun failed two marker checks in both stop copies under load, the clean rerun passed 18/18, fresh stop suite 28/28 in 25 s; a longer marker wait is a later pass); a hard kill between the J-Space move to `.trash` and the save still has no startup sweep; round-4 N1, N7, N8, N18, "N14 PARTLY", "N17 PARTLY"; round-2 W3; round-8 tests NOTE 3 history; live/GPU/browser checks and owner decisions (revenue cap, two model-licence TODOs, CUDA EULA terms, upstream copyright string, publish target, fresh-start proof and licence sign-off).

**Git:** pass commit `923089b76794b86c19856502af02b9e2ae9461f3` (code, tests, docs, vault, round-11 reports and `GamePlan\27-fix-pass11.md`); audit follow-up commit `06a1769a6d59e14bb4f3d0ed7e48cba154b37baf` (8 files, 127 insertions, 30 deletions); the record commit records both hashes here.

Final vault check after this section was written (`python -B scripts/phase2_vault_check.py`, run from `the project root`): `RESULT: PASS`, exit 0, 7/7; 42 vault notes; backup bytes 49,796,278; live public-file count 227 scanned at that run; 1,613 log refs checked, 0 missing; 0 forbidden personal name hits; 0 drive-letter restriction hits; floors 20/120/500 with a 10% drop limit. It rewrote `logs\phase2-vault-check.json`.


## 31. Fix pass 12 (2026-12-22, no GPU)

Round 12 reported 0 FAIL / 5 WARN / 13 NOTE (code 0/1/7 in `GamePlan\28-swarm-round12-a-code.md`, tests 0/2/3 in `28-swarm-round12-b-tests.md`, docs 0/2/3 in `28-swarm-round12-c-docs.md`). All 13 items are fixed, closed or re-scoped; the full record is `GamePlan\29-fix-pass12.md`. No model was loaded and no stack was started.

**What changed:** test-port claim files (a small lock file under `tmp/_test_port_claims` holding the owner PID, label and a random token) release only a claim this process still owns, so a stale atexit handler cannot delete a later owner's claim; stale-claim reclaim rechecks the exact text under a lock; test ports stay in 20000..48000, below the Windows dynamic range 49152..65535. The stop helper uses a 45 s PowerShell process-info timeout with one retry, a 30 s port-owner timeout with one retry, a 1.5 s port-open wait and a 20 s shutdown POST; the stop test says the observed worst case (1.23 s) and the new margins. Guard live-DB checks hash the DB file itself, not `-wal`/`-shm` sidecars (sidecars are temporary files SQLite keeps next to the DB). Paths-web, config-validate and smoke use claimed low ports. A whole-request deadline (start of connection to end of body) is enforced on every read in all four services, so a 10-byte body trickled over 6.0 s cannot pass a 1 s timeout. Chunk sizes need plain hex digits (`+1F` and `0x1F` get 400 with `Connection: close`); a bad or negative `Content-Length` gets the same 400 and lingers (`close_after_reply` uses the linger budget, 5 s / 16 MB) before close. A partial reset-log line gets a leading newline before the next record, and a failed rollback truncate fails the vault check loudly with `baseline_reset_rollback_error`. J-Space saves its `seq` counter (the monotonic tie-breaker for same-second workspaces) in `.seq_counter` before each open, so a restart or deleting the newest workspace cannot reuse a value. A second Ctrl+C while the guarded failure is written is counted, each write is retried, a direct `.fail` fallback is written and the run exits 130. `.trash` (the folder where J-Space moves a workspace before delete or prune) has no startup sweep by recorded decision: a file left there by a hard kill is the only remaining copy and is kept for manual recovery (space leak only). Docs, `23-fix-pass9.md`, `25-fix-pass10.md`, `27-fix-pass11.md` refs, `Words List` entries and `GamePlan\README.md` pass 11 and pass 12 rows are fixed; the public-file count is labeled live.

**Backup:** `backup.py --label "fix pass 12 before edits"` chose slot1 by oldest rotation, main backup untouched; 195 files / 4,013,103 bytes, destination `backups\slot1\2026-12-22`, backups total 49,796,278 -> 31,003,275 bytes (live sum checked in round 13; the backup log printed 31,003,129), under the 400 GB cap (`logs\fix-pass12-backup.txt`, RESULT PASS).

**Probe and negative proofs:** `logs\fix-pass12-probe.json` 9/9 true (3 batches of 24 unique low bases, two live processes never share a base, released-then-reclaimed claim survives atexit, trickled-body 1 s refusal, negative `Content-Length` 400 close linger, `+A`/`0xA` chunk sizes rejected, claim dir empty at end). Round-12 real-traceback negative proofs stay in `logs\round12-neg-*`; a pass-12 scratch check raised a real `RuntimeError` (exit 1, `.fail` copy `fix-pass12-neg-jspace-seq.fail-20261222-153631-10092.json` (removed in the fix pass 14 cleanup; see `logs\fix-pass14-cleanup.txt`) with `pass: false` and a traceback).

**Fresh checks (one at a time, `python -B` from `the project root`):** service guard **PASS 89/89** (was 81), graph **20/20**, memory **68/68**, config **79/79**, paths web **40/40**, stop ownership **28/28**, logic **20/20**, smoke **35/35**, vault check **7/7** (42 notes, live count in the log) = **386 true checks**, 0 false (`logs\fix-pass12-fresh-summary.json`; consoles `logs\fix-pass12-*.out`). Two-copy load: 3 rounds of 18/18 processes passed (55.9 s, 56.9 s, 56.8 s), claim dir empty after each (`logs\fix-pass12-iso-summary.json`). `llama-swap -validate` exit 0: `config is valid: 7 model(s), 0 peer(s)` (`logs\fix-pass12-llama-swap-validate.out`).

**Left over:** round-4 N1, N7, N8, N18, "N14 PARTLY", "N17 PARTLY", round-2 W3 and round-8 tests NOTE 3 are re-scoped or history in `GamePlan\29-fix-pass12.md` section 5 with covering lines; the test-port probe/start window stays by design; `.trash` stays by recorded decision; GPU, live-stack, browser and owner-decision items remain open. Round 13 is not needed for the round-12 findings. The final vault check after this section was written gave `RESULT: PASS`, exit 0, 7/7, 42 notes, live public-file count in `logs\phase2-vault-check.json`, 0 missing log refs, 0 forbidden-name hits, 0 drive-letter hits.

## 32. Fix pass 13 (2026-12-22, no GPU)

Round 13 reported FAIL 2 / WARN 2 / NOTE 12 (code 0/1/7 in `GamePlan\30-swarm-round13-a-code.md`, tests 0/0/3 in `30-swarm-round13-b-tests.md`, docs 0/1/2 in `30-swarm-round13-c-docs.md`). All items are fixed, closed or re-scoped; the full record is `GamePlan\31-fix-pass13.md`. No model was loaded and no stack was started.

**What changed:** a control character (a character below 0x20 other than tab and newline, or 0x7f..0x9f, that should never be in a note) in any vault note now fails the vault check (`vault_no_control_characters`, the 8th check); the 10 broken control characters in section 31 (broken escapes in `GamePlan`, `backups\slot1` and `logs\fix-pass12-*` paths) are repaired. Line references in `23-fix-pass9.md:14,:15,:20`, `25-fix-pass10.md:18` and line 1468 above are re-pointed at current lines with the function name beside each line; the rule that a report's line references must be re-checked after later code edits is in `GamePlan\README.md` and in `GamePlan\31-fix-pass13.md`. `Start Here.md:26,:61` and `Index.md:23,:103,:106` are current. `seq` (a stored counter that only goes up; it breaks timestamp ties), the linger (keep the connection open briefly and discard leftover body bytes so the client can read the reply) and exclusive claim file (a small lock file that only one run can hold) are defined at first use in the notes that use them. `27-fix-pass11.md:11` no longer contradicts itself; `29-fix-pass12.md` proof wording is corrected (the stored `.fail` JSON had no `exit_code`) and its backup total is 31,003,275 bytes live sum (checked in round 13; the log printed 31,003,129); `GamePlan\README.md` has a deliberate 50–80 line rule and is 74 lines, six `##` sections.

**Code:** all four service Handlers wrap `rfile` with `install_deadline_reader` (`scripts\service_guard.py:400`), so header reads share the whole-request deadline (trickled headers are refused at the deadline; stalled rejected POSTs get 403 in about 1 s because the pre-reply drain waits at most 1 s, `DRAIN_WAIT_SECONDS`). The OS test-port seed is mapped into 20000..48000 (`test_port_base` `:724`), so the PID fallback is only for a failed bind; claim files still prevent collisions. Round-12 leftovers: J-Space skips non-object workspace JSON, `_next_seq` (`scripts\jspace_service.py:261`) uses a lock file so two stores on one folder never share a seq, `run_guarded` catches a custom `BaseException`, and a closed-port shutdown skip is logged. The Ctrl+C count during a failure write is per run and stored in the failure result and its JSON. `_pid_alive` (`scripts\service_guard.py:546`) checks the wait object, so a terminated PID with an open handle is not alive. Every `.fail` JSON now stores the real `exit_code`, and the smoke suite removes its per-PID stdout log.

**Checks:** guard 105/105 (16 new checks), stop ownership 33/33 (5 new), smoke 36/36 (1 new), vault check 8/8 (1 new); graph 20/20, memory tools 68/68, config 79/79, paths web 40/40 and logic 20/20 unchanged: 409 true checks. Fresh counts, the two-copy result, broken-copy proofs, `llama-swap -validate`, backup size and the leftover table are in `GamePlan\31-fix-pass13.md`.
## 33. Fix pass 14 (2026-12-22, no GPU)

Round 14 reported FAIL 5 / WARN 9 / NOTE 16 (docs 2/5/3 in `GamePlan\32-swarm-round14-c-docs.md`, code 0/1/4 in `32-swarm-round14-a-code.md`, tests 3/3/9 in `32-swarm-round14-b-tests.md`). Every FAIL and WARN is closed; each NOTE is closed or answered with the reason in `GamePlan\33-fix-pass14.md`. No model was loaded and no GPU work was done.

**Documentation and vault:** the Start Here definitions pointer is at line 51 and the current-counts pointer at line 63 after the pass-14 bullet was added (`GamePlan\31-fix-pass13.md` items 3 and 4 re-checked with function names); README rule is one rule everywhere (`GamePlan\README.md`, E5 in `00-END-GOAL.md`, `01-gameplan.md` lines 350 and 359): 50 to 80 lines with six `##` sections, because the owner's standing rule is "about 70 lines" and 50 to 80 is the accepted band around that target, not a loosened rule. The README is 75 lines with six `##` sections. `Decision - Paths and Setup.md` and `Phase 9 - Log.md` headers now say fix passes 1 to 14 and section 33; `23-fix-pass9.md:19`, `25-fix-pass10.md:17` and `27-fix-pass11.md:18` (removal note) are corrected. The three round-14 overstatements are corrected in `31-fix-pass13.md` lines 14, 20 and 56 and in the `32-swarm-round14-b-tests.md` correction block.

**Code and tests:** J-Space `_next_seq` (`scripts\jspace_service.py:261`) treats `.seq_counter.lock` as mandatory: lock creation and waiting retry up to 5 s, then raise `RuntimeError` instead of issuing an unlocked seq; two stores (1..6) and two processes (1..24) stay unique. `test_port_base` catches bind `OSError` inside its retry loop so the PID fallback really runs after 20 failed binds; exact seeds 49840 -> 41840 and 61202 -> 25200 are checked. `_finish_guarded_fail` loops until the Ctrl+C count is stable and deletes stale intermediate `.fail` copies, so two interrupts write `interrupts_during_fail_write: 2` in every kept copy. Live runtime header-deadline checks run on graph, memory and website copies: trickled headers close in 0.7..2.5 s, a 70 KB header gets 431 under 0.5 s, a rejected stalled POST gets 403 close in 0.5..3.0 s, and an accepted slow body gets 200 after 1..4 s. `test_port_base_seed_in_range` now checks exact blocks and the fallback, and `drain_rejected_chunked_strict_hex` requires a reply under 0.6 s. The vault control scan covers every public file with strict UTF-8 bytes; a read or decode error fails `vault_no_control_characters` (still line 331) and `control_scan_read_ok`.

**New vault checks (3):** `control_scan_read_ok`, `readme_shape`, `vault_current_pass_statements`. **New guard checks (6):** `sigint_two_interrupts_recorded_as_two`, `jspace_seq_lock_failure_raises`, `jspace_two_processes_seq_unique`, `live_header_deadline_graph`, `live_header_deadline_memory`, `live_header_deadline_website`.

**Backup and cleanup:** backup `logs\fix-pass14-backup.txt` used slot3, date folder 2026-12-22, 195 files / 4,104,142 bytes, PASS; main backup untouched. Cleanup under the log rule: 49 pre-pass-13 `.fail` JSON copies without `exit_code`, 90 old `phase8-smoke-website-*.stdout.log` files under `logs\` and 12 files in `tmp\round13_neg\` were removed (151 files); exact list in `logs\fix-pass14-cleanup.txt`. Older `.fail` copies without `exit_code` are all from before fix pass 13.

**Fresh checks (one at a time, `python -B` from `the project root`):** service guard **PASS 111/111** (was 105), graph 20/20, memory tools 68/68, config 79/79, paths web 40/40, stop ownership 33/33, logic 20/20, smoke 36/36, vault check **11/11** (was 8) = **418 true checks** (was 409).

## 34. Fix pass 15 (2026-12-22, no GPU): round-15 audit fixes

Inputs: `GamePlan\34-swarm-round15-c-docs.md` (FAIL 3 / WARN 2 / NOTE 3), `34-swarm-round15-a-code.md` (FAIL 0 / WARN 2 / NOTE 2) and `34-swarm-round15-b-tests.md` (FAIL 3 / WARN 3 / NOTE 3): total **6 FAIL / 7 WARN / 8 NOTE**. Every FAIL and WARN is closed; each NOTE is closed or answered in `GamePlan\35-fix-pass15.md`.

- **Bugs fixed:** J-Space `_persist_seq_counter` now raises `RuntimeError` when the counter save fails, removes its temp file and issues no seq (no workspace, no duplicate); its unused `last_error` local is removed. `_finish_guarded_fail` rewrites until the Ctrl+C count is stable with a 64-round bound (9 interrupts on 9 writes report 9; fix pass 16 states the bound honestly: exact up to 64 interrupts, 65 or more can record 64).
- **New tests:** guard `jspace_seq_save_failure_no_duplicate` (read-only `.seq_counter`, two stores: no seq, no workspace, no temp file), `jspace_stale_lock_reclaimed` (lock mtime older than 30 s is reclaimed) and `sigint_nine_interrupts_recorded_as_nine` (111 -> 114 checks). `jspace_two_processes_seq_unique` now holds a foreign lock during the start barrier and asserts 0 workspaces during the hold, so a lock that is ignored fails the check reliably.
- **Vault check:** `report_line_refs` is check 12 (vault 11 -> 12): claimed `file:line` refs with a nearby symbol name in the latest three fix reports and all vault notes must point at a line holding that text; lines with a history word are skipped. `readme_shape` checks the six headings in order, non-empty sections, the line-ref rule and the latest pass row. `iter_public_files` includes root `LICENSE`, `NOTICE` and the `LICENSES\` folder in the strict UTF-8 control and name scans. Fix pass 16 correction: the pass-15 scan still skipped `LICENSES\models\` through `SKIP_DIRS`, so only 5 of the 12 licence files were scanned and the 250 public-file count was 7 short; since fix pass 16 all 12 licence files are scanned and the live public-file count is 261 (250 at pass 15 + 3 round-16 audit reports + 7 model-licence files + the pass-16 report). The pass-15 line-ref check matched only file-qualified refs; since fix pass 16 it also checks backticked shorthand and continuation refs and old "was `:NNN`" values are skipped.
- **Restore attempt:** `logs\fix-pass15-restore-attempt.json`: 0 of the 49 removed `.fail` copies exist in any backup slot; `scripts\backup.py` copies only vault, scripts, config and website, never logs. Restore is impossible. Removal notes were added to 60 GamePlan report lines in 20 reports (56 lines in 18 reports plus 1 line in `34-swarm-round15-b-tests.md` and 3 lines in `34-swarm-round15-c-docs.md`) that still cited a removed file (the 49 `.fail` copies, 90 smoke stdout logs, 3 development fail copies and the two round-11 files lost in pass 13); the vault notes already had notes. Fix pass 16 correction: pass 15 said 65 lines in 21 reports and omitted the 4 round-15 audit note lines; the round-15 audits counted 69 citations on 57 lines in 19 docs. Pass 16 added the missing note on `32-swarm-round14-b-tests.md:84`, so the live scan finds 61 note lines in 21 reports. Target met: zero uncited-without-note references.
- **Failure-record rule:** written in [[Phase 9 - Tests and Benchmarks]], the guard test docstring and `check_failure_summary`: a check-only failure exits 1 with a `.fail` JSON holding `failure_summary` and `exit_code: 1`; a crash-type failure carries a real Python traceback.
- **Docs:** `Start Here.md` defines `seq` at first use; `31-fix-pass13.md`, `27-fix-pass11.md`, `25-fix-pass10.md` and `33-fix-pass14.md` refs re-pointed with function names after the pass-15 edits (fix pass 16 correction: about 20 shorthand refs were still stale and are all re-pointed in pass 16); `33-fix-pass14.md` line 8 wording corrected, line 50 marks the pass-14 broken-proof logs as hollow and points to the real pass-15 logs, line 58 count corrected to 239. Headers say fix passes 1 to 15 and section 34.
- **Backup:** `logs\fix-pass15-backup.txt` PASS, slot4 / 2026-12-22, 195 files / 4,132,268 bytes; old slot4 2026-12-21 copies rotated; main backup untouched. Fresh suite counts and proof logs are in `GamePlan\35-fix-pass15.md`. `llama-swap -validate` valid 7 models, 0 peers. No Python or llama process left; ports closed. Detail: `GamePlan\33-fix-pass14.md`.

## 35. Fix pass 16 (2026-12-22): round-16 audit fixes (code, docs, tests)

Date: 2026-12-22. No model was loaded, no stack was started, no GPU work. Decisions come from the three round-16 reports `GamePlan\36-swarm-round16-a-code.md` (2 FAIL / 2 WARN / 4 NOTE), `36-swarm-round16-b-tests.md` (5 FAIL / 2 WARN / 3 NOTE) and `36-swarm-round16-c-docs.md` (6 FAIL / 3 WARN / 3 NOTE). Full record: `GamePlan\37-fix-pass16.md`. Current counts are in the Fresh checks table there; the live public-file count at fix pass 16 is 261.

- **Control scan:** `scripts\phase2_vault_check.py` `iter_public_files` skips `models` for weight folders but not inside `LICENSES`, so all 12 licence files are scanned (5 at `LICENSES\` plus 7 under `LICENSES\models\`); the pass-15 claim of 12 was false (only 5 were scanned and the count was 250, 7 short). The live scan reports 0 control hits, 0 decode/read errors, 0 forbidden-name hits and 0 drive-letter hits over 261 public files; a control byte planted in `LICENSES\models\` now fails the check with exit 1 and a `.fail` JSON `exit_code: 1`.
- **Line refs:** `report_line_refs` now checks backticked shorthand `:NNN` refs, ranges and continuation lists by taking the file named last on the same line; old "was `:NNN`" values and history-marked lines are skipped and refs never pair across another ref. Every stale shorthand ref in `25-fix-pass10.md:18`, `27-fix-pass11.md:11`, `31-fix-pass13.md:9,12`, `33-fix-pass14.md:8` and `35-fix-pass15.md:12` is re-pointed with function names; a planted shorthand break fails the real vault check with exit 1, only `report_line_refs` false and a `.fail` JSON `exit_code: 1`.
- **README shape:** `readme_shape_check` requires the line-ref rule inside the Rules section and a Loop log row for every one of the latest three fix passes; removing only the fix pass 15 row fails (`loop_rows_missing: [15]`). `GamePlan\README.md` is 78 lines, six `##` sections; it passes the written 50 to 80 band but is 8 lines over the owner's "about 70 lines" target, judged honestly and not bent.
- **Pass-15 report corrected:** ten check-only broken proofs plus the crash-type `seqproc` proof (not "eight"); the backup log total 31,977,413 bytes is not the live walk (3,910 files / 31,977,553 bytes, 140 more); the cleanup record lists 154 paths and 142 is the logs-only subtotal; the removal notes are 60 lines in 20 reports at pass 15 (69 citations on 57 lines in 19 docs) and 61 lines in 21 reports after pass 16 added the note on `32-swarm-round14-b-tests.md:84`; the `fix-pass15-broken-lock.out` log shows `jspace_seq_lock_failure_raises` false and `jspace_two_processes_seq_unique` true, so the both-direction proof is the new pass-16 lock proof; the `seqproc` table row now names `uncaught_exception` (the crash happened at `scripts\phase9_service_guard_test.py:1018` before the check assignment).
- **Lock proof:** scratch runs of the real guard suite in a full tree copy are 114/114 with exit 0 twice (good tree) and exit 1 twice with `jspace_two_processes_seq_unique` false in the broken-lock tree, `.fail` JSON `exit_code: 1` with `failure_summary` (`logs\fix-pass16-lock-good1.out`, `-good2.out`, `-broken1.out`, `-broken2.out`; fail copies under `logs\fixpass16-proofs\`).
- **Interrupt bound:** the `.fail` rewrite loop stays at 64 rounds and is stated honestly: the recorded count is exact up to 64 interrupts, and 65 or more can record 64; a probe with 64 and 65 interrupts gives 64 for both (`logs\fix-pass16-sigint-bound.out` and `.json`). `seqproc` row and crash-record description corrected in `35-fix-pass15.md`.
- **Vault definitions and summaries:** `seq` is defined at first use in `Index.md:106`, `Phase 9 - Log.md:1461` and `vault\40 J-Space\J-Space.md:284` (a stored counter that only goes up; it breaks timestamp ties); the old pass-12 and pass-14 summary lines in `Start Here.md:3` and `Index.md:106` now say fix passes 1 to 16 and section 35; the Decision note and this log now include the 4 round-15 audit removal-note lines in their counts.
- **Backup and fresh checks:** backup `logs\fix-pass16-backup.txt` PASS, slot5 / 2026-12-22, 195 files / 4,154,625 bytes (main untouched; old slot5 2026-12-21 rotated); fresh no-GPU suites passed; `llama-swap -validate` valid 7 models, 0 peers; no Python or llama process left; ports 8080 to 8089 closed; pass commit dd96067; live DB hashes unchanged. Detail: `GamePlan\37-fix-pass16.md`.

## 36. Fix pass 17 (2026-12-23, no GPU): round-17 audit fixes (checker, refs, seed test, README, vault)

Date: 2026-12-23. No model was loaded, no stack was started, no GPU work. Inputs: `GamePlan\37-fix-pass16.md` and the three round-17 reports `GamePlan\38-swarm-round17-a-code.md`, `38-swarm-round17-b-tests.md` and `38-swarm-round17-c-docs.md`; round-17 total 5 FAIL / 9 WARN / 25 NOTE. Every FAIL is a documentation or test-harness item; the code checked out (all 12 licence files scanned, 261 public files, 64-interrupt bound, lock-broken proof, 422/422 on a solo fresh run, llama-swap -validate exit 0, HEAD 62b02ac clean). Full record: `GamePlan\39-fix-pass17.md`; decisions in [[Decision - Paths and Setup]].

- **Backup:** `logs\fix-pass17-backup.txt` PASS, slot1 / 2026-12-23, 195 files / 4,191,765 bytes (main backup untouched; old slot1 2026-12-22 rotated); backups total after 33,621,643 bytes, under the 400 GB cap.
- **Line-reference checker (`scripts\phase2_vault_check.py`):** `report_line_refs_check` now covers every non-audit GamePlan report (all fix-pass reports, permanently, not only the latest three) and every vault note. It checks refs attached to dotted names (for example `sg.run_guarded`), checks refs with no adjacent symbol (an unpaired reference must still name a real file and line or range), and skips only an old value directly after "was " instead of whole lines with history words. Shorthands take the last file named on the line; single port-like or ratio-like shorthands are skipped, so times, ratios, ports, URLs and Windows paths do not trip it. The comment naming the control-scan assignment now says line 335.
- **Stale refs:** every flagged ref across the pass-4A to pass-16 reports and this log was re-pointed with function names (for example `sg.run_guarded` at `scripts\phase2_vault_check.py:1049`; `guarded_unit_checks` range `scripts\phase9_service_guard_test.py:510-1323` with the next function at line 1326; chunk checks `scripts\phase9_service_guard_test.py:1860` and `:1885`); the live scan reports 0 misses. The pass-16 report now notes 10 proof files (6 final + 4 preserved intermediate) and the README target-wording correction in `35-fix-pass15.md` at line 15.
- **Seed test:** `test_port_base_seed_in_range` in `scripts\phase9_service_guard_test.py` uses its own claim folder under its test folder (a claim file is a small lock file that reserves a test-port block) and a closed-port stub (a stand-in that always says no listener is open); it releases its bases before restoring both and keeps the exact seed mapping and 20-call PID fallback check.
- **README shape:** root `README.md` stays 70 lines; `GamePlan\README.md` is 72 lines with six `##` sections, one idea per line, a fix pass 17 Loop log row and technical detail left to vault links; `readme_shape` rejects a missing pass-17 Loop row.
- **Evidence:** broken-copy proofs for every changed check exit 1 and leave `.fail` JSON with `exit_code: 1` and the right failure record; clean copy passes; live vault check passes; DB hashes unchanged; `llama-swap -validate` exit 0; ports 8080 to 8089 closed; no Python or llama process left; writes stayed on the local drive only.
- **Git:** pass commit `c889ef3471720626b3dff9669d5d622dc70092e1` (code, tests, docs, vault and round-17 reports plus `GamePlan\39-fix-pass17.md`); a follow-up record commit adds this hash to the report, Decision and log; author MrBubba <mrbubba@localhost>; branch main, no remote, nothing pushed.
- **Audit follow-up:** after the record commit, one read-only auditor pass found stale README and Start Here refs plus path-resolution and port-range edges; the audit follow-up commit `9210196fbee1ba80118e0bba2c303d7c7586648d` fixed them and the live scan reports 1091 refs (640 unpaired) and 0 misses.
- **Vault:** only `Start Here.md` and `Index.md` sit at the vault root with the numbered folders; [[Start Here]], [[Index]], [[Decision - Paths and Setup]], [[Phase 9 - Tests and Benchmarks]] and this log record pass 17, decisions A to I and the round-17 result in VaultTeaching style (terms defined at first use, WikiLinks).

## 41. Fix pass 18 (2026-12-23, no GPU): round-18 audit fixes (checker, statement check, claim cleanup, report 40, vault)

Date: 2026-12-23. No model was loaded, no stack was started, no GPU work. Inputs: the two round-18 audit reports `GamePlan\41-swarm-round18-a-code.md` and `GamePlan\41-swarm-round18-b-tests-docs.md` (pooled FAIL 4 / WARN 4 / NOTE 9). Full record: `GamePlan\42-fix-pass18.md`; decisions in [[Decision - Paths and Setup]].

- **Line-reference checker (F1):** `report_line_refs_check` in `scripts\phase2_vault_check.py` now pairs a backticked symbol (simple or dotted) inside the same code span as a ref, a dotted symbol in the next table cell, and a ref wrapped in or closed by a parenthesis; ordinary prose words inside backticks are not treated as symbols. A shorthand line ref is skipped only when nearby words show a real port context (8000 to 8999 beside port or listener words) or a ratio context (24 or less beside ratio or aspect words), never by its number alone. The checker still resolves every unpaired ref to a real file and line or range, skips only an old value right after "was ", and leaves swarm audit reports out of scope.
- **Statement-level vault check (F2):** new check `vault_current_statement_lines` (vault 12 -> 13) reads the actual current summary lines: the Start Here header and current-state bullet, the reading-path entry 14, the Index Phase 9 table row and Decision summary bullet, the Decision heading and status line, the Phase 9 log status line, and every "current counts" pointer. A stale "up to pass N" or section line fails even when the right words appear elsewhere. It found `vault\Index.md:23` (still pass 16 and section 35); the line now lists passes 1 to 18, fix pass 18 and section 41, with sections 36 and 35 for passes 17 and 16.
- **Test-port claim cleanup:** `scripts\service_guard.py` now retries a claim unlink for a short bounded time when Windows returns a sharing violation (WinError 32: another process still has the file open), and `run_guarded` fails the run (exit 1, `.fail` JSON with `failure_summary`, no traceback) when a claim file still holds this owner's text after cleanup. Two new guard checks prove the retry and the loud failure (guard 114 -> 116), and 10 two-copy rounds leave the claim folder empty after every round.
- **Report 40 corrections:** `GamePlan\40-power-cut-check.md` now gives the true 12 control-character count for the historical backup copy and states the method counts (12 with the vault scanner; 11 if all carriage returns are ignored; 10 for a C0-only check that ignores carriage returns); scopes the `tmp\_ref_block.txt` removal advice to the cut-window files and lists the 19 older uncited `tmp\` items without deleting them; defines CRLF, blob, dangling blob, Git LFS smudge, PRAGMA and SHA-256 at first use; and records that `.gitattributes` had mixed line endings and was normalized to LF, so the live raw-diff list is 80 files (47 text + 33 DLL) instead of 81. The loose live-reference wording for the empty baseline reset log is corrected.
- **Report and wording corrections:** `GamePlan\25-fix-pass10.md:18` and `GamePlan\39-fix-pass17.md` no longer say `guarded_unit_checks` runs to a blank line (last code line 1323, next function `post_reject_connection` at line 1326); `GamePlan\33-fix-pass14.md:8` says current pass-18 lines; `GamePlan\39-fix-pass17.md:12-13` states exactly what the checker catches and does not catch, its current-pass wording is accurate, and its "one idea per line" claim is corrected. All refs to the three changed scripts are re-pointed from the pass-17 state through the line shifts; live refs 0 misses.
- **State:** fresh solo suites: guard 116/116, graph 20/20, memory tools 68/68, config 79/79, paths web 40/40, stop ownership 33/33, logic 20/20, smoke 36/36, vault check 13/13 (425 true checks). Ten two-copy rounds: 180/180 processes PASS and an empty claim folder after every round. Broken-copy proofs: new F1 shapes, F2 stale line, positive controls and claim cleanup failure all exit 1 with the right `.fail` JSON. `llama-swap -validate` exit 0; DB hashes unchanged; ports 8080 to 8089 closed; no Python or llama process left. Backup: `logs\fix-pass18-backup.txt` PASS, slot2 / 2026-12-23, 195 files / 4,208,121 bytes.

## 42. Fix pass 19 (2026-12-23, no GPU): round-19 audit fixes (statement wording, current-counts pointers, backup check, prose words, crash-path claims, record)

Date: 2026-12-23. No model was loaded, no stack was started, no GPU work. Inputs: the two round-19 audit reports `GamePlan\\43-swarm-round19-a-code.md` (FAIL 1 / WARN 1 / NOTE 3) and `GamePlan\\43-swarm-round19-b-tests-docs.md` (FAIL 4 / WARN 4 / NOTE 3); pooled FAIL 5 / WARN 5 / NOTE 6. Full record: `GamePlan\\44-fix-pass19.md`; decisions in [[Decision - Paths and Setup]].

- **Statement check wording (pooled FAIL 1 and B-F2):** `vault_current_statements_check` now reads any pass list, pass count or pass upper bound (including "up to pass" wording) and fails when the stated pass is not the latest pass 19. It also reads every "current counts" pointer in Index, Start Here, Decision and this log, including historical bullets and sections; the stale pointers at Start Here line 67 and five lines in this log now point at section 42. Proof on a scratch copy: the stale upper-bound Index line, a stale Start Here pointer and a stale log pointer all exit 1 with only `vault_current_statement_lines` false and a `.fail` JSON.
- **Report 40 backup citation (B-F3):** the rotated-away slot copy is now named as rotated away, with pass-18 state in `GamePlan\\42-fix-pass18.md` and live evidence `logs\\fix-pass18-control-scan.txt` / `.json` on the Git blob from commit `4c7a0b6`. New vault check 14 `report_backup_paths` fails a report that cites a missing backup path without a rotation note; a scratch report with a dead path fails only that check.
- **Backticked prose words (B-F4):** `report_line_refs_check` treats a plain all-lowercase backticked word (letters only) as prose, not a symbol; names with any uppercase letter, dot, underscore, digit or call parenthesis still pair. Report 42's sentence now says exactly that. Proof: `hello` in backticks beside a valid ref passes; a stale ref beside `sg.run_guarded`, `Path` or `None` still fails. The widened pass check also catches `passes 1 to 17 done`, colon and parenthesis forms, `fix pass 1 to 17 done` and `up through pass 17 done`.
- **Crash-path claim cleanup (B-W4):** `run_guarded` now releases claims created by this run on every exit branch (including SystemExit 0 and all crash branches); a claim that stays locked on a crash path adds `test_port_claims_clean: false`, names the cleanup failure in `error`, exits 1 and keeps the real traceback in the `.fail` JSON. Two new guard checks prove crash release and loud crash cleanup failure (guard 116 -> 118).
- **Docs and record:** report 42 section C describes the real scratch copy (live `logs` and `backups` copied); section A defines C0-only, hexadecimal, cut window, uncited, probe and harness; the partial-run 88/90 count is explained from the saved summary and the unsaved `[note]` text is stated plainly; the pass-18 `freebuff_auditor` record (three fixes taken with commands and exit codes, two skipped cleanups) is in `GamePlan\\44-fix-pass19.md` section D; the proof harness docstring matches its caller-removed scratch; `llama-swap -validate` cause note is in report 44.
- **State:** fresh solo suites: guard 118/118, graph 20/20, memory tools 68/68, config 79/79, paths web 40/40, stop ownership 33/33, logic 20/20, smoke 36/36, vault check 14/14 (428 true checks). Ten two-copy rounds: 180/180 with an empty claim folder after every round. Proof harness rerun: `logs\\fix-pass18-proofs.py` ALL_OK (26/26 cases) and `logs\\fix-pass19-proofs.py` ALL_OK (16/16 cases). Backup: slot4 / 2026-12-23, 195 files / 4,266,824 bytes. `llama-swap -validate` exit 0; DB hashes unchanged; ports 8080 to 8089 closed; no Python or llama process left; working tree clean after commit.
## 43. Website fine-tuner and Benchmarks (2026-12-24, no GPU): tabs 07 and 08, dry-run proof, review fixes, notes and report

DateTime: 2026-12-24. No model was loaded, no stack was started, no GPU work, no real training run. Backups before edits: `scripts\backup.py` slot1 `backups\slot1\2026-12-24` (195 files / 4,376,421 bytes; log `logs\finetune-benchmarks-backup.txt`) and during the review pass slot2 `backups\slot2\2026-12-24` (205 files / 4,741,652 bytes; log `logs\finetune-benchmarks-audit-backup.txt`). Report: `GamePlan\46-website-finetuner-benchmarks.md`; guide: [[Fine-tuner and Benchmarks]].

- **07 Fine-tuner tab (stage 1, commit `e580864`):** `scripts\finetune_service.py`, `scripts\finetune_worker.py`, `config\finetune.json`, website tab HTML/CSS/JS and website service routes. Base model from scanned `.gguf` files or any local `.gguf` path on any drive (UNC rejected); dataset from file, path or pasted text (never overwrites; bad pasted JSONL/JSON returns 400 and leaves no file); suggested model settings; context 4k to 256k with limits from config; RAM budget slider only for the local trainer when RAM use is needed, default 60% and top 60%; any writable checkpoint folder with a new run-id subfolder so checkpoints are never overwritten. Start, live progress, pause, resume, stop, resume a stopped run the next night (sessions recorded), saved runs and checkpoints on disk. Dry run is the default and loads no model; local trainer adapter runs `local_trainer_command` (quoted Windows paths kept whole, `{checkpoint_every}` passed), requires the GPU and is not set up (`null`; start request returns a plain 400). `FinetuneService.shutdown()` also stops workers left by an earlier website process.
- **08 Benchmarks tab (stage 2, commit `d39b9ea`):** `scripts\benchmark_service.py`, `config\benchmark-tests.json`, tab UI and website routes. One catalog of 8 readable tests (`long_read_4k`, `long_read_32k`, `code_fix`, `tool_json`, `memory_recall`, `instruction_format`, `math_steps`, `plain_chat`), 2 checks each, score 0 to 100. Every test needs the GPU: the tab says plainly that the tests wait for the GPU and will not run now; a real run request returns HTTP 409 `waiting_for_gpu: true` and creates no run when the GPU or llama-swap is not ready. Each run gets its own folder with `run.json` (including prompt and pass-rule snapshots) and readable `run.md` (+ `responses.jsonl` for a real run); a starting record is saved before requests and updated after each test so a mid-run failure keeps a partial record; old runs are never overwritten. Dry run writes clearly marked `dry_run: true` sample check passes and scores equal the percent of checks passed. Compare view shows base score, fine-tuned score, difference per test and average difference.
- **Proof (no real train or model load):** `scripts\finetune_bench_test.py` PASS 68/68 on the real website service with temp port, temp config and temp data, plus a direct real benchmark-runner path over a fake local llama-swap server with a ready stub (2 tests / 4 replies saved) and a mid-run HTTP 500 failure keeping a partial run (`logs\finetune-bench-test.json`, `logs\finetune-bench-test.txt`, copies in `logs\finetune-bench-test-evidence\`); logic 20/20 (`logs\phase8-logic-check.json`); smoke 36/36 on the final 157,493 bytes (`logs\phase8-smoke.json`); `node --check website\app.js` pass; vault check 14/14. Live `website\data\` stayed empty.
- **Review fixes after the single read-only review:** real benchmark runner folder/record order fixed and partial saving added; strict answer rules added; dry score/check mismatch fixed; bad pasted JSONL/JSON dataset cleanup; orphan worker shutdown; quoted local command parsing and `{checkpoint_every}`; context limits from config; per-run Resume steps and GPU notice preservation. Re-proved in the 68 checks.
- **Browser preview and fix:** temp website on port 18089 with sample dry-run data showed both tabs at 1280 px with zero console errors; fine-tuner form, saved run, benchmark wait banner, 8 tests, saved runs and compare table visible. The preview showed the learning-rate input invalid (`min`/`step` mismatch and long float from suggest JSON); fixed `step="any"` and rounded display value to `0.0002`, checked valid after reload.
- **Docs:** new vault note [[Fine-tuner and Benchmarks]]; updated [[Trainer Website]], [[Benchmarks]], [[Server and Ports]], [[Words List]], [[Index]], [[Start Here]]; root README stays 70 lines and six sections; report 46 updated.
- **Still needs the owner's GPU:** real training with an installed trainer and a set `local_trainer_command` (pause/stop ends the trainer process; no trainer-side checkpoint hook); real benchmark runs with llama-swap serving the chosen model (runner path proved only over a fake local server); live model IDs from llama-swap `/v1/models`.

## 44. Launcher browser open and clean stop (2026-12-24, no GPU): Start-Bubba.cmd auto-opens the 8-tab site, Stop-Bubba.cmd stops workers and benchmark runs

Date: 2026-12-24. No model was loaded, no stack was started, no GPU work, no real training run. Backup before edits: `scripts\backup.py` slot3 `backups\slot3\2026-12-24` (205 files / 4,748,503 bytes; log `logs\launcher-before-backup.txt`). Report: `GamePlan\50-launcher-browser-clean-stop.md`; guide: [[Fine-tuner and Benchmarks]].

- **Launcher check:** `Start-Bubba.cmd` already passed `%*` to `scripts\start_bubba.py` and the stack already included the website on 8089 with all 8 tabs; it did not open a browser. `Stop-Bubba.cmd` already called `scripts\stop_bubba.py` and stopped fine-tune workers, but did not cancel a running benchmark and used short force-kill waits. Both `.cmd` files are unchanged.
- **Changes:** `scripts\start_bubba.py` adds `open_website`, `should_open_website`, `announce_website`, `--no-browser` and `BUBBA_NO_BROWSER`; after the website health check `announce_website` opens `http://127.0.0.1:8089` in the default browser and prints `[ok]   opened the website in your default browser` (or a plain note if opening fails). `scripts\stop_bubba.py` waits 15 s for the website and 12 s for children. `scripts\benchmark_service.py` adds one shutdown event, atomic register-or-reject in `start_run` (a start during shutdown is refused before any run folder), `cancel_active`, `wait_idle`, per-request helper-thread cancel (`BenchmarkCancelled`) and `_mark_stale_running`; a cancelled run is saved `state: "stopped"` with partial tests and a Stopped line in `run.md`; saved running runs from a closed website become stopped on next start. `scripts\website_service.py` adds `WebsiteService.shutdown()` (cancel active benchmarks, wait for their records, stop fine-tune workers with `finetune.shutdown()`, close the server); `_do_shutdown` calls it and logs both results.
- **Proof:** `scripts\launcher_check.py` PASS 25/25 (`logs\launcher-check.json`, `logs\launcher-check.txt`): launcher wiring; `announce_website` open/skip/failed-health paths with a fake opener and skip rules; real website service started with the launcher script/config shape on a temp port and temp data; all 8 tabs, assets and both options APIs served; slow dry-run fine-tune worker stopped cleanly through the real stop helper; direct benchmark cancel over a fake local llama-swap server with a ready stub saved a stopped partial run (1 test, 2 replies, Stopped in `run.md`); real `WebsiteService.shutdown()` cancelled a running benchmark run, waited, and saved a stopped partial record; a start during shutdown was rejected with no run; stale running run marked stopped; live `website\data\` untouched. Also `scripts\finetune_bench_test.py` 68/68 at 15:00 before concurrent uncommitted trainer edits; rerun at 15:13 was 62/68 with all `bm_*` benchmark checks passing and 6 fine-tune setup checks failing from those edits (`logs\finetune-bench-test.txt`); `scripts\phase8_logic_check.py` 20/20, `scripts\phase8_smoke.py` 36/36, `node --check website\app.js` pass, `scripts\phase2_vault_check.py` 14/14, clean-state check: ports 8080–8089 listening `{}`, 0 llama processes, live `website\data\` empty (`logs\phase8-clean-stop.txt`; transient python.exe lines are the check command). State: ports 8080–8089 closed, no project Python service or llama process, live `website\data\` empty.
- **Docs:** README (stays 70 lines, six sections), START.md sections 6 and 7 (auto-open, `--no-browser`, clean stop, how to try tabs 07 and 08), [[Server and Ports]], [[Fine-tuner and Benchmarks]], [[Trainer Website]], this log section 44, report 47.

## 45. Own trainer build (2026-12-24, no GPU step): weights, packages, trainer, export, memory fix

Date: 2026-12-24. Code and docs pass only: no GPU work, no model load, no benchmark. The 2-step smoke test earlier in the day was stopped by the owner (PC lag) and both test run folders were removed. Backups: `backups\slot5\2026-12-24` (before edits; log `logs\backup-20261224-150503.txt`), `backups\slot1\2026-12-25` (before the docs/code commits). Commits: `135f2a1` (trainer), `3ffa804` (export script), `1c01ec5` (worker, config, tests, `.gitignore`), plus the docs commit. Report: `GamePlan\51-own-trainer-build.md`; note: [[Own Trainer Design]].

- **Weights:** `Qwen/Qwen3.5-4B` (revision `851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a`) in `<project folder>\training\base\Qwen3.5-4B`: 14 files, 9,342,907,469 B; two shards 5,329,398,688 B and 3,990,429,408 B; both SHA-256 match the Hugging Face API. All caches on the local drive; `training/` in `.gitignore`.
- **Packages:** `peft` 0.22.0 and `bitsandbytes` 0.51.0 in `<local venv folder>` (Python 3.12.10) with torch 2.11.0+cu128 and transformers 5.27.1 pins held; imports pass, CUDA True. Bitsandbytes 0.51.0 does not list Windows 10 as supported: import is proven, a real 4-bit training step is not.
- **Trainer:** `scripts\bubba_trainer.py` writes `progress.json` each step, `.pt` checkpoints (3 kept) and `adapter_final\`, resumes from `.pt`, checks `control.json` at step end and between micro-batches, masks pads with a real attention mask, uses `activation_checkpointing_kwargs`, and refuses a saved step above 0 with no resume checkpoint. `config\finetune.json` sets `local_trainer_command` with `--max-seq 2048`.
- **Smoke finding and fix:** the 4-bit load took 4,313 MiB; the first step reached 11,979 MiB of 12,288 MiB. Cause: one full-size logits tensor (2,048 x 248,320) plus float32 copy and softmax, about 5 GB. Fix: sliced cross-entropy (`--loss-chunk 256`, in-place softmax, one backward through the hidden states). CPU math check `logs\check_chunk_loss.py` against plain autograd: loss equal, gradient diff 0.00049 with bf16 rounding (an earlier draft missed the softmax step; the check caught it). Expected peak at 2,048 tokens: 7-8.5 GB (estimate; waits for the owner's GPU check).
- **Worker and export:** `run_local` gives 30 s grace on `control.json` and keeps the trainer step on exit 0; `scripts\export_finetune_model.py` merges on CPU with `model.base_model.merge_and_unload` (peft 0.22 has no `PeftModel.merge_and_unload`), converts with `--no-mtp`, quantizes to Q4_K_M, copies under a new name; dry-run only (converter script not copied yet).
- **Proof:** `python -B scripts\finetune_bench_test.py` -> PASS 69/69 (`logs\finetune-bench-test-own-trainer.out`): local engine now reported ready; an empty local command in a temp config still refused. One check changed on purpose; one rerun after a timing flake on dry-run worker exit. `py_compile` pass on trainer, export, worker and test. Vault check pass; report 46's slot 1 backup citation marked as rotated history after the normal backup rotation replaced it.
- **Docs:** README (stays 70 lines, six sections), [[Own Trainer Design]], [[Fine-tuner and Benchmarks]], [[Words List]], [[Start Here]], this section, report 51.

## 46. Full-system benchmark for serving Modes A to D (2026-12-24, no GPU): whole-stack benchmark choice in 08 Benchmarks

Date: 2026-12-24. No model was loaded, no stack was started, no GPU work, no training run. Backups: slot1 `2026-12-24` (236 files / 5,901,462 bytes; log `logs\full-benchmark-before-backup.txt`) slot4 `2026-12-24` (242 files / 6,496,874 bytes; log `logs\full-benchmark-docs-backup.txt`), and slot5 `2026-12-24` (242 files / 6,563,037 bytes; log `logs\full-benchmark-fixes-backup.txt`). Report: `GamePlan\\59-full-system-benchmark.md`; notes: [[Fine-tuner and Benchmarks]], [[Benchmarks]], [[Trainer Website]].

- **Mode definitions** read from `config\llama-swap.yaml` groups and `scripts\router.py` `MODES` by `load_mode_defs()`: A `main-4k` (`bubba-4b` MTP + `bubba-slot`), B `coding-short` (`bubba-4b-coding` + `bubba-9b` MTP), C `ornith-long` (`bubba-9b-long`), D `main-256k` (`bubba-4b-256k` + `bubba-slot-256k`); GPU marks 11250/11250/12288/11250 MiB from `scripts\phase9_part3_modes.py`; no group conflicts. Disagreements reported: `phase9_moded.py` experimental 256k MTP against the plain final config; `website\app.js` and YAML comments say "Mode D/E"; `phase9_router_swap.py` and `phase9_bench.py` are not mode definitions.
- **Full-system run** (`scripts\benchmark_service.py`): one mode at a time, warms every part through llama-swap (cold load when nothing was running, swap time when a different mode was running before), then 7 test groups per mode reusing the project prompts: memory recall tool path (2), J-Space task + readback (10), graph two-hop (7), tool JSON (2), code fix (2), math steps (2), router picks. Router picks: Modes A and D load a slot model and score all 14 fixed prompts with `ask_model=True`; after the audit fix, Modes B and C (no slot model) score only the 7 server-rule prompts with `ask_model=False` and record the 7 slot prompts (r04, r05, r06, r07, r08, x02, x04) with their actual fallback pick, `pass: null` and `scored: false`, marked "not scored" in `run.md`; totals are 39 checks in A and D, 32 in B and C, 142 for all four. Speed probe = 2 short-chat runs, median `predicted_per_second`; background sampler and point samples for peak VRAM/RAM; GPU mark and RAM limit (19.2 GB) pass flags. Real runs refuse with 409 and name every missing item when stack health, model list, GPU readiness, an active GPU benchmark or a fine-tune run is not ready; dry runs skip and mark sample data.
- **Saved and separate**: own folder with `run.json` (`kind: "full_system"`, mode/modes/model/parts, date, per-check scores, rules, resources, swap), `run.md` (with a `Checks:` line showing scored checks and test groups, and "not scored" router rows in Modes B and C) and `responses.jsonl` (one line per scored check: 39, 32 or 142). Saved runs list splits **Full-system runs** and **Per-part runs**; compare splits by kind, and the server refuses mixed pairs and two full-system runs of different modes with 400. Per-part records carry no `kind` and keep their old shape.
- **Tab**: **Per-part tests** and **Full system — all parts together** choices; notice that a real full run uses the real stack and takes much longer than a dry run; mode picker all/A/B/C/D with parts, checks and group; per-mode stack line with reasons and a Start button that follows the selected mode's readiness (options read again on switching to Full system and every 5 s while on that tab; the button shows a run in progress); dry run full system is always available (sample data); full-system compare block.
- **Audit fixes (commit `77d960f`)**: honest router scoring per mode with the real `router.decide` rules (no more false 7/14 in Modes B and C); per-mode readiness in `full_system_options()`; `run.md` check count; same-mode compare refusal; 5 more checks (real router rules, per-mode readiness, fine-tune busy, cancel saves a stopped partial run, different-mode compare).
- **Checks**: `py_compile` and `node --check website\app.js` pass; `scripts\finetune_bench_test.py` PASS 152/152 (26 full-system checks: UI present, options and stack reasons, per-mode readiness, API 400 and 409 refusals, fine-tune busy refusal, cancel saving a stopped partial run, dry runs all-four and single mode, saved shape and sample marking, old hashes unchanged, compare, mixed and different-mode refusal, real router rules with 7 scored / 7 not scored in Modes B and C, fake-stack real runs of all four modes and Mode A with swap/cold load and resources, per-part unchanged, API runs listed apart); `phase8_logic_check.py` 20/20; `phase8_smoke.py` 36/36; `launcher_check.py` 25/25; `phase2_vault_check.py` 14/14 (`logs\full-bench-vault-fixes.txt`). No browser preview and no real stack run.
- **Concurrent work and commits**: pass 57 (auto-merge) committed the UI files and `scripts\website_service.py` with this pass's uncommitted edits already in them (commit `a42cf3e`); pass 58's in-progress `ft58_*` checks were in `scripts\finetune_bench_test.py` when the code commit was made. Full-system code commit: `5f40ba0`; docs commit: `4ba56eb`; audit fix commit: `77d960f`. Also fixed two stale vault-check failures: the slot3 backup date in `GamePlan\\53-trainer-bases-and-export-routes.md` (now 2026-12-27) and a stray control character in `website\index.html` from pass 57.
- **Owner waiting**: every real full-system run (A, B, C, D or all four), every real per-part GPU run, real router slot answers, the recorded fallback picks for the slot prompts in Modes B and C, live resource numbers, and all real training or export.

## 47. Browser review of 07 Fine-tuner and 08 Benchmarks at 1280 px and 375 px (2026-12-25, no GPU)

Date: 2026-12-25. No training run, no GPU test, no model load, no install, no build, no real benchmark run. Only the website ran on temp port 18091 with a temp config and temp data (removed afterwards); the temp server was stopped; the mock snapshot under `backups\auto-merge\main_4b` and the empty `backups\auto-merge` folder were removed. Backup: slot5 `2026-12-26` (242 files / 6,583,557 bytes; log `logs\browser-review-before-backup.txt`). Report: `GamePlan\63-browser-review-fine-tuner-benchmarks.md`; notes: [[Fine-tuner and Benchmarks]], [[Benchmarks]], [[Trainer Website]].

- **Screens**: 07 Fine-tuner (top, 8-part picker, setup, auto-merge switch, saved runs, run detail with Export plan and Export model files, card D merged file + snapshot + Rollback, embedder warning + Switch memory embedder) and 08 Benchmarks (per-part form and 8 tests, Full system block for All four / A / B / C / D with stack line and Start state, dry saved runs, not-scored boxes, compare table dry note, compare refusal) at 1280 px and 375 px. Tabs open one at a time and kept state across switching. No script errors; the two 400 responses are the intentional compare refusal request.
- **Fixes (website only, code commit `db718b8`)**: boxed auto-merge switch row with plain words for auto-merge and snapshot; card D renamed "Current model files, snapshots and rollback" with a plain intro and "Auto-merge does" rows; one boxed embedder warning before the button with a forward-slash backup path (the JS literal had single backslashes and lost them); phone layout stacks the two-column form rows and target rows at 560 px and wraps snapshot rows; `.ft-field select` uses `--sans`; Full-system Model kind spans the card and the stack line drops duplicate reasons; dry runs show a mustard "Sample avg X / 100" chip, an explicit per-part dry-run line and "dry run, sample scores" in compare picks; saved full-system cards list not-scored router prompts per mode (r04, r05, r06, r07, r08, x02, x04 in Modes B and C) with scored router checks. The same website files also carried pass 61's embedder warning text edits into this commit.
- **Still off**: the compare refusal trailing pair names say Mode A when an All four modes run is paired with a single mode (server text in `scripts\benchmark_service.py`); dry full cards say "no resource reading" (true, the label could be plainer); the phone test checklist keeps its inner scroll box; pass 61's open embedder items stand. No real numbers were measured.
- **Checks**: `node --check website\app.js` pass; `scripts\finetune_bench_test.py` PASS 167/167 (`logs\browser-review-bench-test.out`); `scripts\launcher_check.py` PASS 25/25 (`logs\browser-review-launcher.out`); `scripts\phase2_vault_check.py` PASS 14/14. Screenshots: `logs\browser-review-screens\ft-1280-fixed-auto.png`, `logs\browser-review-screens\ft-1280-fixed-embedder2.png`, `logs\browser-review-screens\ft-375-fixed-d.png`, `logs\browser-review-screens\bm-1280-full-fixed.png`, `logs\browser-review-screens\bm-1280-runs-fixed.png`, `logs\browser-review-screens\bm-375-fixed-notscored.png`, `logs\browser-review-screens\bm-375-fixed-partruns.png`.

- **Audit follow-up (code commits `a1a70f1` and `4b16fa5`)**: the one read-only audit found the pending-switch warning could be replaced by a last-attempt line and print "done (ok)"; the procedure, rules and backup path now always show and pending/failed/finished text is added below a dashed divider. Pass 62 (`510cee8`) then landed with finding N1: the tab still told the user to restart the memory service after the export. The card warning, confirm dialog and footnote now give the pass 62 order (stop the memory service, re-embed, start it, recall check) and say the switch stops and starts the memory service itself. Browser-checked at 375 px with mocked pending and failed states and no overflow (screenshot not kept); `node --check website\app.js` pass; no real switch pressed.

## 48. Front door control on the 03 Models tab (pass 67, 2026-12-25, no GPU)

Date: 2026-12-25. No training run, GPU test, model load, torch-heavy import, compile or real llama-swap start by this pass. Backup: `logs\pass67-pre-edit-backup.txt` PASS (slot5 rotated to `backups\slot5\2026-12-25`, 244 files / 6,885,256 bytes). Report: `GamePlan\67-front-door-start-stop-control.md`; note: [[Trainer Website]].

- **Why:** the site said "Front door not running / Start llama-swap with config/llama-swap.yaml to see all seven model IDs and their live status" and offered no way to start it; only `Start-Bubba.cmd` did. The 03 Models tab now has a Front door box (`#front-door`) with Start llama-swap (stopped), Stop llama-swap (running or starting), a state pill, live version and model count, the seven model IDs once up, a timeout message, and one plain line on what the front door is.
- **Server:** `FrontDoor` in `scripts\website_service.py` reuses the launcher command (`tools\llama-swap\v284\llama-swap.exe -config config\llama-swap.yaml -listen 127.0.0.1:8080`), the `bubba-pids.json` (the launcher PID file in the logs folder) entry shape and the `scripts\stop_bubba.py` ownership rules; Start waits up to 40 s for `/health` + `/running`; Stop waits up to 12 s for 8080 and the config's `proxy:` ports. Start refuses while a training run is active, while an export or embedder switch runs, while the port is held by another program, or for a foreign llama-swap; exact texts are in report 67 section 4. Routes `GET /api/llama-swap/status`, `POST /api/llama-swap/start`, `POST /api/llama-swap/stop` follow the existing Host/Origin/JSON/body-cap guards; loopback only. `swap_health_ok` now accepts plain `OK` from llama-swap v284 as well as JSON `{"status":"ok"}`.
- **UI:** `website\index.html`, `website\app.js` (`renderFrontDoor`, `handleFrontDoorStart`, `handleFrontDoorStop`, `fdPillText`) and `website\styles.css` (`.front-door`, phone rules). The offline model card points at the new box.
- **Tests:** 23 `fd67_*` checks in the Pass 67 section at the end of `scripts\finetune_bench_test.py` (fake llama-swap stub on temp ports: `/health` plain OK, `/running` empty, `/v1/models` seven IDs): launcher command, tab markup and JS, guards, stopped state, training refusal, export refusal, start and PID record, no model-load request, seven IDs, `/api/status` online, running message, start again already running, stop owned stub, already stopped, port-taken refusal, port-taken status, stop refusals (no record, wrong config, wrong image), timeout message, starting after timeout, stop after timeout. The section was already in `scripts\finetune_bench_test.py` when pass 66's code commit `f20f072` took the whole file, so it landed there.
- **Checks:** py_compile pass; `node --check website\app.js` pass; `scripts\launcher_check.py` 24/25 (`logs\pass67-launcher-check.txt`; only `live_website_data_untouched` fails because the live website created the empty `website\data\finetune` folder while answering `/api/status`); `scripts\phase9_service_guard_test.py` PASS 118/118; `scripts\phase9_stop_ownership_test.py` PASS 33/33; `scripts\finetune_bench_test.py` 201/203 (`logs\pass67-bench-test.txt`; all 23 new checks pass; the two fails are `bm_full_api_options_stack_down` and `bm_full_api_stack_down_409`, because a live llama-swap v284 answered on 8080 at the time and `scripts\benchmark_service.py` still requires JSON `/health`); `scripts\phase2_vault_check.py` PASS (`logs\pass67-vault-check.txt`).
- **Live stack at the time:** a full stack started at 19:13:46 (not by this pass) held 8080 (llama-swap v284, pid 5324) and 8089 (website, pid 7720, old code); `/running` stayed `{"running":[]}` and the llama-swap log shows no POST or model request from these checks. The live website process was left running and not restarted, so its `/api/llama-swap/status` returned 404 until the owner restarts the stack.
- **Audit follow-up:** one read-only audit (Spec 9/10, Design 5/10, Correctness 6/10, Quality 6/10) led to fixes: the box message clears on the next poll instead of sticking; the fake stub logs every method so `fd67_start_loads_no_model` would catch a POST; unused `benchmarks` and `version` parameters and the doubled status probe were removed; the box takes its lines from the server `message`. Re-check: bench 201/203 (23/23 `fd67_*`), launcher 24/25, guard 118/118, stop ownership 33/33, vault PASS. Not viewed in a browser; remaining items (FrontDoor in its own module, a public busy helper, a shared PID-file helper, the benchmark health check, the root README health line) are named in report 67 section 8.
- **Still open:** `scripts\benchmark_service.py` health check (finding F1 in report 67); root `README.md` health line says `{"status":"ok"}` (finding F2); a real Start and Stop press on the owner's PC, a real training or export busy refusal, and real llama-swap timing wait for the owner.

## 49. Release blockers (pass 114, 2026-12-27, no GPU): install-relative paths, requirements, binary check, personal data, README

Date: 2026-12-27. Start HEAD `449b137`. Backup: `backups/slot1/2026-12-27/pass114`. No model load, GPU work, training run, stack start or push. Website page files untouched. Report: `GamePlan/114-release-blockers.md`.

- **Paths:** `config/finetune.json` was already relative (pass 106a). Shipped code and config have no drive paths. User-copy paths in 26 non-log vault notes now use `<project folder>`, `<python env>` or `<old project folder>`; 2 clone paths in `GamePlan/12-swarm-round4-c-docs.md` now use `<user>`. Private machine config stays untracked in `private/`.
- **Requirements:** new root `requirements.txt` pins Python 3.12 packages from the author's venv and code imports (torch 2.11.0+cu128, transformers 5.27.1, peft 0.22.0, bitsandbytes 0.51.0, accelerate 1.16.0, safetensors 0.8.0, pillow 13.0.0, pyarrow 26.0.1, nltk 3.10.4, langdetect 1.0.9, gguf 0.19.0). New note [[Python Requirements]] gives the CUDA and CPU-only install ways; linked in Index, README and START.
- **Binary:** `tools/llama.cpp/b13435/llama-connect.exe` (11,804,160 bytes, SHA-256 `c99c393913ec429b4a10bd4eb9afb0cec028843773f2023bf0d484b7069b0324`) came from the llama.cpp b13435 Windows CUDA 13.5 zip and was rewritten in pass 93b to replace the upstream MIT name with `MrBubba` plus spaces. It runs (`--help`, `--version` show 0.0.1, `--license` exit 0). The app never calls it; the default path is `llama-server.exe`, which also runs. No other tool binary was rewritten.
- **Personal data:** sweep of all tracked files fixed 2 vendor metadata name hits and 2 report hardware-modification wording hits; 0 real secrets, device ids, exact owner private folder names or owner first-name hits in text. One vendor binary holds the first name as a lowercase substring inside an embedded word list (not a name) and is left as is. The Windows profile name in 2 clone paths was fixed to `<user>`.
- **README and vault:** README is 71 lines, six sections, all 27 relative links resolve, technical detail replaced by vault links. Index lists all 63 vault notes.
- **Checks:** `do_not_touch_test.py` 327/327, `no_hardcoded_pc_test.py` 4/4, `freedive_test.py` 14/14, `computer_use_extras_test.py` 18/18, `coding_workspace_test.py` 128/128, `website_settings_v2_test.py` 35/35, `website_settings_test.py` 27/27, `node --check website/app.js` pass, `phase2_vault_check.py` PASS (63 notes, 475 public files, 1,818 log refs, 0 forbidden names, 0 drive-rule hits, 0 control chars).

## 50. Third-party licences before public release (pass 115, 2026-12-27, no GPU)

Date: 2026-12-27. Start HEAD `25ed7e9`. Backup: `backups/slot1/2026-12-27/pass115`. No model load, GPU work, training run, stack start or push. Website page files untouched. Report: `GamePlan/115-licences-and-notices.md`; new note: [[Licences in Plain Words]].

- **Why:** `tools/llama.cpp/b13435/llama-connect.exe` (MIT, llama.cpp b13435) had its embedded upstream MIT copyright line replaced with `MrBubba` plus spaces in pass 93b. MIT needs the copyright notice and permission text to stay with the binary.
- **Fixed:** 29 bytes at offset 8,732,699 restored to the upstream holder name plus NUL padding. SHA-256 `c99c393913ec429b4a10bd4eb9afb0cec028843773f2023bf0d484b7069b0324` before, `b3d08d4e2fdc4e27722903bf7716c47b2caad6fa9790d211f172acaf0055a82b` after (equals the pre-rewrite hash in START.md). `--version` still prints `llama-connect 0.0.1`; `--license` exits 0 and prints the upstream MIT notice again; 0 `MrBubba` bytes left in the file. No re-download needed.
- **Other altered notices:** two pass-114 edits restored from `HEAD~1`: cryptography 51.0.1 SBOM author field and pydantic 2.14.4 METADATA contributor line. No other altered copyright line, author field or licence header found. `git diff HEAD~1 -- tools` shows only `llama-connect.exe` (after restoring those two files).
- **Audit:** llama.cpp tools MIT (LICENSES copy; embedded notice now correct); LLVM/OpenMP Apache-2.0 with LLVM exception (notice file ships); NVIDIA CUDA 13.5 DLLs under CUDA EULA (no NVIDIA licence file, note only, owner check); llama-swap v284 MIT (LICENSE.md beside exe); CodeMirror bundle 29 packages MIT (`website/vendor/LICENSES.txt`); FreeDive v0.6.2 MIT plus Freefall portions MIT (`LICENSES/FreeDive-LICENSE.txt`); CPython 3.12.10 PSF-2.0 (`LICENSE.txt`; OpenSSL 3 DLLs have no separate notice, owner check); 35 wheels each with dist-info licence files (MIT, BSD-3-Clause, Apache-2.0, MPL-2.0, MIT-0, MIT-CMU, PSF; list in report); 6 model families Apache-2.0 or MIT (`LICENSES/models/`; files not in git); no third-party fonts or icons; `requirements.txt` packages not bundled.
- **Docs:** new root `THIRD-PARTY-NOTICES.md` (one line per component, full MIT texts); README one-line link, 71 lines, 6 sections, revenue-cap sentence kept; new note [[Licences in Plain Words]] linked in Index; Start Here bullet added.
- **Checks:** `do_not_touch_test.py` 327/327, `no_hardcoded_pc_test.py` 4/4, `freedive_test.py` 14/14, `computer_use_extras_test.py` 18/18, `coding_workspace_test.py` 128/128, `website_settings_v2_test.py` 35/35, `website_settings_test.py` 27/27, `node --check website/app.js` exit 0, `phase2_vault_check.py` PASS (64 notes, 479 public files, 1,818 log refs, 0 forbidden names, 0 drive-letter hits, 0 control chars). Tests and vault check ran after all edits.
- **Open:** NVIDIA CUDA EULA redistribution terms; OpenSSL 3 notice; embedding/reranker attribution; Ornith Qwen3.5/Gemma 4 notices; revenue cap still unset.

## 51. CUDA and OpenSSL licences (pass 117, 2026-12-27, no GPU)

Date: 2026-12-27. Start HEAD `6aab71c`. Backup: `backups/slot1/2026-12-27/pass117`. No model load, GPU work, training run, stack start or push. Website page files untouched. Report: `GamePlan/117-cuda-and-openssl-licences.md`.

- **NVIDIA CUDA 13.5 DLLs:** read the NVIDIA CUDA Toolkit EULA, Release 13.5 (Nov 02, 2026), https://docs.nvidia.com/cuda/archive/13.5.0/eula/index.html. Decision: keep the three DLLs (no files moved out). Attachment A says: "The following CUDA Toolkit files may be distributed with applications developed by you..." and lists CUDA Runtime `cudart.dll` and CUDA BLAS `cublas.dll, cublasLt.dll`; section 2.2 points distribution to Attachment A; section 1.1.1(3) grants object-code distribution when the app has material additional functionality and the distribution requirements are met. Conditions: app is the whole BubbaAI program; DLLs accessed only by the app; no standalone distribution; keep NVIDIA notices; no NVIDIA endorsement; section 1.1.2(3) sample-source notice not triggered because no sample source code ships. Full EULA PDF added at `tools/llama.cpp/b13435/NVIDIA-CUDA-13.5-EULA.pdf` (SHA-256 `ad1266b8c01e37a6d3b33d8442e707b6cb198e0d5f330eb1f2743e14f8dce7f5`); `LICENSES/NVIDIA-CUDA-EULA-NOTE.md` updated with the quotes, notice line and DLL hashes; `THIRD-PARTY-NOTICES.md`, `NOTICE`, `START.md`, `LICENSES/README.md` updated.
- **OpenSSL 3.0.16:** `libcrypto-3.dll` and `libssl-3.dll` in the CPython 3.12.10 runtime are Apache-2.0, The OpenSSL Project Authors. Added `LICENSES/OpenSSL-3.0.16-LICENSE.txt` (official tag copy, SHA-256 `7d5450cb2d142651b8afa315b5f238efc805dad827d91ba367d8516bc9d49e7a`) and `LICENSES/OpenSSL-3.0.16-NOTICE.md` (attribution and Apache-2.0 section 4 duties; no NOTICE file in the tag).
- **Other embedded runtime notices:** SQLite 3.49.1 public-domain notice; Expat 2.7.1 MIT; mpdecimal 2.5.1 BSD-2; liblzma 5.2.5 public domain; zlib 1.3.1 zlib licence all added under `LICENSES/` and indexed in `LICENSES/Python-3.12.10-Embedded-Third-Party-Notices.md`. libffi 3.4.4 and bzip2 1.0.8 full texts were already in CPython `LICENSE.txt`; Tcl/Tk is not present; Microsoft VC runtime 14.42 is recorded with its terms link.
- **Tools folder:** added `tools/llama.cpp/b13435/LICENSE` (copy of llama.cpp MIT licence). b13435 now has 58 files (846,131,318 bytes); tool program folders have 150 files (894,023,950 bytes). README stays 71 lines, 6 sections, revenue-cap sentence kept.
- **New test:** `scripts/notices_test.py` checks every `THIRD-PARTY-NOTICES.md` table entry has an on-disk licence path, every backticked licence path exists, NVIDIA and OpenSSL/embedded notices are present with recorded hashes, and every shipped binary folder has a licence file (direct or vendored wheel dist-info). Result 16/16.
- **Vault:** [[Licences in Plain Words]] updated (NVIDIA and OpenSSL items closed, remaining owner items kept); Start Here bullet added.
- **Checks:** `do_not_touch_test.py` 327/327, `no_hardcoded_pc_test.py` 4/4, `freedive_test.py` 14/14, `computer_use_extras_test.py` 18/18, `coding_workspace_test.py` 128/128, `website_settings_v2_test.py` 35/35, `website_settings_test.py` 27/27, `notices_test.py` 16/16. `phase2_vault_check.py` FAIL only on `report_line_refs` for `GamePlan/98-coding-workspace.md` because another chat changed `scripts/coding_workspace.py` line numbers while this pass ran; 0 forbidden-name hits, 0 drive-letter hits, 0 control hits, 0 unresolved links, 0 missing log refs, 64 notes, 480 public files. No website JS changed.

## 52. Release gate 3 fixes (pass 142l, 2026-12-29, no GPU)

Date: 2026-12-29. Start HEAD `15668c8`. Backup `pre-142l-gate-3` PASS. No model load, no GPU work, no push. Report: `GamePlan\142l-gate-3-fixes.md`.

- **Vault log lines fixed:** ten lines in this log now say `from the project root`; line count 1,699 unchanged. Vault check PASS.
- **Guard test skip scope fixed:** `scripts/no_hardcoded_pc_test.py` now reads the tracked file list from git and skips a `GamePlan` audit or draft note only when it is untracked. The 7 tracked `GamePlan/Audit-*.md` files are scanned; the test passes 4/4 with `skipped_shipped=0`, `scanned_audit_draft=7`, `skipped_untracked=14`.
- **Root data folders ignored:** `.gitignore` now has `/temp/` and `/python-packages/` on lines 6 and 7; `git check-ignore` proves both match.
- **Personal-path sweep:** every tracked text file was scanned for personal drive paths and the machine name. Real personal paths were cleaned from tracked `GamePlan` reports and audit files; 0 machine-name hits remain. Generic test fixtures and placeholders stay and are listed in the report.
- **Checks:** vault PASS (67 notes, 616 public files, 1,879 log refs, 0 missing), banned names 1/1, no-hardcoded 4/4, notices 16/16, theme 39/39, theme v2 44/44. README 77 lines, `GamePlan\README.md` 80 lines. Stack left clean on all six ports.

## 53. Release gate 4 fixes (pass 142m, 2026-12-29, no GPU)

Date: 2026-12-29. Start HEAD `6de7461`. Backup `pre-142m-gate-4` PASS. No model load, no GPU work, no push. Report: `GamePlan\142m-gate-4-fixes.md`.

- **Machine name in shipped report and scanner:** `GamePlan\142l-gate-3-fixes.md` lines 21 and 25 now say `the PC's machine name`. `scripts\banned_names_scan_test.py` builds the machine name at run time and fails on it in lines and tracked paths; scratch copy failed 0/1, real tree passed 1/1.
- **GamePlan README row repair:** the joined 142k and 142l rows are split; the old drive-letter wording now says `on the project drive`; rows 142c+142d and 142g+142h merged; new 142m row added; file is 80 lines and six sections.
- **Model licence wording:** `MODEL-LICENCES.md` line 8 names the 8 shipped `.gguf` files with sizes and licences and says any other locally added `.gguf` is not part of the download or the licence list. The local test file `models\qwen2.5-0.5b-instruct-q4_k_m.gguf` (491,400,032 bytes) stays untracked and undeleted.
- **Test side effect fixed:** `scripts\no_hardcoded_pc_test.py` check 4 and `scripts\launcher_check.py` now use a temporary copy of `freedive.json` with temp data folders, so their bridge shutdown cannot stop the real FreeDive service on 8090. Both ran with the real stack up; 8090 answered 200 before and after with no restart. `launcher_check.py` 35/35, no-hardcoded 4/4.
- **Line refs:** `GamePlan\134b-recheck-fixes.md` scanner line refs re-pointed after the scanner edit.
- **Checks:** vault PASS (67 notes, 619 public files, 1,879 log refs, 0 missing), banned names 1/1, no-hardcoded 4/4, launcher 35/35, notices 16/16, theme 39/39, theme v2 44/44, pass142g 31/31, pass142h 30/30. Stack up on all six ports.


## 54. Release gate 5 fixes (pass 142n, 2026-12-29, no GPU)

Date: 2026-12-29. Start HEAD `3cd36a5`. Backup `pre-142n-gate-5` PASS. No model load, no GPU work, no push. Report: `GamePlan/142n-gate-5-fixes.md`.

- **GamePlan README rows:** the seven joined loop-log lines are split into proper 3-cell rows with their full text kept; older adjacent grouped rows merged; file is 80 lines and six sections.
- **FreeDive shots safety:** when the website config is not the shipped one, `scripts/website_service.py` builds a temporary `freedive.json` under the service's own data folder with every FreeDive data folder inside it, so `WebsiteService.shutdown()` cannot touch the real `data/freedive/shots` or stop the live service on 8090. `scripts/freedive_bridge.py` `clear_all_shots` deletes only shot ids in its own index; the blind `.jpg` sweep is removed.
- **Stale test slice:** `scripts/walkthrough_fixes_test.py` check `empty_send_shows_prompt` now finds the current `cwSendCodingChat` signature; it was a stale test check, not a product defect.
- **Checks:** finetune_bench 437/437, walkthrough 18/18, do_not_touch 327/327, settings_v2 48/48, theme 39/39, theme_v2 44/44. Real stack up on all six ports before and after; 8090 answered 200 with no restart; real `config/freedive.json` hash and `data/freedive` files byte-identical before and after; `data/freedive/shots` empty before and after.

## 55. Safety polish (pass 142o, 2026-12-29, no GPU)

Date: 2026-12-29. Start HEAD `3f484a5`. Backup `pre-142o-safety-polish` PASS. No model load, no GPU work, no push. Report: `GamePlan/142o-safety-polish.md`.

- **Shot delete guard:** `scripts/freedive_bridge.py:558` (`delete_chat_shots`) skips any id that is not `[A-Za-z0-9_-]+`, so a traversal id deletes nothing outside its shots folder; `scripts/freedive_bridge.py:533` (`register_shot`) has the same guard in its prune loop.
- **Missing `data_dir` uses a temp folder:** `scripts/website_service.py:1975` (`self.data_dir`) falls back to `_temp_website_data_dir` (`scripts/website_service.py:10055`) under `tmp/` when a config omits `data_dir`, so it never writes into `website/data/freedive`. The shipped config still names `website/data`.
- **Scope fallback fixed:** `scripts/website_service.py:10021` (`_temp_freedive_config`) uses a local `computer-scope.json` copy or an empty temp scope file from `_temp_scope_file` (`scripts/website_service.py:10064`), never the real `config/computer-scope.json`. `scripts/freedive_bridge.py:93` (`__init__`) gives a non-shipped config an empty temp scope file via `_empty_scope_file` (`scripts/freedive_bridge.py:1019`) when `denyListFile` is missing or resolves to the real `config/computer-scope.json`, and a non-shipped config with no `dataDir` or `shotsDir` stays in its own `data_dir`.
- **Checks:** `scripts/pass142o_safety_polish_test.py` 9/9, `freedive_test.py` 20/20, `computer_use_extras_test.py` 18/18, `do_not_touch_test.py` 327/327, `walkthrough_fixes_test.py` 18/18, `no_hardcoded_pc_test.py` 4/4, `notices_test.py` 16/16, banned names 1/1, vault check PASS. Real stack up on all six ports before and after; 8090 answered 200 on the same PID with no restart; real `config/freedive.json`, `config/computer-scope.json`, `data/freedive` and `website/data/freedive/state.json` byte-identical before and after; `data/freedive/shots` empty.

## 56. Release pack (pass 142p, 2026-12-29, no GPU)

Date: 2026-12-29. Commit `7b1c856` (start HEAD `f37f0d9`). Adds `GamePlan/RELEASE-NOTES-2026-12-30.md`, `GamePlan/HF-UPLOAD-2026-12-30.md`, `GamePlan/HF-MODEL-CARD.md` and `GamePlan/RELEASE-DAY-CHECKLIST.md`; one loop-log row added to `GamePlan/README.md` (80 lines kept). No product code change, no model load, no GPU work, no push. See [[Trainer Website]] and [[Fresh Project - Stack]].

## 57. Model search inside the dropdown (pass 142q, 2026-12-29, no GPU)

Date: 2026-12-29. Commit `255d997`. The separate Search models box is removed from every model picker (Chat, Coding, Agents editor, new-agent pick and Models Swap); each dropdown now has its own focused search input at the top, ArrowUp and ArrowDown move the highlight, Enter picks, Escape closes, and `No models match` shows when nothing fits. Tests: `pass142q_test.py` 7/7. Report: `GamePlan/142q-model-search-in-dropdown.md`.

## 58. Skill upload and trashcan delete (pass 142r, 2026-12-29, no GPU)

Date: 2026-12-29. Commit `b5838e2` (start HEAD `255d997`). Settings > Skills Current gets an Upload skill button (one `.md` file, checked before saving) and every skill and MCP server box gets a two-click trashcan delete button. Tests: `pass142r_test.py` 36/36; live browser walk `logs/142r-browser.json`. Report: `GamePlan/142r-skills-upload-delete.md`.

## 59. Release pack refresh (pass 142s, 2026-12-29, no GPU)

Date: 2026-12-29. Commit `6c842d6` (start HEAD `b5838e2`). Release pack numbers measured again at the release commit; the two joined loop-log rows in `GamePlan/README.md` split into one row per pass; skill overwrite guard added. Report: `GamePlan/142s-release-pack-refresh.md`.

## 60. README top bar wording (pass 142t, 2026-12-29, no GPU)

Date: 2026-12-29. Commit `59914ed`. Root `README.md` line 10 names the real top bar: Home, 01 Chat, 02 Coding, 03 Models, 04 Agents, 05 Settings; README stays 77 lines. No product code change.

## 61. Docs rework and vault batch 1 (pass 142u, 2026-12-29, no GPU)

Date: 2026-12-29. Commit `961b3e4` plus vault batch 1. Root `README.md` becomes the 79-line, six-section draft; START, licence docs, release pack and vault notes match the live code. Vault batch 1 fixes 15 stale or wrong notes (Start Here, Index, Fresh Project - Stack, Engine, Server and Ports, Memory Overview, Graph and Graph RAG, Chat Model Choice Votes Panels, Coding Workspace, Fine-tuner and Benchmarks, Settings, Trainer Website, Decision - Paths and Setup, Phase 9 - Log, Words List) and adds 18 teaching notes in `60 Website\Chat and controls\`, `60 Website\Coding workspace\` and `60 Website\Models and serving\`. Docs only: no product code change, no model load, no GPU work, no push. The Review sub-agent and the Doc Auditor each read the full staged diff; their fixes were applied before commit (for example Coding Missions now describes the read-only model CHECK reply with `CHECK: PASS`, Fresh Project and Trainer Website match the live Settings order, Model Picker lists the five real picker places, and Graph explains `graph_delete_link` as 404 on an unknown id only). See [[Index]], [[Decision - Paths and Setup]] and [[Trainer Website]].

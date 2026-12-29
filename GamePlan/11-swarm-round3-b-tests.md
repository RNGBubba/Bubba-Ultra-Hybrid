# 11 — Swarm Audit B, Round 3: Tests and Evidence after Fix Pass 2

Date: 2026-12-21. Read-only audit. No model was loaded, no speed test ran, the stack was not started, no live DB was written. The only project file written is this note. The nine no-model test scripts were run because checking them is the audit job. All started services were stopped; no stack or test port was left open.

Scope: the fix pass 2 claims, the nine no-GPU suites, the vault and GamePlan numbers about them, the round 1 and round 2 status, and the ordered GPU functional pass.

## 1. Fresh test run (this audit)

I ran all nine scripts from `the project root` with `python -B`. Log timestamps of this run are 2026-12-20 21:07:47 to 21:08:12 (machine clock). Console output and JSON log match for every suite: same check count, all checks `true`, `pass: true`.

| Script | Console | JSON log checks | `pass` | Exit | Log |
| --- | --- | --- | --- | --- | --- |
| `phase9_service_guard_test.py` | `RESULT: PASS` | 38/38 true | true | 0 | `logs/phase9-service-guard-test.json` |
| `phase9_graph_tools_test.py` | `RESULT: PASS` | 16/16 true | true | 0 | `logs/phase9-graph-tools-test.json` |
| `phase9_memory_tools_test.py` | `RESULT: PASS` | 32/32 true | true | 0 | `logs/phase9-memory-tools-test.json` |
| `phase9_config_validate_test.py` | `RESULT: PASS` | 48/48 true | true | 0 | `logs/phase9-config-validate-test.json` |
| `phase9_paths_web_test.py` | `RESULT: PASS` | 24/24 true, `non_bool_checks: []` | true | 0 | `logs/phase9-paths-web-test.json` |
| `phase8_logic_check.py` | `RESULT: PASS` | 20/20 true | true | 0 | `logs/phase8-logic-check.json` + `.txt` |
| `phase8_smoke.py` | `SMOKE RESULT: PASS` | 33/33 true | true | 0 | `logs/phase8-smoke.json` + `.txt` |
| `phase9_stop_ownership_test.py` | `RESULT: PASS` | 11/11 true | true | 0 | `logs/phase9-stop-ownership-test.json` |
| `phase2_vault_check.py` | `RESULT: PASS` | 7/7 true | true | 0 | `logs/phase2-vault-check.json` |

Vault check details from the 21:08 fresh log: 41 vault notes, 1,169,491 bytes; 183 public files scanned; 519 log refs checked, 0 missing; 0 unresolved wikilinks; 0 forbidden-name hits; 0 drive-restriction hits.

A second run after this note was written (21:18) scanned 186 public files: the 183 earlier files plus this note and the two other round-3 notes (`GamePlan/11-swarm-round3-a-code.md`, `GamePlan/11-swarm-round3-c-docs.md`). It exited 1: 7 checks, `pass: false`, 0 forbidden-name hits, but **3 drive-restriction hits in `GamePlan/11-swarm-round3-c-docs.md` lines 11, 32 and 52**. This note has 0 hits. `logs/phase2-vault-check.json` now holds that failing run. See F4.

All nine claimed counts in the fix pass 2 report match the logs: guard 38/38, graph 16/16, memory 32/32, config 48/48, paths 24/24, logic 20/20, smoke 33/33, stop ownership 11/11, vault 7/7. The four wrong counts from round 2 are fixed in the current claims.

Live data after the run: `memory/memory.db` sha256 `6356f90ec758a688c2517d890c98c5faeead7e5a677e60c8c5d04613f1451eac`, `graph/graph.db` sha256 `03143c7154ba9a0fa6210d63bd706bcedb0fe2a8f14fab453d6662215347fdc3`, both `-wal` files 0 bytes (sha256 `e3b0c442…`), both `-shm` files sha256 `fd4c9fda…`. These match `logs/phase9-fixpass2-backup.txt` and the test logs. `config/llama-swap.yaml` is 5,730 bytes, mtime 2026-12-20 20:36:47.

## 2. Negative checks: does each suite fail when it should?

For each suite I made a temporary copy in the system temp folder (outside the project), changed one condition, and ran it. The copy kept the suite's own temp folder inside the project root where the script needs it; only the evidence output path was redirected. Result: every suite reports FAIL in its result line or check list. Two suites still exit 0 on failure (W1 below).

| Suite | Deliberately broken case | Failing check(s) | Result | Exit |
| --- | --- | --- | --- | --- |
| guard | Graph body `{}` gives a 400 on the allowed website-origin POST | `graph_website_origin_ok: False` | FAIL | 1 |
| graph tools | Update a missing note id | `update_note`, `update_note_readback` False | FAIL | 1 |
| memory tools | Stub embed returns a different vector | `update_fact_chunk_reembedded: False` | FAIL | 1 |
| config validate | Prompts file missing the `graph` auto-keyword list | `prompts_file_valid: False` | FAIL | 1 |
| paths web | Wrong expected root (`root + "_wrong"`) | `get_paths_has_root_and_labels: False` | FAIL | 1 |
| logic check | Remove one graph link from the fixture (1-hop path) | `graph_longest_is_two_hop: False` | FAIL | **0** |
| smoke | Valid model `bubba-4b` in the bad-model probe (503, not 400) | `bad_model_400: False` | FAIL | **0** |
| stop ownership | Correct-looking record with the wrong script path | `recorded_good_entry_allowed`, `recorded_good_entry_posts_shutdown`, `missing_entry_still_refused_after_checks` False | FAIL | 1 |
| vault check | Temp vault with `[[Missing Note]]` and `logs/no-such-file.txt` | `vault_wikilinks_resolve`, `vault_log_refs_exist` False | FAIL | 1 |
| vault check (error) | Root path that does not exist | `script_error: False`, `error` recorded, log still written | FAIL | 1 |

The guard 400 case proves the old "400 counts as pass" fault is gone. The wrong-root case proves the paths labels/root comparison is not vacuous. The vault error case proves the log is written even on an exception.

## 3. Round 2 items: status

| Round 2 ID | Status | Proof |
| --- | --- | --- |
| R1 guard count 28 vs 26 | **CLOSED** | Fresh log 38/38; `Start Here.md:46`, `Index.md:104`, `Decision - Paths and Setup.md` test table and `Phase 9 - Log.md` section 15 all say 38/38. |
| R2 memory count 21 vs 19 | **CLOSED** | Fresh log 32/32; docs say 32/32. |
| R3 smoke 33 vs 31 | **PARTLY CLOSED** | Fix-pass claim now matches the fresh 33/33 log, but Phase 8 notes still quote 31/31 and 85,611 B while citing `logs/phase8-smoke.json`, which now holds the 33-check, 94,022 B run. Old final 31-check log not kept. See F2. |
| R4 config count 17/16 vs 18 | **CLOSED** | Fresh log 48/48; docs say 48/48. One pass-1 row is not marked as corrected (W3). |
| R5 paths web truthy string | **CLOSED** | 24 real booleans, `non_bool_checks: []`, hardcoded label map, root and temp compared; broken-root copy fails. |
| R6 vault check had no log | **CLOSED** | `logs/phase2-vault-check.json` exists, 7/7, 41/183/519/0/0/0/0; error path still writes a log (tested). Self-exclusion issue in W2. |
| W1 guard 400 pass + DB hashes + log values | **PARTLY CLOSED** | Exact 403 on GET and POST, exact 200 for allowed website origin; `-wal`/`-shm` hashed and both hash maps written to the log; a 400 now fails. Still open: the test sends `st, _ = request(...)` and does not check the JSON body of the allowed 200 replies. |
| W2 memory HTTP edit/delete | **CLOSED** | `logs/phase9-memory-tools-test.json` 32/32: real `make_handler` HTTP server on temp DB, `/memory/update` and `/memory/delete` 200, DB/chunk/graph checks, missing fact 400; wrong-embed copy fails. |
| W3 search/recall after edit/delete, orphan rows | **OPEN** | No real-embed test. `scripts/memory_service.py` `delete_fact` still removes only facts, chunks and graph rows; `raw`, `episodes`, `summaries` rows and `entities.mentions` stay. `update_fact` changes facts/chunks/graph labels only. Listed as open in `Decision - Paths and Setup.md`. |
| W4 website prompts for edit/delete/add tools | **CLOSED** | `config/website-prompts.json` mentions `memory_update`, `memory_delete`, `graph_add_note`, `graph_add_link`, `graph_update_*`, `graph_delete_*`; `website_service.py` holds no prompt or test words; config test proves it. Model-driven use still open under G4. |
| W5 clean-stop ownership in all helpers | **PARTLY CLOSED** | New `stop_bubba.py` verifies PID, image, script/config and port owner before any POST/kill; `phase9_stop_ownership_test.py` 11/11 proves refusal against a foreign listener. Old helpers still kill by image name and exclude only their own PID: `phase9_clean_stop_part2b.py` (`taskkill /F /IM`, line 148), `phase9_clean_stop_mem_end.py` (same, line 141), `phase9_clean_stop_part2a.py`, `phase9_clean_stop_jspace_fix.py` (line 154). |
| W6 memory clamps and type checks | **CLOSED** | `bounded_int` clamps `k`/`candidate_k` to 1–50 and rejects bool/string/float; `save` rejects non-list `entities`/`triples` and bad triple items; 32/32 checks. No side effect on bad input. HTTP 400 status for these bad values is only proven by code path, not by a request (N1). |
| N1 backup slot2 observation | **CLOSED** | `backups/slot3/2026-12-21` exists: 168 files, 2,623,012 bytes, matching `logs/phase9-fixpass2-backup.txt`. |
| N2 live config has 0 the project drive text | **CLOSED / SUPERSEDED** | The old observation was true in pass 1. Fix pass 2 changed the generator to absolute quoted paths, so `config/llama-swap.yaml` now has 15 `the project root` path lines. The docs that still say 0 hits are now wrong (F3). |
| N3 live DB hashes unchanged | **CLOSED** | Current hashes match the fix pass 2 record and test logs, including `-wal` (empty) and `-shm` (`fd4c9fda…`). |
| N4 logs current and temp dirs gone | **CLOSED** at pass 2 | Logs 20:55–20:59 came after script edits 20:54–20:58. Temp dirs are not gone: five `_phase9_*` test folders remain under `tmp/` (N2). |

Round 2 totals: 12 CLOSED, 3 PARTLY CLOSED (R3, W1, W5), 1 OPEN (W3).

## 4. Round 1 items: status

| Round 1 ID | Status | Proof |
| --- | --- | --- |
| C1 quiet Modes A–D 4/4 | **OPEN** | Still quoted as **4/4 PASS** at `Benchmarks.md:454`, `:466`, `:1004`, `Start Here.md:3`, Phase 8 notes; no log exists. The "output overwritten" note is present but the pass is still quoted. |
| C2 Ornith XML detector and wording | **PARTLY CLOSED** | Detector fixed and unit-tested (`xml_detector_function_calls`, `xml_detector_tool_call`, `xml_detector_plain_text` in `logs/phase9-config-validate-test.json`); wording fixed in `Phase 9 - Log.md` and `Benchmarks.md`. `logs/phase9-preflight.json` mtime is still 2026-12-19 17:52; no live edge-prompt rerun. |
| C3 quiet plan 11:48 overwritten | **OPEN** | `Benchmarks.md:439` and `:468` still quote 1.712 / 5.989 / 4.459 / 0.147 s, peak 7757 MiB, marked overwritten; no log and not removed. |
| C4 cap4096 file not named | **OPEN** | `Benchmarks.md:259` still says "4096, 4096 and 8192 tokens" and does not name `logs/phase4-coding-task-cap4096.json`. |
| C5 Phase 5 two GPU fields | **OPEN** | `Benchmarks.md:277` still shows "1521 (before 626)" with no field name (`gpu_after_load` vs `loaded_gpu`). |
| G1 Mode B over 11250 MiB | **OPEN** | No rerun. `logs/phase9-part3-modes.json` still has Mode B 11356 MiB; `Benchmarks.md:929` keeps the FAIL. |
| G2 crash/restart persistence | **OPEN** | No test script or log added. |
| G3 graph/memory update/delete | **PARTLY CLOSED** | Graph tools 16/16 and memory HTTP routes 32/32 (embed stubbed). Real-embed edit/delete, search/recall after edit/delete and orphan rows still open (W3). |
| G4 model-driven graph add/link | **OPEN** | No model test. Also covers new graph/memory tools. |
| G5 RAM climb / Mode B RAM | **OPEN** | No soak test. |
| G6 live error paths | **OPEN** | Offline smoke only; no live service-down, swap-down or timeout test. |
| G7 real phones / other browsers / 320 px | **OPEN** | No browser log after the Folders tab and six-tab row were added. |
| G8 concurrency | **OPEN** | No new test. |
| G9 graph chats in Modes B/C/D | **OPEN** | No new test. |
| G10 website chat matrix per mode | **OPEN** | No new test. |
| G11 Ornith coding task on Mode B | **OPEN** | No new test. |
| G12 memory/graph near-capacity | **OPEN** | Limits exist in code (`graph_service.py`), no test; J-Space cap was already done. |
| G13 Ornith edge loop fallback | **OPEN** | No model rerun. |
| G14 concurrent/interrupted writes | **OPEN** | No test. |
| G15 optional 261k J-Space task | **OPEN** | Optional; not run. |

Round 1 totals: 0 CLOSED, 2 PARTLY CLOSED (C2, G3), 18 OPEN.

## 5. New findings in round 3

| ID | Severity | Finding and proof | Fix |
| --- | --- | --- | --- |
| F1 | **FAIL** | `Decision - Paths and Setup.md:25` says "stop ownership 9 (new)" in the Evidence counts row. `logs/phase9-stop-ownership-test.json` has 11 checks, and every other note says 11/11. | Change to 11 (the new suite has 11 checks). |
| F2 | **FAIL** | Phase 8 notes quote the offline smoke as 31/31 on 4 files / 85,611 B with five tabs, citing `logs/phase8-smoke.json`. That file now holds the 33-check run of 2026-12-20 20:55 and this audit's 21:08 rerun (33/33, 94,022 B: index 16,696, CSS 40,164, JS 36,657, favicon 505), and `website/index.html` has six tabs (`role="tab"` count 6). The old final 31-check log was overwritten; no dated copy exists (`phase8-smoke-tabs1.*` is the earlier 14:32 run). Same stale quotes: `Benchmarks.md:407,417,1004`, `Phase 8 - Website.md:49`, `Phase 8 - Log.md:198`, `Start Here.md:3,49`, `Index.md:100`. | Keep a dated copy of the old log and label it historical, or update the Phase 8 notes and summaries to the 33-check run, 94,022 B and six tabs. |
| F3 | **FAIL** | Docs say no active config hardcodes a drive and the grep check has "0 hits outside config/paths.json" (`Decision - Paths and Setup.md:9`; `Phase 9 - Log.md:781`). `config/llama-swap.yaml` (5,730 B) has 15 lines with `the project root` paths (llama-server, model, draft-model, Ornith), because fix pass 2 switched the generator to absolute quoted paths. | Reword: the generated `llama-swap.yaml` holds absolute paths resolved from `config/paths.json`; source files and hand-written configs hold none. |
| F4 | **FAIL** | The current `logs/phase2-vault-check.json` run (21:18) has `pass: false`, exit 1, `c_ban_hit_count: 3`, all three in `GamePlan/11-swarm-round3-c-docs.md` (lines 11, 32, 52). The other public files, including this note, have 0 hits. The public set is not clean while that note stands as written. | Reword the three lines in that note without the restricted phrase, then rerun `phase2_vault_check.py` and keep 0 hits. |
| W1 | **WARN** | `phase8_logic_check.py` and `phase8_smoke.py` print FAIL and write `pass: false` but exit 0. Broken-copy runs: logic `RESULT: FAIL`, exit 0; smoke `SMOKE RESULT: FAIL`, exit 0. Neither uses `bool(checks)` before `all()`, so an empty check map would pass. | Return 1 from `main()` and call `sys.exit(main())`; set `pass = bool(checks) and all(...)`. |
| W2 | **WARN** | `phase2_vault_check.py` skips itself (`SELF_PATH`), and its own source matches the drive-restriction patterns twice (line 9 docstring, line 199 rule 3). A copy run with the real script in scope reports `public_no_c_drive_ban: False` with hits at `scripts/phase2_vault_check.py:9` and `:199`; the 0-hit result and the 183-file count exclude the scanner. | Reword the docstring and pattern strings so the script does not match its own check, or include it and report the detector lines separately. |
| W3 | **WARN** | `Phase 9 - Log.md:797` says "Pass 1 numbers in section 14 are marked corrected". Not true for two pass-1 lines: the FAIL 3 row (`:780`) shows PASS 48/48 (the pass-1 log had 18 checks) with no correction note, and the pass-1 closing paragraph says `phase8_smoke.py PASS 33/33` (the pass-1 log had 31 checks) with no correction note. | Mark both as pass-2 counts, or restore the pass-1 numbers with a note. |
| N1 | **NOTE** | Memory clamp and wrong-type 400 status is tested only at manager level (`search_rejects_*`, `save_rejects_*` call `clamp_mgr.search`/`save`). No HTTP request sends bad `k`/`candidate_k`/`entities`/`triples` to prove the 400 status; the handler maps `ValueError` to 400 in code. | Add 4 HTTP requests to `phase9_memory_tools_test.py` on the in-process server and check status 400 and no side effect. |
| N2 | **NOTE** | Five suites leave test folders under `tmp/` after a run: `_phase9_guard_test`, `_phase9_graph_tools_test`, `_phase9_memory_tools_test`, `_phase9_config_validate_test`, `_phase9_paths_web_test`. They were present before and after this audit run. Round 2 N4 had said none were left. | Remove `TEST_DIR` in the `finally` block of each script. |
| N3 | **NOTE** | `phase9_stop_ownership_test.py` defines `foreign_bad` near the end and never uses it. | Delete the dead variable. |
| N4 | **NOTE** | `phase2_vault_check.py` check `private_and_baseresearch_excluded` requires `private/machine-rules.md` to exist. `private/` is in `.gitignore`, so on a clean checkout of the public project the check fails and the suite cannot reach 7/7. | Make the check conditional on `private/` existing, or use a public marker for the exclusion test. |
| N5 | **NOTE** | `phase8_smoke.py` calls `p.c.kill_all()` at start; `phase3_common.py:123-128` runs `taskkill /F /IM llama-server.exe` and `llama-swap.exe` by image name. Running the smoke test while a model stack is loaded stops that stack without asking. | Check for live stack ports and refuse, or document it as offline-only and stop by owned PID. |

## 6. Vault and GamePlan numbers about the suites

Checked against the nine fresh logs:

- `Start Here.md:46` and `Index.md:104`: guard 38/38, graph 16/16, memory 32/32, config 48/48, paths web 24/24, logic 20/20, smoke 33/33, stop ownership 11/11, vault check 7/7 — **all match**.
- `Decision - Paths and Setup.md` test results table: all nine counts match; **one mismatch** in the pass 2 table line 25 ("stop ownership 9") — see F1.
- `Phase 9 - Log.md` section 15: all counts and details match the fresh logs (41 vault notes, 183 public files, 519 log refs, zeros, stop ownership 11/11). Section 14 has two uncorrected pass-1 counts (W3).
- Vault check numbers in `Decision - Paths and Setup.md:53`: 41 vault notes, 0 unresolved wikilinks, 0 missing refs, 0 forbidden-name hits, 0 drive-restriction hits — match; mutable totals are left to the JSON log.
- Stale quotes outside the fix-pass claims: Phase 8 smoke 31/31 and 85,611 B against a log that now has 33/33 and 94,022 B (F2); drive hardcode claim contradicted by `config/llama-swap.yaml` (F3); quiet Modes 4/4 (C1), quiet plan 11:48 (C3), `cap4096` (C4) and the 1521 field name (C5) still open.
- `logs/phase9-fixpass2-backup.txt`: 168 files, 2,623,012 bytes, vault 45, scripts 93, config 25, website 4 files / 94,022 B — confirmed on disk in `backups/slot3/2026-12-21`.

## 7. Still untested; ordered GPU functional pass

The round 2 order (section 6 of `10-swarm-round2-b-tests.md`) is still the right shape: no-model fixes first, then one model set at a time with a clean stop between loads. Updates needed:

1. **No model** — fix F1, F2, F3 (doc counts, Phase 8 stale smoke quotes, drive-path wording); W3 (section 14 marks); W1 (exit codes); W2 and N4 (vault script wording and clean-checkout behaviour). Also finish the remaining no-model test gaps: W1 body checks in `phase9_service_guard_test.py`, N1 HTTP 400 checks in `phase9_memory_tools_test.py`, N2 temp cleanup.
2. **No model** — W5 remainder: give the old clean-stop helpers (`phase9_clean_stop_part2a.py`, `part2b.py`, `mem_end.py`, `jspace_fix.py`) the same ownership checks as `stop_bubba.py` or mark them retired; test a helper started by a parent Python process.
3. **No model** — Folders tab in a real browser: open tab 06, Browse, pick a folder, Save to a temp paths file, bad path and UNC errors, zero console errors; six-tab row at 320, 360, 375 and 1280 px with `scrollWidth <= innerWidth` (round 2 step 3).
4. **No model** — persistence and restart on temp copies: graph note + link, J-Space workspace, write → stop → restart → read back; kill mid-write and check SQLite integrity; graph limits 2000 notes / 8000 links; decide and test a memory near-capacity limit (G2, G12, G14).
5. **No model** — error paths with services down and a missing tool service through the website loop with llama-swap stopped; record status, error text and wait time (G6 no-model part).
6. **Launchers, no model load** — run `Start-Bubba.cmd`: the three tool services, website and llama-swap start, no model loaded; check `/health` on 8080, 8084, 8087, 8088, 8089 and that 8085/8086 stay closed; run `Stop-Bubba.cmd`, check all ports close and no llama process stays; keep both logs.
7. **Load Mode A** — (a) 50-turn RAM soak with per-process sampling (G5); (b) memory `update`/`delete` with the real embed model on a temp DB, `memory_search` after edit (new text found, old text not) and after delete (gone), and decide the orphan `raw`/`episodes`/`summaries`/`entities.mentions` question (W3, G3); (c) model-driven `memory_save`, `memory_update`, `memory_delete`, `memory_search` and `graph_add_note`/`graph_add_link`/`graph_update_*`/`graph_delete_*` on temp copies (G4); (d) stop a real recorded `llama-server.exe` memory child on 8085/8086 with `stop_bubba.py` (new; fix pass 2 only used a foreign listener); (e) website chat matrix plain/memory/graph/J-Space, 3 runs each; (f) kill one tool service mid-chat, kill llama-swap mid-chat, force a timeout, then recover (G6); (g) 3–5 concurrent tool chats from two sessions (G8); (h) memory write → stop → restart → recall on a temp DB (G2); (i) parallel save + search and kill during a write (G14).
8. **Load Mode B** — (a) quiet-desktop budget rerun, baseline and net VRAM against 11250 MiB and RAM 19.2 GB; decide mark or config change (G1, G5); (b) Ornith coding task, 3 runs thinking off + 1 thinking on, record passes/lines/time/flags (G11); (c) graph two-hop chat 3 runs on a temp graph copy (G9); (d) website chats in Mode B, including the pair reload time (G10).
9. **Load Mode C** — (a) graph two-hop chat 3 runs (G9); (b) website chat matrix in Mode C (G10); (c) Ornith #32348 edge prompt thinking off/on; rerun `phase9_preflight.py` and keep the log; confirm the fixed XML detector flags the text block and check the website tool-loop fallback (C2, G13).
10. **Load Mode D** — (a) graph two-hop chat 3 runs (G9); (b) website chat matrix in Mode D (G10); (c) optional J-Space multi-step task at 261k (G15).
11. **After all runs** — update the round 1 and round 2 status tables with the new logs; keep the Mode B FAIL and every kept failure visible; rerun the nine no-model suites and `phase2_vault_check.py` on the final docs (expect 186 public files at the time of this audit: 183 plus the three round-3 notes; fix F4 first and keep 0 hits).

## 8. Verdict

**NOT CLEAN** — new findings: **FAIL 4, WARN 3, NOTE 5** (F1–F4, W1–W3, N1–N5). The current vault check log is FAIL because of the concurrent c-docs round-3 note (F4).
Round 2: 12 CLOSED, 3 PARTLY CLOSED (R3, W1, W5), 1 OPEN (W3).
Round 1: 0 CLOSED, 2 PARTLY CLOSED (C2, G3), 18 OPEN.
All nine no-GPU suites pass their fresh run and match their logs; every deliberately broken copy reports a failure, but two suites still exit 0 on failure (W1).

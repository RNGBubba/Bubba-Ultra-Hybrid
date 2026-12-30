# 12 — Swarm Audit B, Round 4: Tests and Evidence

Vault batch 3 note (2026-12-30): `vault/60 Website/Trainer Website.md` was split into a hub plus archive in vault batch 2 (2026-12-29). The line references to it in this historical report no longer point at the quoted text and cannot be mapped with certainty; they are kept as history.

Date: 2026-12-21. Read-only audit. No model was loaded, no speed test ran, the stack was not started, no live DB was written. The only project file written is this note. I ran the nine no-GPU test scripts, deliberately broken copies in the system temp folder (evidence output redirected to temp), and the vault check with two temporary plants that were removed. All started processes were stopped; no port was left open; `tmp/` holds only the pre-existing `phase9-image-red-square.png`.

Machine log times below are 2026-12-20 (the PC clock); the vault date is 2026-12-21.

## 1. Fresh run of the nine no-GPU suites

I ran every script from `the project root` with `python -B`. Console output, JSON log and exit code match for all nine. The count quoted in the vault matches the log for all eight code suites. The vault-check count does not match (see section 2).

| Script | Console | JSON checks | `pass` | Exit | Log | Vault quote |
| --- | --- | --- | --- | --- | --- | --- |
| `scripts/phase9_service_guard_test.py` | `RESULT: PASS` | 39/39 true | true | 0 | `logs/phase9-service-guard-test.json` | 39/39 match |
| `scripts/phase9_graph_tools_test.py` | `RESULT: PASS` | 16/16 true | true | 0 | `logs/phase9-graph-tools-test.json` | 16/16 match |
| `scripts/phase9_memory_tools_test.py` | `RESULT: PASS` | 52/52 true | true | 0 | `logs/phase9-memory-tools-test.json` | 52/52 match |
| `scripts/phase9_config_validate_test.py` | `RESULT: PASS` | 61/61 true | true | 0 | `logs/phase9-config-validate-test.json` | 61/61 match |
| `scripts/phase9_paths_web_test.py` | `RESULT: PASS` | 30/30 true, `non_bool_checks: []` | true | 0 | `logs/phase9-paths-web-test.json` | 30/30 match |
| `scripts/phase9_stop_ownership_test.py` | `RESULT: PASS` | 16/16 true | true | 0 | `logs/phase9-stop-ownership-test.json` | 16/16 match |
| `scripts/phase8_logic_check.py` | `RESULT: PASS` | 20/20 true | true | 0 | `logs/phase8-logic-check.json` + `.txt` | 20/20 match |
| `scripts/phase8_smoke.py` | `SMOKE RESULT: PASS` | 34/34 true | true | 0 | `logs/phase8-smoke.json` + `.txt` | 34/34 match |
| `scripts/phase2_vault_check.py` | `RESULT: PASS` | 7/7 true | true | 0 | `logs/phase2-vault-check.json` | 7/7 match; counts do not (section 2) |

Fresh vault-check log (22:35 run, before the round-4 notes): 42 vault notes, 193 public files scanned, 572 forward-slash `logs/...` refs, 0 unresolved wikilinks, 0 missing refs, 0 forbidden-name hits, 0 drive-restriction hits. Smoke log: 4 site files, 16,696 + 40,164 + 36,657 + 505 = 94,022 bytes, complete graph snapshot (3 notes, 2 links, two-hop path), shutdown exit 0.

Live DB hashes after all runs: `memory/memory.db` `6356f90e…`, `graph/graph.db` `03143c71…`, both `-wal` empty (`e3b0c442…`). This matches the guard, graph and memory logs' recorded hashes.

Public-file count is mutable: 193 at the 22:35 run, 194 after the parallel `GamePlan/12-swarm-round4-a-code.md` appeared at 22:46, and 195 after this note. The kept `logs/phase2-vault-check.json` is the run after this note was written (195 public files, 42 vault notes, 572 refs, 0 hits, PASS 7/7).

## 2. Claimed results against the logs

| Claim | Log / count | Result |
| --- | --- | --- |
| guard 39/39 | 39/39 | match |
| graph 16/16 | 16/16 | match |
| memory 52/52 | 52/52 | match |
| config 61/61 | 61/61 | match |
| paths web 30/30 | 30/30 | match |
| stop ownership 16/16 | 16/16 | match |
| logic 20/20 | 20/20 | match |
| smoke 34/34 | 34/34 | match |
| vault check 7/7 | 7/7 | match |
| 42 vault notes | 42 | match |
| 193 public files | 193 at 22:35 (194 after the parallel round-4 code note, 195 after this note) | match at run time; mutable (NOTE T7) |
| 561 log refs | **572** forward-slash refs in the fresh log | **FAIL (T2)** |
| 0 hits | 0 forbidden-name, 0 restriction | match |

`logs/phase2-vault-check.json` is the only evidence for this suite. The 561 figure predates the section 21 edit in the Phase 9 log (which added 11 `logs/...` refs); no kept log has 561. Separately, `vault/80 Work on the project/Decisions/Decision - Paths and Setup.md:53` (in the current "Test results (all no-model, logs kept)" table) says "41 vault notes"; the fresh log has 42. That is a second stale count (FAIL T1).

## 3. Negative tests: can every suite fail?

Broken copies were made in the system temp folder; `PYTHONPATH` pointed at `scripts/`, and only the evidence output paths were redirected so no project log was overwritten. Every suite exited nonzero and named the failing check.

| Suite | Deliberate break in the copy | Failing check(s) | Result | Exit |
| --- | --- | --- | --- | --- |
| guard | Allowed website-origin POST to graph sends `{}` (400) | `graph_website_origin_ok: False` | FAIL | 1 |
| graph tools | "Missing note" probe updates an existing note (200) | `update_missing_note_404: False` | FAIL | 1 |
| memory | Stub embed returns a different vector | `update_fact_chunk_reembedded: False` | FAIL | 1 |
| config | Prompt check requires an extra absent tool key | `prompts_file_valid: False` | FAIL | 1 |
| paths | Expected root has `_wrong` appended | `get_paths_has_root_and_labels: False` | FAIL | 1 |
| stop ownership | Recorded good entry uses the wrong script path | `recorded_good_entry_allowed`, `recorded_good_entry_posts_shutdown`, `missing_entry_still_refused_after_checks`, `kill_all_leaves_foreign_server_alive_no_post`, `recorded_stop_posts_shutdown_to_own_pid` False | FAIL | 1 |
| logic | One link removed from the fixture (one-hop path) | `graph_longest_is_two_hop: False` | FAIL | 1 |
| smoke | Bad-model probe uses valid `bubba-4b` (503 offline, not 400) | `SMOKE RESULT: FAIL` | FAIL | 1 |

Vault check plants (temporary `vault/zz-audit4-plant.md`, removed in `finally`):

| Plant | Hits in `logs/phase2-vault-check.json` | Result | Exit |
| --- | --- | --- | --- |
| Forbidden personal name (built from character codes) | `forbidden_name_hit_count: 1` at `vault/zz-audit4-plant.md:2` | FAIL | 1 |
| Drive-restriction line (rule 3) | `c_ban_hit_count: 1` at `vault/zz-audit4-plant.md:2` | FAIL | 1 |
| Plant removed | 0 and 0, 7/7 | PASS | 0 |

No plant file remains (`git status` shows only the parallel round-4 note and this note as untracked).

## 4. Download scripts: is the proof real and repeatable?

Log: `logs/phase9-download-test.txt` (machine time 2026-12-20 22:18:17; written after the last edits of `download-bubba.sh` 22:14 and `download-bubba.cmd` 22:18). I counted 14 `TEST:` blocks, 65 `ASSERT PASS`, 0 `ASSERT FAIL`, and `SUMMARY: PASS`.

| Case | `download-bubba.sh` | `download-bubba.cmd` |
| --- | --- | --- |
| Space check too low (`--dry-run`) | exit 1, 0 HTTP requests | exit 1, 0 HTTP requests |
| Full download (2 files, 220,000 B) | exit 0, 2 OK, hashes match | exit 0, 2 OK, hashes match |
| Skip if complete | exit 0, 2 SKIPPED, 0 HTTP | exit 0, 2 SKIPPED, 0 HTTP |
| Resume `.part` (40,000 B) | exit 0, HTTP 206 `Range: bytes=40000-` | exit 0, HTTP 206 `Range: bytes=40000-` |
| SHA-256 mismatch | exit 1, bad file removed | exit 1, bad file removed |
| HTTP 404 | exit 1, FAILED row | exit 1, FAILED row |
| Real `--dry-run` on `models` | exit 0, 8 SKIPPED, 12,707,151,680 B | exit 0, 8 SKIPPED, 12,707,151,680 B |

I reran both real `--dry-run` commands myself. sh: exit 0 in 53 s; cmd: exit 0. Both printed 8 `SKIPPED` rows, `Total bytes: 12707151680`, `Verified bytes (OK + SKIPPED): 12707151680`, `RESULT: PASS`. So the real dry-run is repeatable and matches the log. Script line counts match the docs (399 and 332).

The synthetic part is a one-off: the harness and the modified script copies lived in the system temp folder `bubba-dl-test-pmh9rivd` and were deleted; no test script exists in the repo (grep for `bubba-dl-test`, `test-huge`, `test-badhash` finds only the log). The log is detailed and internally consistent (server request list, exit codes, file hashes), but the 12 synthetic cases cannot be rerun from the repo as it stands. Finding T4 (WARN).

## 5. Round 1, 2 and 3 items: status

### Round 3

| ID | Status | Proof |
| --- | --- | --- |
| F1 Decision "stop ownership 9" | **CLOSED** | `Decision - Paths and Setup.md:25` now says "stop ownership 16 (11; new)". |
| F2 Phase 8 notes quote smoke 31/31 against a 34/34 log | **PARTLY CLOSED** | `Phase 8 - Website.md:23,39,49,50,80` and `Phase 8 - Log.md:58,120` now carry "old count, old log overwritten; current 34/34". Still stale: `Trainer Website.md:115,123` (line 123 cites `logs\phase8-smoke.txt` / `.json`, which holds 34/34) and `Benchmarks.md:1024`. See T3 (FAIL). |
| F3 drive-hardcode claim vs generated config | **CLOSED** | `Decision - Paths and Setup.md:9` and `Phase 9 - Log.md:781` now say hand-written configs hold no drive and the generated `config/llama-swap.yaml` holds absolute paths resolved from `config/paths.json`. |
| F4 round-3 c-docs restriction hits | **CLOSED** | Lines 11, 32 and 52 of `GamePlan/11-swarm-round3-c-docs.md` reworded; fresh vault check has 0 restriction hits. |
| W1 logic/smoke exit 0 on failure | **CLOSED** | Broken copies of both exit 1; both use `bool(checks) and all(...)`. |
| W2 vault check skips itself | **CLOSED** | `iter_public_files()` includes `scripts/phase2_vault_check.py` (verified); fresh log 0 hits; docstring updated. |
| W3 section 14 pass-1 counts not marked | **CLOSED** | FAIL 3 row shows "61/61 (2026-12-21; pass-2 count was 48, pass-1 log had 18 checks)"; closing paragraph shows 34/34 with pass-1/pass-2 history. |
| N1 memory HTTP 400 status not sent | **CLOSED** | 11 bad HTTP requests plus no-side-effect check in the memory suite (52/52). |
| N2 temp folders left in `tmp/` | **CLOSED** | All five scripts remove `TEST_DIR`; after the fresh run `tmp/` held only `phase9-image-red-square.png`. |
| N3 dead `foreign_bad` variable | **CLOSED** | Absent from `scripts/phase9_stop_ownership_test.py`. |
| N4 vault check needs `private/machine-rules.md` | **CLOSED** | The exclusion check uses only the scanned-file list and hit list; no private file is required. |
| N5 smoke kills a live stack | **CLOSED** | `scripts/phase8_smoke.py` checks stack ports 8080/8084–8089 and raises "refusing to run: live stack ports are open" before `kill_all()`. |

### Round 2

| ID | Status | Proof |
| --- | --- | --- |
| R1–R4 wrong counts | **CLOSED** | Fresh logs 39/52/34/61; docs say 39/52/34/61. |
| R5 paths check truthy string | **CLOSED** | 30 real booleans, `non_bool_checks: []`; broken-root copy fails. |
| R6 vault check had no log | **CLOSED** | `logs/phase2-vault-check.json` exists and is written on error (round 3 proof). |
| W1 guard 400 pass + DB hash values | **CLOSED** | Allowed replies require 200 with JSON body (`ok is True`; `/health` status/service/port); log records `live_memory_db_hashes` and `live_graph_db_hashes` including `-wal`/`-shm`. |
| W2 memory HTTP edit/delete | **CLOSED** | Real `make_handler` server on a temp DB; `/memory/update` and `/memory/delete` 200, DB/chunk/graph checks, missing fact 400. |
| W3 real-embed search/recall after edit/delete, orphan rows | **OPEN** | No real-embed test. `scripts/memory_service.py` `delete_fact` still removes only graph nodes/edges, chunks and the fact (lines 1158–1168); `raw`, `episodes`, `summaries` and `entities.mentions` stay. |
| W4 prompts mention new tools | **CLOSED** | `config/website-prompts.json` names `memory_update`, `memory_delete`, `graph_add_note`, `graph_add_link`, `graph_update_note`, `graph_delete_note`. |
| W5 clean-stop ownership in all helpers | **PARTLY CLOSED** | Every helper calls `stop_bubba.stop_recorded_processes`; the stop ownership test proves 16/16 and no image-name kill. Residual: process-count lines still exclude only own PID (`part2b.py:123`, `mem_end.py:116`, `jspace_fix.py:129`, `part3.py:120`); `part2a.py:105` counts all Python processes; no dummy-parent test. See T5 (WARN). |
| W6 memory clamps and type checks | **CLOSED** | `bounded_int` 1–50, list/type checks, save caps, hop clamp; HTTP 400s and no side effects tested. |
| N1–N4 | **CLOSED** | Backup slot3 exists; paths wording fixed; DB hashes match; test temp folders are removed now. |

### Round 1

| ID | Status | Proof |
| --- | --- | --- |
| C1 quiet Modes A–D 4/4 no log | **OPEN** | Still quoted at `Benchmarks.md:474`, `Phase 8 - Log.md:80,84`, `Start Here.md:3`; marked output overwritten; no log exists. |
| C2 Ornith XML detector and wording | **PARTLY CLOSED** | Detector fixed and unit-tested (3 checks in config suite); wording fixed. `logs/phase9-preflight.json` mtime is still 2026-12-19 17:52; no live edge-prompt rerun. |
| C3 quiet plan 11:48 overwritten | **PARTLY CLOSED** | Timing numbers 1.712 / 5.989 / 4.459 / 0.147 s are gone; `Benchmarks.md:488` still quotes peak 7757 MiB / 16.04 GB (labelled log overwritten). |
| C4 cap4096 file not named | **OPEN** | `Benchmarks.md:279` still says "4096, 4096 and 8192 tokens" without naming `logs\phase4-coding-task-cap4096.json`. |
| C5 Phase 5 two GPU fields | **OPEN** | `Benchmarks.md:297` still shows "1521 (before 626)" with no field name. |
| G1 Mode B over 11250 MiB | **OPEN** | No rerun; `logs/phase9-part3-modes.json` still 11356 MiB. |
| G2 crash/restart persistence | **OPEN** | No test or log. |
| G3 graph/memory update/delete | **PARTLY CLOSED** | Graph 16/16 and memory HTTP routes 52/52 (embed stubbed). Real-embed edit/delete, search/recall after edit/delete, orphans and model-driven use still open. |
| G4 model-driven graph add/link and new tools | **OPEN** | No model test. |
| G5 RAM climb / Mode B RAM | **OPEN** | No soak test. |
| G6 live error paths | **OPEN** | Offline smoke only. |
| G7 real phones / other browsers / 320 px | **OPEN** | No browser log after the Folders tab and six-tab row. |
| G8 concurrency | **OPEN** | No new test. |
| G9 graph chats in Modes B/C/D | **OPEN** | No new test. |
| G10 website chat matrix per mode | **OPEN** | No new test. |
| G11 Ornith coding task on Mode B | **OPEN** | No new test. |
| G12 memory/graph near-capacity | **OPEN** | No graph 2000/8000 limit test; memory has no limit test (J-Space cap was done earlier). |
| G13 Ornith edge loop fallback | **OPEN** | No model rerun. |
| G14 concurrent/interrupted writes | **OPEN** | No test. |
| G15 optional 261k J-Space task | **OPEN** | Optional; not run. |

Round 3: 12 CLOSED, 1 PARTLY CLOSED (F2), 0 OPEN. Round 2: 13 CLOSED, 1 PARTLY CLOSED (W5), 1 OPEN (W3). Round 1: 0 CLOSED, 3 PARTLY CLOSED (C2, C3, G3), 17 OPEN.

## 6. New findings in round 4

| ID | Severity | Finding and proof | Fix |
| --- | --- | --- | --- |
| T1 | **FAIL** | `vault/80 Work on the project/Decisions/Decision - Paths and Setup.md:53` (current "Test results (all no-model, logs kept)" table) says "41 vault notes". Fresh `logs/phase2-vault-check.json` has 42. | Change to 42 or remove the mutable count (the same row already sends public-file and byte totals to the JSON log). |
| T2 | **FAIL** | The claimed "561 log refs" does not match any current log. Fresh `logs/phase2-vault-check.json` has 572 forward-slash refs; the 561 value predates section 21 of the Phase 9 log. | Quote 572 from the log or omit the mutable total from claims. |
| T3 | **FAIL** | Round 3 F2 residual: `vault/60 Website/Trainer Website.md:115` and `:123` quote smoke 31/31; line 123 cites `logs\phase8-smoke.txt` / `.json`, which holds the 34/34 six-tab run. `vault/70 Tests and benchmarks/Benchmarks.md:1024` also says "offline smoke 31/31" with no historical tag. | Add "old count, old log overwritten; current 34/34 (2026-12-21)" to those lines, or point to a kept dated copy of the old log. |
| T4 | **WARN** | `logs/phase9-download-test.txt` is a real, detailed log (14 tests, 65 asserts, 0 failures) and the real `--dry-run` reproduced (exit 0, 8 SKIPPED, 12,707,151,680 B for both scripts), but the synthetic harness and modified script copies were deleted (`%TEMP%\bubba-dl-test-pmh9rivd`) and no test script is kept in the repo. The 12 synthetic cases are a one-off and cannot be rerun from the repo. | Keep the harness as `scripts/test_download_scripts.py` (local HTTP server, 2 test files, copies with only the list block replaced) or document the exact steps, and record the SHA-256 of the two tested scripts in the log. |
| T5 | **WARN** | Round 2 W5 residual: clean-stop helpers still exclude only their own PID from the Python process count (`scripts/phase9_clean_stop_part2b.py:123`, `mem_end.py:116`, `jspace_fix.py:129`, `part3.py:120`); `part2a.py:105` counts all Python processes; no dummy-parent test exists. The stop action itself is fixed (all helpers call `stop_bubba.stop_recorded_processes`; 16/16 test). | Exclude the parent PID in those counts (or retire the helpers), and add a dummy-parent Python launch check to `scripts/phase9_stop_ownership_test.py`. |
| T6 | **NOTE** | `scripts/phase2_vault_check.py` checks only forward-slash `logs/...` refs (572 counted). Vault notes also hold 841 `logs\...` backslash refs; all 841 exist today (this audit resolved each with glob, 0 missing), but a future missing backslash ref would not be caught. | Normalise `\` to `/` in the reference regex before matching and globbing. |
| T7 | **NOTE** | Vault-check totals are mutable: public files went 193 → 194 → 195 as `GamePlan/12-swarm-round4-a-code.md` and this note appeared; vault notes went 41 → 42 when the download note was added; refs went 561 → 572 with section 21. Quoting them in docs or claims goes stale at once (source of T1, T2). | Keep only the stable 7/7 pass and the zero counts in docs; read all totals from `logs/phase2-vault-check.json` (the check still looks for leftover 561: it found none in project files). |

## 7. Still needs a real model on the GPU, in order

No-model work first: fix T1–T3, add the kept download harness (T4), the helper PID counts (T5) and the backslash ref check (T6), then rerun the nine suites and the vault check.

Then one model set at a time, with a clean stop between loads:

1. **Mode A** (Bubba 4B + slot, plus the memory embed/rerank pair on the GPU):
   a. **Memory edit/delete with the real embed model** on a temp DB: save a fact, `memory_update` it, run `memory_search` and check the new text is found and the old text is not; `memory_delete` it and check search/recall no longer returns it. Decide whether the orphan `raw`, `episodes`, `summaries` rows and stale `entities.mentions` are acceptable (W3, G3).
   b. Model-driven calls of `memory_save/update/delete/search` and `graph_add_note/link`, `graph_update_note/link`, `graph_delete_note/link` on temp copies, then read back (G4).
   c. **Website Trainer check:** full chat matrix through the website (plain, memory, graph, J-Space; 3 runs each), Folders tab Browse/Save in a real browser, six tabs at 320/360/375/1280 px with `scrollWidth <= innerWidth`, zero console errors, screenshots (G7, G10).
   d. Live error paths: kill one tool service mid-chat, kill llama-swap mid-chat, force a timeout, then recover (G6).
   e. Concurrency: 3–5 parallel tool chats and one mode swap from two sessions (G8).
   f. RAM soak: 50+ sequential tool chats with per-process RAM sampling (G5).
   g. Persistence: memory write → stop → restart → recall; parallel save + search and kill during a write, check SQLite integrity (G2, G14).
2. **Mode B** (Ornith + 4B coding, MTP on): quiet-desktop budget rerun with baseline and net VRAM against 11250 MiB and RAM 19.2 GB (G1); Ornith coding task, 3 thinking-off + 1 thinking-on (G11); graph two-hop chat 3 runs on a temp graph copy (G9); website chat matrix in Mode B with pair reload time (G10).
3. **Mode C** (Ornith 256k long): graph two-hop chat 3 runs (G9); website chat matrix (G10); Ornith #32348 edge prompt and the website tool-loop fallback, then rerun `scripts/phase9_preflight.py` so the fixed XML detector flags the text block (C2, G13).
4. **Mode D** (Bubba 4B 256k + slot): graph two-hop chat 3 runs (G9); website chat matrix (G10); optional J-Space multi-step task at 261k (G15).
5. **Launchers / capacity (no model or any load):** run `Start-Bubba.cmd`, check `/health` on 8080/8084/8087/8088/8089, run `Stop-Bubba.cmd`, check ports close and no process stays; stop a real recorded `llama-server.exe` memory child on 8085/8086 with `stop_bubba.py`; fill a temp graph DB to 2000 notes / 8000 links and check refusals and latency (G12).

## 8. Verdict

**NOT CLEAN** — new round 4 findings: **FAIL 3 (T1, T2, T3), WARN 2 (T4, T5), NOTE 2 (T6, T7)**.

- All nine no-GPU suites pass their fresh run; console, JSON log and vault count match for the eight code suites. Every deliberately broken copy exits 1, and the vault check fails on both plants and passes after removal.
- The claimed vault-check log-ref total (561) and one vault row (41 vault notes) do not match the fresh log (572 refs, 42 notes).
- Round 3: 12 CLOSED, 1 PARTLY CLOSED (F2), 0 OPEN. Round 2: 13 CLOSED, 1 PARTLY CLOSED (W5), 1 OPEN (W3). Round 1: 0 CLOSED, 3 PARTLY CLOSED (C2, C3, G3), 17 OPEN.
- Download evidence: the log is real and the real `--dry-run` reproduced; the 12 synthetic cases are a one-off because the harness was deleted.

# Round 12 swarm audit (tests and evidence) of BubbaAI

Date: 2026-12-22, 14:35-15:15 local. Auditor: tests and evidence axis (Buffy), read-only on project files.
Baseline audited: fix pass 11 commits `923089b7`, `06a1769a`, `c38672af`. Report audited: `GamePlan\27-fix-pass11.md` and the evidence in `logs\`.
No model loaded, no stack started, no GPU work. No project file was edited. Only this report and new logs under `logs\round12-*` were written. Scratch copies and probe scripts under `tmp\round12_*` were deleted. The other two round-12 reports (`GamePlan\28-swarm-round12-a-code.md`, `GamePlan\28-swarm-round12-c-docs.md`) were not touched.

**Verdict: not fully CLEAN. FAIL 0, WARN 2, NOTE 3.** Every pass-11 claim held under fresh runs, and all 7 new checks can fail with exit 1, a `.fail` copy and a real traceback. The two WARNs are test-robustness gaps: the stop-ownership marker checks can false-fail under heavy load through subprocess timeouts (not a marker race), and the two-copy proof is sensitive to other processes (live graph.db sidecars and the OS ephemeral port range).

Note on the run window: another round-12 auditor was active on the same machine from about 14:34 to 15:07 (their `logs\r12-code-*` files and their two reports). Rounds 1, 7 and 8 of the two-copy proof overlapped that activity. Rounds 9 to 11 ran with no other Python process; those were clean.

## 1. Fresh run of the nine suites (counts against 378)

Nine suites, one at a time, `python -B` from the project root, 14:37:23-14:39:04. Canonical outputs were saved before the run as `logs\round12-pre-<suite>.json`; fresh copies are `logs\round12-fresh-<suite>.json` and `.out`. Summary `logs\round12-fresh-summary.json`.

| Suite | Result | Time | Evidence |
| --- | --- | --- | --- |
| Service guard | **PASS 81/81** | 39.8 s | `logs\round12-fresh-service-guard.json`, `logs\round12-fresh-service-guard.out` |
| Graph tools | **PASS 20/20** | 4.0 s | `logs\round12-fresh-graph-tools.json` |
| Memory tools | **PASS 68/68** | 4.7 s | `logs\round12-fresh-memory-tools.json` |
| Config validate | **PASS 79/79** | 0.5 s | `logs\round12-fresh-config-validate.json` |
| Paths web | **PASS 40/40** | 7.0 s | `logs\round12-fresh-paths-web.json` |
| Stop ownership | **PASS 28/28** | 24.9 s | `logs\round12-fresh-stop-ownership.json` |
| Phase 8 logic | **PASS 20/20** | 0.3 s | `logs\round12-fresh-logic.json` |
| Phase 8 smoke | **PASS 35/35** | 20.0 s | `logs\round12-fresh-smoke.json` |
| Vault check | **PASS 7/7** | 1.8 s | `logs\round12-fresh-vault.json` |

Total 81+20+68+79+40+28+20+35+7 = **378 true checks**, the same as `27-fix-pass11.md`. **No count moved.** Vault details from that run: 42 vault notes, 227 public files, 1,613 log refs, 0 unresolved wikilinks, 0 missing logs, 0 forbidden-name hits, 0 drive-letter hits, vault bytes 1,346,206, backup bytes 49,796,278, `baseline_updated: true`. Later runs by the other auditor added two report files: canonical `logs\phase2-vault-check.json` at 15:07 is 42 notes / 229 public files / 1,613 log refs, pass true. After this report the count is 230 public files; no drop occurred.

## 2. Two full copies at once (18 processes) and the stop-ownership marker checks

Driver and scratch copies: `tmp\round12_iso.py` built copies of all nine suites with output paths redirected to `logs\round12-iso-r<round>-*.json` and `.out`; stop-ownership copies also logged timing of `service_shutdown_allowed`, `process_info`, `port_owner` and `post_shutdown` to `logs\round12-stop-diag-*.jsonl`. Eleven rounds ran (198 copies). Summaries `logs\round12-iso-r1-summary.json` to `r11-summary.json`.

| Round | Result | Time | Failures |
| --- | --- | --- | --- |
| 1 | 17/18 | 42.2 s | smoke-a: website port 51800 already in use |
| 2 | **18/18** | 43.2 s | none |
| 3 | **18/18** | 43.0 s | none |
| 4 | **18/18** | 44.1 s | none |
| 5 | **18/18** | 42.1 s | none |
| 6 | **18/18** | 45.1 s | none |
| 7 | 16/18 | 43.0 s | guard a/b: `live_graph_db_unchanged` false |
| 8 | 15/18 | 43.8 s | guard a/b: `live_graph_db_unchanged` false; smoke-b: website port 55040 already in use |
| 9 | **18/18** | 45.1 s | none |
| 10 | **18/18** | 44.2 s | none |
| 11 | **18/18** | 43.0 s | none |

- **Clean rounds: 8 of 8 passed 18/18 (144/144 copies).** Rounds 2-6 and the no-other-process rounds 9-11 all passed with full counts (81, 20, 68, 79, 40, 28, 20, 35, 7). The pass-11 18/18 claim holds when no other process is active on the machine.
- **Port claims:** the per-round port logs `logs\round12-portlog-r2..r11.jsonl` show no shared base between different PIDs in any round (one line in `r8` was interleaved by two writers; no duplicate base appeared). The dedicated probe `logs\round12-port-claims.json` ran 3 batches of 24 separate processes (both offsets `(0,)` and `(0,2,4,6)`): every batch had 24 unique bases, all multiples of 40, no overlapping blocks, all 24 claim files seen while the children lived, 0 reclaim locks, 0 claim files after exit. See `logs\round12-ports-probe.out`.
- **Round 1/8 port failures:** Windows dynamic port range is 49152-65535 (16,384 ports), which overlaps the 20000-65000 test range. `phase9_paths_web_test.py:120,169` and `phase9_config_validate_test.py:320` bind port-0 servers that do not take a claim. Any other process (including the concurrent auditor) can hold a port in the probe/start window. This is the probe/start window pass 11 already notes as by design, but the overlap with the OS ephemeral range makes it reachable in practice. Both failures were "port already in use" from `require_port_free` in `website_service.py`.
- **Round 7/8 `live_graph_db_unchanged` failures:** the live graph data hash never changed (`03143c7154ba9a0f...` in every round). Only the sidecar hashes changed. In round 8 the guard copies hashed `-wal` (empty, `e3b0c442...`) and `-shm` (`fd4c9fda...`) at start, which were absent at end; in round 7 they were absent at start and changed by end. `phase9_service_guard_test.py:807-817` hashes `""`, `-wal` and `-shm`; `website_service.py:619-621` reads live `graph/graph.db` with a normal `query_only` connection. A single smoke run probe (`logs\round12-sidecar-probe.json`) created no sidecars, and a 10 ms watcher on the graph folder during clean rounds 9-11 logged nothing (`logs\round12-sidecar-watch-r9-11.jsonl`, 0 bytes). So the sidecars came from the other auditor's concurrent process, not from the 18 suite copies. Still, the guard check can fail whenever any other process holds live graph.db open in WAL mode.
- **Stop-ownership marker checks (the main question):** all 22 stop-ownership copies in the 11 rounds passed, including every marker check (`recorded_good_entry_posts_shutdown`, `recorded_stop_posts_shutdown_to_own_pid`).
  - **The marker wait is zero.** The helper writes `shutdown\n` and closes the file before it sends the HTTP reply (`phase9_stop_ownership_test.py:104-113`). The test checks the marker immediately after the POST returns (`:157-159`) and after `stop_recorded_processes` (`:352-353`); there is no polling loop and no retry.
  - **Margin:** the only time limits are inside the calls before the POST: PowerShell `process_info` timeout 20 s (`stop_bubba.py:76`), netstat `port_owner` timeout 15 s (`service_guard.py:104`), and the shutdown POST timeout 8 s (`stop_bubba.py:51`). In 12 instrumented copies (rounds 6-11), the maxima were `process_info` 1.23 s, `port_owner` 0.137 s, `post_shutdown` 0.028 s, every POST status 200, no `allowed` errors. Rounds 2-5 had maxima of 0.96 s for the allowed check. That is a 16x margin under a normal 18-process run.
  - **Cause of the pass-11 intermediate failure:** the two `.fail` copies (`logs\fix-pass11-iso-phase9_stop_ownership_test-a.fail-20261221-203714-6128.json`, `-b.fail-20261221-203720-13260.json`) ran 82 s and 87 s (started 20:35:52/53, finished 20:37:14/20:37:20) against about 25 s alone and 43-45 s in our 18-copy rounds. Copy b had `recorded_good_entry_allowed: true` but `recorded_good_entry_posts_shutdown: false`; copy b and copy a then failed the second marker check. That fits a 20 s `process_info` (or 15 s `port_owner`) timeout on the allowed check inside `request_service_shutdown` / `stop_recorded_processes`: when the allowed check returns false, no POST is sent, so the marker stays at its old count while the kill path still stops the helper. **Conclusion: load flakiness from bounded subprocess timeouts, not a marker timing bug.** The suite still has no retry for a timed-out allowed check, so it remains a WARN for pass 12. (removed in the fix pass 14 log cleanup; the file no longer exists; see `logs\fix-pass14-cleanup.txt`; fix pass 15 could not restore it because backups copy only vault, scripts, config and website, not logs)

## 3. Negative proofs for the new pass-11 checks

Scratch copies of `scripts\phase9_service_guard_test.py` raised a `RuntimeError` immediately after the target check assignment (for the two chunked checks, just after the drain-probe `except` block so it escapes the probe and is caught by the outer handler). Each run exited 1, wrote one new `.fail` copy and printed a real traceback naming the check. Summary `logs\round12-neg-summary.json` (PASS 8/8); consoles `logs\round12-neg-<check>.out`.

| Check broken | rc | `.fail` copy under `logs\` | Traceback |
| --- | --- | --- | --- |
| `jspace_tie_order_uses_seq` | 1 | `round12-neg-jspace_tie_order_uses_seq.fail-20261222-145206-8764.json` | real (removed in the fix pass 14 log cleanup; the file no longer exists; see `logs\fix-pass14-cleanup.txt`; fix pass 15 could not restore it because backups copy only vault, scripts, config and website, not logs) |
| `test_port_base_collision_free` | 1 | `round12-neg-test_port_base_collision_free.fail-20261222-145223-1020.json` | real (removed in the fix pass 14 log cleanup; the file no longer exists; see `logs\fix-pass14-cleanup.txt`; fix pass 15 could not restore it because backups copy only vault, scripts, config and website, not logs) |
| `run_guarded_unformattable_error_fail_copy` | 1 | `round12-neg-run_guarded_unformattable_error_fail_copy.fail-20261222-145241-4228.json` | real (removed in the fix pass 14 log cleanup; the file no longer exists; see `logs\fix-pass14-cleanup.txt`; fix pass 15 could not restore it because backups copy only vault, scripts, config and website, not logs) |
| `chunked_oversize_header_fast_413` | 1 | `round12-neg-chunked_oversize_header_fast_413.fail-20261222-145322-12100.json` | real (removed in the fix pass 14 log cleanup; the file no longer exists; see `logs\fix-pass14-cleanup.txt`; fix pass 15 could not restore it because backups copy only vault, scripts, config and website, not logs) |
| `chunked_malformed_body_400_close` | 1 | `round12-neg-chunked_malformed_body_400_close.fail-20261222-145402-4856.json` | real (removed in the fix pass 14 log cleanup; the file no longer exists; see `logs\fix-pass14-cleanup.txt`; fix pass 15 could not restore it because backups copy only vault, scripts, config and website, not logs) |
| `vault_reset_log_failure_fails_loud` | 1 | `round12-neg-vault_reset_log_failure_fails_loud.fail-20261222-145428-5752.json` | real (removed in the fix pass 14 log cleanup; the file no longer exists; see `logs\fix-pass14-cleanup.txt`; fix pass 15 could not restore it because backups copy only vault, scripts, config and website, not logs) |
| `vault_corrupt_previous_fails_loud_and_reset_recovers` | 1 | `round12-neg-vault_corrupt_previous_fails_loud_and_reset_recovers.fail-20261222-145456-10768.json` | real (removed in the fix pass 14 log cleanup; the file no longer exists; see `logs\fix-pass14-cleanup.txt`; fix pass 15 could not restore it because backups copy only vault, scripts, config and website, not logs) |
| Broken config copy (`test_port_base(..., start=65000)`) | 1 | `round12-neg-config-portbase.fail-20261222-145456-1912.json` | real (`SystemExit: [FAIL] no free test port base found near 65000`) |

Supporting probes (all PASS):

- **Port claim, two processes no sharing:** `logs\round12-port-claims.json` (above) plus the 10 two-copy rounds' port logs.
- **J-Space `seq` ordering:** `logs\round12-jspace-seq.json`: 320 back-to-back pairs (640 workspaces): 309 pairs share one created second, 2 share the exact mtime, **0 seq failures, 0 order failures**; `_sorted_workspaces()` equals creation order, `list_workspaces` equals reverse creation order; a restarted store restored the counter and gave seq 641 after 640.
- **`run_guarded`:** `logs\round12-guarded.json` PASS. Ctrl+C exits 130 with a `.fail` copy and real traceback; a `__str__` that raises keeps the copy and gives 130 for Ctrl+C and 1 for `ValueError` with `could not be printed` in the error; `sys.tracebacklimit = "not-an-int"` keeps the copy for both and reports `traceback formatting failed`; `SystemExit(3)` keeps code 3.
- **Chunked bodies:** `logs\round12-chunked.json` PASS 12/12, 0 aborted connections. 4 KB chunked accepted 200; 1.12 MB chunked rejected with 403 and `Connection: close` in 14.7 ms; 2.1 MB Content-Length 413 close; 2.16 MB chunked 413 close; slow 2.6 MB (26 pieces, 0.08 s apart) 413 close in 2,102 ms; header-only oversized chunk size 413 close in **0.25 ms**; negative chunk size 400 close (`invalid chunk size`, 0.23 ms); bad terminator 400 close (`invalid chunk terminator`, 0.67 ms); truncated body 400 close (`ended early`, 0.24 ms); zero chunk + EOF 400 close (`before the trailer ended`, 0.73 ms); trailer over 64 lines 400 close (`ended early (trailer too long)`, 0.66 ms); header-only over-cap Content-Length 413 close (0.21 ms).
- **Vault:** `logs\round12-vault.json` PASS 6/6. Invalid previous JSON, JSON array, object without `details`, and non-positive totals each fail loudly with `previous run JSON is not usable`, exit 1, one `.fail` copy, no reset log, baseline not moved (notes null / `baseline_updated` not true), and print `PREVIOUS RUN ERROR:`; `--reset-baseline` recovery passes with one reset-log line, 42 notes, `PREVIOUS RUN WARNING:` and `BASELINE RESET:`. A blocked reset-log directory fails the run, keeps 100/400/3000 in the output, leaves no file, and the next normal run still reports `DRIFT FAIL ... below the previous run (100)`. A simulated `fsync` failure after a partial line leaves the reset log exactly at its previous content (`{"old": true}\n`, 15 bytes) with the new line cut, keeps 100/400/3000, and sets `baseline reset log append failed`.
- **Live note count in vault checks:** `phase9_service_guard_test.py:608` computes `live_notes`; it is used at `:646,:647,:667,:747` (4 uses of `== live_notes`) in the three reset checks and the corrupt-previous check; no hardcoded 42 in lines 600-760. Live count 42 equals the fresh vault result 42.

## 4. Stress

`logs\round12-stress.json` PASS. Six rounds of 400 rejected 8 KB POSTs (100 J-Space 403, 100 graph 403, 100 memory 403, 100 J-Space text/plain 415) = **2,400 requests, 0 bad status, 0 errors**. Two rounds of 200 rejected chunked POSTs (100 J-Space 403 close, 100 graph 403 close) = **400 requests, 0 errors, 0 missing `Connection: close`**. **`ConnectionAbortedError` count: 0** (round-2 W3 not seen). Console `logs\round12-stress-probe.out`. The fresh guard run and all clean guard copies also had `reject_stress` 400/400 with no errors.

## 5. J-Space `.trash` after a hard kill

`logs\round12-trash.json` PASS. A helper created a store with cap 1 and one old workspace, replaced `_save` with `os._exit(9)`, and called `open_workspace`. The process exited 9 between the trash move and the new save: the data folder had 0 `.json` files and `.trash` held `ws-20200101-000000-old0.73c187.json`. A fresh `jspace_service.py` start on the same folder listed 0 workspaces and left the trash file in place; a new `jspace_open` succeeded (200, list count 1) and the trash file was still there. `jspace_service.py` uses `.trash` only in the prune path (`:370-390`), with no startup sweep. **Confirmed: a hard kill leaves one orphan file in `.trash` that no later start cleans (space leak, no data loss).** This matches pass 11's left-open item.

## 6. Test-port claim folder and evidence hygiene

- `tmp\_test_port_claims` after all runs: directory exists, **empty** (0 files, no `.reclaim` locks), no stale claims, no growth. The probe children saw 24 claims per batch while they ran and 0 after exit.
- Live DB hashes unchanged at the end: `memory\memory.db` `6356f90ec758a688...`, `graph\graph.db` `03143c7154ba9a0f...`; no `-wal`/`-shm` sidecars.
- Pass-11 report evidence re-checked: `logs\fix-pass11-isolation-summary.json` (18/18, 67.5 s), `logs\fix-pass11-jspace-300-pairs.json` (300 pairs, 0 order failures), `logs\fix-pass11-edges.json` (15 cases), `logs\fix-pass11-guarded.json`, `logs\fix-pass11-vault-probe.json` all exist and agree with `27-fix-pass11.md`. The 7 new guard checks in `phase9_service_guard_test.py` are at lines 373, 499, 550, 1046, 1050, 702, 734 (81 checks minus 7 = 74 old).

## 7. Final checks

- Fresh vault check: **7/7 PASS**, 42 notes / 227 public files / 1,613 log refs at 14:39 (`logs\round12-fresh-vault.json`); canonical at 15:07: 42/229/1,613, pass true. A final run after this report is recorded in `logs\round12-final-vault.json`.
- `llama-swap -config config\llama-swap.yaml -validate`: exit 0, `config is valid: 7 model(s), 0 peer(s)` (`logs\round12-llamaswap-validate.out`).
- Download harness `python -B scripts\test_download_scripts.py --log logs\round12-download-test.txt`: exit 0, `SUMMARY: PASS (all assertions passed); asserts pass=55 fail=0` (`logs\round12-download-harness.out`, `logs\round12-download-test.txt`).
- Ports: no listener on 8080 or 8084-8089. Processes: no Python or llama process left. Git: no tracked change; only the sibling reports and this report are untracked.

## Findings

- **WARN 1 - stop-ownership marker checks can false-fail under heavy load through subprocess timeouts.** The marker write is synchronous before the HTTP reply (zero wait, no race). The marker checks fail only when the allowed-check path returns false or the POST fails; that path uses `process_info` (PowerShell, 20 s timeout, `stop_bubba.py:76`) and `port_owner` (netstat, 15 s timeout, `service_guard.py:104`), and the POST has an 8 s timeout (`stop_bubba.py:51`), with no retry in the suite. Our 22 stop copies passed with a 1.23 s maximum, but the pass-11 intermediate pair ran 82-87 s and failed exactly these checks. Fix direction: retry or lengthen the timeout for the allowed check (or catch a subprocess error and re-check) so a loaded run cannot produce a false FAIL.
- **WARN 2 - two-copy isolation is sensitive to other processes on the machine.** Clean rounds passed 8/8 (144/144 copies), but while the other round-12 auditor was active, guard copies failed `live_graph_db_unchanged` twice because live `graph\graph.db` `-wal`/`-shm` sidecars appeared or vanished (the data hash never changed; `website_service.py:619-621` reads the live DB with a normal `query_only` connection, and the guard hashes sidecars at `phase9_service_guard_test.py:807-817`), and smoke failed twice on a test port already in use (51800, 55040) because the 20000-65000 test range overlaps the Windows dynamic range 49152-65535 and suite port-0 servers (`phase9_paths_web_test.py:120,169`, `phase9_config_validate_test.py:320`) do not take a claim. Fix direction: make the live-DB hash check tolerate or avoid sidecars (or open the snapshot without creating them), and move test ports out of the ephemeral range or claim the port-0 servers too.
- **NOTE 1 - pass-11 stored negative proof has no traceback.** `logs\fix-pass11-neg-all.json` shows 7 cases with `traceback: false` (check forced false; `.fail` copy has `failure_summary` only). The pass-11 report text does not claim a traceback for those cases, so the claim is accurate, but it is weaker than the round-11/round-12 proof style. The fresh table in section 3 adds exit 1, one `.fail` copy and a real traceback for all 7 checks and the config copy.
- **NOTE 2 - J-Space `.trash` orphan after a hard kill is not swept.** Confirmed by `logs\round12-trash.json` and by the absence of any startup `.trash` code; one file stays in `.trash` after a hard kill between the move and the save.
- **NOTE 3 - canonical log paths are overwritten by concurrent runs.** The suites write fixed paths such as `logs\phase2-vault-check.json` and `logs\phase9-*.json`; the other auditor's run and mine overwrote each other's canonical files during the overlap. My fresh evidence is preserved under `logs\round12-fresh-*` and `logs\round12-pre-*`; this is why the public-file count in the canonical vault JSON grew from 227 to 229 to 230. No project data changed.

## What needs a GPU, live stack, browser or the owner

Not run in this pass by rule, so not verified here: any model-loaded tool call, the real llama-swap proxy with a model, the website pages in a browser, the full stack start/stop through `Start-Bubba.cmd`/`Stop-Bubba.cmd`, and the owner decisions (revenue cap, two model-licence TODOs, CUDA EULA terms, upstream copyright string, publish target, fresh-start proof and licence sign-off).

## Open items for pass 12

1. Stop-ownership allowed-check path: retry or lengthen the `process_info` (20 s) / `port_owner` (15 s) / POST (8 s) limits, or retry once on failure, so a loaded run cannot false-fail the marker checks. (WARN 1)
2. Two-copy isolation: stop the guard `live_graph_db_unchanged` check from failing on transient `-wal`/`-shm` sidecars from another reader of live graph.db; consider moving test ports out of the Windows dynamic range 49152-65535 or claiming the port-0 servers in paths web and config validate. (WARN 2)
3. Store a real-traceback negative proof for the new checks in the pass report (the round-12 proofs already exist under `logs\round12-neg-*`). (NOTE 1)
4. Add a startup sweep of J-Space `.trash`, or document the orphan cleanup. (NOTE 2)
5. Round 4: N1, N7, N8, N18, "N14 PARTLY", "N17 PARTLY". Round 2: W3 (stress clean in round 12; keep watching). Round 8 tests NOTE 3 history.
6. Live/GPU/browser checks and owner decisions listed above.

**Totals: FAIL 0 / WARN 2 / NOTE 3.**

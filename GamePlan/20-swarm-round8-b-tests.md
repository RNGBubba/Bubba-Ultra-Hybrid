# 20. Swarm audit round 8B: tests and evidence

Date: 2026-12-21 (machine clock 16:26-16:39). Read-only audit of tests and evidence of fix pass 7. No GPU work, no model load, no stack start. The only project file written is this report; my own console copies and JSON copies are under `logs\round8-*`. Logs and scratch folders from the stopped earlier round-8 attempt were deleted first, and every number below comes from a fresh run in this pass. No source, config, data, vault note or past report was edited. HEAD `8247856` ("Record the fix pass 7 commit hash in the report and Phase 9 log"), pass commit `aa82414a265a5717e35692ba30e1e4d989a7f4d3`, branch `main`, no remote. Before this report, `git status --short` showed two untracked files not mine: `GamePlan/20-swarm-round8-a-code.md` and `GamePlan/20-swarm-round8-c-docs.md` (sibling round-8 audits, finished at 16:37 and 16:31).

This audit found no FAIL item. Findings: **FAIL 0, WARN 1, NOTE 4**.

## 1. Verdict and fresh counts

**CLEAN: 0 FAIL / 1 WARN / 4 NOTE.**

All nine no-GPU suites pass, run one at a time with `python -B` from `the project root`. Every count matches the fix pass 7 claim and the docs (`vault\Start Here.md` line 49; `vault\80 Work on the project\Logs\Phase 9 - Log.md` section 26). Each run exited 0; each JSON log has `pass: true` and only true boolean checks (345 true checks in total).

| Suite | Result | Time (machine clock) | Fix pass 7 claim | Match | Console copy |
| --- | --- | --- | --- | --- | --- |
| Service guard | **PASS 48/48** | 16:26:24-16:26:36 | 48 | yes | `logs\round8-seq-phase9_service_guard_test.out` |
| Graph tools | **PASS 20/20** | 16:26:38-16:26:40 | 20 | yes | `logs\round8-seq-phase9_graph_tools_test.out` |
| Memory tools | **PASS 68/68** | 16:26:42-16:26:45 | 68 | yes | `logs\round8-seq-phase9_memory_tools_test.out` |
| Config validate | **PASS 79/79** | 16:26:45-16:26:45 | 79 | yes | `logs\round8-seq-phase9_config_validate_test.out` |
| Paths web | **PASS 40/40** | 16:26:47-16:26:52 | 40 | yes | `logs\round8-seq-phase9_paths_web_test.out` |
| Stop ownership | **PASS 28/28** | 16:26:52-16:27:16 | 28 | yes | `logs\round8-seq-phase9_stop_ownership_test.out` |
| Phase 8 logic | **PASS 20/20** | 16:27:16-16:27:16 | 20 | yes | `logs\round8-seq-phase8_logic_check.out` |
| Phase 8 smoke | **PASS 35/35** | 16:27:17-16:27:36 | 35 | yes | `logs\round8-seq-phase8_smoke.out` |
| Vault check | **PASS 7/7** (42 notes) | 16:27:36-16:27:38 | 7/7 (42 notes) | yes | `logs\round8-seq-phase2_vault_check.out` |

JSON copies taken right after each run: `logs\round8-seq-phase9-service-guard-test.json`, `logs\round8-seq-phase9-graph-tools-test.json`, `logs\round8-seq-phase9-memory-tools-test.json`, `logs\round8-seq-phase9-config-validate-test.json`, `logs\round8-seq-phase9-paths-web-test.json`, `logs\round8-seq-phase9-stop-ownership-test.json`, `logs\round8-seq-phase8-logic-check.json`, `logs\round8-seq-phase8-smoke.json`, `logs\round8-seq-phase2-vault-check.json`. Each has the same started/finished times as the table and the same count.

Guard detail (16:26:24-16:26:36): `jspace_prune_refuses_active_409: True`, `reject_post_large_body_no_abort: True`, and `reject_stress` = `{requests: 400, ok: true, errors: []}`.

## 2. Two-copy isolation: 18/18 runs exit 0

Two processes of each suite were started at the same time (16:28:02-16:29:07). Every pair passed with the full count in both copies and no error, traceback or `FAILED_RUN_LOG` line in any copy. Console copies: `logs\round8-iso-*-a.out` and `logs\round8-iso-*-b.out`.

| Suite (x2) | Exit codes | Result |
| --- | --- | --- |
| Service guard | 0 / 0 | PASS 48/48 both; 400-request stress ok in both |
| Graph tools | 0 / 0 | PASS 20/20 both |
| Memory tools | 0 / 0 | PASS 68/68 both |
| Config validate | 0 / 0 | PASS 79/79 both |
| Paths web | 0 / 0 | PASS 40/40 both |
| Stop ownership | 0 / 0 | PASS 28/28 both |
| Phase 8 logic | 0 / 0 | PASS 20/20 both |
| Phase 8 smoke | 0 / 0 | PASS 35/35 both, distinct per-run ports 51483 and 51484 (`logs\round8-iso-phase8_smoke-a.out`, `logs\round8-iso-phase8_smoke-b.out`) |
| Vault check | 0 / 0 | PASS 7/7 both (42 notes, 211 public files, 1,503 refs, 0 missing) |

No shared collision was seen. The smoke pair used different website ports and temp folders; the stop pair (`logs\round8-iso-phase9_stop_ownership_test-a.out`, `logs\round8-iso-phase9_stop_ownership_test-b.out`) and the vault pair both passed without a `PermissionError` or a retry error in their output.

**Live memory logs unchanged:** before the audit and after every batch, `logs\phase5-memory-service.log` stays 55,113 bytes, last write 14:05:46, sha256 `1ed2c49793482b963ab909907e176e0959897658e31a29f8bde4f44d8d1954c6`; `logs\phase5-memory-requests.jsonl` stays 331,104 bytes, last write 14:05:51, sha256 `c2e447860fba013913c23ccf0d69c5d6013f0816d7e925775d898c164ae598e0`. No test entry was appended in the sequential, isolation, stress or negative runs.

**Live DB hashes unchanged, no sidecars:** `memory\memory.db` 434,176 bytes sha256 `6356f90ec758a688c2517d890c98c5faeead7e5a677e60c8c5d04613f1451eac`; `graph\graph.db` 40,960 bytes sha256 `03143c7154ba9a0fa6210d63bd706bcedb0fe2a8f14fab453d6662215347fdc3`. `memory\` and `graph\` hold only their database file (no `-wal`, no `-shm`). `tmp\` holds only `phase9-image-red-square.png`.

## 3. Drain helper and stress repeats

`scripts\service_guard.py:222-247` has `drain_body(handler, cap=65536)`; the four services call it before a 403/415 reply (memory, J-Space, graph and website).

The guard suite's `reject_post_large_body_no_abort` check sends 400 rejected POSTs with an 8 KB body (100 bad-Origin each to J-Space, graph and memory, plus 100 `text/plain` to J-Space) and requires the exact 403/415. It ran to completion in six rounds: the sequential run, both isolation copies, and three extra sequential guard runs at 16:29:31-16:29:44, 16:29:46-16:29:59 and 16:30:01-16:30:16 (`logs\round8-stress-guard-1.out`, `logs\round8-stress-guard-2.out`, `logs\round8-stress-guard-3.out`). Every round had `reject_stress` = `{requests: 400, ok: true, errors: []}` and exit 0 with 48/48. That is **2,400 rejected 8 KB POSTs in this audit with no `ConnectionAbortedError`**.

## 4. Negative proof: broken J-Space copy and `.fail` log survival

Scratch copies and a wrapper lived in `tmp\_round8_neg\`; no project script was edited. The wrapper ran the guard suite against a scratch copy of `scripts\jspace_service.py` (the guard `start()` rebuilds the child path from the scripts folder, so the wrapper supplied its own `start()` for the scratch copy). The guard JSON output was redirected to my own log names, so the shared project JSON log was not touched. Scratch folder deleted at the end.

| Broken copy | Break | Exit | Failing check(s) | Fail copy |
| --- | --- | --- | --- | --- |
| `jspace_broken_age.py` | `if age < self.workspace_idle_seconds:` changed to `if False:` (idle-age 409 refusal disabled) | 1 | `jspace_prune_refuses_active_409`, `jspace_prune_refusal_keeps_workspace` | `logs\round8-neg-guard.fail-20261221-163513-12588.json` (from `logs\round8-neg-guard-run.out`) (removed in the fix pass 14 log cleanup; the file no longer exists; see `logs\fix-pass14-cleanup.txt`; fix pass 15 could not restore it because backups copy only vault, scripts, config and website, not logs) |
| `jspace_broken_start.py` | `raise RuntimeError("round8 deliberate startup break")` at line 2 | 1 | startup error: J-Space copy did not start | `logs\round8-neg-guard-exc.fail-20261221-163538-3584.json` (from `logs\round8-neg-guard-exc.out`) (removed in the fix pass 14 log cleanup; the file no longer exists; see `logs\fix-pass14-cleanup.txt`; fix pass 15 could not restore it because backups copy only vault, scripts, config and website, not logs) |

- **Requirement 5 is met:** the idle-age broken copy made the guard suite exit 1 and print `jspace_prune_refuses_active_409: False` (and `jspace_prune_refusal_keeps_workspace: False`), `FAILED_RUN_LOG: ...`, `RESULT: FAIL`. The `.fail` JSON has `pass: false`, 46 true checks, those two false checks, and no `error` or `traceback` key.
- **`.fail` copy survives a rerun:** the healthy guard run then wrote the same main log (`logs\round8-neg-guard.json`) and passed 48/48 (exit 0, `logs\round8-neg-guard-rerun.out`). The `.fail` copy `logs\round8-neg-guard.fail-20261221-163513-12588.json` was still there and still held the failed run. (removed in the fix pass 14 log cleanup; the file no longer exists; see `logs\fix-pass14-cleanup.txt`; fix pass 15 could not restore it because backups copy only vault, scripts, config and website, not logs)
- **Traceback:** the exception case (`logs\round8-neg-guard-exc.json`, `logs\round8-neg-guard-exc.fail-20261221-163538-3584.json`) has `pass: false`, `error: "RuntimeError: jspace_broken_start.py did not start; ..."` and a `traceback` key with 7 lines; it printed `ERROR:` and the traceback on the console. A pure check failure has no Python exception, so it has no `traceback` key. See NOTE 1. (removed in the fix pass 14 log cleanup; the file no longer exists; see `logs\fix-pass14-cleanup.txt`; fix pass 15 could not restore it because backups copy only vault, scripts, config and website, not logs)

## 5. Validate, vault check, download harness and dry runs

- **`llama-swap -validate`:** `tools\llama-swap\v284\llama-swap.exe -config config\llama-swap.yaml -validate` exit 0: `config is valid: 7 model(s), 0 peer(s)`.
- **Vault check (run at 16:27:36-16:27:38, before this report and before the two sibling round-8 reports appeared):** `RESULT: PASS`, exit 0, 7/7; 42 vault notes (1,280,832 bytes; mutable); backup bytes 35,430,296; 211 public files scanned; 0 unresolved wikilinks; 1,503 log refs checked, 0 missing; 0 forbidden personal name hits; 0 drive-letter restriction hits; floors 20/50/1. Output: `logs\round8-seq-phase2_vault_check.out`.
- **Download harness:** `python -B scripts\test_download_scripts.py --log logs\round8-download-test.log` exit 0; 55 `ASSERT PASS`, 0 `ASSERT FAIL`, `SUMMARY: PASS` (`logs\round8-download-harness.out`). The harness log `logs\round8-download-test.log` holds 12 `TEST:` blocks (sh and cmd space check, full download, skip, resume, SHA-256 mismatch, HTTP 404). The console copy prints the 55 assertion lines and not the 12 `TEST:` names.
- **Real dry runs (no network, hash the 8 model files):** `bash download-bubba.sh --dry-run` exit 0 (`logs\round8-dryrun-sh.out`); `cmd.exe /c` with argument conversion off running `download-bubba.cmd --dry-run` exit 0 (`logs\round8-dryrun-cmd.out`). Each printed 8 `SKIPPED` rows, `Total bytes: 12707151680`, `Verified bytes (OK + SKIPPED): 12707151680`, `RESULT: PASS`.
- **Backup slot:** `backups\slot2\2026-12-21-pass7` has 172 files / 2,864,283 bytes (vault 46 / 1,275,439; scripts 95 / 1,423,501; config 26 / 68,257; website 4 / 94,830; `backups-README.md` 2,256). It matches `logs\fix-pass7-backup.txt` (`RESULT: PASS`) and `19-fix-pass7.md`. Every rotation slot 1-5 holds `2026-12-21`; `backups\main` holds `2026-12-18`.

## 6. Accuracy check of `19-fix-pass7.md` and `18-swarm-round7-b-tests.md`

### 6.1 `19-fix-pass7.md` (current pass)

| Claim | Fresh check | Result |
| --- | --- | --- |
| Commits `aa82414a...` and record `8247856`; local only, no remote, tree clean | `git log` shows both commits; `git remote -v` empty; tree clean apart from the two sibling round-8 reports | true |
| Backup slot 172 files / 2,864,283 B; total 32,566,013 -> 35,430,296 B; log PASS | Slot and log match; vault check backup bytes 35,430,296 | true |
| Counts 48/20/68/79/40/28/20/35/7 | Fresh sequential runs match every count; JSON copies match | true |
| Isolation: 18/18 exit 0 with the same counts | Fresh two-copy run: 18/18 exit 0, same counts; smoke ports 51483/51484 | true |
| "One stop pair first hit a Windows `PermissionError` on the shared JSON replace; ... the stop and vault pairs then passed" | No `PermissionError` text in any log. The only stop fail log (`logs\phase9-stop-ownership-test.fail-20261221-143042-11772.json`, started 14:30:19, finished 14:30:42) shows `stop_wrapper_checks_exit_code: false` (27 true, 1 false) and no `error`/`traceback`; `scripts\phase9_stop_ownership_test.py` was modified at 14:31:17, after that failure; `Stop-Bubba.cmd` was last modified at 12:33:13. The 14:34 isolation stop pair passed both copies (`logs\fix-pass7-iso-stop-a.out`, `logs\fix-pass7-iso-stop-b.out`). Fresh stop pairs pass. | **not supported; see WARN 1** |
| Negative proof: broken J-Space copy exits 1, fails `jspace_prune_refuses_active_409`, keeps `logs\phase9-service-guard-test.fail-20261221-144025-6112.json` | Fail log exists (started 14:40:16), `pass: false`, `jspace_prune_refuses_active_409: false` and `jspace_prune_refusal_keeps_workspace: false`, 46 true; `logs\fix-pass7-negative-guard.out` ends `RESULT: FAIL`; fresh broken-copy run repeats the result (section 4) | true |
| "The guard and memory suites also store the full traceback in the JSON log and print it on error" | True for an exception (7-line traceback stored and printed in the fresh exception run). Check-only failures have no traceback (existing 14:40 fail log and fresh check-failure log) | true for errors; see NOTE 1 |
| Helper `phase9_jspace_fix_check.py` not run as a pair | Not run in this audit either; its lines 35-55 and 62-71 match the per-PID/free-port description | unchanged, not verified by run |
| `llama-swap -validate` exit 0, 7 models, 0 peers | Fresh run: exit 0, same line; `config\llama-swap.yaml` 5,911 bytes | true |
| Live DBs/configs unchanged; live memory log last write 14:05:46; no port or process left; `tmp\` only the PNG | DB hashes match; live log last writes 14:05:46 / 14:05:51; no listener 8080-8089; no Python or llama process; `tmp\` only the PNG | true |
| Final vault check: 42 notes, 1,280,808 bytes, 211 public files, 1,503 refs, 0 missing, 0 hits, 0 drive-rule hits, backup 35,430,296, PASS 7/7 | Fresh run at 16:27: 42 notes, 1,280,832 bytes (+24), 211 public files, 1,503 refs, 0 missing, 0 hits, backup 35,430,296, PASS 7/7 | all match except bytes; see NOTE 2 |
| Line refs (new code and tests) | Spot-checked: `jspace_service.py:145` `WorkspaceCapBusy`, `:174` idle setting, `:575-576` 409 reply; guard test `:155` busy config, `:232` prune checks, `:254` busy check, `:268` stress body, `:343` failed copy; `service_guard.py:222` `drain_body`, `:250` `test_port_base`; `memory_service.py:1329` request log, `:1382` drain; graph/website drain blocks; stop test `:291` immutable read, `:303` wrapper check; smoke `:27` temp dir; `phase9_jspace_fix_check.py:35` PID; clean-stop and graph immutable opens | all sampled refs match |

### 6.2 `18-swarm-round7-b-tests.md` (round-7 report, kept as written)

| Claim | Fresh check | Result |
| --- | --- | --- |
| Sequential counts 43/20/68/79/40/26/20/34/7 | Fresh runs now give 48/20/68/79/40/28/20/35/7. The differences are exactly the fix pass 7 additions (guard +5, stop +2, smoke +1) that `19-fix-pass7.md` lists. 18-b is the round-7 record on the fix pass 6 tree (`HEAD a1068a4`), and it matches the fix pass 6 counts in `17-fix-pass6.md` | historical; see NOTE 3 |
| Download harness: 12 tests, 55 asserts, 0 failures | Fresh: 12 `TEST:` blocks in the harness log, 55 `ASSERT PASS`, 0 `ASSERT FAIL`, PASS | true |
| `llama-swap -validate` exit 0, 7 models, 0 peers; config 5,911 bytes | Fresh: same; config 5,911 bytes | true |
| `download-bubba.sh` 332 lines sha256 `770686db...`; `download-bubba.cmd` 399 lines sha256 `99625954...` | Fresh: 332 / 399 lines and the same sha256 values for both files | true |
| Live DB hashes unchanged | Same two sha256 values now | true |
| Vault check 42 notes, 1,268,014 bytes, 209 public files, 1,485 refs | Historical at run C; fresh run at 16:27 is 42 notes, 1,280,832 bytes, 211 public files, 1,503 refs. Growth comes from fix pass 7 docs/vault edits, the `19-fix-pass7.md` report and the record commit | historical, expected |
| Negative proof table and broken-copy exits | Not re-run here (round-7 evidence on the old tree); the same checks now exist in the current suites and my fresh broken J-Space copy reproduces the exit-1 and named-check behavior | historical |

## 7. Findings

**FAIL: none.**

| ID | Severity | Finding and evidence | Why it matters | Smallest real fix |
| --- | --- | --- | --- | --- |
| 1 | **WARN** | **`19-fix-pass7.md` describes the first stop failure as a Windows `PermissionError` on the shared JSON replace, but the logs do not support that.** No log under `logs\` contains `PermissionError`. The only stop fail log is `logs\phase9-stop-ownership-test.fail-20261221-143042-11772.json`: started 14:30:19, finished 14:30:42, 27 true checks and `stop_wrapper_checks_exit_code: false`, `pass: false`, no `error` or `traceback` key. `scripts\phase9_stop_ownership_test.py` has mtime 14:31:17 (after that run) and `Stop-Bubba.cmd` has mtime 12:33:13. A `write_log` replace error would raise a traceback, not a false check. The 14:34 isolation stop pair passed both copies, and my fresh isolation stop pair passed both copies. The report also does not mention the 14:30 check failure at all. | The pass record names a cause and a mechanism that no evidence shows; a reader cannot tell what was actually fixed at 14:31, and the `PermissionError` retry in `sg.write_log` is untested by any recorded run. | Correct section 4 of `19-fix-pass7.md` to describe the real 14:30 stop failure (`stop_wrapper_checks_exit_code` false and the test change at 14:31), or record it as not evidenced. Separately prove the `PermissionError` retry with a small test (two writers on the same log) if that claim is kept. |
| 2 | **NOTE** | **A `.fail` copy is kept for every failed run, but a check-only failure has no `traceback` key.** The fresh check-failure log `logs\round8-neg-guard.fail-20261221-163513-12588.json` and the fix pass 7 log `logs\phase9-service-guard-test.fail-20261221-144025-6112.json` have `error`/`traceback` absent; the suite stores those keys only in its `except` block. The fresh exception case `logs\round8-neg-guard-exc.fail-20261221-163538-3584.json` has `error` and a 7-line `traceback`. The `.fail` copy survived a healthy rerun in both cases (section 4). | Requirement 4 says a failed run keeps a `.fail` copy "plus a traceback". For a plain false check there is no exception and therefore no traceback; the failed-check names are printed and stored in `checks`. | Optional: add a `failed_checks` list (and a short text field such as `failure_summary`) to the JSON for check-only failures, so the `.fail` copy carries a reason for the failure even without an exception. (removed in the fix pass 14 log cleanup; the file no longer exists; see `logs\fix-pass14-cleanup.txt`; fix pass 15 could not restore it because backups copy only vault, scripts, config and website, not logs) |
| 3 | **NOTE** | **Vault byte figure drift:** `19-fix-pass7.md` quotes 1,280,808 vault bytes; the fresh run gives 1,280,832 (+24). The record commit `8247856` replaced `PASS_COMMIT_HASH` (16 chars) with the 40-char pass hash in `vault\80 Work on the project\Logs\Phase 9 - Log.md` (one line, +24 bytes). The report marks the byte count as mutable. All other vault numbers match fresh runs: 42 notes, 211 public files, 1,503 log refs, 0 missing, backup 35,430,296 bytes. | Mutable size quoted in a report always drifts; the report already warns about it. | No change needed; or drop the byte figure and cite `logs\phase2-vault-check.json` only. |
| 4 | **NOTE** | **`18-swarm-round7-b-tests.md` numbers are round-7 history, not fresh numbers.** Its counts 43/20/68/79/40/26/20/34/7 and its vault figures (1,268,014 bytes, 209 public files, 1,485 refs) match the fix pass 6 tree at its date and cannot be reproduced on the current tree; fresh runs give 48/20/68/79/40/28/20/35/7 and 1,280,832 bytes / 211 public files / 1,503 refs. The diffs are the documented fix pass 7 additions and edits. Everything else checked in 18-b (harness 12/55, validate, config 5,911 B, download script line counts and sha256, DB hashes) matches today. | Historical reports should not be read as current claims; 19 explicitly keeps them as written. | No change needed; keep 18-b as history. |
| 5 | **NOTE** | **Sibling round-8 reports change vault totals.** The fresh vault run at 16:27:36 saw 211 public files and 1,503 refs, matching 19. `GamePlan/20-swarm-round8-a-code.md` and `GamePlan/20-swarm-round8-c-docs.md` appeared afterwards (16:37 and 16:31), and this report adds one more file; final totals are in section 10. | Mutable total, not a defect. | None. |

## 8. Looks good (no finding)

- All nine suites pass with the exact fix pass 7 counts; 345/345 checks are true.
- Two-copy isolation works for all nine suites: 18/18 exit 0, distinct smoke ports, distinct test folders and ports, no log replacement error, and no write to the live memory logs.
- The live memory and graph DBs are byte-identical after every run, with no sidecar files.
- The rejected-POST drain removes the earlier `ConnectionAbortedError`: six full 400-request stress rounds (2,400 rejected 8 KB POSTs) had zero errors.
- The `.fail-<stamp>-<pid>` copy mechanism works: a failed run keeps its own copy and a later passing rerun of the same log does not remove it.
- A broken J-Space copy exits 1 and names `jspace_prune_refuses_active_409`; the fix pass 7 fail log shows the same.
- `llama-swap -validate` exits 0 with 7 models and 0 peers; the vault check passes 7/7 with 0 missing refs, 0 name hits and 0 drive-rule hits.
- Download evidence reproduces: 12 tests, 55 asserts, 0 failures; both dry runs exit 0 with 8 `SKIPPED` rows, 12,707,151,680 total and verified bytes, `RESULT: PASS`.
- Fix pass 7 backup slot and log match every quoted file count and byte count.

## 9. Left open (needs a GPU, live stack, browser, or the owner)

Carried from `19-fix-pass7.md` section 5 and `18-swarm-round7-b-tests.md` section 9; nothing here was run in this audit.

1. **Real-embed memory edit/delete/search:** save, update, search (new text found, old text not), delete, recall on a temp DB with the real embed model; decide the orphan `raw`, `episodes`, `summaries`, `entities` rows; no retention policy chosen (round-4 N7, N8; round-2 W3).
2. **Model-driven tool calls:** 4B calls of memory and graph tools on temp copies, then read back; graph chats in Modes B/C/D.
3. **Crash/restart and interrupted writes:** stop/restart recall, parallel save and search, kill a service during a save and check SQLite integrity and row counts.
4. **Website (real browser):** Folders tab Browse/Save; six-tab row at 320, 360, 375 and 1280 px with no overflow and no console errors; full chat matrix (plain, memory, graph, J-Space; 3 runs each) in Modes B/C/D; multi-tab and long session; real phones and a second browser.
5. **Live error paths and concurrency:** kill a tool service or llama-swap mid-chat, force a timeout, recover; 3-5 parallel tool chats; one mode swap from two sessions.
6. **RAM soak:** 50+ sequential tool chats with per-process RAM sampling.
7. **Mode B and Ornith:** budget rerun against 11250 MiB and 19.2 GB with the desktop idle clarified; Ornith coding task on Mode B with the final build; Ornith edge prompt through the website chat with graph tools; rerun `scripts\phase9_preflight.py` live.
8. **Graph capacity:** fill a temp graph DB to 2,000 notes / 8,000 links and check refusals and latency; decide a memory capacity limit; optional 261k J-Space task in Mode D.
9. **Launchers live (no model):** run `Start-Bubba.cmd`, check health on 8080, 8084, 8087, 8088, 8089, run `Stop-Bubba.cmd` on the real stack, and stop a real recorded memory child; this exercises the wrapper exit-code block with real stop results.
10. **Earlier recorded items still open:** round-4 N1 (router availability config-only by design), N18 (old Phase 3-6 helper literals), N14 PARTLY (vault check skips unknown suffixes and scans line by line), N17 PARTLY (old pass record is history); `phase9_jspace_fix_check.py` was still not executed as a pair (unchanged from 19).
11. **Owner decisions:** revenue cap; embedding/reranker attribution wording; Ornith Qwen3.5 / Gemma 4 notices; NVIDIA CUDA EULA terms; upstream `llama-connect.exe` copyright string; publish target and handles; fresh-start proof and licence sign-off.

## 10. Final state after the audit

- Only project file written by this audit: this report. My console and JSON copies are `logs\round8-*`; the shared nine JSON logs were rewritten by the suites as in every run (the guard JSON holds the last stress run, `logs\round8-stress-guard-3.out` time; the other eight hold the last isolation run unless a later check rewrote them). The kept `logs\phase9-service-guard-test.fail-20261221-144025-6112.json` and `logs\phase9-stop-ownership-test.fail-20261221-143042-11772.json` were not touched.
- Scratch copies, wrapper and `tmp\_round8_neg\` were deleted; `tmp\` holds only `phase9-image-red-square.png`. No broken copy, temp vault or scratch file remains in the project.
- No model was loaded and no stack was started; no listener on 8080-8089; no Python or llama process is left.
- Live DB hashes unchanged with no sidecars; live memory logs unchanged at 14:05:46 / 14:05:51 with the hashes in section 2.
- `git status --short` shows the two sibling untracked reports (`GamePlan/20-swarm-round8-a-code.md`, `GamePlan/20-swarm-round8-c-docs.md`) and this report.
- Final vault check after this report was written (`python -B scripts/phase2_vault_check.py`, run from `the project root`, 16:40): `RESULT: PASS`, exit 0, 7/7; 42 vault notes (1,280,832 bytes; mutable); backup bytes 35,430,296; 214 public files scanned (211 + the two sibling round-8 reports + this report); 0 unresolved wikilinks; 1,503 log refs checked, 0 missing; 0 forbidden personal name hits; 0 drive-letter restriction hits; floors 20/50/1. It rewrote `logs\phase2-vault-check.json`.

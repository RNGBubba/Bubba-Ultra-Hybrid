# 24. Swarm audit round 10B: tests and evidence

Date: 2026-12-21 (machine clock 18:21-18:38). Read-only audit of tests and evidence of fix pass 9. No GPU work, no model load, no stack start. The only project file written by this audit is this report; my own console, JSON and text copies are under `logs\round10-*`. No source, config, data, test, vault note or past report was edited; no test bug blocked a run. HEAD `b9dafeb1bf4ec3dd7f0d08a3b5f339f244fc5c83` ("Record the fix pass 9 auditor follow-up hash and final vault check"), branch `main`, no remote. Pass-9 commits: `17dcb366` (fix pass 9), `d7c34cc7` (record hash), `2484c7e7` (auditor follow-up), `b9dafeb1` (second record hash); author `MrBubba <mrbubba@localhost>`. Before my report, `git status --short` showed two untracked files not mine: `GamePlan/24-swarm-round10-a-code.md` and `GamePlan/24-swarm-round10-c-docs.md` (sibling round-10 audits; the vault counts bound `24-c` between 18:23:02 and 18:25:50, and `24-a` appeared between the 18:31:40 and 18:35 checks; neither is mine).

This audit found no FAIL item and no WARN item. Findings: **FAIL 0, WARN 0, NOTE 4**.

## 1. Verdict and fresh counts

**CLEAN: 0 FAIL / 0 WARN / 4 NOTE.**

All nine no-GPU suites pass, run one at a time with `python -B` from `the project root` (18:21:35-18:23:02). Every count matches `23-fix-pass9.md` and `Phase 9 - Log` section 28. Each run exited 0; each JSON copy has `pass: true` and only true boolean checks (359 true checks in total). JSON copies were taken right after each run and have the started/finished times in the table.

| Suite | Result | Time (machine clock) | Pass-9 claim | Match | Console copy | JSON copy |
| --- | --- | --- | --- | --- | --- | --- |
| Service guard | **PASS 62/62** | 18:21:37-18:22:00 | 62 | yes | `logs\round10-seq-phase9_service_guard_test.out` | `logs\round10-seq-phase9-service-guard-test.json` |
| Graph tools | **PASS 20/20** | 18:22:01-18:22:04 | 20 | yes | `logs\round10-seq-phase9_graph_tools_test.out` | `logs\round10-seq-phase9-graph-tools-test.json` |
| Memory tools | **PASS 68/68** | 18:22:06-18:22:08 | 68 | yes | `logs\round10-seq-phase9_memory_tools_test.out` | `logs\round10-seq-phase9-memory-tools-test.json` |
| Config validate | **PASS 79/79** | 18:22:09 | 79 | yes | `logs\round10-seq-phase9_config_validate_test.out` | `logs\round10-seq-phase9-config-validate-test.json` |
| Paths web | **PASS 40/40** | 18:22:11-18:22:16 | 40 | yes | `logs\round10-seq-phase9_paths_web_test.out` | `logs\round10-seq-phase9-paths-web-test.json` |
| Stop ownership | **PASS 28/28** | 18:22:16-18:22:40 | 28 | yes | `logs\round10-seq-phase9_stop_ownership_test.out` | `logs\round10-seq-phase9-stop-ownership-test.json` |
| Phase 8 logic | **PASS 20/20** | 18:22:40 | 20 | yes | `logs\round10-seq-phase8_logic_check.out` | `logs\round10-seq-phase8-logic-check.json` |
| Phase 8 smoke | **PASS 35/35** | 18:22:41-18:23:00 | 35 | yes | `logs\round10-seq-phase8_smoke.out` | `logs\round10-seq-phase8-smoke.json` |
| Vault check | **PASS 7/7** (42 notes) | 18:23:01-18:23:02 | 7/7 (42 notes) | yes | `logs\round10-seq-phase2_vault_check.out` | `logs\round10-seq-phase2-vault-check.json` |

Text copies: `logs\round10-seq-phase8-logic-check.txt`, `logs\round10-seq-phase8-smoke.txt`. Run order and times are in `logs\round10-seq-times.txt`. No run failed.

Guard detail: the 13 new checks are all true (`jspace_prune_locked_file_409`, `jspace_prune_locked_file_restores_all`, `jspace_prune_vanished_file_no_409`, `jspace_prune_failed_save_restores`, `guard_failure_summary_label`, `run_guarded_system_exit_fail_copy`, `run_guarded_txt_is_plain_text`, `write_log_fail_copy_names_unique`, `run_guarded_locked_target_keeps_fail_copy`, `drain_reject_70kb_no_abort`, `drain_reject_1mb_no_abort`, `drain_reject_chunked_no_abort`, `drain_reject_over_2mb_413_no_abort`); `jspace_overcap_refusal_deletes_nothing: True`; `reject_stress` = `{requests: 400, ok: true, errors: []}` (`logs\round10-seq-phase9-service-guard-test.json`).

Vault run before this report: 42 vault notes, 1,313,073 bytes, backup bytes 42,921,316, 219 public files scanned, 1,542 log refs checked with 0 missing, 0 unresolved wikilinks, 0 forbidden personal name hits, 0 drive-letter restriction hits; floors 20/120/500, max drop share 0.10, `drift_messages: []`, previous totals 42/219/1,542, `baseline_reset: null`.

## 2. J-Space atomicity, for real

Scratch script under `tmp\_round10_neg\` (deleted after the runs); project files untouched. Output `logs\round10-jspace-atomic.out`, JSON `logs\round10-jspace-atomic.json`; all SHA-256 hashes are in the JSON. All three cases passed.

| Case | Setup | Result | Hashes before/after | `.trash` / side files |
| --- | --- | --- | --- | --- |
| Locked victim over HTTP | Scratch J-Space service on a free loopback port, data folder with 5 idle old files, cap 2 (4 planned victims), the 4th victim held open; `POST /tools/jspace_open` with the website Origin | **409**, error `workspace limit reached (2) and workspace 'ws-20200101-000004-old04' could not be removed (PermissionError: [WinError 32] ...); nothing was pruned; retry later`; 5 files before and after | 5 of 5 hashes identical (`unchanged: true`) | `.trash` empty (`[]`), no side files |
| Vanished planned file | In-process `JSpaceStore`, 3 idle old files, cap 1, idle grace 300 s; the oldest file is deleted after the listing, before the age check | No error, 200 shape (`ok: true`); new workspace `ws-20261221-182437-3c5a` created; `pruned_workspaces` = the other two victims (`old01`, `old02`); vanished `old00` not reported as pruned and gone | Recorded before (3) and after (new file only); the two pruned victims were byte-identical to their before hashes | `.trash` empty, no side files |
| Forced `_save` failure | In-process `JSpaceStore`, 4 idle old files, cap 1 (4 victims moved), `_save` patched to raise `OSError("round10 deliberate save failure")` | Exception `OSError: round10 deliberate save failure`; 4 files before and after; `pruned_total` 0 | 4 of 4 hashes identical (`restored_all: true`) | `.trash` empty, no side files |

Code: `scripts\jspace_service.py:307-424` (`open_workspace`; age check `:275-296`, move to trash `:348-368`, restore on move failure `:359-368`, save in try with restore `:374-387`, delete after clean save `:388-397`). The four in-process guard checks are also true in the fresh guard run (`logs\round10-seq-phase9-service-guard-test.json`).

## 3. Failure logs

Scratch wrappers and copies lived in `tmp\_round10_neg\` (deleted); no project script was edited.

| Case | Break | Exit | `.fail` copy | Content |
| --- | --- | --- | --- | --- |
| Check-only failure | Scratch copy of the config suite with one extra check forced false (`round10_deliberate_check_only_false`) | 1 | `logs\round10-neg-checkonly.fail-20261221-182547-4964.json` | `pass: false`, 79/80 checks true, one false check, `failure_summary` = `Check failure summary (no Python exception was raised):` / `round10_deliberate_check_only_false: FAILED`; **no `traceback` key**; console `logs\round10-neg-checkonly.out` (removed in the fix pass 14 log cleanup; the file no longer exists; see `logs\fix-pass14-cleanup.txt`; fix pass 15 could not restore it because backups copy only vault, scripts, config and website, not logs) |
| Uncaught exception | `sg.run_guarded` called with a function that raises `ValueError("round10 deliberate uncaught exception")` | 1 | `logs\round10-neg-uncaught.fail-20261221-182548-6940.json` (and `.txt`) | `pass: false`, `error: ValueError: round10 deliberate uncaught exception`, `checks.uncaught_exception: false`, real `Traceback (most recent call last)` (guard `run_guarded` frame + scratch frame); the `.txt` copy is plain text (`started:`, `ERROR:`, traceback, `RESULT: FAIL`); console `logs\round10-neg-uncaught.out` (removed in the fix pass 14 log cleanup; the file no longer exists; see `logs\fix-pass14-cleanup.txt`; fix pass 15 could not restore it because backups copy only vault, scripts, config and website, not logs) |
| Real config loader `SystemExit` | Config suite `main()` with the real `sc.load_memory` fed a scratch `memory.json` with host `0.0.0.0` (`require_loopback_host`) | 1 | `logs\round10-neg-configexit.fail-20261221-182548-11684.json` | `pass: false`, `exit_code: 1`, `error: SystemExit: memory.json service host must be 127.0.0.1, got '0.0.0.0'`, `checks.uncaught_system_exit: false`, real `Traceback (most recent call last)` ending in `phase3_slot_config.py:74` `SystemExit`; console printed `EXIT_CODE: 1` and `FAILED_RUN_LOG:` (`logs\round10-neg-configexit.out`) |

Code: `scripts\service_guard.py:336-385` (`write_log`), `:388-403` (`check_failure_summary`), `:406-410` (`fail_traceback`), `:413-425` (`_guarded_plain_text`), `:428-448` (`_finish_guarded_fail`), `:451-482` (`run_guarded`, `SystemExit` branch `:461-473`). The three related guard checks (`guard_failure_summary_label`, `run_guarded_system_exit_fail_copy`, `run_guarded_txt_is_plain_text`) are true in the fresh guard run.

## 4. Drain, clean close and stress rounds

**Specified bodies** (`tmp\_round10_neg\drain_close.py` against a scratch J-Space service on a free port; each case sent 3 times; `logs\round10-drain-close.out`, `logs\round10-drain-close.json`):

| Rejected POST | Status (3 of 3) | Error field | Client errors | `will_close` |
| --- | --- | --- | --- | --- |
| 70,000 B JSON, bad Origin | 403 | present | none | true (3 of 3) |
| 1,048,576 B JSON, bad Origin | 403 | present | none | true (3 of 3) |
| Chunked 70 x 16,384 B (~1.12 MB), bad Origin | 403 | present | none | true (3 of 3) |
| 2.1 MB JSON body (`{"x": "a" * 2_100_000}`), valid website Origin, `/tools/jspace_open` | 413 | contains `too large` | none | true (3 of 3) |

No `ConnectionAbortedError` and no close error was seen in any of the 12 requests. Code: `scripts\service_guard.py:36` (`DRAIN_CAP`), `:227-285` (`drain_body`), `:288-315` (`close_after_reply`); callers in all four services: J-Space `:541,592,597,601,630-632`, memory `:1336,1384,1389,1393,1421-1423`, graph `:914,967,972,976,1014-1016`, website `:1058,1160,1164,1168,1193-1195`.

**400-request stress rounds:** the guard suite's `reject_post_large_body_no_abort` (400 rejected 8 KB POSTs: 100 bad Origin each to J-Space, graph and memory, plus 100 `text/plain` to J-Space) ran to completion in six rounds: the sequential run, three extra sequential runs at 18:26:17-18:26:37, 18:26:39-18:26:59 and 18:27:01-18:27:23 (`logs\round10-stress-guard-1.out` to `-3.out`, JSON `logs\round10-stress-guard-1.json` to `-3.json`), and both isolation copies (section 6). Every round had `reject_stress` = `{requests: 400, ok: true, errors: []}`, 62/62 and exit 0. That is **2,400 rejected 8 KB POSTs in this audit with no client abort**.

**Residual gap (finding 1):** a chunked POST with a **valid** Origin is not parsed or drained (`read_json_object` reads only `Content-Length`). In a probe (`logs\round10-chunked-valid-probe.json`), a chunked 4 KB POST to `/tools/jspace_list` with the website Origin got 200 with `count: 0` (the body was ignored and treated as `{}`), and a chunked 132 x 16 KB (2,162,688 B) POST to the same path got **`ConnectionAbortedError: [WinError 10053]`** on the client with no reply. See finding 1.

## 5. Vault guard proofs

Scratch copies of `scripts\phase2_vault_check.py` under `tmp\_round10_neg\` used scratch log names, so the shared `logs\phase2-vault-check.json` kept its real previous totals and the real reset log stayed empty.

| Proof | Setup | Exit | Console line | JSON evidence |
| --- | --- | --- | --- | --- |
| Normal run | Real script, sequential run 18:23:01-18:23:02 | 0 | `RESULT: PASS`, no `DRIFT FAIL` | `logs\round10-seq-phase2-vault-check.json`: 7/7, `drift_messages: []`, floors 20/120/500, max drop 0.10 |
| Raised floor | Scratch copy with `MIN_VAULT_NOTES = 50` (`logs\round10-vault-floor.out`) | 1 | `DRIFT FAIL: vault notes count 42 is below the drift floor 50 (previous run none)` | `logs\round10-vault-floor.json`, fail copy `logs\round10-vault-floor.fail-20261221-182550-1940.json`: `pass: false`, only `vault_notes_found` false, `failure_summary`, no `traceback` key (removed in the fix pass 14 log cleanup; the file no longer exists; see `logs\fix-pass14-cleanup.txt`; fix pass 15 could not restore it because backups copy only vault, scripts, config and website, not logs) |
| Fake previous run (more than 10% drop) | Previous details 100 notes / 400 public files / 3,000 refs in `logs\round10-vault-drop.json` (`logs\round10-vault-drop.out`) | 1 | three `DRIFT FAIL:` lines: notes 42 is 58.0% below 100 (limit 10%, 90 expected); public files 220 is 45.0% below 400 (limit 360); log refs 1,542 is 48.6% below 3,000 (limit 2,700) | `logs\round10-vault-drop.json`, fail copy `logs\round10-vault-drop.fail-20261221-182551-13196.json`: `pass: false`, three checks false, three drift messages, `previous_totals` 100/400/3000, `failure_summary`, no `traceback` key (removed in the fix pass 14 log cleanup; the file no longer exists; see `logs\fix-pass14-cleanup.txt`; fix pass 15 could not restore it because backups copy only vault, scripts, config and website, not logs) |
| Reset with fake previous run | Same fake baseline; `--reset-baseline "round10 planned shrink test"` (`logs\round10-vault-reset-ok.out`) | 0 | `BASELINE RESET: ... previous={'vault_notes': 100, 'public_files': 400, 'log_refs': 3000} new={'vault_notes': 42, 'public_files': 220, 'log_refs': 1542} reason=round10 planned shrink test`; `RESULT: PASS` | `logs\round10-vault-reset-ok.json`: 7/7, `baseline_reset` and `details.baseline_reset` hold the same record (previous, new, reason, time), `drift_messages: []`; one matching JSON line appended to scratch `logs\round10-vault-resets.jsonl`; real `logs\phase2-vault-baseline-resets.jsonl` still 0 bytes |
| Reset with raised floor | Fake previous run plus `MIN_VAULT_NOTES = 50`; `--reset-baseline "round10 floor test"` (`logs\round10-vault-reset-floor.out`) | 1 | `BASELINE RESET: ... reason=round10 floor test`, then only `DRIFT FAIL: vault notes count 42 is below the drift floor 50 (previous run 100)`; no drop message | `logs\round10-vault-reset-floor.json`, fail copy `logs\round10-vault-reset-floor.fail-20261221-182555-8712.json`: `pass: false`, `baseline_reset` present, one drift message (removed in the fix pass 14 log cleanup; the file no longer exists; see `logs\fix-pass14-cleanup.txt`; fix pass 15 could not restore it because backups copy only vault, scripts, config and website, not logs) |
| Reset, no reason | `--reset-baseline` with no argument (`logs\round10-vault-noreason.out`) and with an empty string (`logs\round10-vault-emptyreason.out`) | 1 / 1 | `ERROR: SystemExit: --reset-baseline needs a non-empty reason argument`, `EXIT_CODE: 1` | Fail copies `logs\round10-vault-noreason.fail-20261221-182555-11532.json` and `logs\round10-vault-noreason.fail-20261221-182555-11900.json`: `pass: false`, `exit_code: 1`, real traceback; `logs\round10-vault-noreason.json` holds the guarded failure |

Code: `scripts\phase2_vault_check.py:13-33` (docstring), `:50` (`RESET_LOG`), `:56-59` (floors 20/120/500, `MAX_DROP_SHARE` 0.10), `:137-146` (reset reason parse), `:224-267` (previous totals, floors, drop check, reset record and reset-log line), `:288-303` (`failure_summary` and `sg.write_log`), `:312` (`DRIFT FAIL:` print). A reset skips only the drop loop condition (`reset_reason is None and ...` at `:243`); floors and all other checks still run. Normal run stays 7 checks.

## 6. Two-copy isolation: 18/18 exit 0

Two processes of each suite were started at the same time (about 18:27:42-18:29:13). Every pair passed with the full count and exit 0; no output contains `RESULT: FAIL`, `FAILED_RUN_LOG` or `Traceback`. Console copies: `logs\round10-iso-<script>-a.out` and `-b.out`; shared JSON copies: `logs\round10-iso-<log>.json` (and `.txt` for logic and smoke).

| Suite (x2) | Exit codes | Result |
| --- | --- | --- |
| Service guard | 0 / 0 | PASS 62/62 both; 400-request stress ok in both |
| Graph tools | 0 / 0 | PASS 20/20 both |
| Memory tools | 0 / 0 | PASS 68/68 both |
| Config validate | 0 / 0 | PASS 79/79 both |
| Paths web | 0 / 0 | PASS 40/40 both |
| Stop ownership | 0 / 0 | PASS 28/28 both |
| Phase 8 logic | 0 / 0 | PASS 20/20 both |
| Phase 8 smoke | 0 / 0 | PASS 35/35 both, distinct per-run website ports **59886** and **59888** (`logs\round10-iso-phase8_smoke-a.out:3`, `-b.out:3`; sequential run used 56431) |
| Vault check | 0 / 0 | PASS 7/7 both (42 notes; 0 unresolved, 0 missing, 0 hits) |

No shared collision was seen. The stop pair and the vault pair passed without a `PermissionError` or retry message in their output.

**Live memory logs unchanged:** before the audit and after every batch, `logs\phase5-memory-service.log` is sha256 `1ed2c49793482b963ab909907e176e0959897658e31a29f8bde4f44d8d1954c6` (55,113 bytes, last write 14:05:46); `logs\phase5-memory-requests.jsonl` is sha256 `c2e447860fba013913c23ccf0d69c5d6013f0816d7e925775d898c164ae598e0` (331,104 bytes, last write 14:05:51). No test entry was appended in any run.

**Live DB hashes unchanged, no sidecars:** `memory\memory.db` sha256 `6356f90ec758a688c2517d890c98c5faeead7e5a677e60c8c5d04613f1451eac`; `graph\graph.db` sha256 `03143c7154ba9a0fa6210d63bd706bcedb0fe2a8f14fab453d6662215347fdc3`. `memory\` and `graph\` hold only their database file (no `-wal`, `-shm` or journal).

## 7. Validate, download harness, dry runs, backup and final vault check

- **`llama-swap -validate`:** `tools\llama-swap\v284\llama-swap.exe -config config\llama-swap.yaml -validate` exit 0: `config is valid: 7 model(s), 0 peer(s)` (`logs\round10-validate.out`).
- **Download harness:** `python -B scripts/test_download_scripts.py --log logs\round10-download-test.log` exit 0; 12 `TEST:` blocks, 55 `ASSERT PASS`, 0 `ASSERT FAIL`, `SUMMARY: PASS` (`logs\round10-download-harness.out`, `logs\round10-download-test.log`).
- **Real dry runs (no network):** `bash download-bubba.sh --dry-run` exit 0 (`logs\round10-dryrun-sh.out`); `download-bubba.cmd --dry-run` exit 0 (`logs\round10-dryrun-cmd.out`). Each ends with `Total bytes: 12707151680`, `Verified bytes (OK + SKIPPED): 12707151680`, `RESULT: PASS`.
- **Backup slot and reset log:** `backups\slot1\2026-12-21-pass9` holds 195 files / 3,766,665 bytes; backups total 42,921,316 bytes (4,725 files); `logs\phase2-vault-baseline-resets.jsonl` exists and is 0 bytes (no real reset). Every number matches `23-fix-pass9.md` and the vault check.
- **Final vault check after this report was written** (`python -B scripts/phase2_vault_check.py`, run from `the project root`, see section 12): `RESULT: PASS`, exit 0, 7/7; 42 vault notes; backup bytes 42,921,316; 222 public files scanned (219 + sibling `24-swarm-round10-a-code.md` + this report; sibling `24-c-docs.md` was already in the 219); 0 unresolved wikilinks; 1,542 log refs checked, 0 missing; 0 forbidden personal name hits; 0 drive-letter restriction hits; floors 20/120/500 with a 10% drop limit; `drift_messages: []`. Output `logs\round10-final-vault.out`; it rewrote `logs\phase2-vault-check.json`.

## 8. Accuracy check of `23-fix-pass9.md`, section 28 and the four commits

| Claim | Fresh check | Result |
| --- | --- | --- |
| Four commits `17dcb366`, `d7c34cc7`, `2484c7e7`, `b9dafeb1`; local only, no remote; author `MrBubba` | `git log` shows all four; `git remote -v` empty; HEAD is `b9dafeb1` | true |
| Backup slot 195 files / 3,766,665 B; backups total 42,921,316 B; reset log empty | Counted fresh; matches | true |
| Counts 62/20/68/79/40/28/20/35/7; 359 true checks; every run exit 0 | Fresh sequential runs match every count and exit 0; 359 total true checks | true |
| Item 1: J-Space prune atomic; 4 new guard checks; `.trash` restore on lock and failed save; vanished file skipped | Guard checks true; locked HTTP 409 with 5/5 hashes identical and empty `.trash`; vanished skipped; failed save restored 4/4 | true |
| Item 2: `SystemExit` caught with `.fail` copy and real traceback; port base picked in `main()`; `.fail` copy before replace; vault check uses `sg.write_log` | Real config loader `SystemExit` exits 1 with `exit_code: 1`, real traceback, `.fail` copy; port calls at guard `:309`, graph `:67`, memory `:104`, paths web `:243`; code and guard checks match | true |
| Item 3: floors 20/120/500; `--reset-baseline` skips only the drop check, records `baseline_reset`, appends reset-log line, needs a reason; floors still enforced under reset | All five proofs reproduced (section 5); real reset log stays 0 bytes | true; reset-on-failed-run behavior is finding 2 |
| Item 4: `DRAIN_CAP` 1 MB; chunked drain; `close_after_reply` in all four services; 4 drain checks; stress stays | Code lines match; all four services call it; 4 checks true; 12 of 12 specified bodies clean; 2,400 stress POSTs clean | true; accepted-origin chunked body gap is finding 1 |
| Item 5: `.fail` counter `-1`, `-2`; temp name uses `time.time_ns()` | `scripts\service_guard.py:351-357` (counter) and `:359` (`time.time_ns()`) match; `write_log_fail_copy_names_unique` true | true |
| Item 6: check-only failure stores `failure_summary`, not `traceback`; nine suites updated; guard `:589-600` | Check-only copy has `failure_summary` and no `traceback` key; all nine suites store `failure_summary` and print it separately; guard lines `:590,598-601` | true |
| Item 7: `.txt` outputs get plain text | `run_guarded_txt_is_plain_text` true; uncaught `.txt` fail copy is plain text | true |
| Item 8: `_oldest_workspace` removed; smoke waits 0.1 s and polls twice; test-port window kept | No `_oldest_workspace` in `jspace_service.py`; `phase8_smoke.py:96-98`; `test_port_base` unchanged at `service_guard.py:318-333` | true; the item's `phase9_service_guard_test.py:309` ref is the port call already cited in item 2 (finding 4) |
| Item 9-14: smoke 35/35 wording, reading list sections 13 to 28, single backslashes and dated counts in `Start Here.md:49-52`, `19-fix-pass7.md:20,63,87`, `21-fix-pass8.md:15`, `jspace_service.py:15-24` docstring | `Start Here.md:3,26,49-52`; `Phase 8 - Log.md:120`; `Phase 8 - Website.md:39`; `19-fix-pass7.md` lines; `21-fix-pass8.md:15` Where cites `phase2_vault_check.py:52-59,152-153,227-266,295-301,312`; docstring lines 15-24 | true |
| Item 15-16: own `## Fix pass 8` / `## Fix pass 9` sections; `GamePlan\README.md` lists `22-swarm-round9-*.md` and `23-fix-pass9.md`; loop row says fix passes 1 to 9 done | `Graph and Graph RAG.md:177-187`; `Memory Overview.md:106-114`; `README.md:21,70` | true; round-10 reports are not listed yet (finding 3) |
| Final vault line: 42 notes, 219 public files, 1,542 refs, backup 42,921,316, PASS 7/7 | Fresh run at 18:23:01-18:23:02 gave every number, `drift_messages: []` | true |
| Proof files quoted in `23-fix-pass9.md` (negative-proofs summary 7 true; `fix-pass9-neg-guard.fail-...` with `failure_summary`, no `traceback` key, 61/62, only the over-cap check false; `fix-pass9-neg-config-exit...`) | Checked the three: summary 7 of 7 true; check-only fail copy matches; config-exit fail copy matches | true |
| Section 28 text matches the report and the fresh runs | Counts, proof list, left-open list and git paragraph match; history notes kept | true |
| Live DB hashes unchanged, no sidecars, live memory logs 14:05:46 / 14:05:51, no ports or processes, `tmp\` only the PNG | Checked before and after every batch; matches | true |

## 9. Findings

**FAIL: none. WARN: none.**

| ID | Severity | Finding and evidence | Why it matters | Smallest real fix |
| --- | --- | --- | --- | --- |
| 1 | **NOTE** | **A chunked POST with a valid Origin is not parsed or drained.** `read_json_object` (`scripts\service_guard.py:484-503`) reads only `Content-Length`; with `Transfer-Encoding: chunked` it sees 0 and returns `{}` without reading the body. Probe (`logs\round10-chunked-valid-probe.json`): chunked 4 KB POST to `/tools/jspace_list` with the website Origin returned 200 with an empty list (body ignored), and chunked 132 x 16 KB (2,162,688 B) returned `ConnectionAbortedError: [WinError 10053]` on the client with no reply. Fix pass 9 fixed drain for rejected POSTs (403/413/415) only; no standing test sends an accepted chunked POST. | A direct chunked client can be aborted on a large body, and a small chunked body is silently treated as `{}`. The website (`fetch` with a JSON string) and local scripts send `Content-Length`, so normal callers are not affected; the four specified drain cases are clean (section 4). | Optional: reject `Transfer-Encoding: chunked` in `read_json_object` with 400/415 after draining, or decode it up to the cap like `drain_body`; add one guard check. |
| 2 | **NOTE** | **A `--reset-baseline` run that still fails on a floor keeps the reset record and writes the new totals as the baseline.** Evidence: `logs\round10-vault-reset-floor.out` prints `BASELINE RESET:` and `DRIFT FAIL: ... floor 50`, exits 1; `logs\round10-vault-reset-floor.json` has `pass: false`, `baseline_reset` with new totals 42/220/1542 and `details` new totals; the scratch reset log `logs\round10-vault-resets.jsonl` got the second line for that failed run. The next normal run reads previous totals from that failed run JSON and compares against the new totals. | The failure is not hidden (exit 1, `.fail` copy, reset-log line with reason), but the baseline moves even when the reset run failed its floor check. | Optional: write the reset log line and `baseline_reset` only when the run passes (keep floors blocking the baseline move), or document that a failed reset still moves the baseline totals. |
| 3 | **NOTE** | **`GamePlan\README.md` does not list the round-10 reports yet.** Row 21 stops at `22-swarm-round9-*.md` (`:21`); `24-swarm-round10-a-code.md`, `24-swarm-round10-c-docs.md` and this report exist now. | Mutable doc index; a sibling round-10 report or the next pass can add the row. | Add `24-swarm-round10-*.md` (and `25-fix-pass10.md` when it exists) to the README row. |
| 4 | **NOTE** | **One small line ref in `23-fix-pass9.md` item 8 points at the port call, not a check.** The item 8 `Where` cell ends with `scripts\phase9_service_guard_test.py:309`; line 309 is `PORT_BASE = sg.test_port_base(os.getpid(), (0, 2, 4, 6))` inside `main()`, the same line item 2 already cites for the `SystemExit` path. The item 8 claims themselves (`_oldest_workspace` gone, smoke poll `:96-98`, test-port code `:318-333`) check out. | A reader of item 8 cannot see a check for the retained test-port window there. All other `Where` refs checked (items 1-7, 9-14, section 28) match. | Drop that ref from item 8 or move it under item 2 with the phrase "port pick line". |

## 10. Looks good (no finding)

- All nine suites pass with the exact fix pass 9 counts; 359/359 checks true; all exit 0.
- J-Space prune is atomic for real: a locked 4th victim over HTTP gives 409 with 5/5 identical hashes and an empty `.trash`; a vanished planned file is skipped with no 409; a forced `_save` failure restores all 4 moved files.
- Failure handling works end to end: check-only failure exits 1 with `failure_summary` and no `traceback` key; uncaught exception and a real config loader `SystemExit` each exit 1 with a `.fail` copy and a real traceback; `.txt` fail copies are plain text.
- Rejected POSTs at 70 KB, 1 MB, chunked ~1.12 MB (403) and a 2.1 MB body (413) get the right answer and a clean close on all 3 trials each, with no client abort; six full stress rounds (2,400 rejected 8 KB POSTs) had zero errors.
- The vault drift guard works: normal 7/7; raised floor and fake previous run give `DRIFT FAIL:` and exit 1 with `.fail` copies; `--reset-baseline "reason"` skips only the drop check, records `baseline_reset` and one reset-log line, still enforces floors, and exits 1 with no reason or an empty reason.
- Two-copy isolation works for all nine suites: 18/18 exit 0, smoke ports 59886 and 59888, no log replacement error, no live memory log or DB change.
- `llama-swap -validate` exits 0 with 7 models and 0 peers; download harness passes 12 tests / 55 asserts / 0 failures; both dry runs exit 0 with 12,707,151,680 total and verified bytes and `RESULT: PASS`.
- Backup slot, backups total, reset log size and every quoted `23-fix-pass9.md` count and proof file match.

## 11. What needs a GPU, the live stack, the browser or the owner

Carried from `23-fix-pass9.md` section 3 and `22-swarm-round9-b-tests.md` section 11; nothing here was run in this audit.

1. **Real-embed memory edit/delete/search:** save, update, search (new text found, old text not), delete, recall on a temp DB with the real embed model; decide the orphan `raw`, `episodes`, `summaries`, `entities` rows; no retention policy chosen (round-4 N7, N8; round-2 W3).
2. **Model-driven tool calls:** 4B calls of memory, graph and J-Space tools on temp copies, then read back; graph chats in Modes B/C/D.
3. **Crash/restart and interrupted writes:** stop/restart recall, parallel save and search, kill a service during a save and check SQLite integrity and row counts; a hard kill between the J-Space move to `.trash` and the save (no startup sweep yet).
4. **Website (real browser):** Folders tab Browse/Save; six-tab row at 320, 360, 375 and 1280 px with no overflow and no console errors; full chat matrix (plain, memory, graph, J-Space; 3 runs each) in Modes B/C/D; multi-tab and long session; real phones and a second browser.
5. **Live error paths and concurrency:** kill a tool service or llama-swap mid-chat, force a timeout, recover; 3-5 parallel tool chats; one mode swap from two sessions.
6. **RAM soak:** 50+ sequential tool chats with per-process RAM sampling.
7. **Mode B and Ornith:** budget rerun against 11250 MiB and 19.2 GB with the desktop idle clarified; Ornith coding task on Mode B with the final build; Ornith edge prompt through the website chat with graph tools; rerun `scripts\phase9_preflight.py` live.
8. **Graph capacity:** fill a temp graph DB to 2,000 notes / 8,000 links and check refusals and latency; decide a memory capacity limit; optional 261k J-Space task in Mode D.
9. **Launchers live (no model):** run `Start-Bubba.cmd`, check health on 8080, 8084, 8087, 8088, 8089, run `Stop-Bubba.cmd` on the real stack, and stop a real recorded memory child; this exercises the wrapper exit-code block with real stop results.
10. **Earlier recorded items still open:** round-4 N1 (router availability config-only by design), N18 (old Phase 3-6 helper literals), N14 PARTLY (vault check skips unknown suffixes and scans line by line), N17 PARTLY (old pass record is history); round-8 tests NOTE 3 (round-7 counts stay as history); test-port probe/start window (kept with reason in `23-fix-pass9.md` item 8); `--reset-baseline` has no standing suite check; `phase9_jspace_fix_check.py` was still not executed as a pair.
11. **Owner decisions:** revenue cap; embedding/reranker attribution wording; Ornith Qwen3.5 / Gemma 4 notices; NVIDIA CUDA EULA terms; upstream `llama-connect.exe` copyright string; publish target and handles; fresh-start proof and licence sign-off.

## 12. Final state after the audit

- Only project file written by this audit: this report. My console, JSON and text copies are `logs\round10-*`; the shared nine JSON logs were rewritten by the suites as in every run (the guard JSON holds the last isolation copy, 18:27:44-18:28:06; the other eight hold the last isolation copy unless a later check rewrote them). Old `logs\fix-pass9-*` fail copies and `logs\phase9-paths-web-test.fail-20261221-175035-9464.json` were not touched. (removed in the fix pass 14 log cleanup; the file no longer exists; see `logs\fix-pass14-cleanup.txt`; fix pass 15 could not restore it because backups copy only vault, scripts, config and website, not logs)
- Scratch scripts, copies, config files and the `tmp\_round10_neg\` folder were deleted; `tmp\` holds only `phase9-image-red-square.png`. No broken copy or scratch vault remains.
- No model was loaded and no stack was started; no listener on 8080-8089; no Python or llama process is left.
- Live DB hashes unchanged with no sidecars; live memory logs unchanged at 14:05:46 / 14:05:51 with the hashes in section 6.
- `git status --short` shows the untracked round-10 reports `GamePlan/24-swarm-round10-a-code.md`, `24-swarm-round10-b-tests.md` and `24-swarm-round10-c-docs.md`; nothing was committed by this audit.
- Final vault check after this report was written (`python -B scripts/phase2_vault_check.py`, run from `the project root`, 18:38): `RESULT: PASS`, exit 0, 7/7; 42 vault notes (size mutable, in `logs\phase2-vault-check.json`); backup bytes 42,921,316; 222 public files scanned (219 + `24-swarm-round10-a-code.md` + this report); 0 unresolved wikilinks; 1,542 log refs checked, 0 missing; 0 forbidden personal name hits; 0 drive-letter restriction hits; floors 20/120/500 with a 10% drop limit. Output: `logs\round10-final-vault.out`; it rewrote `logs\phase2-vault-check.json`.

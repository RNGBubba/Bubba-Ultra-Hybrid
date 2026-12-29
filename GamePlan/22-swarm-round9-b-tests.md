# 22. Swarm audit round 9B: tests and evidence

Date: 2026-12-21 (machine clock 17:04-17:27). Read-only audit of tests and evidence of fix pass 8. No GPU work, no model load, no stack start. The only project file written by this audit is this report; my own console, JSON and text copies are under `logs\round9-*`. No source, config, data, test, vault note or past report was edited; no test bug blocked a run. HEAD `d228135b935e6d3ad4f22c47167f6308b04e20ea` ("Record the fix pass 8 commit hash in the report and Phase 9 log"), pass commit `568f88c1a422f76683075287616799aeab9f6076`, branch `main`, no remote. Both commits are by `MrBubba <mrbubba@localhost>`; the pass commit changes 27 files (+903/-110), the record commit changes 2 files (+2/-2). Before my report, `git status --short` showed one untracked file not mine: `GamePlan/22-swarm-round9-c-docs.md` (sibling round-9 docs audit). Sibling `GamePlan/22-swarm-round9-a-code.md` appeared at 17:24:20, after my final vault run at 17:23; both sibling reports are not mine.

This audit found no FAIL item and no WARN item. Findings: **FAIL 0, WARN 0, NOTE 5**.

## 1. Verdict and fresh counts

**CLEAN: 0 FAIL / 0 WARN / 5 NOTE.**

All nine no-GPU suites pass, run one at a time with `python -B` from `the project root`. Every count matches `21-fix-pass8.md` (guard 49) and the docs (`vault\Start Here.md` line 49; `vault\80 Work on the project\Logs\Phase 9 - Log.md` section 27). Each run exited 0; each JSON copy has `pass: true` and only true boolean checks (346 true checks in total). JSON copies were taken right after each run and have the same started/finished times as the table.

| Suite | Result | Time (machine clock) | Pass-8 claim | Match | Console copy | JSON copy |
| --- | --- | --- | --- | --- | --- | --- |
| Service guard | **PASS 49/49** | 17:07:55-17:08:09 | 49 | yes | `logs\round9-seq-guard.out` | `logs\round9-seq-phase9-service-guard-test.json` |
| Graph tools | **PASS 20/20** | 17:08:11-17:08:13 | 20 | yes | `logs\round9-seq-graph.out` | `logs\round9-seq-phase9-graph-tools-test.json` |
| Memory tools | **PASS 68/68** | 17:08:15-17:08:18 | 68 | yes | `logs\round9-seq-memory.out` | `logs\round9-seq-phase9-memory-tools-test.json` |
| Config validate | **PASS 79/79** | 17:08:18-17:08:19 | 79 | yes | `logs\round9-seq-config.out` | `logs\round9-seq-phase9-config-validate-test.json` |
| Paths web | **PASS 40/40** | 17:09:16-17:09:22 | 40 | yes | `logs\round9-seq-paths.out` | `logs\round9-seq-phase9-paths-web-test.json` |
| Stop ownership | **PASS 28/28** | 17:08:19-17:08:43 | 28 | yes | `logs\round9-seq-stop.out` | `logs\round9-seq-phase9-stop-ownership-test.json` |
| Phase 8 logic | **PASS 20/20** | 17:08:43 | 20 | yes | `logs\round9-seq-logic.out` | `logs\round9-seq-phase8-logic-check.json` |
| Phase 8 smoke | **PASS 35/35** | 17:08:44-17:09:03 | 35 | yes | `logs\round9-seq-smoke.out` | `logs\round9-seq-phase8-smoke.json` |
| Vault check | **PASS 7/7** (42 notes) | 17:09:03-17:09:05 | 7/7 (42 notes) | yes | `logs\round9-seq-vault.out` | `logs\round9-seq-phase2-vault-check.json` |

Text copies: `logs\round9-seq-phase8-logic-check.txt`, `logs\round9-seq-phase8-smoke.txt`. My first paths-web launch at 17:08:19 had a broken shell argument (it tried to open `scripts\web`, rc 2) and never ran the suite; I reran it alone and the table shows that run. No other run failed.

Guard detail: `jspace_overcap_refusal_deletes_nothing: True`, `jspace_prune_refuses_active_409: True`, `jspace_prune_refusal_keeps_workspace: True`, `reject_post_large_body_no_abort: True`, `reject_stress` = `{requests: 400, ok: true, errors: []}` (`logs\round9-seq-phase9-service-guard-test.json`).

Vault run before this report: 42 vault notes, 1,293,178 bytes (mutable), backup bytes 39,154,651, 215 public files scanned, 1,519 log refs checked with 0 missing, 0 unresolved wikilinks, 0 forbidden personal name hits, 0 drive-letter restriction hits; floors 40/190/1400, max drop share 0.10, `drift_messages: []`, previous totals 42/215/1,519.

## 2. Failure handling: broken copies, `.fail` copies, tracebacks, reruns

Scratch copies and wrappers lived in `tmp\_round9_neg\`; no project script was edited. A wrapper loaded the guard suite, sent `OUT_JSON` to my own log name, and replaced `start()` so the J-Space service came from a scratch copy (the guard's own `start()` rebuilds the child path from the scripts folder). The guard JSON copies are in `logs\round9-neg-*.json`; the shared project JSON log was not touched by these runs.

| Case | Break | Exit | Failing check(s) | Fail copy | Traceback |
| --- | --- | --- | --- | --- | --- |
| Check-only break | old partial-prune loop in a scratch `jspace_broken_age.py` (idle old file deleted before the fresh file is refused) | 1 | `jspace_overcap_refusal_deletes_nothing` only; 48/49 true | `logs\round9-neg-guard.fail-20261221-171208-9240.json` | 3-line summary starting `Traceback (no Python exception was raised; one or more checks failed):`, names the check `FAILED` (removed in the fix pass 14 log cleanup; the file no longer exists; see `logs\fix-pass14-cleanup.txt`; fix pass 15 could not restore it because backups copy only vault, scripts, config and website, not logs) |
| Startup exception | scratch `jspace_broken_start.py` raises `RuntimeError("round9 deliberate startup break")` at line 2 | 1 | startup error: J-Space copy did not start; 7/8 true, `error: False` | `logs\round9-neg-guard-exc.fail-20261221-171218-10964.json` | real 7-line Python traceback; console printed `ERROR:` and the traceback (removed in the fix pass 14 log cleanup; the file no longer exists; see `logs\fix-pass14-cleanup.txt`; fix pass 15 could not restore it because backups copy only vault, scripts, config and website, not logs) |
| Uncaught exception | `sg.run_guarded` called with a function that raises `ValueError("round9 deliberate uncaught exception")` | 1 | `uncaught_exception: False` | `logs\round9-neg-uncaught.fail-20261221-171248-12768.json` | real 7-line Python traceback; main log also written (removed in the fix pass 14 log cleanup; the file no longer exists; see `logs\fix-pass14-cleanup.txt`; fix pass 15 could not restore it because backups copy only vault, scripts, config and website, not logs) |

- **Exit 1 and `.fail` copy:** each broken run exited 1, printed `FAILED_RUN_LOG:` with the `.fail` path, and printed `RESULT: FAIL`. The check-only fail copy has `pass: false`, 48 true checks, the one false check, and a `traceback` key (summary). The two exception fail copies have `pass: false`, `error`, and a real `Traceback (most recent call last)` (outputs `logs\round9-neg-guard.out`, `logs\round9-neg-guard-exc.out`, `logs\round9-neg-uncaught.out`).
- **A passing rerun does not overwrite or delete the `.fail` copy:** a healthy guard run then wrote the same main logs (`logs\round9-neg-guard.json` 49/49, `logs\round9-neg-guard-exc.json` 49/49, both exit 0: `logs\round9-neg-guard-rerun.out`, `logs\round9-neg-guard-exc-rerun.out`). The `.fail` copies stayed on disk with their failed content (2,654 / 1,455 / 601 bytes; main logs 2,444 / 2,444 / 171 bytes). A passing rerun after the uncaught case also kept the `.fail` copy (`logs\round9-neg-uncaught-rerun.out`).
- **Code check:** all nine suites call `sg.fail_traceback` or `sg.check_failure_traceback` before writing the log and exit through `sys.exit(sg.run_guarded(main, ...))`: guard `:358,:372`, graph `:181,:195`, memory `:414,:428`, config `:67,:432`, paths `:445,:459`, stop `:72,:371`, logic `:39,:167`, smoke `:298,:311`, vault `:256,:306`. Helper definitions: `scripts\service_guard.py:269` `write_log`, `:297` `check_failure_traceback`, `:316` `fail_traceback`, `:323` `run_guarded`.

## 3. Vault drift floors

Scratch copies of `scripts\phase2_vault_check.py` under `tmp\_round9_neg\` pointed `OUT_JSON` at my own log names, so the shared `logs\phase2-vault-check.json` kept its real previous totals.

| Proof | Setup | Exit | Console line | JSON evidence |
| --- | --- | --- | --- | --- |
| Raised floor | `MIN_VAULT_NOTES = 50` in the scratch copy (`logs\round9-drift-floor.out`) | 1 | `DRIFT FAIL: vault notes count 42 is below the drift floor 50 (previous run none)` | `logs\round9-drift-floor.json` and `logs\round9-drift-floor.fail-20261221-171310-1832.json`: `pass: false`, `vault_notes_found: False`, one drift message, traceback summary (removed in the fix pass 14 log cleanup; the file no longer exists; see `logs\fix-pass14-cleanup.txt`; fix pass 15 could not restore it because backups copy only vault, scripts, config and website, not logs) |
| Fake previous run (more than 10% drop) | previous details 100 notes / 400 public files / 3,000 log refs in `logs\round9-drift-drop.json` (`logs\round9-drift-drop.out`) | 1 | `DRIFT FAIL: vault notes count 42 is 58.0% below the previous run (100); limit is 10% (90 or more expected)`, and the same for public files (215 vs 400, 46.2%, limit 360) and log refs (1,519 vs 3,000, 49.4%, limit 2,700) | `logs\round9-drift-drop.json` and `logs\round9-drift-drop.fail-20261221-171311-13132.json`: `pass: false`, `vault_notes_found`, `public_files_scanned` and `vault_log_refs_exist` all false, three drift messages, `previous_totals` 100/400/3000, traceback summary (removed in the fix pass 14 log cleanup; the file no longer exists; see `logs\fix-pass14-cleanup.txt`; fix pass 15 could not restore it because backups copy only vault, scripts, config and website, not logs) |
| Normal run | real script, sequential run at 17:09:03-17:09:05 | 0 | `RESULT: PASS`, `DRIFT FAIL` absent | `logs\round9-seq-phase2-vault-check.json`: 7/7, `drift_messages: []`; floors printed as 40/190/1400, max drop 0.10 |

Code: floors `scripts\phase2_vault_check.py:41-44`, previous details read `:127-132`, drift checks and messages `:199-232`, `DRIFT FAIL` print `:281`.

## 4. J-Space all-or-nothing over the cap

- **Guard check:** `logs\round9-seq-phase9-service-guard-test.json` has `jspace_overcap_refusal_deletes_nothing: True` (check at `scripts\phase9_service_guard_test.py:268-280`: cap 1 folder with one idle file plus the fresh workspace; 409 and both files stay).
- **Direct multi-file proof** (`tmp\_round9_neg\jspace_direct.py`, cap 1 and idle grace 300 s, scratch data folder with three files: two idle old files and one fresh file; `logs\round9-jspace-overcap.json`, `logs\round9-jspace-overcap.out`): POST `/tools/jspace_open` returned **409**, error `workspace limit reached (1) and workspace 'ws-20261221-fresh' is still in use (idle 1 s < 300 s grace); nothing was pruned; retry later`; the three files and their SHA-256 hashes were identical before and after (`unchanged: true`, `nothing_deleted: true`). The folder was two over the cap, so one old idle file would have been removed by the old loop; nothing was removed.
- **Control:** the same shape with three idle old files returned 200, pruned all three old files, and left one new workspace (`pruned_workspaces` length 3, `files_after` has only the new file).
- Code: prune plan and age check before any unlink at `scripts\jspace_service.py:319-330`, delete loop after `:330-338`; `_sorted_workspaces` at `:243`.

## 5. Two-copy isolation: 18/18 exit 0

Two processes of each suite were started at the same time (about 17:13:32-17:14:50; the first outputs closed at 17:13:45 and the last at 17:14:50). Every pair passed with the full count in both console copies and no error, traceback or `FAILED_RUN_LOG` line in any copy. Console copies: `logs\round9-iso-<suite>-a.out` and `logs\round9-iso-<suite>-b.out`; shared JSON copies: `logs\round9-iso-<log>.json` (and `.txt` for logic and smoke).

| Suite (x2) | Exit codes | Result |
| --- | --- | --- |
| Service guard | 0 / 0 | PASS 49/49 both; 400-request stress ok in both |
| Graph tools | 0 / 0 | PASS 20/20 both |
| Memory tools | 0 / 0 | PASS 68/68 both |
| Config validate | 0 / 0 | PASS 79/79 both |
| Paths web | 0 / 0 | PASS 40/40 both |
| Stop ownership | 0 / 0 | PASS 28/28 both |
| Phase 8 logic | 0 / 0 | PASS 20/20 both |
| Phase 8 smoke | 0 / 0 | PASS 35/35 both, distinct per-run website ports 63108 and 63109 (`logs\round9-iso-smoke-a.out`, `logs\round9-iso-smoke-b.out`) |
| Vault check | 0 / 0 | PASS 7/7 both (42 notes, 216 public files, 1,519 refs, 0 missing; 215 + the sibling round-9 docs report) |

No shared collision was seen. The stop pair and the vault pair passed without a `PermissionError` or retry message in their output.

**Live memory logs unchanged:** before the audit and after every batch, `logs\phase5-memory-service.log` stays 55,113 bytes, last write 14:05:46, sha256 `1ed2c49793482b963ab909907e176e0959897658e31a29f8bde4f44d8d1954c6`; `logs\phase5-memory-requests.jsonl` stays 331,104 bytes, last write 14:05:51, sha256 `c2e447860fba013913c23ccf0d69c5d6013f0816d7e925775d898c164ae598e0`. No test entry was appended in the sequential, isolation, stress, drain or negative runs.

**Live DB hashes unchanged, no sidecars:** `memory\memory.db` sha256 `6356f90ec758a688c2517d890c98c5faeead7e5a677e60c8c5d04613f1451eac`; `graph\graph.db` sha256 `03143c7154ba9a0fa6210d63bd706bcedb0fe2a8f14fab453d6662215347fdc3`. `memory\` and `graph\` hold only their database file.

## 6. Stress rounds and drain-gap status

The guard suite's `reject_post_large_body_no_abort` sends 400 rejected POSTs with an 8 KB body (100 bad Origin each to J-Space, graph and memory, plus 100 `text/plain` to J-Space) and requires the exact 403/415 (`scripts\phase9_service_guard_test.py:282-316`). It ran to completion in six rounds: the sequential run, both isolation copies, and three extra sequential guard runs at 17:15:00-17:15:14, 17:15:16-17:15:30 and 17:15:32-17:15:45 (`logs\round9-stress-guard-1.out`, `-2.out`, `-3.out`; JSON copies `logs\round9-stress-guard-1.json` to `-3.json`). Every round had `reject_stress` = `{requests: 400, ok: true, errors: []}`, 49/49 and exit 0. That is **2,400 rejected 8 KB POSTs in this audit with no `ConnectionAbortedError`**.

**Drain-gap claim (round-8 code NOTE 2, listed as still open in `21-fix-pass8.md` section 3):** still open in the code. `scripts\service_guard.py:223` is `drain_body(handler, cap=65536)`; `:232-238` read `Content-Length` and return 0 when it is absent or 0, so a `Transfer-Encoding: chunked` body is not drained, and `:239` caps the read at 65,536 bytes for larger bodies. There is no other drain before the 403/415 reply in any of the four services (`drain_body` callers: graph `:965,:970,:974`, J-Space `:540,:545,:549`, memory `:1382,:1387,:1391`, website `:1158,:1162,:1166`).

I also measured the behaviour on this machine against a scratch J-Space test service (bad Origin, so the expected reply is 403; output `logs\round9-drain-gap.out`, JSON `logs\round9-drain-gap.json`):

| Rejected POST | Requests | Statuses seen | Client errors |
| --- | --- | --- | --- |
| 8 KB JSON (control) | 20 | 403 | 0 |
| 64 KB JSON (control at the cap) | 20 | 403 | 0 |
| 70 KB JSON (over the cap) | 20 | 403 | 0 |
| 1 MB JSON (over the cap) | 5 | 403 | 0 |
| 32 KB chunked JSON (4 x 8 KB chunks) | 20 | 403 | 0 |
| 4 KB chunked `text/plain` (bad Origin, so 403 first) | 10 | 403 | 0 |

So the code gap is real by inspection, but this run did not reproduce a client abort for bodies over 64 KB or chunked bodies: all 95 requests returned 403 with no error. The gap stays a NOTE (see finding 1).

## 7. Validate, download harness, dry runs, backup and final vault check

- **`llama-swap -validate`:** `tools\llama-swap\v284\llama-swap.exe -config config\llama-swap.yaml -validate` exit 0: `config is valid: 7 model(s), 0 peer(s)` (`logs\round9-validate.out`).
- **Download harness:** `python -B scripts/test_download_scripts.py --log logs\round9-download-test.log` exit 0; 55 `ASSERT PASS`, 0 `ASSERT FAIL`, `LOG: logs\round9-download-test.log` (`logs\round9-download-harness.out`). The harness log holds 12 `TEST:` blocks: sh and cmd space check, full download, skip, resume, SHA-256 mismatch, HTTP 404 (`logs\round9-download-test.log`).
- **Real dry runs (no network):** `bash download-bubba.sh --dry-run` exit 0 (`logs\round9-dryrun-sh.out`); `download-bubba.cmd --dry-run` exit 0 (`logs\round9-dryrun-cmd.out`). Each ends with `Total bytes: 12707151680`, `Verified bytes (OK + SKIPPED): 12707151680`, `RESULT: PASS`.
- **Backup slot:** `backups\slot1\2026-12-21-pass8` has 195 files / 3,724,355 bytes (vault 46 / 1,288,257; scripts 118 / 2,270,755; config 26 / 68,257; website 4 / 94,830; `backups-README.md` present). Backups total 39,154,651 bytes. Every number matches `21-fix-pass8.md` and the vault check.
- **`.obsidian/`:** `vault/.obsidian` and `GamePlan/.obsidian` exist locally, are ignored by `.gitignore:21-22` (comment at `:19-20`), and `git ls-files` shows no Obsidian file tracked. Matches item 9.

## 8. Accuracy check of `21-fix-pass8.md` and the round-8 tests findings

### 8.1 `21-fix-pass8.md` (current pass)

| Claim | Fresh check | Result |
| --- | --- | --- |
| Commits `568f88c...` and record `d228135`; local only, no remote | `git log` shows both; `git remote -v` empty | true |
| Backup slot 195 files / 3,724,355 B; backups total 39,154,651 B; log PASS | Slot matches on file count, byte count and per-folder numbers | true |
| Counts 49/20/68/79/40/28/20/35/7; 346 true checks; every run exit 0 | Fresh sequential runs match every count and exit 0; JSON copies all `pass: true` with only true checks; 346 total | true |
| Item 1: J-Space prune all or nothing; new guard check; broken copy exits 1 and names only that check | Guard check true; direct multi-file over-cap case 409 with zero deletions; broken old-loop copy exits 1 with only `jspace_overcap_refusal_deletes_nothing` false | true |
| Item 2: fail copies and tracebacks in every suite; wrappers in stop, config, logic; all exit through `run_guarded` | Check-only failure keeps `.fail` copy with summary traceback; startup and uncaught exceptions keep `.fail` copies with real tracebacks; healthy reruns keep the `.fail` copies; all nine suites store a traceback and call `run_guarded` | true |
| Item 3: floors 40/190/1400 and 10% drop limit; raised floor and fake previous run fail with `.fail` copy and traceback | Both proofs reproduced with `DRIFT FAIL:` lines and `.fail` copies; normal run 7/7 | true; `Where` ref `:290-292` is off (finding 3) |
| Item 4: `19-fix-pass7.md` section 4 records the real 14:30 stop failure and run order | Lines 49 and 63 show isolation first (14:32-14:34), negative (14:40), sequential (14:42-14:43), the 14:30:19-14:30:42 `stop_wrapper_checks_exit_code` failure and the 14:31:17 correction; row 10 relabelled | true |
| Item 5: section 5 lists round-7 tests N4 and closing line is accurate | Lines 77 and 81 show the N4 bullet and the reworded closing line | true |
| Item 6: Decision `:25` and `:139` relabelled fix pass 5 counts; title/status/heading/guard/vault rows/pass-8 counts | Matches `Decision - Paths and Setup.md:1,3,25,45,53,128-140`; guard row 49/49, floors 40/190/1400 with 10% limit, pass-8 backup and `.obsidian/` bullet present | true |
| Item 7: `19-fix-pass7.md:87` quotes 1,280,832 bytes; `17-fix-pass6.md:44` points to the current section | Line 87 says 1,280,832 bytes (marked mutable) and 214 public files; line 44 says section 27 (pass 7 in 26, pass 5 in 24) | true |
| Item 8: public file count 214 in the pass-7 report; 215 after `21-fix-pass8.md` | Fresh vault run before this report: 215 public files (214 + `21-fix-pass8.md`); 42 notes, 1,519 refs | true |
| Item 9: `.obsidian/` stays out; `.gitignore:19-22` comment and rules; recorded in vault | `.gitignore:19-22` matches; `git check-ignore` matches both folders; Decision `:133` and `Start Here.md:49` record it | true; `Start Here.md:49-50` has a double-backslash path typo (finding 4) |
| Final vault line: 42 notes, 215 public files, 1,519 refs, 0 missing, 0 hits, 0 drive-rule hits, backup 39,154,651, floors 40/190/1400, 10% limit, PASS 7/7 | Fresh run at 17:09:03-17:09:05 gave every number, `drift_messages: []`, PASS 7/7 | true |
| Live DB hashes unchanged, no sidecars, live memory logs 14:05:46 / 14:05:51, no ports or processes, `tmp\` only the PNG | All checked before and after every batch; `tmp\` at audit start held only `phase9-image-red-square.png` | true |

### 8.2 Round-8 tests findings (20-b) status

| Round-8 item | Status after pass 8 | Fresh check |
| --- | --- | --- |
| WARN 1: `19-fix-pass7.md` stop `PermissionError` claim not supported | Closed | `19-fix-pass7.md:49,63` now record the real 14:30 `stop_wrapper_checks_exit_code: false` failure and the 14:31:17 fix; the `PermissionError` retry is described only as a mechanism with no recorded trigger |
| NOTE 2: check-only failure had no `traceback` key | Closed | Check-only fail copies now carry a traceback summary (`logs\round9-neg-guard.fail-20261221-171208-9240.json`); real exceptions carry a real traceback (removed in the fix pass 14 log cleanup; the file no longer exists; see `logs\fix-pass14-cleanup.txt`; fix pass 15 could not restore it because backups copy only vault, scripts, config and website, not logs) |
| NOTE 3: vault byte figure mutable | Still marked mutable in `19-fix-pass7.md:87` | Fresh vault bytes are 1,293,178 (report already says mutable and points to the JSON log) |
| NOTE 4: `18-swarm-round7-b-tests.md` is round-7 history | Kept as history | Not re-run here; no change claimed |
| NOTE 5: sibling reports change vault totals | Handled | Fresh run before this report: 215 public files; final numbers after this report and the sibling round-9 reports are in section 12 |

## 9. Findings

**FAIL: none. WARN: none.**

| ID | Severity | Finding and evidence | Why it matters | Smallest real fix |
| --- | --- | --- | --- | --- |
| 1 | **NOTE** | **Round-8 code NOTE 2 (drain gap) is still open in code.** `scripts\service_guard.py:223` has `cap=65536`; `:232-238` return 0 when `Content-Length` is missing (chunked bodies are not drained); `:239` caps the read for bodies over 64 KB. The four services call only this helper before a 403/415 reply. `21-fix-pass8.md` section 3 lists this as left open. My fresh trials (95 requests: 20 x 70 KB, 5 x 1 MB, 20 x 32 KB chunked, 10 x 4 KB chunked, plus controls) all returned 403 with 0 client errors (`logs\round9-drain-gap.out`, `logs\round9-drain-gap.json`). | A large or chunked rejected POST can still leave unread bytes; the code gap is documented but not fixed. It did not cause a client error in this run. | Optional: reject or close with an explicit drain for `Transfer-Encoding: chunked` and larger than 64 KB, or add a test that documents the accepted residual. |
| 2 | **NOTE** | **J-Space module docstring still describes the pre-pass-8 prune rule.** `scripts\jspace_service.py:15-19` says `When max_workspaces (200) files exist, jspace_open deletes the oldest workspace file ... If the oldest workspace is still in use ... refuses`. Pass 8 changed the code to plan every file that must go (`:319-330`), delete several when the folder is over the cap, and refuse with 409 if any victim is still in use. | A reader of the script header sees a rule that is no longer true (oldest-only, partial prune possible). The vault note (`J-Space.md:274`) and report are correct. | Update the docstring lines 15-19 to the all-or-nothing rule. |
| 3 | **NOTE** | **One `Where` line reference in `21-fix-pass8.md` points to the wrong code.** Item 3 cites `scripts\phase2_vault_check.py:290-292`; those lines print the missing-log loop (`:290-291`) and the forbidden-name count line (`:292`), and the `ERROR:`/traceback print is at `:298-300`. The drift checks are at `:199-232`, the failed-copy write at `:273`, and the `DRIFT FAIL` print at `:281`. The other cited refs checked (`:36-44`, `:127-132`, `:199-232`; `jspace_service.py:243-267,319-336`; guard `:265-280`; `.gitignore:19-22`) match. | A reader following the ref lands on unrelated print code. | Change the ref to `:199-232,252-273,281`. |
| 4 | **NOTE** | **Double backslash in two code spans of `vault\Start Here.md`.** Line 49 shows `` `GamePlan\\21-fix-pass8.md` `` and line 50 shows `` `GamePlan\\19-fix-pass7.md` `` (two backslash characters inside a code span). The same line's other paths and all other checked docs use one backslash. | Cosmetic path typo; the link still reads clearly but is not an exact path. | Replace the double backslash with one in those two code spans. |
| 5 | **NOTE** | **`GamePlan\README.md` does not list the round-9 reports yet.** Row 21 lists `20-swarm-round8-*.md` and `21-fix-pass8.md`; `GamePlan/22-swarm-round9-a-code.md`, `22-swarm-round9-b-tests.md` and `22-swarm-round9-c-docs.md` exist now (the two siblings are not mine). | Mutable doc index; the sibling round-9 docs audit may own the README update. | Add `22-swarm-round9-*.md` (and `23-fix-pass9.md` when it exists) to the README row. |

## 10. Looks good (no finding)

- All nine suites pass with the exact fix pass 8 counts; 346/346 checks true; all exit 0.
- Two-copy isolation works for all nine suites: 18/18 exit 0, smoke ports 63108 and 63109, no log replacement error, no live memory log write.
- The new failure handling works end to end: check-only failure, startup error and uncaught exception each exit 1, keep a `.fail` copy, and carry a traceback; healthy reruns of the same log keep the `.fail` copy.
- The vault drift floors work: raised floor and fake previous run print `DRIFT FAIL:` and exit 1 with `.fail` copies; the normal run passes 7/7 with no drift message.
- The J-Space all-or-nothing fix holds for a folder over the cap (direct 3-file cap-1 case: 409 and identical hashes; all-idle control: 200 and only the new workspace).
- Six full 400-request stress rounds (2,400 rejected 8 KB POSTs) had zero errors.
- The live memory and graph DBs are byte-identical after every run, with no sidecar files; live memory log hashes and last-write times are unchanged.
- `llama-swap -validate` exits 0 with 7 models and 0 peers; download harness passes 12 tests / 55 asserts / 0 failures; both dry runs exit 0 with 12,707,151,680 total and verified bytes and `RESULT: PASS`.
- Backup slot and `logs\fix-pass8-backup.txt` match every quoted file and byte count.
- Round-8 tests items are closed or kept as stated history.

## 11. Left open (needs a GPU, live stack, browser, or the owner)

Carried from `21-fix-pass8.md` section 3 and `20-swarm-round8-b-tests.md` section 9; nothing here was run in this audit.

1. **Real-embed memory edit/delete/search:** save, update, search (new text found, old text not), delete, recall on a temp DB with the real embed model; decide the orphan `raw`, `episodes`, `summaries`, `entities` rows; no retention policy chosen (round-4 N7, N8; round-2 W3).
2. **Model-driven tool calls:** 4B calls of memory and graph tools on temp copies, then read back; graph chats in Modes B/C/D.
3. **Crash/restart and interrupted writes:** stop/restart recall, parallel save and search, kill a service during a save and check SQLite integrity and row counts.
4. **Website (real browser):** Folders tab Browse/Save; six-tab row at 320, 360, 375 and 1280 px with no overflow and no console errors; full chat matrix (plain, memory, graph, J-Space; 3 runs each) in Modes B/C/D; multi-tab and long session; real phones and a second browser.
5. **Live error paths and concurrency:** kill a tool service or llama-swap mid-chat, force a timeout, recover; 3-5 parallel tool chats; one mode swap from two sessions.
6. **RAM soak:** 50+ sequential tool chats with per-process RAM sampling.
7. **Mode B and Ornith:** budget rerun against 11250 MiB and 19.2 GB with the desktop idle clarified; Ornith coding task on Mode B with the final build; Ornith edge prompt through the website chat with graph tools; rerun `scripts\phase9_preflight.py` live.
8. **Graph capacity:** fill a temp graph DB to 2,000 notes / 8,000 links and check refusals and latency; decide a memory capacity limit; optional 261k J-Space task in Mode D.
9. **Launchers live (no model):** run `Start-Bubba.cmd`, check health on 8080, 8084, 8087, 8088, 8089, run `Stop-Bubba.cmd` on the real stack, and stop a real recorded memory child; this exercises the wrapper exit-code block with real stop results.
10. **Earlier recorded items still open:** round-4 N1 (router availability config-only by design), N18 (old Phase 3-6 helper literals), N14 PARTLY (vault check skips unknown suffixes and scans line by line), N17 PARTLY (old pass record is history); round-8 code NOTE 5 (test-port probe/start window and single smoke liveness poll unchanged); `phase9_jspace_fix_check.py` was still not executed as a pair.
11. **Owner decisions:** revenue cap; embedding/reranker attribution wording; Ornith Qwen3.5 / Gemma 4 notices; NVIDIA CUDA EULA terms; upstream `llama-connect.exe` copyright string; publish target and handles; fresh-start proof and licence sign-off.

## 12. Final state after the audit

- Only project file written by this audit: this report. My console, JSON and text copies are `logs\round9-*`; the shared nine JSON logs were rewritten by the suites as in every run (the guard JSON holds the last stress run, `logs\round9-stress-guard-3.out` time; the other eight hold the last isolation run unless a later check rewrote them). Old `logs\fix-pass8-*.fail` and the kept stop fail copy were not touched.
- Scratch copies, wrappers and `tmp\_round9_neg\` were deleted; `tmp\` holds only `phase9-image-red-square.png`. No broken copy or scratch vault remains.
- No model was loaded and no stack was started; no listener on 8080-8089; no Python or llama process is left.
- Live DB hashes unchanged with no sidecars; live memory logs unchanged at 14:05:46 / 14:05:51 with the hashes in section 5.
- `git status --short` shows the untracked round-9 reports `GamePlan/22-swarm-round9-a-code.md`, `22-swarm-round9-b-tests.md` and `22-swarm-round9-c-docs.md`; nothing was committed by this audit.
- Final vault check after this report was written (`python -B scripts/phase2_vault_check.py`, run from `the project root`, 17:27): `RESULT: PASS`, exit 0, 7/7; 42 vault notes (size mutable, in `logs\phase2-vault-check.json`); backup bytes 39,154,651; 218 public files scanned (215 + the three round-9 reports `22-swarm-round9-a-code.md`, `22-swarm-round9-b-tests.md` and `22-swarm-round9-c-docs.md`); 0 unresolved wikilinks; 1,519 log refs checked, 0 missing; 0 forbidden personal name hits; 0 drive-letter restriction hits; floors 40/190/1400 with a 10% drop limit. Output: `logs
ound9-final-vault.out`; it rewrote `logs\phase2-vault-check.json`.

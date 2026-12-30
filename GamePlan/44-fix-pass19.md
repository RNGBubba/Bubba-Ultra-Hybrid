# Fix pass 19: round-19 audit closure (2026-12-23, no GPU)

Date: 2026-12-23. Project: Bubba at `the project root`. This report closes the two round-19 audits: `GamePlan\43-swarm-round19-a-code.md` (Chat 1, totals FAIL 1 / WARN 1 / NOTE 3) and `GamePlan\43-swarm-round19-b-tests-docs.md` (Chat 3, totals FAIL 4 / WARN 4 / NOTE 3). Pooled totals: FAIL 5 / WARN 5 / NOTE 6. No model was loaded, no GPU work was done, no live stack was started and nothing was pushed. Work order: backup, fix, prove, fresh suites, broken-copy proofs, ten two-copy rounds, vault update, commit.

**Result: all 5 FAIL, all 5 WARN and all 6 NOTE items are closed in code, report or vault text; every proof and limit is listed below.**

## A. Terms used in this report (plain definitions)

- **Statement-level check:** a check that reads the actual summary line (the line that states the current pass or section) and fails when that line is stale, even if the right words appear somewhere else in the note.
- **Current counts pointer:** a sentence that says where the current test counts are, such as "current counts are in section 42" or "current counts are in the fix pass 19 line above". Every such pointer must name the latest pass section.
- **Pass claim:** a phrase that states how many fix passes are done, such as "fix passes 1 to 19 done", "fix passes up to pass 17 done" or "17 fix passes done". The stated pass must be the latest pass.
- **Backup rotation:** the backup rule in `scripts\backup.py` that keeps the main backup and 5 rotating slots, reusing the oldest slot; old slot copies are deleted. A rotated-away slot copy no longer exists.
- **Cut window:** the short time window just after the power cut whose files are listed in report 40's cut-window table; a file is in the cut window when that table names it.
- **Uncited:** not named by any report or note as evidence; an uncited item is a leftover file that no document points to.
- **C0-only count:** a count of only the C0 control byte values 0 to 31; it leaves out byte values 127 to 159. A C0-only count that also ignores carriage return gives 10 here.
- **Hex byte code (hexadecimal):** a byte value written in base 16, for example `0x0c` is the value 12; "hex" means base 16.
- **Probe:** a small test script or case that makes one change on a scratch copy and checks the result.
- **Harness:** a script that runs a set of probes or suite cases and writes a summary; the proof harness runs all proof cases on a scratch copy.
- **Broken copy:** a scratch copy of a project file with one deliberate break, used outside the project to show that a check fails loudly when the behaviour is wrong.
- **Crash path:** the code branch that runs when a suite raises an unexpected exception, a non-zero SystemExit or BaseException instead of returning normally.
- **Claim file:** a small text file under `tmp\_test_port_claims` that reserves a test-port block for one test process. The file stores the process ID, a random token and the port base.
- **Sharing violation:** a Windows file error (WinError 32) when one process tries to delete a file that another process still has open.
- **Retry:** trying the same action again a short time later, a limited number of times, before reporting failure.
- **Traceback:** the printed Python error report that shows the chain of function calls where an exception was raised.
- **HTTP POST / HTTP 200:** POST is the HTTP request method that asks a server to do an action; HTTP 200 is the success reply code. Here POST asks the test helper to shut down, and 200 means the helper accepted the request.
- **Content-Length:** the HTTP header that gives the byte count of the request body.
- **Positive control:** a probe that must fail, to show that a checker still catches the bad shape it already knew.
- **Freebuff auditor:** a read-only audit helper run in chat that reviews the work like a demanding reviewer, scores spec, design, correctness and quality, and names the top gaps; it changes nothing and the caller makes the fixes.

## B. Pooled findings: what it was, what changed, proof command, exit code

Every command runs from `the project root` with `python -B`. The pass-18 proof harness is `logs\fix-pass18-proofs.py` (rerun, ALL_OK); new pass-19 proof cases are in `logs\fix-pass19-proofs.py` and run on the scratch copy `<local scratch folder>` outside the repository. New summary: `logs\fixpass19-proofs\summary.json`; each expected-failure run has a saved `.fail` JSON there. Harness exit code is 0 when every case matches its expected outcome.

| Item | What it was | What changed | Proof command | Exit code |
| --- | --- | --- | --- | --- |
| A FAIL 1 + B FAIL 2: statement wording gap | "fix passes up to pass 17 done" on `vault\Index.md:23` passed check 13 while the section sentence stayed current. | `check_pass_claim` in `vault_current_statements_check` now reads any pass list, pass count or upper bound (comma, "and", "to", "through", dash, ellipsis, colon or parentheses, "passes 1 to 17", "fix passes up to/through 17", "fix pass 1 to 17 done", "up to/through pass 17", "N fix passes", pass count and number of passes) and fails when the stated pass is not the latest pass 19. Historical bullets keep the old-bullet exception. | `python -B logs\fix-pass19-proofs.py p19_up_to_pass17 p19_up_to_pass17_free p19_pass_count p19_passes_1_to_17 p19_colon_1_to_17 p19_singular_range p19_paren_range p19_up_through p19_index_passes_1_to_17` | 1 per probe (expected); only `vault_current_statement_lines` false, `.fail` JSON `exit_code: 1`, `failure_summary`, no traceback; positive controls `p19_stale_index_old`, `p19_stale_section`, `p19_pass18_index_line` still fail |
| B FAIL 1: stale current counts pointers | `vault\Start Here.md:67` pointed at pass 15 and `vault\80 Work on the project\Logs\Phase 9 - Log.md:812,914,1101,1203,1245` pointed at section 31; check 13 did not read them. | Check 13 now calls `check_current_count_pointers` on every line of Index, Start Here, Decision and Phase 9 - Log, including historical bullets and log sections. The Start Here pointer now names fix pass 19 and the five log pointers name section 42 with current pass sections; the historical doc-sync sentence at log line 1468 now says "counts then in section 30". | `python -B logs\fix-pass19-proofs.py p19_stale_counts_start_here p19_stale_counts_log` | 1 per probe (expected); only `vault_current_statement_lines` false; message names the stale pointer |
| B FAIL 3: report 40 cited a rotated-away backup | `GamePlan\40-power-cut-check.md:110` cited `backups\slot2\2026-12-22\...` which pass 18's rotation deleted. | Report 40 now says the slot was rotated away, cites `logs\fix-pass18-backup.txt` for the rotation, `GamePlan\42-fix-pass18.md` section G for pass-18 state, and live evidence `logs\fix-pass18-control-scan.txt` / `.json` on the Git blob from commit `4c7a0b6`; it defines hex byte codes and C0-only. New check 14 `report_backup_paths` fails a report that cites a missing backup path without a rotation/deletion note (swarm audit reports stay out of scope by design). | `python -B logs\fix-pass19-proofs.py p19_missing_backup_path p19_rotated_backup_ok` | 1 for the dead citation (expected), 0 for the rotated note; only `report_backup_paths` false |
| B FAIL 4: backticked prose claimed not a symbol | `GamePlan\42-fix-pass18.md:31` said ordinary prose words in backticks are not symbols, but a probe with `` `hello` `` beside a valid ref failed. | `report_line_refs_check` now uses `_symbol_like_token`: a plain all-lowercase backticked word (letters only, no uppercase letter, dot, underscore, digit or call parenthesis) is prose and is not treated as a symbol; names with any uppercase letter, a dot, an underscore or a digit, or a name followed by `(` still pair. Report 42's sentence now says exactly that. | `python -B logs\fix-pass19-proofs.py p19_prose_word_ok p19_real_symbol_stale_fail p19_real_symbol_mixed_span_fail` | 0 for `` `hello` `` beside a valid ref (both separate and mixed span, expected); 1 for a real symbol with a stale ref (expected), only `report_line_refs` false |
| A WARN 1 + B WARN 1 + B NOTE 2: scratch copy description | Report 42 section C said the harness copies no `logs`/`backups`, but it copies both; the harness docstring said it removes the scratch tree and `main()` did not. | Report 42 section C now describes the real copy (only `.git`, `models`, `tools`, `private`, `BaseResearch`, `tmp`, `__pycache__` skipped, so live `logs` and `backups` are copied; empty `logs`/`tmp` created only when absent; a copy without them fails the clean baseline with 2 misses). The pass-18 harness `main()` now removes the scratch tree in a `finally` wrapper. Audit proof of the old wrong copy: `logs\round19-b-upto-probe.json` (`method_42C_scratch`, 2 misses). | `python -B logs\fix-pass18-proofs.py clean_baseline` | 0; 14/14 checks true, 0 misses, scratch tree absent after the run |
| B WARN 2: undefined terms | Report 42 used C0-only, hex byte codes, cut window and uncited without definitions; probe and harness had no Words List row. | Report 42 section A defines all of them; `vault\90 Reference\Terms\Words List.md` adds C0-only count, hexadecimal (hex), cut window, uncited, probe, harness, crash path and backup rotation; Start Here and Decision add short plain definitions at first use. | `python -B logs\fix-pass19-proofs.py p19_docs_facts` | 0 |
| B WARN 3: pass-18 auditor record missing | The `freebuff_auditor` audit that pass 18 reported had no file record. | Section D records what it is, the three fixes taken with their verification commands and exit codes, and the two cleanups skipped with reasons; report 42 section I points to it. | `python -B logs\fix-pass19-audit-record-check.py` | 0; evidence `logs\fix-pass19-audit-record-check.json` |
| B WARN 4: crash-path claim cleanup silent | `run_guarded` released claims only on the normal path; a crash branch left cleanup to atexit, which retried 0.6 s and ignored the result. | `run_guarded` now releases claims created by the run on SystemExit 0 and on all crash branches (`_release_created_claims`, `_finish_crash_with_claims`). A locked claim on a crash path adds `checks.test_port_claims_clean: false`, names the cleanup failure in `error`, sets exit 1 and keeps the real traceback in the `.fail` JSON. Two new guard checks: `test_crash_path_releases_claims` and `test_crash_path_claim_cleanup_failure_fails_loud` (guard 116 -> 118). | `python -B logs\fix-pass19-proofs.py p19_crash_broken_copy` | broken-copy guard suite exits 1 (expected) with only the two crash checks false; clean guard suite exits 0, 118/118 |
| A NOTE 1 + B NOTE 1: partial-run 88/90 evidence | Report 42 quoted `[note] owned shutdown HTTP None` and `marker_lines(marker) == 1`; those strings are not saved in logs. | Report 42 section E now says exactly how 88/90 comes from the saved summary (5 rounds × 18 results = 90; rounds 1 and 3 are 17/18), names the failed case and check from the summary and fail JSONs, and states plainly that the `[note]` console line was seen in the pass-18 session but is not saved. The later `marker_lines(marker) == 1` checks at `scripts\phase9_stop_ownership_test.py:246` and `:255` passed (the fail JSON lists only `recorded_good_entry_posts_shutdown` false). | `python -B logs\fix-pass19-proofs.py p19_docs_facts` | 0 |
| A NOTE 2 / B NOTE 3: traceability slips | Commit `47bacd6` message mentioned a harness edit that lives in ignored `logs\` and was not in the commit. | Recorded here and in section D; the pass-18 harness stays in ignored `logs\` as before. Older pass-era wording is history and is not rewritten. | `python -B logs\fix-pass19-proofs.py p19_docs_facts` | 0 |
| A NOTE 3: first `llama-swap -validate` RC=1 | Pass-19-a's first validate exited 1 with an empty saved log; the rerun exited 0. | Investigated: `llama-swap.exe -validate` without `-config` exits 1, writes 0 bytes to stdout and 82 bytes to stderr (`ERROR at least one of -config or -config-dir must be provided`), so a log that saves stdout only is empty. With `-config config/llama-swap.yaml -validate` (either flag order) it exits 0 with `config is valid: 7 model(s), 0 peer(s)`. A missing config path exits 1 with `config validation failed`. The audit's saved `logs\round19-a-llama-swap-validate.out` has only `RC=1`, not the command, so the exact first command could not be confirmed; the flag-less command reproduces the empty-stdout exit 1 shape. Evidence: `logs\fix-pass19-llama-probe-stdout.out`, `.stderr.out`, `logs\fix-pass19-llama-probe2.out`, `logs\fix-pass19-llama-probe3.out`. | `./tools/llama-swap/v284/llama-swap.exe -config config/llama-swap.yaml -validate` | 0; `config is valid: 7 model(s), 0 peer(s)`; no server or model started |

## C. Pass-19 proof matrix (scratch copy outside the repo)

Harness `logs\fix-pass19-proofs.py` rebuilds `<local scratch folder>` from the live tree (same skip list as the pass-18 harness: `.git`, `models`, `tools`, `private`, `BaseResearch`, `tmp`, `__pycache__`; live `logs` and `backups` are copied) and removes it at the end. Each probe changes one checked document on the scratch copy, runs the scratch `scripts\phase2_vault_check.py`, reads `logs\phase2-vault-check.json`, saves the new `.fail` JSON into `logs\fixpass19-proofs\`, then restores the document. `exit` is the checker process exit code. `fail JSON` means the saved copy has `pass: false`, `exit_code: 1`, a non-empty `failure_summary`, no `traceback` key, and the failure summary names the expected check only; console output has no Python traceback and ends `RESULT: FAIL`.

| Case | Probe shape on scratch | Expect | Checker exit | Result |
| --- | --- | --- | --- | --- |
| clean_baseline | no change | pass | 0 | OK: 14/14 true, 0 misses, 0 statement issues, backup missing 0 |
| p19_up_to_pass17 | Index line 23: current pass list replaced by "fix passes up to pass 17 done", section sentence stays current | fail | 1 | OK: only vault_current_statement_lines false; issue "stale pass claim 17 (latest is 19)" |
| p19_up_to_pass17_free | free-text line "probe note: fix passes up to pass 17 done" in the Decision current section | fail | 1 | OK: only vault_current_statement_lines false; stale pass claim 17 |
| p19_pass_count | free-text line "probe note: 17 fix passes done" in the Decision current section | fail | 1 | OK: only vault_current_statement_lines false; stale pass claim 17 |
| p19_passes_1_to_17 | free-text line "probe note: passes 1 to 17 done" in the Decision current section | fail | 1 | OK: only vault_current_statement_lines false; stale pass claim 17 |
| p19_colon_1_to_17 | free-text line "probe note: fix passes: 1 to 17 done" | fail | 1 | OK: only vault_current_statement_lines false; stale pass claim 17 |
| p19_singular_range | free-text line "probe note: fix pass 1 to 17 done" | fail | 1 | OK: only vault_current_statement_lines false; stale pass claim 17 |
| p19_paren_range | free-text line "probe note: fix passes (1-17) done" | fail | 1 | OK: only vault_current_statement_lines false; stale pass claim 17 |
| p19_up_through | free-text line "probe note: up through pass 17 done" | fail | 1 | OK: only vault_current_statement_lines false; stale pass claim 17 |
| p19_index_passes_1_to_17 | Index line 23 pass list replaced with "passes 1 to 17 done" | fail | 1 | OK: only vault_current_statement_lines false; stale pass claim 17 |
| p19_stale_index_old | restore the exact old `Index.md:23` line from commit `340cec9` (pass 16, section 35) | fail | 1 | OK: vault_current_statement_lines and vault_current_pass_statements false; stale pass claim 16 |
| p19_pass18_index_line | restore the pass-18 `Index.md:23` line from commit `9eef892` (pass 18 done, section 41) | fail | 1 | OK: vault_current_statement_lines and vault_current_pass_statements false; stale pass claim 18 |
| p19_stale_section | Decision status current counts section 42 changed to section 35 | fail | 1 | OK: only vault_current_statement_lines false; current counts point at section 35 |
| p19_stale_counts_start_here | Start Here line 67 "fix pass 19 line above" changed to "fix pass 15 line above" | fail | 1 | OK: only vault_current_statement_lines false; current counts point at fix pass 15 |
| p19_stale_counts_log | one historical log line "current counts are in section 42" changed to "section 31" | fail | 1 | OK: only vault_current_statement_lines false; current counts point at section 31 |
| p19_missing_backup_path | append a report 40 line citing the dead `backups\slot2\2026-12-22\...\Phase 9 - Log.md` path with no rotation note | fail | 1 | OK: only report_backup_paths false; 1 missing entry in report 40 |
| p19_missing_backup_folder | append a report 40 line citing the dead slot path and the word "folder" (old regex passed on "older" inside "folder") | fail | 1 | OK: only report_backup_paths false; 1 missing entry in report 40 |
| p19_rotated_backup_ok | append a report 40 line citing the same dead path and saying it was rotated away | pass | 0 | OK: 14/14 true, 0 misses |
| p19_prose_word_ok | append a report line with a valid ref and `` `hello` `` as a separate word and in a mixed span | pass | 0 | OK: 14/14 true, 0 misses |
| p19_real_symbol_stale_fail | stale ref (line 757) beside `` `sg.run_guarded` `` | fail | 1 | OK: only report_line_refs false; 1 miss in report 31 |
| p19_real_symbol_mixed_span_fail | one code span holding `` `sg.run_guarded` `` and stale ref line 757 | fail | 1 | OK: only report_line_refs false; 1 miss in report 31 |
| p19_real_symbol_path_stale_fail | stale ref (line 757) beside `` `Path` `` | fail | 1 | OK: only report_line_refs false; 1 miss in report 31 |
| p19_real_symbol_none_stale_fail | stale ref (line 757) beside `` `None` `` | fail | 1 | OK: only report_line_refs false; 1 miss in report 31 |
| p19_crash_broken_copy | scratch `service_guard.py` drops crash-path claim release; scratch guard suite runs | fail | 1 | OK: 116/118 true, both crash checks false, guard exit 1 |
| p19_docs_facts | report 40/42 corrections, Words List rows, README shape, current vault statements | pass | 0 | OK: all 13 fact checks true |

## D. Pass-18 `freebuff_auditor` audit record

- **What it is:** a read-only audit helper (`freebuff_auditor`) run in chat after the pass-18 commits. It reads the conversation, scores spec, design, correctness and quality, and names the top gaps. It changes no file; the caller applies the fixes. The pass-18 session spawned it once, received a report in chat, and applied three fixes; this section is the file record the round-19 audit asked for.
- **Fix 1, round-duration total:** `GamePlan\42-fix-pass18.md` said the ten round durations summed to 1421.9. The fix was a text edit (1421.9 -> 1424.1; no shell command exit code for an edit). Verification command `python -B logs\fix-pass19-audit-record-check.py` exits 0 and reads `logs\fix-pass18-iso-summary.json`: the ten durations are 131.1, 133.2, 150.3, 130.9, 134.7, 152.8, 146.0, 151.2, 144.8 and 149.1, sum 1424.1; the report contains `**1424.1**`. Evidence: `logs\fix-pass19-audit-record-check.json`.
- **Fix 2, pin old-state probes:** `logs\fix-pass18-proofs.py` lines 176 and 485 (pass-18 file) changed from `HEAD:` to the pass-17 commit `340cec9b3066e7c07b9936ddeca128f5ace37daa`, then the full harness ran. Command `python -B logs\fix-pass18-proofs.py` exited 0 with `ALL_OK=True`, 26/26 cases true (`logs\fix-pass18-proofs-run.out`, `logs\fix-pass18-proofs-run.rc`; summary `logs\fixpass18-proofs\summary.json`). Pass 19 keeps those pins and reruns the harness after updating only live-state expectations (vault check 14, pass-19 vault text); the rerun result is in section F.
- **Fix 3, backup total wording:** `GamePlan\42-fix-pass18.md` wording now matches the saved backup log: `logs\fix-pass18b-backup.txt` says `backups total after: 33933200 bytes`, and the live `backups` folder was 33,933,340 bytes at pass 18 (the pass-19 backup log `logs\fix-pass19-backup-run.out` shows `backups total before: 33933340 bytes`). Verification command `python -B logs\fix-pass19-audit-record-check.py` exits 0 (checks `33,933,200` and `33,933,340` in report 42).
- **Cleanup skipped 1:** split the `scripts\phase2_vault_check.py` monolith into smaller files. Reason: it is the existing structure, behavior is covered by the checker suites and proofs, and a split would churn line references in reports and vault notes for no correctness gain.
- **Cleanup skipped 2:** move the new claim helper functions (`_release_claim_list`, `_finish_claim_cleanup_failure`, and pass-19 `_release_created_claims`, `_finish_crash_with_claims`) beside the older claim helpers in `scripts\service_guard.py`. Reason: the layout is pre-existing, the behavior is tested by guard checks and broken-copy proofs, and a move would add line-reference churn.
- **Traceability note:** pass-18 commit `47bacd6` changed only `GamePlan\42-fix-pass18.md` but its message also mentioned the proof-harness pin; the harness is under ignored `logs\`, so it is not in that commit. The harness change is recorded here.

## E. Crash-path cleanup proof and 10 two-copy rounds

- **Crash release check (`test_crash_path_releases_claims`):** a guarded suite takes a claim with `test_port_base`, then raises `RuntimeError`. `run_guarded` returns exit 1, writes the crash `.fail` JSON with `uncaught_exception: false` and a real traceback, and the claim file is gone before the call returns. Check true in the fresh guard suite.
- **Crash locked-claim check (`test_crash_path_claim_cleanup_failure_fails_loud`):** a guarded suite takes a claim, opens the claim file and raises `RuntimeError` while the handle stays open. The cleanup retry expires; the crash result gains `checks.test_port_claims_clean: false`, `error` names `test-port claim cleanup failed`, exit code 1, the real traceback stays in the `.fail` JSON, and the console prints `RESULT: FAIL`. Check true in the fresh guard suite.
- **Broken-copy proof (`p19_crash_broken_copy`):** on a scratch copy, `_finish_crash_with_claims` is replaced by a plain `_finish_guarded_fail` call (no claim release). The scratch guard suite exits 1 with only `test_crash_path_releases_claims` and `test_crash_path_claim_cleanup_failure_fails_loud` false, `.fail` JSON `exit_code: 1` and `failure_summary`, no traceback. The two new tests go red when the crash path returns to its old silent behavior.
- **Ten two-copy rounds:** harness `logs\fix-pass19-iso.py` runs 10 rounds of two live-tree copies of all nine suites in parallel (18 processes per round, shared claim folder), same method as `logs\fix-pass18-iso.py`. Console `logs\fix-pass19-iso-run.out`, summary `logs\fix-pass19-iso-summary.json`, run exit code in `logs\fix-pass19-iso-run.rc`. The table below lists every round.

| Round | Passed | Claim files after | Duration (s) |
| --- | --- | --- | --- |
| 1 | 18/18 | 0 | 132.9 |
| 2 | 18/18 | 0 | 129.6 |
| 3 | 18/18 | 0 | 127.5 |
| 4 | 18/18 | 0 | 130.3 |
| 5 | 18/18 | 0 | 131.2 |
| 6 | 18/18 | 0 | 133.1 |
| 7 | 18/18 | 0 | 132.6 |
| 8 | 18/18 | 0 | 134.5 |
| 9 | 18/18 | 0 | 150.6 |
| 10 | 18/18 | 0 | 215.3 |
| **Total** | **180/180** | **0 every round** | **1417.6** |

## F. Fresh solo suites, proof harness rerun and state

- **Fresh solo suites (final tree, run 2026-12-23):** command `python -B logs\fix-pass19-run-fresh.py` exits 0; summary `logs\fix-pass19-fresh-summary.json`, per-suite logs `logs\fix-pass19-fresh-*.out` and `.json`; all nine suites exit 0 and every check is true: **428/428 checks**.

| Suite | Checks | True | Exit |
| --- | --- | --- | --- |
| guard | 118 | 118 | 0 |
| graph tools | 20 | 20 | 0 |
| memory tools | 68 | 68 | 0 |
| config validate | 79 | 79 | 0 |
| paths web | 40 | 40 | 0 |
| stop ownership | 33 | 33 | 0 |
| phase 8 logic | 20 | 20 | 0 |
| phase 8 smoke | 36 | 36 | 0 |
| vault check | 14 | 14 | 0 |
| **Total** | **428** | **428** | |

  Vault details: 272 public files scanned, 42 vault notes, 69 docs checked by the line-ref check, 1135 line refs, 693 unpaired refs, 0 misses, 0 statement issues, 0 missing backup paths, 0 control/forbidden/drive hits, 0 unresolved wikilinks; README 74 lines, 6 sections, loop rows 17, 18 and 19 present.

- **Pass-19 proof harness:** command `python -B logs\fix-pass19-proofs.py` exits 0; `ALL_OK=True`, 25/25 cases true (`logs\fix-pass19-proofs-run.out`, `logs\fix-pass19-proofs-run.rc` = 0, summary `logs\fixpass19-proofs\summary.json`); scratch `<local scratch folder>` removed at the end.
- **Pass-18 proof harness rerun:** command `python -B logs\fix-pass18-proofs.py` exits 0; `ALL_OK=True`, 26/26 cases true (`logs\fix-pass19-proofs18-run.out`, `logs\fix-pass19-proofs18-run.rc` = 0, summary `logs\fixpass18-proofs\summary.json`); scratch `<local scratch folder>` removed at the end. The pass-18 harness needed these pass-19 updates: clean baseline 13 -> 14 checks, stale section-pointer anchor 41 -> 42, stale-ref GOOD line 1049 -> 1138, claim-cleanup patch anchor now includes the release call, report-40 rotated-citation checks, historical docs checks pinned to commit `47bacd6`, and a false-check allowance for the extra `vault_current_pass_statements` failure on stale Index probes.
- **Audit record check:** command `python -B logs\fix-pass19-audit-record-check.py` exits 0, all four checks true (`logs\fix-pass19-audit-record-check.json`).
- **Running state:** `llama-swap -validate` exits 0 with `config is valid: 7 model(s), 0 peer(s)` (`logs\fix-pass19-llama-validate.out`; no server or model started); memory DB SHA-256 `6356f90e...` and graph DB SHA-256 `03143c71...` match the pass-18 fresh guard result, with no WAL or SHM files; `tmp\_test_port_claims` is empty; the 19 older `tmp\` items are present untouched; ports 8080 to 8089 closed; no Python or llama process left; both scratch trees absent; working tree clean after the pass-19 commit.

## G. Docs and vault updates

- **Report 42:** section A adds probe, harness, C0-only, hex byte code, cut window and uncited definitions; line 31 states the plain-word prose rule the code now uses; section C describes the real scratch copy; section E explains the 88/90 count and states the unsaved `[note]` text plainly; section I points to the pass-18 auditor record in section D.
- **Report 40:** the dead slot citation is now a rotated-away note with live evidence (`logs\fix-pass18-control-scan.txt` / `.json` on Git blob `4c7a0b6`) and a pointer to report 42 section G; hex byte codes and C0-only are defined.
- **Vault:** [[Index]] line 23 lists fix passes 1 to 19 with the pass-19 record in section 42; [[Start Here]] adds the fix pass 19 bullet, updates the header date line, reading-path item 14, the Phase 9 bullet and the stale pass-15 pointer; [[Phase 9 - Log]] updates its Status line, the five current-counts pointers to section 42 and adds section 42; [[Decision - Paths and Setup]] updates title/status/pointers and adds the Fix pass 19 section; [[Phase 9 - Tests and Benchmarks]] records the widened statement check, prose rule, backup check and crash-path cleanup; [[Words List]] adds the new term rows; `GamePlan\README.md` is 74 lines with six sections, rows 17, 18 and 19 in the Loop log, round-19 audit reports and report 44 in the Files table.
- **Re-pointed refs:** the pass-19 code edits shifted lines in `scripts\phase2_vault_check.py`, `scripts\service_guard.py` and `scripts\phase9_service_guard_test.py`; every stale line ref in reports and vault notes was re-pointed with its symbol and the live scan has 0 misses.

## H. Backup, state and commit

- **Backup:** `logs\fix-pass19-backup-run.out` PASS, slot4 / 2026-12-23, 195 files / 4,266,824 bytes; backups total 33,933,340 -> 34,067,896 bytes, cap 400 GB; main backup untouched.
- **State:** fresh solo suites 428/428 checks true (guard 118/118, graph 20/20, memory 68/68, config 79/79, paths 40/40, stop 33/33, logic 20/20, smoke 36/36, vault 14/14); ten two-copy rounds 180/180 with an empty claim folder after every round; `logs\fix-pass19-proofs.py` ALL_OK=True 25/25; `logs\fix-pass18-proofs.py` ALL_OK=True 26/26; `logs\fix-pass19-audit-record-check.py` exit 0; `llama-swap -validate` exit 0; DB hashes match pass 18 (memory `6356f90e...`, graph `03143c71...`, no WAL/SHM); `tmp\_test_port_claims` empty; 19 old `tmp\` items present; ports 8080 to 8089 closed; no Python or llama process left; scratch trees absent; working tree clean after commit.
- **Git:** pass-18 HEAD was `9eef892f28f8a74e90f1dc8e5a3eeb3b4d6119d0`; pass-19 commit `d891a4df6f045bd02a8aba83da919c4706679c43` adds this report and the pass-19 fixes; the section J audit follow-up commit is the final HEAD (author MrBubba <mrbubba@localhost>, not pushed; both hashes are in the final reply).

## I. Limits and what was not proved

- No model was loaded and no GPU run or live chat was done, by rule.
- The first `llama-swap -validate` exit 1 from pass-19-a could not be tied to an exact command because its saved log has only `RC=1`; the flag-less command reproduces RC=1 with empty stdout and a stderr message.
- The `[note] owned shutdown HTTP None` text from the pass-18 partial run was not saved in logs; the count 88/90 and the failed check are proved from the saved partial summary and fail JSONs. The high-CPU (96 to 100%) condition was not recreated.
- The pass-18 `freebuff_auditor` run was chat-only; its record rests on the pass-18 session report and the saved verification logs named in section D.
- Swarm audit reports remain out of the backup-path and line-ref scope by design, because audit snapshots quote old paths and refs as findings.
- `llama-swap -validate` validates the config only; it does not start a server or load a model.

## J. Audit follow-up (post-commit `freebuff_auditor` run)

One read-only `freebuff_auditor` run ran alone after commit `d891a4d`; it scored spec 6, design 5, correctness 6 and quality 5 and named four worthwhile gaps. All four are fixed before the follow-up commit:

- **Pass-claim wordings:** the checker now reads plural and singular ranges and counts: "passes 1 to 17 done", "fix passes: 1 to 17 done", "fix pass 1 to 17 done", "fix passes (1-17) done", "up through pass 17 done", "fix passes up to 17", pass count and number-of-passes forms; ellipsis lists are read too. New proof cases: p19_passes_1_to_17, p19_colon_1_to_17, p19_singular_range, p19_paren_range, p19_up_through, p19_index_passes_1_to_17.
- **Real single-word symbols:** `_symbol_like_token` now pairs any name with an uppercase letter, so `Path` and `None` are symbols; `hello` stays prose. Report 42, the log section 42 bullet, the Phase 9 tests note, the README rule and section B row now state the lowercase-only rule. New proof cases: p19_real_symbol_path_stale_fail, p19_real_symbol_none_stale_fail.
- **Backup history words:** `BACKUP_HISTORY_RE` now uses word boundaries (rotation, reuse, deletion, removal, replaced, oldest, older, gone, no longer); "older" inside "folder", broad "was " and "already exists" no longer pass. Reports 13 line 5 and 31 line 8 now say their missing slot copies were rotated away. New proof case: p19_missing_backup_folder.
- **Report and harness accuracy:** section F now lists the actual pass-18 harness changes for pass 19 (including the false-check allowance); the unused helper in the pass-19 proof harness is removed. Proof cases grew from 16 to 25; final rerun totals are in section F and the final reply.
- **Skipped design cleanups:** splitting the 1138-line vault checker, deduplicating the three claim-release blocks in `run_guarded`, and extracting the inline crash checks from the 2194-line guard test were skipped for the same reason as section D (line-reference churn across all reports and notes, behavior already covered by checks and proofs); they remain follow-up work.
- **Backup before these edits:** `logs\fix-pass19-audit-followup-backup-run.out` PASS, slot5 / 2026-12-23, 195 files / 4,375,451 bytes; backups total 34,288,862 bytes; main backup untouched. Log: `logs\fix-pass19-audit-followup-backup.txt`.
- **Follow-up rerun:** fresh solo suites 428/428 with all nine exit 0; ten two-copy rounds 180/180 with an empty claim folder after every round (round durations in section E, table updated after these edits); pass-19 proof harness 25/25 ALL_OK; pass-18 proof harness 26/26 ALL_OK; live vault check 14/14; claim folder empty; ports 8080 to 8089 closed; no Python or llama process left; scratch trees absent; working tree clean after the follow-up commit.

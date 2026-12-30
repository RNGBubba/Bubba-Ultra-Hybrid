# Fix pass 18: round-18 audit closure (2026-12-23, no GPU)

Date: 2026-12-23. Project: Bubba at `the project root`. This report closes the two round-18 audits: `GamePlan\41-swarm-round18-a-code.md` (Chat 1, totals FAIL 2 / WARN 1 / NOTE 5) and `GamePlan\41-swarm-round18-b-tests-docs.md` (Chat 3, totals FAIL 2 / WARN 3 / NOTE 4). Pooled totals: FAIL 4 / WARN 4 / NOTE 9. No model was loaded, no GPU work was done, no live stack was started and nothing was pushed. Work order: backup, fix, prove, fresh suites, broken-copy proofs, ten two-copy rounds, vault update, commit.

**Result: all 4 FAIL, all 4 WARN and all 9 NOTE items are closed in code, report or vault text; every proof and limit is listed below.**

## A. Terms used in this report (plain definitions)

- **Claim file:** a small text file under `tmp\_test_port_claims` that reserves a test-port block for one test process. The file stores the process ID, a random token and the port base.
- **Sharing violation:** a Windows file error (WinError 32) when one process tries to delete a file that another process still has open.
- **Retry:** trying the same action again a short time later, a limited number of times, before reporting failure.
- **Statement-level check:** a check that reads the actual summary line (the line that states the current pass or section) and fails when that line is stale, even if the right words appear somewhere else in the note.
- **CRLF / LF:** CRLF is a carriage return byte (13) followed by a line feed byte (10), the normal Windows line ending; LF is the single line feed byte (10) used by Unix-style text.
- **Git blob:** the stored content of one file version inside Git.
- **Dangling blob:** a Git blob that no commit or branch points to any more; it is unreferenced stored content, not corruption.
- **Git LFS / smudge:** Git LFS (Large File Storage) keeps large files outside the normal Git store and leaves a small pointer text file in their place. Smudge is the Git LFS step that replaces that pointer with the full large file when the working tree is checked out.
- **PRAGMA:** a command in SQLite (the local single-file database engine) that asks the database engine for information or runs a maintenance check.
- **SHA-256:** a one-way fingerprint hash: a fixed 64-character hexadecimal value computed from file bytes; equal hashes mean the bytes match.
- **Traceback:** the printed Python error report that shows the chain of function calls where an exception was raised.
- **HTTP POST / HTTP 200:** POST is the HTTP request method that asks a server to do an action; HTTP 200 is the success reply code. Here POST asks the test helper to shut down, and 200 means the helper accepted the request.
- **Content-Length:** the HTTP header that gives the byte count of the request body.
- **Positive control:** a probe that must fail, to show that a checker still catches the bad shape it already knew.
- **Broken copy:** a scratch copy of a project file with one deliberate break, used outside the project to show that a check fails loudly when the behaviour is wrong.
- **Probe:** a small test script or case that makes one change on a scratch copy and checks the result.
- **Harness:** a script that runs a set of probes or suite cases and writes a summary; the proof harness runs all proof cases on a scratch copy.
- **C0-only count:** a count of only the C0 control byte values 0 to 31; it leaves out byte values 127 to 159. A C0-only count that also ignores carriage return gives 10 here.
- **Hex byte code (hexadecimal):** a byte value written in base 16, for example `0x0c` is the value 12; "hex" means base 16.
- **Cut window:** the short time window just after the power cut whose files are listed in report 40's cut-window table; a file is in the cut window when that table names it.
- **Uncited:** not named by any report or note as evidence; an uncited item is a leftover file that no document points to.

## B. Pooled findings: what it was, what changed, proof command, exit code

Every command runs from `the project root` with `python -B`. The proof harness is `logs\fix-pass18-proofs.py`; old-state probes read the pass-17 commit `340cec9b3066e7c07b9936ddeca128f5ace37daa`, so the harness stays reproducible after later commits. Its summary is `logs\fixpass18-proofs\summary.json`, and each expected-failure run has a saved `.fail` JSON in `logs\fixpass18-proofs\`. Harness exit code is 0 when every case matches its expected outcome. Each probe runs on the scratch copy `<local scratch folder>` outside the repository.

| Item | What it was | What changed | Proof command | Exit code |
| --- | --- | --- | --- | --- |
| Chat 1 FAIL 1: checker shapes | `report_line_refs` accepted a stale ref beside a dotted symbol in a table row, a symbol and ref in one code span, and a ref closed by a parenthesis. | `report_line_refs_check` in `scripts\phase2_vault_check.py` now pairs a simple or dotted symbol inside the same code span, a symbol in the next table cell, and a ref wrapped in or closed by a parenthesis; a backticked plain word (lowercase letters only, with no uppercase letter, dot, underscore, digit or call parentheses) is treated as prose, not a symbol, while a name with any uppercase letter, a dot, an underscore or a digit, or a name followed by `(` is still paired as a symbol. | `python -B logs\fix-pass18-proofs.py f1_table f1_mixed_span f1_paren_bt f1_paren_plain` | 1 per probe (expected); only `report_line_refs` false, `.fail` JSON has `exit_code: 1`, `failure_summary`, no traceback |
| Chat 1 FAIL 2: small shorthand skip | All shorthand line numbers of 24 or less and in 8000 to 8999 were skipped by number alone, so `:12` against a 3-line file passed. | A shorthand ref is skipped only when nearby words show a real port context (8000 to 8999 beside port or listener words) or a ratio context (24 or less beside ratio or aspect words); otherwise it resolves to the last file named on the line and is range-checked and symbol-checked. | `python -B logs\fix-pass18-proofs.py f1_small_shorthand f1_small_shorthand_3line f1_port_ratio_context` | 1, 1, 0 (expected); clean port/ratio control exits 0 |
| Chat 3 FAIL 1 (F2): stale Index line | `vault\Index.md:23` still said fix passes 1 to 16 and section 35; the vault check only needed the right words somewhere in the file. | New check 13 `vault_current_statement_lines` reads the real summary lines (Start Here, Index reading path and Phase 9 row, Decision heading and bullet, log status line, current-count pointers). `Index.md:23` now lists passes 1 to 18, fix pass 18 and section 41 with sections 36 and 35 for passes 17 and 16. | `python -B logs\fix-pass18-proofs.py f2_stale_index_line f2_stale_section_pointer` | 1 per probe (expected); only `vault_current_statement_lines` false, `.fail` JSON has `exit_code: 1`, `failure_summary`, no traceback |
| Chat 3 FAIL 2: coverage claim too broad | `GamePlan\39-fix-pass17.md:12-13` claimed dotted-name and unpaired coverage without the table/mixed-span/parenthesis/small-shorthand limits. | Report 39 now states exactly what the pass-17 checker caught and missed, that an unpaired ref checks file and range only, and that swarm audit reports are excluded by design. Pass-18 checker closes the shapes listed above. | `python -B logs\fix-pass18-proofs.py f1_table f1_small_shorthand f1_swarm_excluded docs_corrections` | 1, 1, 0, 0 (expected); swarm exclusion documented in summary JSON |
| Chat 1 WARN 1: report 40 cleanup scope | Report 40 sized its removal advice as whole-tree although `tmp\` also holds 19 older uncited items outside the cut window. | Report 40 now scopes removal to the cut-window table only, lists the 19 older `tmp\` items and says to leave them, and keeps `tmp\phase9-image-red-square.png` as cited evidence. Nothing in `tmp\` was deleted except the pass-18 temp scripts made by this pass. | `python -B logs\fix-pass18-proofs.py report40_facts tmp_untouched` | 0; 19 items still present, `_ref_block.txt` present |
| Chat 3 WARN 1: silent claim cleanup | After 6 of 10 parallel rounds the claim folder held stale files (10, 8, 4, 6, 1, 1) while every process passed; old `_unlink_claim_if_mine` swallowed every unlink `OSError` and returned False. | `scripts\service_guard.py` retries a Windows sharing violation for a short bounded time (`_unlink_claim_if_mine_retry`), releases every claim created by a guarded run, and fails that run with exit 1 and a check-only `.fail` JSON when a claim still holds this owner's text. Two new guard checks prove the retry and the loud failure: `test_port_claim_unlink_retries_sharing_violation` and `test_port_claim_cleanup_failure_fails_run` (guard 114 to 116). | `python -B logs\fix-pass18-proofs.py claim_old_silent claim_new_loud claim_broken_cleanup` | harness: 0 (all expected); old silent: 0 with leftover claim (bug reproduced); new loud: 1; broken-copy guard suite: 1 with only `test_port_claim_cleanup_failure_fails_run` false |
| Chat 3 WARN 2: control count and `.gitattributes` | Report 40 said 10 control characters while the vault scanner found 12; `.gitattributes` had mixed CRLF/LF line endings. | True count is 12: rerun of the vault scanner gives 12 hits, excluding all carriage returns gives 11, a C0-only count ignoring carriage return gives 10. `.gitattributes` was normalized to LF and now equals HEAD byte for byte; live raw-diff list is 80 files (47 text + 33 DLL) instead of 81. | `python -B logs\fix-pass18-proofs.py report40_facts control_scan` | 0; scanner 12, excluding CR 11, C0-only 10; `.gitattributes` byte-equal to HEAD |
| Chat 3 WARN 3: undefined terms | Report 40 used CRLF, blob, dangling blob, Git LFS smudge, PRAGMA and SHA-256 without definitions; report 39 used traceback without a definition. | Report 40 defines CRLF, LF, blob, dangling blob, Git LFS, smudge, PRAGMA and SHA-256 at first use; report 39 defines traceback; the Words List has entries for all new terms. | `python -B logs\fix-pass18-proofs.py report40_facts docs_corrections` | 0 |
| Chat 1 NOTE 1: live counts | The tree now holds 266 public files and 67 checked docs after report 40, not 265 and 66. | Report 39 and this report give the historical pass-17 run and the later live counts; final live counts are in section F. | `python -B scripts\phase2_vault_check.py` | 0 (see section F for counts) |
| Chat 1 NOTE 2: HEAD hash | Actual HEAD was `340cec9`, not `a2fd0c2`; `a2fd0c2` was the parent and report 40's check-start HEAD. | Report 39 and report 40 wording now separate check-start HEAD from live HEAD; this report names both and says the pass-18 commit is the HEAD that adds this report (its hash is in the final reply). | `git rev-parse HEAD` and `python -B logs\fix-pass18-proofs.py docs_corrections` | 0 |
| Chat 1 NOTE 3: swarm reports excluded | Stale refs inside swarm audit reports are not checked, which is a real coverage limit. | Kept out of scope by design because audit reports quote old refs as findings; report 39 and this report state the limit (probe proves a planted swarm report still passes). | `python -B logs\fix-pass18-proofs.py f1_swarm_excluded` | 0 (expected pass; documented limit) |
| Chat 1 NOTE 4: re-pointed shorthand wording | `25-fix-pass10.md:18` said `guarded_unit_checks` ran to a blank line; `33-fix-pass14.md:8` still said "Current pass-16 lines". | Report 25 says last code line 1323 and next function at 1326; report 33 says "Current pass-18 lines" and current Start Here refs; all refs to the three changed scripts are re-pointed with 0 misses. | `python -B logs\fix-pass18-proofs.py docs_corrections` and `python -B scripts\phase2_vault_check.py` | 0, 0 |
| Chat 1 NOTE 5: loose live-reference wording | Report 40 said vault notes and reports read the empty baseline reset log. | Report 40 now says the Decision note names it and `scripts\phase2_vault_check.py` appends to it and reads it only in the rollback path; an empty live log is valid and stays. | `python -B logs\fix-pass18-proofs.py report40_facts` | 0 |
| Chat 3 NOTE 1: loose current-pass wording | Report 39 described the vault current-pass check as requiring pass 17 and section 36 in four files, hiding that it was word-presence only. | Report 39 now names the exact words and files and says the old check was word-presence only; pass 18 adds the statement-level check. | `python -B logs\fix-pass18-proofs.py docs_corrections` | 0 |
| Chat 3 NOTE 2: "one idea per line" | Report 39 claimed one idea per line for `GamePlan\README.md`, but table rows carry several facts. | Report 39 says the tables carry several facts per row and that "one idea per line" is not literal; README is now 73 lines after its pass-18 row, with rows 16, 17 and 18 required. | `python -B logs\fix-pass18-proofs.py docs_corrections` and `python -B scripts\phase2_vault_check.py` | 0, 0 |
| Chat 3 NOTE 3: HEAD state | State brief said HEAD `a2fd0c2`, but live HEAD was `340cec9`. | No project fault; report 40 names its check-start HEAD correctly; this pass records live HEAD and says the pass-18 commit is the HEAD that adds this report in section I. | `git rev-parse HEAD` | 0 |
| Chat 3 NOTE 4: pass-17 counts | Pass-17 counts 265 public files and 66 docs were right for its run and moved with new reports. | Report 39 marks them as pass-17 historical and gives later counts; final counts are in section F. | `python -B logs\fix-pass18-proofs.py docs_corrections` | 0 |

## C. F1 proof matrix (scratch copy outside the repo)

The scratch copy `<local scratch folder>` is made fresh from the live tree by the proof harness: it skips only `.git`, `models`, `tools`, `private`, `BaseResearch`, `tmp` and `__pycache__`, so it copies the live `logs` and `backups` folders and hidden folders such as `.freebuff`, and it creates empty `logs` and `tmp` folders only when they are absent (a copy built without `logs` and `backups` fails the clean baseline with 2 misses). Each probe appends one line to a checked document, runs the scratch `phase2_vault_check.py`, reads `logs\phase2-vault-check.json`, copies the new `.fail` JSON into the project evidence folder, then restores the document. `exit` is the checker process exit code. `fail JSON` means the saved copy has `pass: false`, `exit_code: 1`, a non-empty `failure_summary`, no `traceback` key, and the failure summary names `report_line_refs` only. Console output has no Python traceback.

| Case | Probe shape | Expect | Checker exit | Result |
| --- | --- | --- | --- | --- |
| clean_baseline | no change to the copied live docs | pass | 0 | all 13 checks true, `report_line_refs` true, 0 misses |
| f1_table | stale ref cell then dotted symbol cell in one markdown table row | fail | 1 | only `report_line_refs` false; miss names `sg.run_guarded` not at the stale line |
| f1_mixed_span | stale ref and dotted symbol inside one backticked span | fail | 1 | same loud contract |
| f1_paren_bt | backticked stale ref wrapped in parentheses, followed by the symbol | fail | 1 | same loud contract |
| f1_paren_plain | plain stale ref closed by `)` then the symbol | fail | 1 | same loud contract |
| f1_small_shorthand | `:12` shorthand under a file mention, paired with a symbol that is not on line 12 | fail | 1 | same loud contract; ref is checked, not skipped |
| f1_small_shorthand_3line | 3-line scratch file, `:12` and `:25` shorthands; both out of range | fail | 1 | both shorthands reported (miss_count 2) |
| f1_port_ratio_context | `:8123` beside port words and `:16` beside ratio words | pass | 0 | both skipped as real context, no false miss |
| f1_moved | "moved from" stale ref plus symbol | fail | 1 | positive control still fails |
| f1_comma_inside | trailing comma inside the backticks | fail | 1 | positive control still fails |
| f1_comma_outside | trailing comma outside the backticks | fail | 1 | positive control still fails |
| f1_two_refs | one good ref, then a second stale ref on the same line | fail | 1 | positive control; only the stale ref misses |
| f1_old_report | stale ref in old permanent report `13-fix-pass4-a-code-tests.md` | fail | 1 | positive control still fails |
| f1_unpaired_range | unpaired ref past the end of the file | fail | 1 | positive control still fails |
| f1_wrong_path | ref to a missing file plus symbol | fail | 1 | positive control still fails |
| f1_history_was | old value right after "was " | pass | 0 | unchanged narrow history skip |
| f1_swarm_excluded | stale ref in a swarm audit report | pass | 0 | documented limit, unchanged |

## D. F2 proof matrix (scratch copy outside the repo)

| Case | Change on scratch copy | Expect | Checker exit | Result |
| --- | --- | --- | --- | --- |
| clean_baseline | none | pass | 0 | 13/13 checks true, `vault_current_statement_lines` true |
| f2_stale_index_line | restore the exact old `vault\Index.md:23` sentence (passes 1 to 16, section 35) while other notes stay current | fail | 1 | only `vault_current_statement_lines` false, message names `vault/Index.md:23`; `.fail` JSON has `exit_code: 1`, `failure_summary`, no traceback |
| f2_stale_section_pointer | change a current-counts pointer in the Decision note from section 41 to section 35 while other text stays | fail | 1 | only `vault_current_statement_lines` false; message names the stale section line; same `.fail` JSON contract |

## E. Claim cleanup proof and 10 two-copy rounds

- **Old silent bug reproduced (`claim_old_silent`):** a scratch script imports the HEAD copy of `service_guard.py`, takes a claim with `test_port_base`, keeps the claim file open and lets the process exit. Old `_unlink_claim_if_mine` catches the Windows PermissionError (sharing violation), returns False and the process exits 0 while the claim file stays. Exactly the observed leftover.
- **New loud failure (`claim_new_loud`):** the same scenario through `run_guarded`: the retry window expires, the run returns exit 1, writes `claim-new-loud.fail.json` with `pass: false`, `exit_code: 1`, `checks.test_port_claims_clean: false`, non-empty `failure_summary`, no traceback, and the console prints `RESULT: FAIL`. The claim stays until the handle closes.
- **Retry proof (`test_port_claim_unlink_retries_sharing_violation`):** guard check opens the claim, a timer closes the handle after 0.12 s, `_release_test_base` retries and returns True; check true in the fresh guard suite (`python -B scripts\phase9_service_guard_test.py`, exit 0, 116/116 checks).
- **Broken-copy proof (`claim_broken_cleanup`):** scratch `service_guard.py` bypasses the cleanup failure return (returns the suite's rc even when claims remain). The scratch guard suite exits 1, false check only `test_port_claim_cleanup_failure_fails_run`, saved `.fail` JSON has `exit_code: 1`, `failure_summary`, no traceback. The new test therefore fails loudly when cleanup handling is removed. Proof command `python -B logs\fix-pass18-proofs.py claim_old_silent claim_new_loud claim_broken_cleanup` exits 0 when every expected case matches; the fresh guard suite `python -B scripts\phase9_service_guard_test.py` exits 0 with both new checks true in 116/116.
- **Stop-ownership helper fix (test failure under high CPU load):** the first attempt at the 10-round proof ran while the owner was gaming (CPU load 96 to 100%) and failed 2 of its first 5 rounds. The saved summary `logs\fix-pass18-iso-before-helper-fix-partial.json` has 5 rounds × 18 results = 90 results; rounds 1 and 3 are 17/18, so 88/90. Both failures were copy `a` of `phase9_stop_ownership_test`, only check `recorded_good_entry_posts_shutdown` false (the two fail JSONs list that check only). The `[note] owned shutdown HTTP None` console text was seen in the pass-18 session output but is not saved in the logs; the later checks at `scripts\phase9_stop_ownership_test.py:246` and `:255` require `marker_lines(marker) == 1` and they passed, which supports that the helper received the POST. The test helper sent its HTTP 200 reply without reading the small request body; under load the client could lose the reply when the helper closed the connection with unread body bytes. The helper now reads the `Content-Length` bytes before it sends 200. The edit stays on one generated-source line, so the test file is still 518 lines and the suite still has 33 checks. Proof: `python -B scripts\phase9_stop_ownership_test.py` exits 0 with 33/33; the partial failed run is saved at `logs\fix-pass18-iso-before-helper-fix-partial.json`; the full 10-round run below is 180/180.
- **Ten two-copy rounds:** harness `logs\fix-pass18-iso.py` ran 10 rounds (same method as `logs\round18-b-iso.py`: 18 processes per round, two copies of all nine suites sharing the live claim folder). Console log `logs\fix-pass18-iso-run.out`, summary `logs\fix-pass18-iso-summary.json`, run exit code 0 in `logs\fix-pass18-iso-run.rc`. Every round passed 18/18 and every round ended with 0 claim files; total 180/180.

| Round | Passed | Claim files after | Duration (s) |
| --- | --- | --- | --- |
| 1 | 18/18 | 0 | 131.1 |
| 2 | 18/18 | 0 | 133.2 |
| 3 | 18/18 | 0 | 150.3 |
| 4 | 18/18 | 0 | 130.9 |
| 5 | 18/18 | 0 | 134.7 |
| 6 | 18/18 | 0 | 152.8 |
| 7 | 18/18 | 0 | 146.0 |
| 8 | 18/18 | 0 | 151.2 |
| 9 | 18/18 | 0 | 144.8 |
| 10 | 18/18 | 0 | 149.1 |
| **Total** | **180/180** | **0 every round** | **1424.1** |

## F. Fresh solo suites (nine suites, one at a time)

Run fresh from `the project root` in the live tree with `python -B`; console and JSON logs are saved under `logs\fix-pass18-fresh-*` and `logs\fix-pass18-fresh-summary.json`.

| Suite | Checks | Result |
| --- | --- | --- |
| `phase9_service_guard_test.py` | 116/116 | PASS, exit 0 |
| `phase9_graph_tools_test.py` | 20/20 | PASS, exit 0 |
| `phase9_memory_tools_test.py` | 68/68 | PASS, exit 0 |
| `phase9_config_validate_test.py` | 79/79 | PASS, exit 0 |
| `phase9_paths_web_test.py` | 40/40 | PASS, exit 0 |
| `phase9_stop_ownership_test.py` | 33/33 | PASS, exit 0 |
| `phase8_logic_check.py` | 20/20 | PASS, exit 0 |
| `phase8_smoke.py` | 36/36 | PASS, exit 0 |
| `phase2_vault_check.py` | 13/13 | PASS, exit 0 |
| **Total** | **425/425** | **all exit 0** |

Final live vault check (check 13 of 13): 269 public files, 42 vault notes, 68 checked docs, 1120 refs, 668 unpaired, 0 misses, 1640 log refs, 0 control hits, 0 forbidden hits, 0 drive hits, statement latest pass 18 and section 41 with 0 issues, README 73 lines with 6 sections and rows 16, 17 and 18 present, and Index line 23 current. Fresh run summary: `logs\fix-pass18-fresh-summary.json`.

## G. Report 40 corrections and evidence

- **Control count:** `logs\fix-pass18-control-scan.txt` and `.json` hold the rerun. The vault scanner `scan_control_file` finds 12 hits on the historical log content (line 1501 two 0x02; line 1505 0x82 and 0x0c; line 1507 lone 0x0d and two 0x0c; line 1509 four 0x0c; line 1511 one 0x02). Excluding all carriage returns gives 11. A C0-only count ignoring carriage return gives 10. True count is 12 because a lone CR and 0x7f to 0x9f are control characters, while CR in CRLF is allowed.
- **Line endings:** `.gitattributes` was normalized to LF; `git hash-object` equals HEAD and `git ls-files --eol .gitattributes` shows LF in the working tree. Live raw-diff list: 47 text files + 33 Git LFS DLL files = 80 (81 at check time).
- **Scratch scope:** report 40 now scopes removal advice to cut-window files only. The 19 older uncited `tmp\` items are: `_phase9_stop_ownership_test_5436\`, `probe13.py`, `probe13_headers\`, `probe13_headers.py`, `probe13_sig\`, `probe13b\`, `probe13b.py`, `probe13c.py`, `probe13d.py`, `probe13e.py`, `probe13f.py`, `probe13g.py`, `round13_iso.py`, `round13_neg.py`, `round16_audit_docs.py`, `round16_audit_guard.py`, `round16_audit_vault.py`, `round16_fresh.py`, `round16_stale2.py`. `tmp\phase9-image-red-square.png` is cited evidence and stays. `tmp\_ref_block.txt` remains present and was not deleted (report 40 only recommends removal; this pass keeps it).
- **Definitions and wording:** report 40 defines CRLF, LF, blob, dangling blob, Git LFS, smudge, PRAGMA and SHA-256 at first use; the empty baseline reset log row now gives the accurate reader (`phase2_vault_check.py` appends and reads only on rollback; empty is valid).

## H. Changed files and vault updates

- **Code:** `scripts\service_guard.py` (bounded retry, release list, cleanup failure exit 1), `scripts\phase9_service_guard_test.py` (2 new checks; 116 guard checks), `scripts\phase2_vault_check.py` (F1 pairing/shorthand rules and statement-level check 13; 13 vault checks), `scripts\phase9_stop_ownership_test.py` (helper reads POST body before 200; 518 lines and 33 checks unchanged).
- **Reports:** `GamePlan\25-fix-pass10.md`, `GamePlan\31-fix-pass13.md`, `GamePlan\33-fix-pass14.md`, `GamePlan\39-fix-pass17.md`, `GamePlan\40-power-cut-check.md`, `GamePlan\README.md` (73 lines, pass-18 row), new `GamePlan\42-fix-pass18.md`, plus the two round-18 audit reports committed with the work.
- **Vault:** `vault\Index.md` (line 23 and summaries current), `vault\Start Here.md` (pass-18 bullet, 80 lines, current counts), `vault\80 Work on the project\Decisions\Decision - Paths and Setup.md`, `vault\80 Work on the project\Logs\Phase 9 - Log.md` (section 41), `vault\80 Work on the project\Phases\Phase 9 - Tests and Benchmarks.md`, `vault\90 Reference\Terms\Words List.md` (new term definitions). `report_line_refs` live scan: 0 misses.
- **Other:** `.gitattributes` normalized to LF; proof/evidence logs under `logs\fixpass18-proofs\` and `logs\fix-pass18-*` (including `logs\fix-pass18-iso.py` and the 10-round outputs); own temp scripts in `tmp\fix18_*` removed before commit.

## I. Backup, state and commit

- **Backup:** two PASS runs. Before edits: `logs\fix-pass18-backup.txt`, slot2 / 2026-12-23, 195 files / 4,208,121 bytes. Before report edits: `logs\fix-pass18b-backup.txt`, slot3 / 2026-12-23, 195 files / 4,266,472 bytes (backup log total after 33,933,200 bytes; live backups folder total 33,933,340 bytes), cap 400 GB.
- **Audit record:** the pass-18 session ran one read-only `freebuff_auditor` audit after the pass-18 commit; what it is, the three fixes taken with their verification commands and exit codes, and the two skipped cleanups are recorded in `GamePlan\44-fix-pass19.md` section D.
- **State:** proof harness `logs\fix-pass18-proofs.py` exited 0 with ALL_OK=True (26/26 cases; log `logs\fix-pass18-proofs-run.out`, summary `logs\fixpass18-proofs\summary.json`); fresh suite total 425/425; ten two-copy rounds 180/180 with an empty claim folder after every round; `llama-swap -validate` exited 0 (no model start); DB hashes unchanged; ports 8080 to 8089 closed; no Python or llama process left; test claim folder empty; working tree clean after commit.
- **Git:** pass-17 HEAD was `340cec9b3066e7c07b9936ddeca128f5ace37daa`; the pass-18 commit is the HEAD that adds this report (author MrBubba <mrbubba@localhost>, not pushed; its hash is in the final reply).

## J. Limits and what was not proved

- No model was loaded and no GPU run or live chat was done, by rule.
- The old silent claim failure was reproduced with the HEAD `service_guard.py` copy and a locked claim; the 6-of-10 stale counts from round 18 are historical evidence (`logs\round18-b-iso-summary.json`) and were not re-created before the fix.
- Shorthand port/ratio skips are contextual: a real file line in 8000 to 8999 beside port words, or a real line 24 or less beside ratio words, is still skipped by design. No live file has 8000 lines, and the ratios in live docs are not file refs.
- Swarm audit reports remain out of the line-ref scope by design, so a stale current-fact ref inside an audit snapshot is not caught.
- The 10-round proof ran while the owner was gaming (CPU load 96 to 100%). The first partial attempt exposed the stop-ownership helper HTTP body race; the fix and the clean 180/180 rerun are in section E.
- `llama-swap -validate` validates the config only; it does not start a server or load a model.

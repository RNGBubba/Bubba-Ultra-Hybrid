# Round 19 tests and documentation verification audit: fix pass 18

Date: 2026-12-23. Read-only audit of Bubba at `the project root`. No model was loaded, no GPU work was done, no stack was started, no tracked file was changed by me except this report, and nothing was pushed. Work stayed on the project drive; my scratch trees (`<local scratch folder>*`, `<local scratch folder>`) were removed at the end. New evidence is under `logs\round19-b-*` (ignored by Git). The parallel round-19-a audit ran at the same time: it ran fresh suites in the live tree while my fresh run was active, and it committed its own report `GamePlan\43-swarm-round19-a-code.md` as `1c1bc6e` at 18:00:54. I did not touch its files. State at my start: HEAD `47bacd613af6be6ee7f2991c06421973f6a82325` (author MrBubba <mrbubba@localhost>, 47 commits, tracked tree clean, no remote). State before my report commit: HEAD `1c1bc6e`, parent `47bacd6`, tracked tree clean.

**Totals: FAIL 4 / WARN 4 / NOTE 3.**

The code and test counts of pass 18 hold: nine fresh suites 425/425; ten two-copy rounds 180/180 with an empty claim folder after every round; the new line-ref shapes and the old `Index.md:23` sentence fail loudly on scratch copies and clean copies pass; the harness rerun is ALL_OK 26/26; the old stop-helper race is reproduced and the body-read fix closes it. The problems still standing are in the vault statement check, one dead backup path in report 40, one false statement in report 42 about backticked words, and a wrong scratch description in report 42.

## 1. Findings (strongest first)

### FAIL

**F1. Stale "current counts" pointers to pass 15 and section 31 remain in the vault, and check 13 does not read them.**
- `vault\Start Here.md:67` (Fix pass 2 bullet) still says "current counts are in the fix pass 15 line above".
- `vault\80 Work on the project\Logs\Phase 9 - Log.md:812`, `:914`, `:1101`, `:1203` and `:1245` still say "current counts are in section 31 (fix pass 11 counts in section 30; ...)".
- `vault\80 Work on the project\Logs\Phase 9 - Log.md:1580` says check 13 reads "and every `current counts` pointer"; that is not true. In `scripts\phase2_vault_check.py:653`, the Start Here pass reads only `check_pass_claim`/`check_section_claims`, which do not match "fix pass 15 line above"; the Phase 9 log part reads only the Status line and the latest section heading, so its historical sections are skipped by design.
- Proof: `python -B logs/round19-b-stale-probe.py` (`logs\round19-b-stale-probe.json`). Live copy passes 13/13. Changing `Start Here.md:67` to "fix pass 17 line above" and changing the five log lines to "section 30" both still exit 0, pass 13/13, with `issues: []`. So the checker cannot catch these stale pointers, and the live vault still contains them.

**F2. Check 13 passes a stale "fix passes up to pass 17 done" sentence on `vault\Index.md:23` when the section sentence stays current.**
- `check_pass_claim` (`scripts\phase2_vault_check.py:681`) matches only "fix passes" followed by pass words joined by comma, `and` or `to`, then `done`; "pass 17" after "up to" does not match. The reading-path item check (`:725`) only requires the words "fix pass 18" and "section 41" somewhere on the line, and the section sentence still has them.
- Proof: `python -B logs/round19-b-upto-probe.py` (`logs\round19-b-upto-probe.json`, `logs\round19-b-upto-evidence\index_up_to_pass17.*`). Replacing `fix passes 1, 2, 3A, 3B, 4A, 4B, 5, ..., 17 and 18 done` on `Index.md:23` with `fix passes up to pass 17 done` while keeping `the fix pass 18 record is section 41 ...` gives exit 0, pass true, 13/13 true, `statement_issues: []`, no `.fail` JSON. This contradicts the claim at `vault\80 Work on the project\Logs\Phase 9 - Log.md:1580` and `vault\80 Work on the project\Phases\Phase 9 - Tests and Benchmarks.md:86` that the check "fails a stale `up to pass N` or section line". The exact old pass-16 line from `340cec9` does fail (harness and my proof), so the gap is this wording shape.

**F3. `GamePlan\40-power-cut-check.md:110` still cites a historical backup copy that pass 18 deleted.**
- The line says "one historical copy (`backups\slot2\2026-12-22\vault\80 Work on the project\Logs\Phase 9 - Log.md`) holds 12 control characters..." and adds the fix-pass-18 rerun "on the matching git blob". That folder no longer exists. `logs\fix-pass18-backup.txt:12` says `rotate: clearing oldest slot slot2 (old dates ['2026-12-22']; removing ['2026-12-22']) after verified copy`. Now `backups\slot1` to `slot3` hold `2026-12-23` and `slot4`/`slot5` hold `2026-12-22`; `scan_control_file` finds 0 hits in every remaining backup copy of that log.
- The harness pins `control_scan` to `git show 4c7a0b6:vault/80 Work on the project/Logs/Phase 9 - Log.md` (`logs\fix-pass18-proofs.py:383`), not to the cited backup file, and `report40_facts` only checks strings, so the harness passes while the path is dead. Report 42 says report 40's corrections are closed; this path was not updated. Proof: `ls backups/slot*`, `python -B logs/fix-pass18-proofs.py control_scan`, `grep "clearing oldest slot" logs/fix-pass18-backup.txt`.

**F4. Report 42 says ordinary prose words in backticks are not symbols; a probe shows they are.**
- `GamePlan\42-fix-pass18.md:31` says the checker "pairs a simple or dotted symbol inside the same code span, a symbol in the next table cell, and a ref wrapped in or closed by a parenthesis; ordinary prose words in backticks are not symbols."
- Proof: `python -B logs/round19-b-prose-probe.py` (`logs\round19-b-prose-probe.json`). A clean report line `probe `scripts\phase2_vault_check.py:1049` `hello`` exits 1, only `report_line_refs` false, miss "claimed text not at line" (the checker demands `hello` on line 1049). `probe `hello scripts\phase2_vault_check.py:757` end` also exits 1. In `scripts\phase2_vault_check.py:1006` an isolated backticked word counts as a symbol, and the stopword list (`and the for ...`) applies only inside a mixed span. The live docs still pass with 0 misses, but the claim is false and the checker can reject a valid report that puts a backticked word beside a ref.

### WARN

**W1. Report 42 describes a scratch copy that the harness does not build; that copy cannot pass the clean baseline.**
`GamePlan\42-fix-pass18.md:51` says the scratch copy has "no `backups` ... or `logs` copy; empty `logs` and `tmp` folders are created". `logs\fix-pass18-proofs.py:23` skips only `.git`, `models`, `tools`, `private`, `BaseResearch`, `tmp` and `__pycache__`, so it copies the live `logs` and `backups` folders. Proof: `python -B logs/round19-b-upto-probe.py` (`method_42C_scratch`): a copy built as 42 describes exits 1 with `vault_log_refs_exist` and `report_line_refs` false (2 misses for `backups\README.md:1` at `GamePlan\15-fix-pass5.md:32,68`); the proper copy (`proper_clean`) exits 0, 13/13. The proof results are still valid; the method text is wrong.

**W2. Pass-18 text introduces terms without a definition, which is a VaultTeaching rule breach.**
`GamePlan\42-fix-pass18.md:37` uses "C0-only count"; line 125 uses hex byte codes (`0x02`, `0x82`, `0x0c`, `0x0d`, `0x7f to 0x9f`) without defining "hex" or "C0". `vault\Start Here.md:49` and `vault\80 Work on the project\Decisions\Decision - Paths and Setup.md:225` use "cut window"/"cut-window" and "uncited" with no definition or WikiLink. 42 also uses "probe" and "harness" without a Words List entry. Section A of 42 defines CRLF, LF, blob, dangling blob, LFS, smudge, PRAGMA, SHA-256, traceback, HTTP, POST, Content-Length, positive control and broken copy, and the Words List has those rows (`vault\90 Reference\Terms\Words List.md:150-162`), but not the new terms. Proof: grep those files and `grep -n "C0\|cut window" vault/90 Reference/Terms/Words List.md` (no row).

**W3. The `freebuff_auditor` audit that the brief says pass 18 ran has no record in the tree or logs.**
`GamePlan\42-fix-pass18.md`, `GamePlan\42` commit messages (`f9b7a4f`, `47bacd6`), `vault\80 Work on the project\Logs\Phase 9 - Log.md` section 41 and every `logs\fix-pass18-*` / `logs\fixpass18-proofs\*` file were searched: no mention of `freebuff_auditor`, no list of three fixes taken or two cleanups skipped, and no reason why skipping was acceptable. `git grep -n freebuff_auditor` finds only old pass-11 text in `GamePlan\27-fix-pass11.md` and the Phase 3/7 logs. The audit outcome therefore cannot be checked against any file; only the chat transcript could show it.

**W4. Claim cleanup is loud on the normal path but still silent on the crash path.**
`run_guarded` (`scripts\service_guard.py:1071-1080`) releases claims created by a normal run and exits 1 through `_finish_claim_cleanup_failure` when one stays locked. The exception branches (`SystemExit`, `KeyboardInterrupt`, `Exception`, `BaseException`, lines 1081-1128) do not call `_release_claim_list`; cleanup then happens only at interpreter exit through `_atexit_release_claim` -> `_release_test_base`, which retries 0.6 s and ignores the result. A crash while another process holds a claim longer than that can still leave a claim without the loud cleanup failure. Not seen in tests: fresh guard 116/116 and all 20 parallel guard copies passed. Proof: read the named lines; `python -B scripts\phase9_service_guard_test.py`.

### NOTE

**N1. The partial-run diagnostic text quoted by report 42 is not in the saved logs.**
`GamePlan\42-fix-pass18.md:87` says the failures showed `[note] owned shutdown HTTP None` and that `marker_lines(marker) == 1` later showed the helper received the POST. The saved partial evidence (`logs\fix-pass18-iso-before-helper-fix-partial.json`/`.out`) has only round totals and the failed check name. The claim is supported indirectly: the fail JSONs (`logs\phase9-stop-ownership-test.fail-20261223-162151-7536.json`, `...162614-7472.json`) list only `recorded_good_entry_posts_shutdown` false, so the later checks that require `marker_lines(marker) == 1` (`scripts\phase9_stop_ownership_test.py:246,255`) passed. The quoted note itself is not verifiable from disk.

**N2. The proof harness does not remove its scratch tree although its docstring says it does.**
`logs\fix-pass18-proofs.py:7` says `<local scratch folder>` "is removed at the end"; `main()` (`:455`) never removes it. The tree was absent at my start, recreated by my rerun at 17:45 and present until I removed it at 18:18. Proof: `ls /e` before and after.

**N3. Small traceability slips in reports and commit text.**
`47bacd6` changes only `GamePlan\42-fix-pass18.md` (3 lines) but its message says "The proof harness now reads the pass-17 commit for old-state probes"; the harness is in gitignored `logs\`, so that edit is not in the commit. Older reports keep pass-era "current lines" wording (for example `GamePlan\29-fix-pass12.md:19`), which is history but reads stale next to pass 18.

## 2. Fresh solo suite run (nine suites, one at a time)

Run from `the project root` with `python -B` by `logs\round19-b-run-fresh.py`; logs `logs\round19-b-fresh-*` and `logs\round19-b-fresh-summary.json`. Every suite exit code 0, no false check, no traceback, total 425/425; all counts match the expected 425 and pass 18's table.

| Suite | Checks | True | Exit | Seconds |
| --- | --- | --- | --- | --- |
| guard `scripts\phase9_service_guard_test.py` | 116 | 116 | 0 | 164.4 |
| graph | 20 | 20 | 0 | 10.5 |
| memory | 68 | 68 | 0 | 17.6 |
| config | 79 | 79 | 0 | 2.0 |
| paths | 40 | 40 | 0 | 9.8 |
| stop | 33 | 33 | 0 | 135.5 |
| logic | 20 | 20 | 0 | 1.9 |
| smoke | 36 | 36 | 0 | 33.8 |
| vault | 13 | 13 | 0 | 11.5 |
| **Total** | **425** | **425** | **0** | |

The vault run at 17:43 (before `1c1bc6e` and this report) gave 269 public files, 42 vault notes, 68 checked docs, 1120 refs, 668 unpaired, 0 misses, 1640 log refs, 0 control/forbidden/drive hits, latest pass 18 and section 41 with 0 issues. Condition note: the parallel round-19-a chat ran its own fresh suites in the live tree during my run (its `logs\round19-a-run-fresh.py` started 17:37:25, mine 17:37:04). I ran one suite at a time and never two copies of one suite, but the machine was not otherwise idle; counts stayed exact.

## 3. Ten two-copy parallel rounds and the stop-helper pressure case

Harness `logs\round19-b-iso.py 10`; console `logs\round19-b-iso-run.out`, summary `logs\round19-b-iso-summary.json`, run exit 0 (`logs\round19-b-iso-run.rc`), 18 processes per round (two copies of all nine suites, live tree), claim folder checked right after each round.

| Round | PASS | Claims after | Seconds |
| --- | --- | --- | --- |
| 1 | 18/18 | 0 | 160.0 |
| 2 | 18/18 | 0 | 163.2 |
| 3 | 18/18 | 0 | 100.7 |
| 4 | 18/18 | 0 | 100.4 |
| 5 | 18/18 | 0 | 102.3 |
| 6 | 18/18 | 0 | 101.5 |
| 7 | 18/18 | 0 | 105.7 |
| 8 | 18/18 | 0 | 100.3 |
| 9 | 18/18 | 0 | 101.1 |
| 10 | 18/18 | 0 | 101.2 |
| **Total** | **180/180** | **0 every round** | **1136.4** |

Both guard copies in every round reported 116/116; both stop copies reported 33/33; no suite failed. `all_passed: true`, `all_claims_empty: true`. Rounds 1 and 2 overlapped the last probes of the round-19-a chat; no claim file was present at any round end.

- **Pass-18 partial run:** `logs\fix-pass18-iso-before-helper-fix-partial.json` has 5 rounds, 88/90, failures in rounds 1 and 3, both `phase9_stop_ownership_test` copy a, only `recorded_good_entry_posts_shutdown` (32 true, 1 false). The two fail JSONs match.
- **Helper fix:** `git show 340cec9..HEAD -- scripts\phase9_stop_ownership_test.py` changes one generated-source line (line 130): read `Content-Length` bytes with `self.rfile.read(_body_len)` before writing the marker and replying 200. File stays 518 lines; stop suite stays 33 checks.
- **Pressure probe (`logs\round19-b-helper-probe.py`, `logs\round19-b-helper-probe.json`):** old helper (reply without reading the body) and new helper on free loopback ports, each with a timing probe and 671 urllib POSTs with body `{}` (350 sequential + 8 threads x 40) under the 18-process load.
  - Old: reply arrived before the 2-byte body was sent (`reply_before_body_sent: true`); 6 of 671 requests got no reply (`ConnectionAbortedError: [WinError 10053]`), while the helper wrote the marker 671/671 times. That is the same shape as the pass-18 failure: POST handled, reply lost.
  - New: no reply before the body (`false`), reply after the body was `HTTP/1.0 200 OK`; 0 of 671 errors; marker 671/671.
- **Verdict:** the failure mode is really reproduced, and the one-line body read closes that race (one probe run plus 40 stop copies in the 10 rounds and fresh 33/33). It is not proved that no other load race exists; the 10 rounds and probe found none.

## 4. Broken-copy proofs and the proof harness

My own proofs: `python -B logs/round19-b-proofs.py` (`logs\round19-b-proofs.json`, console `logs\round19-b-proofs-run.out`, fail copies under `logs\round19-b-proofs\`), scratch `<local scratch folder>`, exit 0, 10/10 cases ok.

| Case | Exit | Only false check | `.fail` JSON | Result |
| --- | --- | --- | --- | --- |
| clean_baseline (clean vault) | 0 | none | none | 13/13, 0 misses |
| clean_report (new clean report with a good ref) | 0 | none | none | 13/13, refs 1121, docs 69 |
| table_dotted_symbol (table row: stale ref cell, symbol cell) | 1 | `report_line_refs` | exit_code 1, summary, no traceback | 1 miss |
| mixed_code_span (symbol and ref in one backtick span) | 1 | `report_line_refs` | same contract | 1 miss |
| paren_ref_then_open (ref then `(\`symbol\`)`) | 1 | `report_line_refs` | same contract | 1 miss |
| paren_ref_wrapped_bt (ref in parentheses then symbol) | 1 | `report_line_refs` | same contract | 1 miss |
| paren_ref_closed_plain (plain ref closed by `)` then symbol) | 1 | `report_line_refs` | same contract | 1 miss |
| small_shorthand_3line (`:12` and `:25` against a 3-line file) | 1 | `report_line_refs` | same contract | 2 misses |
| small_shorthand_symbol (`:12` beside a symbol not on line 12) | 1 | `report_line_refs` | same contract | 1 miss |
| stale_index_line (exact old pass-16 `Index.md:23` line) | 1 | `vault_current_statement_lines` | same contract | issue names `Index.md` line 23 |

All fail runs end `RESULT: FAIL`, have no console traceback, and their `.fail` JSON has `pass: false`, `exit_code: 1`, non-empty `failure_summary`, no `traceback` key.

Harness rerun: `python -B logs/fix-pass18-proofs.py` -> exit 0, `ALL_OK=True`, 26/26 cases ok (`logs\round19-b-pass18-proofs-rerun.out`, `.rc`; copy of the evidence in `logs\round19-b-pass18-proofs-rerun\`; the original pass-18 evidence was backed up first in `logs\round19-b-preserved-pass18-proofs\`, because the harness rewrites `logs\fixpass18-proofs\`).

Pinning check: the harness rebuilds scratch from the live tree on every run. Old-state pins: (1) `claim_old_silent` loads `scripts/service_guard.py` from `340cec9` to reproduce the old silent unlink bug; that old code fails as expected and the current code is loud (`claim_new_loud` ok, `claim_broken_cleanup` guard suite exit 1, only `test_port_claim_cleanup_failure_fails_run` false). (2) `f2_stale_index_line` takes line 23 of `vault/Index.md` from `340cec9` (the old pass-16/section-35 line) and splices it into a copy of the live Index, then runs the live checker; this proves the live checker rejects the old text and does not weaken the probe. (3) `control_scan` pins the old log content to commit `4c7a0b6` rather than a file on disk; this is valid for the 12/11/10 counts (my own scan of the backup file in round 18 also gave 12), but it hides that the backup file named in report 40 was later rotated away (F3).

## 5. Report 42: claim-by-claim evidence

Verified true against commands/logs I ran (details in sections 2 to 4 and 8):
- Pooled totals FAIL 4 / WARN 4 / NOTE 9 = `41-swarm-round18-a-code.md` (2/1/5) + `41-swarm-round18-b-tests-docs.md` (2/3/4); both reports already committed.
- Fresh suite table 425/425, exit 0 for all, guard 116, graph 20, memory 68, config 79, paths 40, stop 33, logic 20, smoke 36, vault 13.
- Final live vault numbers: 269 public files, 42 vault notes, 68 docs, 1120 refs, 668 unpaired, 0 misses, 1640 log refs, 0 control/forbidden/drive hits, statement pass 18/section 41 with 0 issues; README 73 lines, 6 sections, rows 16, 17 and 18 present (`logs\fix-pass18-fresh-vault.json`; my fresh run at 17:43 matched all). Before my report the live count is now 270 public files because `43-swarm-round19-a-code.md` was committed; after this report it is 271; notes 42, docs 68, refs 1120, unpaired 668 do not change.
- 10 two-copy rounds: round table and durations 131.1, 133.2, 150.3, 130.9, 134.7, 152.8, 146.0, 151.2, 144.8, 149.1; sum 1424.1 s; `all_passed: true`, `all_claims_empty: true`, run rc 0 (`logs\fix-pass18-iso-summary.json`, `logs\fix-pass18-iso-run.rc`). `47bacd6` fixed the old total 1421.9 to 1424.1.
- Partial run 88/90 and failure names; helper edit `Content-Length`; stop file 518 lines, 33 checks.
- Backup: slot2 `2026-12-23` 195 files / 4,208,121 bytes; slot3 `2026-12-23` 195 files / 4,266,472 bytes, both fully readable (my walk, `logs\round19-b-appendix-check.json`); `logs\fix-pass18b-backup.txt` total after 33,933,200 bytes and live `backups` folder 33,933,340 bytes (matches report 42's wording).
- `.gitattributes` `i/lf w/lf`; raw byte diff is exactly the 80 Appendix A names (47 text + 33 DLL), `.gitattributes` not in it; 19 old `tmp\` items present (`tmp\phase9-image-red-square.png`, `tmp\_ref_block.txt` and the claims folder also present).
- Guard 114 -> 116: new checks at `scripts\phase9_service_guard_test.py:799` (`test_port_claim_unlink_retries_sharing_violation`) and `:840` (`test_port_claim_cleanup_failure_fails_run`); both true in fresh and parallel runs; broken-cleanup proof in harness.
- Proof harness 26/26 ALL_OK; old-state pins as in section 4; `docs_corrections`, `report40_facts`, `control_scan`, `tmp_untouched` all ok.
- `llama-swap -validate` exit 0 with 7 models; DB hashes unchanged; ports closed; no Python/llama left (section 8).

Not supported or wrong: F2 (up-to-pass shape), F4 (prose words), W1 (scratch description), W3 (`freebuff_auditor` audit absent from report and logs), W2 (undefined new terms), W4 (crash-path cleanup). F1 shows the "every current counts pointer" wording in the vault log is not supported.

## 6. Documentation and vault

- `vault\Index.md` is current: line 23 lists fix passes 1 to 18, "the fix pass 18 record is section 41", with sections 36/35/34/33 for passes 17/16/15/14; Index lines 103 and 106 agree; Start Here line 49 and Phase 9 bullet line 68, Decision heading/status, Phase 9 log Status line and `## 41.` heading are current. Check 13 passes on the live tree.
- Stale "current" text found: F1 (`Start Here.md:67`; `Phase 9 - Log.md:812, 914, 1101, 1203, 1245`). Historical bullets that state their own older pass are allowed by design.
- New reports: `42-fix-pass18.md` is linked from `GamePlan\README.md:73`, `vault\Start Here.md:49`, `Phase 9 - Log.md` section 41, and the Decision note; both `41-swarm-round18-*` reports are linked from `GamePlan\README.md:18`, `42-fix-pass18.md:3` and `Phase 9 - Log.md` section 41. `43-swarm-round19-a-code.md` was added and committed by the parallel audit at HEAD `1c1bc6e`.
- Removal notes: no tracked file was deleted by pass 18 (`git diff --diff-filter=D --name-only 340cec9..47bacd6` is empty). Pass 18 removed its own `tmp\fix18_*` temp scripts and report 42 records that; no report cites them with a line ref. The backup folder `slot2\2026-12-22` was deleted by backup rotation; report 40 still cites it without a note (F3).
- Rules: vault root holds only `Start Here.md` and `Index.md` (plus the local `.obsidian` config folder); 42 vault notes. No forbidden personal name in public files (my scan 0; vault check 0). Root `README.md` 70 lines with 6 `##` sections; `GamePlan\README.md` 73 lines with 6 sections. `.gitattributes` line-ending state is described accurately in 40/42 (LF now; 47 CRLF text + 33 DLL = 80 raw-diff files). 19 old `tmp\` items are present and listed in `40-power-cut-check.md` section 4.1 and report 42.
- Teaching style: W2 for new undefined terms; 42 section A and the Words List now define the round-18 flagged terms (CRLF, LF, blob, dangling blob, Git LFS, smudge, PRAGMA, SHA-256, traceback, HTTP POST/200, Content-Length, statement-level check, sharing violation, retry). Vault touched notes use `[[WikiLinks]]`; no broken WikiLink (0 unresolved).

## 7. Fresh state (before this report commit)

From `logs\round19-b-final-state.json` and `logs\round19-b-appendix-check.json`:
- `llama-swap.exe -config config/llama-swap.yaml -validate`: exit 0, `config is valid: 7 model(s), 0 peer(s)` (no server, no model load).
- Ports 8080 to 8089: all closed.
- Processes: only the state-check Python process itself; no llama process; no test process left.
- Claim folder `tmp\_test_port_claims`: 0 files. `tmp\` holds 22 entries: the 19 old items, `_ref_block.txt`, `phase9-image-red-square.png` and the empty `_test_port_claims` folder.
- DB: `memory\memory.db` 434,176 bytes sha256 `6356f90ec758a688c2517d890c98c5faeead7e5a677e60c8c5d04613f1451eac`; `graph\graph.db` 40,960 bytes sha256 `03143c7154ba9a0fa6210d63bd706bcedb0fe2a8f14fab453d6662215347fdc3`; no `-wal`, `-shm` or `-journal` files. Both match pass 18.
- Backups: slot2 and slot3 readable (195 files each, totals above); live `backups` folder 33,933,340 bytes; all remaining backup copies of the Phase 9 log have 0 control characters.
- Git: at start HEAD `47bacd6`, tracked tree clean (47 commits, author MrBubba); before my commit HEAD `1c1bc6e` (parallel audit report), parent `47bacd6`, tracked tree clean, 403 tracked files, author MrBubba <mrbubba@localhost>, no remote. My report commit adds only `GamePlan\43-swarm-round19-b-tests-docs.md`.
- Scratch: no `<local scratch folder>*` or `<local scratch folder>` tree left.

## 8. Could not check

- No model was loaded and no GPU run or live chat was done, by rule; model file content was not hashed.
- No file or log records the `freebuff_auditor` audit, its three fixes or its two skipped cleanups (W3); only the pass-18 chat transcript could confirm that.
- The exact 96 to 100% CPU condition of the pass-18 partial run was not recreated; my pressure probe ran with the 18-process round load and reproduced the lost-reply race. It cannot rule out other timing-dependent failures.
- The quoted `[note] owned shutdown HTTP None` text from the partial run is not in the saved logs (N1); the check results support the story indirectly.
- The historical backup file `backups\slot2\2026-12-22\...\Phase 9 - Log.md` no longer exists after pass-18 backup rotation; its 12-hit scan was checked on the matching Git blob `4c7a0b6` only.
- My fresh run shared the live tree with the parallel round-19-a audit for its first minutes; counts matched 425/425 but the machine was not fully quiet. `llama-swap -validate` was not called while a server ran (it only validates the config).

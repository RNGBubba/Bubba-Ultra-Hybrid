# Fix pass 15: round-15 audit fixes (docs, code, tests)

Date: 2026-12-22. Branch: `main` (no remote, nothing pushed). Author: MrBubba <mrbubba@localhost>.
No model loaded, no stack started, no GPU work. Inputs: the three round-15 reports `GamePlan\34-swarm-round15-c-docs.md` (docs: 3 FAIL / 2 WARN / 3 NOTE), `34-swarm-round15-a-code.md` (code: 0 FAIL / 2 WARN / 2 NOTE) and `34-swarm-round15-b-tests.md` (tests: 3 FAIL / 3 WARN / 3 NOTE), total 6 FAIL / 7 WARN / 8 NOTE. Every FAIL and WARN is closed; each NOTE is closed or answered in section 5. Vault record: [[Phase 9 - Log]] section 34, [[Decision - Paths and Setup]] fix pass 15 section, [[Phase 9 - Tests and Benchmarks]] failure-record rule.

## 1. Items (one line each)

1. **FIXED - Seq counter save failure now fails loudly (code 1 / W1).** `scripts\jspace_service.py:240` `_persist_seq_counter` removes its temp file on error and raises `RuntimeError` ("seq counter save failed: ...; refusing to issue an unpersisted seq"); `_next_seq` (`scripts\jspace_service.py:261`) persists first and only then advances `seq_counter` and returns the new value. With `.seq_counter` read-only, two stores opening together both get the error, no workspace, no duplicate `seq`, no `.seq_counter.tmp-*` and no lock left; the mandatory lock behaviour is unchanged (`jspace_seq_lock_failure_raises`). Proof: new guard check `jspace_seq_save_failure_no_duplicate` (`scripts\phase9_service_guard_test.py:968`) and fresh guard run 114/114.
2. **FIXED - Restore attempt and removal notes (code 2 / decision A).** Backup before edits: `backups\slot4\2026-12-22`, 195 files / 4,132,268 bytes (slot4/2026-12-21 rotated, main untouched, live backups total 31,977,413 bytes of a 429,496,729,600 byte cap; `logs\fix-pass15-backup.txt` PASS). Restore of the 49 cited `.fail` copies was attempted and is impossible: `scripts\backup.py` `SOURCES` is `("vault","scripts","config","website")` and never copies `logs`; 0 of the 49 exist in any of the 6 backup folders (`logs\fix-pass15-restore-attempt.json`; `logs\fix-pass14-cleanup.txt` lists 142 removed: 90 old smoke stdout logs, 49 `.fail` copies, 3 development fail copies). Fallback applied: removal notes on 69 citation lines in 23 `GamePlan` reports (65 lines in 21 reports + 1 line in `34-swarm-round15-b-tests.md` + 3 lines in `34-swarm-round15-c-docs.md`), plus the two round-11 files lost in pass 13; sample wording checked by hand. Rescan result: zero uncited-without-note references outside the round-15 audit text itself. Nothing was restored; the 90 smoke logs, 49 `.fail` copies, 3 development fail copies and `tmp\round13_neg\` stay removed.
3. **FIXED - Ctrl+C rewrite bound and 9-interrupt test (code 3 / N1).** `scripts\service_guard.py:921` `_finish_guarded_fail` rewrite loop raised from 8 to 64 rounds, so the recorded count is exact for 9 interrupts on 9 writes. Proof: new guard check `sigint_nine_interrupts_recorded_as_nine` (`scripts\phase9_service_guard_test.py:1128`): 9 real Ctrl+C events on 9 write calls give count 9, one kept copy and exit 130.
4. **FIXED - Dead `last_error` removed (code 4 / N2).** `scripts\jspace_service.py` `_next_seq` no longer has the unused local; errors are reported through the explicit `RuntimeError` from item 1.
5. **FIXED - Line references re-pointed and guarded by a new checker (docs 1 / F1).** `GamePlan\31-fix-pass13.md` items 1, 2, 3, 4, 5, 8 and 9, `27-fix-pass11.md` item 4, `25-fix-pass10.md` item 11 and `33-fix-pass14.md` line 8 now point at the current lines, checked after the pass-15 edits with function names (`_finish_guarded_fail` `scripts\service_guard.py:921`, `run_guarded` `:1052`, `_read_chunked_json` `:1116`, `drain_body` `:408`, `_DeadlineRfile` `:329`, `_next_seq` `scripts\jspace_service.py:261`, `guarded_unit_checks` `scripts\phase9_service_guard_test.py:509`, `main` `:1482`, `report_line_refs_check` `scripts\phase2_vault_check.py:617`). New vault check `report_line_refs` (`scripts\phase2_vault_check.py:617`) verifies that a file:line ref next to a backticked symbol points at a line that holds that symbol, over the latest three fix reports and all vault notes; history-marked lines are skipped and refs never pair across another ref. Latest run: 34 refs checked, 0 misses. Old pass-12 refs in `29-fix-pass12.md` lines 8, 9, 11 to 14 and 16 carry a history marker that points to this report. Vault 11 -> 12 checks.
6. **FIXED - Count in the pass-14 report corrected (docs 2 / F2).** `33-fix-pass14.md` line 58 now says 239 (three round-14 reports and the report itself; the earlier 238 wording was wrong). Other counts in that report were checked against the logs: guard 111, graph 20, memory 68, config 79, paths 40, stop 33, logic 20, smoke 36, vault 11, total 418; backup slot3 195 files / 4,104,142 bytes; backup log total 30,534,342 bytes and live walk 30,534,488 bytes (146 bytes more, both now given).
7. **FIXED - Terms defined before first use (docs WARN).** `vault\Start Here.md` fix pass 13 bullet (now line 51) defines `seq` at its first use, and the fix pass 15 bullet (line 49) also defines `seq` at its first use; the pass-12 bullet follows. Other vault notes checked: `Decision - Paths and Setup.md` defines `seq` in its pass-12 section before later uses, `Phase 9 - Log.md` defines it at first use in section 30.
8. **FIXED - README shape check extended (README re-check).** `scripts\phase2_vault_check.py:535` `readme_shape_check` now checks the six expected headings in exact order, non-empty body under each heading, the line-ref rule row and that the loop log has a row for the latest fix pass (15), as well as 50 to 80 lines and six headings. `GamePlan\README.md` is 77 lines, six `##` sections, and has the fix pass 15 loop row and round-15 report list; `report_line_refs` closes the stale-ref part of the README re-check.
9. **FIXED - Real broken-copy proofs (tests 1 / F1).** Scratch copies of the project under `tmp\fixpass15_scratch\` are broken in the code and the real suite entry points are run (`scripts\phase9_service_guard_test.py` or `scripts\phase2_vault_check.py`); each run exits 1 and leaves a `.fail` JSON with `exit_code: 1`. Logs: `logs\fix-pass15-broken-seed.out`, `-drain.out`, `-lock.out`, `-sigint.out`, `-seqproc.out`, `-live.out`, `-vaultcheck.out` (summary over the five vault cases) and case files `logs\fix-pass15-broken-vault-*.out`; fail copies under `logs\fixpass15-proofs\`; summary `logs\fix-pass15-broken-summary-guard.json` and `-vault.json`. `33-fix-pass14.md` line 50 now calls the pass-14 logs hollow direct-call demos and points to these real pass-15 logs.
10. **FIXED - Failure-record rule written and applied (tests 2 / F3 / decision B).** Rule: a check-only failure exits 1 and writes a `.fail` JSON with `failure_summary` and `exit_code` 1 (complete record, no traceback); a crash-type failure (unexpected exception) keeps a real traceback and exit 1. Written in `vault\80 Work on the project\Phases\Phase 9 - Tests and Benchmarks.md` ("Failure record rule (fix pass 15, decision B)"), `scripts\service_guard.py:850` `check_failure_summary` docstring, `scripts\phase9_service_guard_test.py` module docstring, `GamePlan\README.md` rules and the resolution block in `34-swarm-round15-b-tests.md`. The eight check-only broken proofs (seed, drain, lock, sigint, live, and the vault readme/current/decode/read/lineref cases) produce `exit_code: 1` + `failure_summary`, no traceback; the crash-type proof `seqproc` has a real traceback.
11. **FIXED - Control scan covers all public files (tests 3 / W1).** `scripts\phase2_vault_check.py:120` `iter_public_files` now includes root `LICENSE`, `NOTICE` and every file under `LICENSES\` (root names in `ROOT_NAMES`, `LICENSES` in `PUBLIC_DIRS`, 12 licence files included). The strict UTF-8 scan (`scan_control_file` at `scripts\phase2_vault_check.py:496`) now reports 0 hits and 0 read/decode errors over all public files (live count in final run).
12. **FIXED - Deterministic two-process seq check (tests 4 / W2).** `jspace_two_processes_seq_unique` (`scripts\phase9_service_guard_test.py:941`) starts both worker processes on a ready-file barrier, the parent writes a foreign `.seq_counter.lock`, releases the go file and holds the lock 0.4 s: the check asserts 0 workspaces exist during the hold, then 24 unique seqs 1 to 24 after release, counter 24 and no lock left. A broken lock writes during the hold and fails the check every time; the lock-broken proof `logs\fix-pass15-broken-lock.out` shows this check false with exit 1.
13. **FIXED - Stale lock reclaim tested (tests 5 / W3).** New guard check `jspace_stale_lock_reclaimed` (`scripts\phase9_service_guard_test.py:986`) writes a lock with mtime 120 s old and proves reclaim (open succeeds, seq 1, lock removed, counter 1); the fresh-lock refusal stays checked by `jspace_seq_lock_failure_raises`.

## 2. Fresh suite counts

Fresh suites, one at a time, `python -B` from `E:\Bubba`; consoles `logs\fix-pass15-<suite>.out`, summary `logs\fix-pass15-fresh-summary.json`.

| Suite | Result | Checks |
| --- | --- | --- |
| Guard | **PASS 114/114** | 114 |
| Graph tools | **PASS 20/20** | 20 |
| Memory tools | **PASS 68/68** | 68 |
| Config validate | **PASS 79/79** | 79 |
| Paths web | **PASS 40/40** | 40 |
| Stop ownership | **PASS 33/33** | 33 |
| Phase 8 logic | **PASS 20/20** | 20 |
| Phase 8 smoke | **PASS 36/36** | 36 |
| Vault check | **PASS 12/12** | 12 |
| **Total** | **422/422 true checks** | 422 |

- Pass 14 was 418/418 (guard 111, vault 11); pass 15 adds 3 guard checks (seq save failure, stale lock, 9 interrupts) and 1 vault check (`report_line_refs`), total 422.
- Vault check: details in `logs\phase2-vault-check.json` from the final fresh run: 250 public files scanned, 42 vault notes, 0 forbidden-name hits, 0 drive-letter hits, 0 control-character hits, 0 scan errors, `readme_shape` true (77 lines, 6 sections, latest pass 15), `vault_current_pass_statements` true, `report_line_refs` true (34 refs, 0 misses).
- `llama-swap -validate`: exit 0, `config is valid: 7 model(s), 0 peer(s)`.
- Ports 8080 to 8089 closed and no Python or llama process left after the runs; memory and graph live DB hashes unchanged (recorded in the final guard JSON).
- No model loaded, no GPU work.

## 3. Backup, restored and removed

- Backup before edits: `backups\slot4\2026-12-22`, 195 files / 4,132,268 bytes, PASS; old slot4 (2026-12-21) rotated after verified copy; main backup untouched; backups total after 31,977,413 bytes (cap 429,496,729,600 bytes). Evidence: `logs\fix-pass15-backup.txt`.
- Restored: none. The 49 cited `.fail` copies were not in any backup slot; the backup tool covers only vault, scripts, config and website (not logs), so byte-for-byte restore from slot3 was not possible. Evidence: `logs\fix-pass15-restore-attempt.json`.
- Removal notes added instead: 69 citation lines in 23 reports (65 lines in 21 reports plus 4 lines in the round-15 audit reports) and the pass-13 lost-file notes.
- Still removed as decided: 90 old smoke stdout logs, the 49 `.fail` copies, 3 development fail copies, `tmp\round13_neg\` 12 files. Pass-15 development fail copies from three probe runs (19:26, 19:29, 19:35) were removed from `logs\` after their fixes passed; the proof `.fail` copies stay under `logs\fixpass15-proofs\`.

## 4. Broken-copy proofs

Each scratch copy runs the real suite entry point; every case exits 1 and writes a `.fail` JSON with `exit_code: 1`. Check-only cases carry `failure_summary` and no traceback (rule in item 10); the crash-type `seqproc` case carries `uncaught_exception` and a real traceback. Scratch copies have empty `logs\` and `backups\` folders, so some baseline-dependent vault checks also fail there (for example `vault_log_refs_exist`); the named target check is false in each case.

| Case | Broken part in scratch copy | Exit | `.fail` JSON | Target check false |
| --- | --- | --- | --- | --- |
| seed | `test_port_base` ignores the OS seed | 1 | `exit_code: 1`, summary | `test_port_base_seed_in_range` |
| drain | chunk-size token accepts `+` and `x` | 1 | `exit_code: 1`, summary | `drain_rejected_chunked_strict_hex` |
| lock | lock timeout continues unlocked | 1 | `exit_code: 1`, summary | `jspace_seq_lock_failure_raises` |
| sigint | interrupt counter capped at 1 | 1 | `exit_code: 1`, summary | `sigint_two_interrupts_recorded_as_two` |
| seqproc | `_next_seq` returns local counter + 1 (crash) | 1 | `exit_code: 1`, **real traceback** (`uncaught_exception`) | `jspace_two_processes_seq_unique` |
| live | deadline reader not installed in 3 services | 1 | `exit_code: 1`, summary | live header deadline checks |
| vault-readme | fake 90-line two-section README | 1 | `exit_code: 1`, summary | `readme_shape` |
| vault-current | stale pass name in Start Here | 1 | `exit_code: 1`, summary | `vault_current_pass_statements` |
| vault-decode | invalid UTF-8 file in scripts | 1 | `exit_code: 1`, summary | `control_scan_read_ok`, `vault_no_control_characters` |
| vault-read | missing file added to scan list | 1 | `exit_code: 1`, summary | `control_scan_read_ok`, `vault_no_control_characters` |
| vault-lineref | stale file:line ref in a report | 1 | `exit_code: 1`, summary | `report_line_refs` |

Logs: `logs\fix-pass15-broken-*.out`; fail copies: `logs\fixpass15-proofs\*.fail.json`; summaries: `logs\fix-pass15-broken-summary-guard.json`, `logs\fix-pass15-broken-summary-vault.json`.

## 5. Notes closed or answered (the reason it stays)

- Code NOTE 1 (9 interrupts record 8): closed by item 3; 64-round bound and 9-interrupt check passing.
- Code NOTE 2 (`last_error` dead state): closed by item 4; local removed.
- Docs NOTE 1 (README 50 to 80 band vs "about 70"): stays as history; the target and band are stated openly in the README rule, E5 and the vault; the owner rule is settled and no change is needed. README is now 77 lines, six sections.
- Docs NOTE 2 (backup total log value vs live walk): stays as history; the known 146-byte display difference is explained; pass-15 backup total gives the log value and the live total, and the pass-14 report now gives both too.
- Docs NOTE 3 (check key name and public count rising): stays; the key is `vault_current_pass_statements`; the public file count is live and rises with each new report/note (it is recorded in the final vault JSON, not hardcoded in reports).
- Tests NOTE 1 (pass-14 example deadline numbers overwritten by the new JSON): stays; `33-fix-pass14.md` calls them example values from the pass-14 run; the fresh guard JSON holds the pass-15 live numbers and the bands pass.
- Tests NOTE 2 (backup live walk omits nothing in report): closed by adding the live total to `33-fix-pass14.md` line 32; pass-15 backup record gives both values.
- Tests NOTE 3 (cleanup record "kept 22" vs final 21): stays as history; `logs\fix-pass14-cleanup.txt` records 22 before the 3 pass-14 development copies were removed and `33-fix-pass14.md` line 19 says 21 stay; this report confirms the same sequence.

## 6. What I could not check

- Restore of the 49 `.fail` copies: attempted and impossible because the backup tool never copies `logs`; no backup slot holds any of them. The fallback removal notes are applied; no hash/size proof of restored files can exist because no file was restored.
- GPU use, a real llama-swap stack with a loaded model, live model chat and browser UI checks were not run (no model loads, no GPU work per the task). `llama-swap -validate` was run and is valid for 7 models.
- The broken-copy proofs use scratch copies with empty logs/backups, so baseline-dependent vault checks fail there too; they prove exit 1 and `.fail` record shape, not a clean vault baseline in the scratch tree.

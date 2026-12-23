# Fix pass 14: round-14 audit fixes (docs, code, tests)

Date: 2026-12-22. Branch: `main` (no remote, nothing pushed). Author: MrBubba <mrbubba@localhost>.
No model loaded, no stack started, no GPU work. Inputs: the three round-14 reports `GamePlan\32-swarm-round14-c-docs.md` (docs: 2 FAIL / 5 WARN / 3 NOTE), `32-swarm-round14-a-code.md` (code: 0 FAIL / 1 WARN / 4 NOTE) and `32-swarm-round14-b-tests.md` (tests: 3 FAIL / 3 WARN / 9 NOTE), total 5 FAIL / 9 WARN / 16 NOTE. Every FAIL and WARN is closed; each NOTE is closed or answered in section 4. Vault record: [[Phase 9 - Log]] section 33. Public files count is a live count in `logs\phase2-vault-check.json`.

## 1. Items (one line each)

1. **FIXED - Start Here pointers and 31-fix-pass13 refs (docs 1).** `31-fix-pass13.md` items 3 and 4 now point to `Start Here.md:63` (current-counts line, line 62 at pass 13 before the pass-14 bullet) and `Start Here.md:51` (linger and `seq` definitions, line 50 at pass 13). Some line refs in that report were re-pointed after the pass-14 edits, but the round-15 docs audit found stale ones; fix pass 15 re-pointed them again (see `GamePlan\35-fix-pass15.md` item 1) and added the `report_line_refs` vault check. Current pass-16 lines: item 1 scan block `scripts\phase2_vault_check.py:233-246`, check assignment `:335` (was `:331`); item 2 refs updated in `31:9` (`scripts\service_guard.py` `_safe_text` `:879`, `_safe_format_exc` `:890`, `_guarded_plain_text` `:904`, `_finish_guarded_fail` `:921`, `run_guarded` `:1052`, `test_port_base` `:714`, `_claim_test_base` `:622`, `pick_free_port` `:787`; `scripts\phase9_service_guard_test.py` `guarded_unit_checks` `:509`, `main` `:1484`, calls `:1509-1511`, port call `:1486`, `jspace_atomic_unit_checks` `:296`; `scripts\jspace_service.py` `_sorted_workspaces` `:382`, `open_workspace` `:444`; `scripts\phase2_vault_check.py` `main` `:154`, `sg.write_log` `:441,448`, `sg.run_guarded` `:777`).
2. **FIXED - README rule, one rule everywhere (docs 2, owner decision).** `GamePlan\README.md`, `GamePlan\00-END-GOAL.md:114` (E5) and `GamePlan\01-gameplan.md:350,359` all say 50 to 80 lines with six `##` sections. The reason is recorded in the README rule line, E5, `01-gameplan.md`, `Decision - Paths and Setup.md` "Fix pass 14" and here: the owner's standing rule is "about 70 lines"; 50 to 80 is the accepted band around that target (final in fix passes 13 and 14), not a loosened rule. The README is 75 lines with six `##` sections after the pass-14 loop row was added; E5 passes at 75 lines (74 before the row).
3. **FIXED - Stale vault headers (docs 3).** `Decision - Paths and Setup.md` line 1 is "# Paths and Setup (Fix Passes 1 to 14)" and line 3 says fix passes 1 to 14, current counts in section 33, sections 33 down to 25 mapped; `Phase 9 - Log.md` line 3 says fix passes 1 to 14 done, current counts section 33, section 32 pass 13. `Index.md` and `Start Here.md` say passes 1 to 14 and section 33.
4. **FIXED - Stale line refs (docs 4).** `23-fix-pass9.md:19` now points to `scripts\service_guard.py:904-920` (`_guarded_plain_text`) and `_finish_guarded_fail` `:921`, test `scripts\phase9_service_guard_test.py:542` (`run_guarded_txt_is_plain_text` in `guarded_unit_checks` `:509`); `25-fix-pass10.md:17` now points to `README.md:21` (file table row) and the build row `:71` saying fix passes 1 to 14 done.
5. **FIXED - Automated README shape and vault-current checks (docs 5).** `scripts\phase2_vault_check.py` adds `readme_shape` (fails when `GamePlan\README.md` is outside 50 to 80 lines or does not have six `##` sections) and `vault_current_pass_statements` (fails when the Start Here, Decision, Phase 9 - Log or Index notes do not name fix pass 14, passes 1 to 14 and section 33). Both are in the normal vault test run and counted in the totals (vault 8 -> 11).
6. **FIXED - Pass-11 deletion removal note (docs 6).** `27-fix-pass11.md:18` now has: both historical `.fail` copies were removed by mistake in the fix pass 13 log cleanup and do not exist; record at `31-fix-pass13.md:82`, `Phase 9 - Log` lines 1445 and 1468, and `25-fix-pass10.md` lines 47 and 51.
7. **FIXED - Control-character scanner blind spots (docs 7).** The scan now covers every public file from `iter_public_files()`, not only vault notes; `scan_control_file` reads raw bytes and decodes strict UTF-8 (no `errors="replace"`); a read or decode error is returned as an error entry and fails `vault_no_control_characters` (still line 331) and the new `control_scan_read_ok`. A CR in a CRLF line ending is allowed; a lone CR is a hit. Proof: fresh vault check 0 hits, 0 scan errors; broken proof `logs\fix-pass14-broken-vaultcheck.out` (bad UTF-8 gives decode error; 90-line README and 2-section README both fail; empty vault gives stale).
8. **FIXED - J-Space seq lock is mandatory (code W1).** `scripts\jspace_service.py:261` `_next_seq` retries lock creation and a busy lock up to `_SEQ_LOCK_WAIT_SECONDS = 5.0`, then raises `RuntimeError` (no unlocked seq, no workspace written). A lock older than `_SEQ_LOCK_STALE_SECONDS = 30.0` is still reclaimed. Proof: guard checks `jspace_seq_lock_failure_raises` (lock create denied and fresh foreign lock both raise, no JSON written, foreign lock kept), `jspace_two_stores_seq_unique` (1, 2, 3) and `jspace_two_processes_seq_unique` (two real processes, 24 unique values 1 to 24, counter 24, no lock left).
9. **FIXED - PID test-port fallback reachable (code N1).** `scripts\service_guard.py:714` `test_port_base` catches bind `OSError` inside the 20-try seed loop, so the documented PID fallback `20000 + (pid % 700) * 40` really can run. Seed mapping is unchanged: 49840 -> 41840, 61202 -> 25200 (12345 -> 32320). Proof: strengthened guard check `test_port_base_seed_in_range` (exact blocks and 2001 -> fallback 44040 after 20 failing calls).
10. **FIXED - Ctrl+C count edges (code N2).** `scripts\service_guard.py:921` `_finish_guarded_fail` writes in a loop until the interrupt count is stable (up to 64 rounds), sets `interrupts_during_fail_write` before each write, and deletes stale intermediate `.fail` copies, so every kept copy carries the final count and two Ctrl+C keys report 2. Proof: new guard check `sigint_two_interrupts_recorded_as_two` (raise on writes 1 and 2; one kept copy with field 2, printed `INTERRUPTS_DURING_FAIL_WRITE: 2`, exit 130); old sigint check now reads all copies, not only the newest.
11. **FIXED - Runtime header-deadline checks on graph, memory, website (code N3 / tests WARN).** New guard checks start 1 s and 30 s timeout service copies (temp configs, temp DBs, temp website data) and run four live probes on each: `_deadline_live_probe` records trickled headers closed 0.7..2.5 s, 70 KB header 431 under 0.5 s, rejected stalled POST 403 close 0.5..3.0 s, accepted slow body 200 after 1..4 s. Checks: `live_header_deadline_graph`, `live_header_deadline_memory`, `live_header_deadline_website`. Fresh values are in `logs\phase9-service-guard-test.json` `deadline_live` (for example graph 1.094 s / 431 0.001 s / 403 1.010 s / 200 1.253 s; website 1.021 s / 431 0.219 s / 403 1.070 s / 200 1.206 s). All three can fail: a broken wiring or missing deadline makes the trickle run to 4 s and the check false.
12. **FIXED - Log cleanup (code N4).** Record `logs\fix-pass14-cleanup.txt`: under the log cleanup rule (old development-run stdout logs and failed copies whose causes are fixed are removed) 49 older `.fail` JSON copies without `exit_code` (all pre-pass-13), 90 old `phase8-smoke-website-*.stdout.log` files in `logs\`, and 12 files in `tmp\round13_neg\` were removed (151 files), then 3 pass-14 development fail copies were removed after their cause was fixed (total 154 files). 21 historical `.fail` copies with `exit_code` stay. No removed name is cited as an existing path in the vault. Fix pass 15 correction: the 49 removed `.fail` copies were not in any backup slot (`scripts\backup.py` copies only vault, scripts, config and website, not logs; see `logs\fix-pass15-restore-attempt.json`), so they could not be restored; every GamePlan report line that still cited a removed file now carries a removal note, so no citation reads as an existing path in the vault or the GamePlan reports.
13. **FIXED - Seed and drain checks can fail (tests 1).** `test_port_base_seed_in_range` asserts exact mapped blocks and the caught-error fallback; broken proof `logs\fix-pass14-broken-seed.out` (seed ignored, always block 20000) gives `test_port_base_seed_in_range = False`. `drain_rejected_chunked_strict_hex` now also requires the reply under 0.6 s; broken proof `logs\fix-pass14-broken-drain.out` (drain strict-hex check removed in a scratch copy) gives 403 at 1.045 s, so the check would be False.
14. **FIXED - Round-14 tests report overstatements and scratch cleanup (tests 2).** `31-fix-pass13.md` lines 14 (seed proof), 20 (smoke stdout logs) and 56 (`tmp\round13_neg\`) are corrected in place; `32-swarm-round14-b-tests.md` has a "Fix pass 14 corrections" block and keeps its audit history; `tmp\round13_neg\` is deleted.

## 2. Files changed

- Code: `scripts\jspace_service.py`, `scripts\service_guard.py`, `scripts\phase2_vault_check.py`.
- Tests: `scripts\phase9_service_guard_test.py` (6 new checks; 105 -> 111), `scripts\phase2_vault_check.py` (3 new checks; 8 -> 11).
- Docs: `GamePlan\README.md`, `GamePlan\00-END-GOAL.md`, `GamePlan\01-gameplan.md`, `GamePlan\23-fix-pass9.md`, `GamePlan\25-fix-pass10.md`, `GamePlan\27-fix-pass11.md`, `GamePlan\31-fix-pass13.md`, `GamePlan\32-swarm-round14-b-tests.md`, `GamePlan\33-fix-pass14.md` (new).
- Vault: `Start Here.md`, `Index.md`, `80 Work on the project\Decisions\Decision - Paths and Setup.md`, `80 Work on the project\Logs\Phase 9 - Log.md`.

## 3. Backup, fresh checks and proofs

- Backup before any edit: `python -B scripts\backup.py --label "fix pass 14 before edits" --log logs/fix-pass14-backup.txt`, exit 0 PASS. Slot **slot3 / 2026-12-22**, **195 files / 4,104,142 bytes**; old slot3 2026-12-21 copies rotated; main backup untouched; backups total 30,534,342 bytes in the log; live walk 30,534,488 bytes (146 bytes more; same display difference as earlier passes), cap 429,496,729,600 bytes, under the cap.
- Fresh suites (one at a time, `python -B` from `E:\Bubba`; consoles `logs\fix-pass14-<suite>.out`, summary `logs\fix-pass14-fresh-summary.json`):

| Suite | Fresh | Old |
| --- | --- | --- |
| Service guard | **PASS 111/111** | 105 |
| Graph tools | **PASS 20/20** | 20 |
| Memory tools | **PASS 68/68** | 68 |
| Config validate | **PASS 79/79** | 79 |
| Paths web | **PASS 40/40** | 40 |
| Stop ownership | **PASS 33/33** | 33 |
| Phase 8 logic | **PASS 20/20** | 20 |
| Phase 8 smoke | **PASS 36/36** | 36 |
| Vault check | **PASS 11/11** | 8 |
| **Total** | **418/418 true checks** | 409 |

- Vault check: 42 notes, 239 public files, 1,625 log refs, 0 missing, 0 forbidden-name hits, 0 drive-letter hits, 0 control-character hits, 0 scan errors, `readme_shape` 75 lines / 6 sections.
- `llama-swap -validate`: exit 0, `config is valid: 7 model(s), 0 peer(s)`.
- Broken-copy proofs: the pass-14 logs `logs\fix-pass14-broken-seed.out`, `logs\fix-pass14-broken-drain.out` and `logs\fix-pass14-broken-vaultcheck.out` were hollow direct-call demos: exit 0 and no `.fail` JSON (round-15 tests audit F1). Fix pass 15 corrected this item: real broken-copy suite runs now exit 1 with a `.fail` JSON holding `exit_code: 1` in `logs\fix-pass15-broken-seed.out`, `logs\fix-pass15-broken-drain.out`, `logs\fix-pass15-broken-vaultcheck.out` and the other `logs\fix-pass15-broken-*.out` files; see `GamePlan\35-fix-pass15.md`. No model loaded, no GPU work.

## 4. Notes closed or answered (the reason it stays)

- Docs NOTE 1 (pointer "near `:246`"): closed; `31-fix-pass13.md:8` now says scan block `scripts\phase2_vault_check.py:233-246`, helper `scripts\phase2_vault_check.py:498` and the assignment `scripts\phase2_vault_check.py:335`.
- Docs NOTE 2 (README number wording): closed, one rule 50 to 80 with six `##` sections everywhere; the "about 70 lines" owner rule and the reason are written in the vault and in this report.
- Docs NOTE 3 (backup total printed 29,700,669 vs live 29,700,815): stays as history; `31-fix-pass13.md:42` already states both numbers.
- Code N1, N2, N3, N4: closed by items 9, 10, 11 and 12 above.
- Tests NOTE 7 (public files 236 vs 235): stays as history; the public-file count is live and is 239 in this pass (three round-14 reports and this report; fix pass 15 correction: the earlier 238 wording was wrong).
- Tests NOTE 8 (49 old `.fail` copies without `exit_code`): closed in the cleanup (removed, recorded; they were pre-pass-13).
- Tests NOTE 9 (11 two-copy rounds 18/18): stays as history; the two-copy proof ran in round 14 and no change in this pass weakens it.
- Tests NOTE 10 (stop marker 10 s wait honest, per-wait time not logged): stays; source order and round-14 evidence support it; no code change.
- Tests NOTE 11 (probe numbers within noise): stays as history; new live checks use bands, not exact timings.
- Tests NOTE 12 (`_pid_alive` handle case and `g1` checks): stays as history; unchanged and passing.
- Tests NOTE 13 (pass-13 evidence logs): stays as history; the three wrong statements are corrected.
- Tests NOTE 14 (DB hashes, no processes, backup sizes): stays as history; re-checked fresh in this pass.
- Tests NOTE 15 (fresh suite JSONs overwritten by isolation runs): stays; `logs\fix-pass14-fresh-summary.json` and the pass-14 consoles now hold the fresh counts.

## 5. What I could not check

GPU use, real llama-swap stack with a loaded model, live model chat and browser UI checks were not run (no model loads, no GPU work per the task). The live deadline checks use real service processes with temporary configs, so the model-free HTTP paths are checked; the model-backed paths are not.

# Round 16 tests and evidence verification audit: fix pass 15

Date: 2026-12-22 (local), after commit `9c9d29c` (fix pass 15, not pushed). Branch: `main`. Auditor: outsider check of `GamePlan\35-fix-pass15.md` and its evidence.
No model loaded, no GPU work. Project files were not changed; this report and files under `logs\round16-*` are the only new outputs. Scratch copies were made under `tmp\round16-scratch\` and removed.

**Verdict: FAIL 5 / WARN 2 / NOTE 3.**

The fix-pass 15 code and test behavior is mostly real: every target check I broke went red, the two-process check was stable, and the fresh total is 422/422. The FAIL items are the leftover control-scan blind spot for 7 licence files, one stale line reference that the new checker cannot see, and three wrong or unsupported claims in the pass-15 report.

## 1. Fresh suite counts (item 6) - PASS

All nine suites ran fresh, one at a time, `python -B` from `the project root`. Consoles: `logs\round16-fresh-<suite>.out`; summary: `logs\round16-fresh-summary.json`.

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

The 422 file-by-file sum matches the pass-15 report. No check passed while its target was broken in the tests below. Fresh guard 114/114 includes the 3 new checks; fresh vault 12/12 includes `report_line_refs`.

## 2. Rebuilt broken-copy proofs (item 1) - PASS

I built fresh scratch copies of the committed tree, broke the same parts, and ran the real entry points (`scripts\phase9_service_guard_test.py` or `scripts\phase2_vault_check.py`). Each run exited 1 and wrote a `.fail` JSON with `exit_code: 1`. The console files carry `RUNNER:` and `RESULT: FAIL`; nothing is a direct function-call demo.

| Rebuilt case | Exit | `.fail` `exit_code` | `failure_summary` | Real traceback | Target check false |
| --- | --- | --- | --- | --- | --- |
| proof-seed | 1 | 1 | yes | no | `test_port_base_seed_in_range` |
| proof-drain | 1 | 1 | yes | no | `drain_rejected_chunked_strict_hex` |
| proof-lock | 1 | 1 | yes | no | `jspace_seq_lock_failure_raises` |
| proof-sigint | 1 | 1 | yes | no | `sigint_two_interrupts_recorded_as_two` (and the nine-interrupt check) |
| proof-seqproc | 1 | 1 | no | **yes** | `uncaught_exception` |
| proof-live | 1 | 1 | yes | no | 3 live header-deadline checks |
| vault readme break | 1 | 1 | yes | no | `readme_shape` |
| vault current | 1 | 1 | yes | no | `vault_current_pass_statements` |
| vault decode | 1 | 1 | yes | no | `vault_no_control_characters`, `control_scan_read_ok` |
| vault read | 1 | 1 | yes | no | `vault_no_control_characters`, `control_scan_read_ok` |
| vault lineref | 1 | 1 | yes | no | `report_line_refs` |

The stored pass-15 proof logs and fail copies (`logs\fix-pass15-broken-*.out`, `logs\fixpass15-proofs\`) show the same shapes: 6 guard proofs (5 check-only with summary, `seqproc` with a real traceback) and 5 vault proofs. Logs: `logs\round16-broken-*.out`, fail copies: `logs\round16-proofs\`. Scratch copies have empty logs and backups, so the 5 baseline vault-reset checks also fail there; the named target check is false in each.

## 3. New checks and targeted breaks (items 2, 3, 4, 5)

- **`report_line_refs` (item 2):** 3 refs broken on separate fresh scratch copies with full logs and vault: `35-fix-pass15.md` ref `:921` changed to `:920`; `33-fix-pass14.md` ref `scripts\jspace_service.py:261` changed to `:260`; vault `Phase 9 - Log.md` ref `:261` changed to `:1`. Each run exited 1 with `.fail` `exit_code: 1` and `failure_summary`, and only `report_line_refs` was false. A clean scratch copy passes 12/12 (console `logs\round16-broken-good.out`: `RESULT: PASS`). Limit found: see FAIL 2.
- **`readme_shape` (item 3):** four separate breaks: swapped heading order; emptied the `## Test PC (short form)` section; removed the line-ref rule row; removed the fix pass 15 row. Each run exited 1 with `.fail` `exit_code: 1` and `failure_summary`, and only `readme_shape` was false.
- **New guard checks (item 4):**
  - `jspace_seq_save_failure_no_duplicate`: scratch copy with the old swallow-and-continue persist gives exit 1 and this check false.
  - `jspace_stale_lock_reclaimed`: scratch copy that issues `seq` 2 gives exit 1 and this check false; a second copy that disables reclaim (stale age compared to 10 times the threshold) raises `RuntimeError: seq counter lock busy` and exits 1 with a real traceback.
  - `sigint_nine_interrupts_recorded_as_nine`: scratch copy with the bound back at 8 rounds gives exit 1 and only this check false (`sigint_two_interrupts_recorded_as_two` stays true).
  - New vault check: the 3 `report_line_refs` breaks above.
  - Green: fresh guard 114/114 and vault 12/12; clean scratch vault copy passes.
- **Two-process seq check (item 5):** full guard suite on a clean scratch copy 3 times: `jspace_two_processes_seq_unique` true 3/3 (suite exits 1 only because the scratch has no vault baseline logs). Full guard suite on a copy whose `_next_seq` takes no lock (still persists) 3 times: the check is false 3/3, exit 1 each time, no flakiness. Logs: `logs\round16-twoproc-tp-good-*.out`, `logs\round16-twoproc-tp-broken-*.out`, `logs\round16-proofs\round16-twoproc-*`.

## 4. Decision A and removal notes (item 8) - PASS

- `scripts\backup.py` `SOURCES = ("vault", "scripts", "config", "website")`; there is no `logs` folder in the copy set. `backups\` has 6 dated folders (`main\2026-12-18`, `slot1..slot4\2026-12-22`, `slot5\2026-12-21`) plus config-history and git history; 0 files with `fail` in their name exist in any of them.
- All 49 names in section 3 of `logs\fix-pass14-cleanup.txt` and all 3 names in section 4 are absent from `logs\`. `logs\fix-pass15-restore-attempt.json` matches: `removed_in_pass14: 142`, `present_in_backups: []`.
- Removal notes: 69 primary note lines in 23 `GamePlan` reports (65 in 21 reports + 1 in `34-swarm-round15-b-tests.md` + 3 in `34-swarm-round15-c-docs.md`). All 60 `GamePlan` lines that cite one of the 49+3 removed names in 20 reports carry `no longer exists`/`could not restore` on the same line; 0 uncited-without-note lines. Sample wording checked by reading the lines. The extra note lines cover pass-13 lost files and `tmp\round13_neg` files; lines in `31-fix-pass13.md` for the four proof copies still exist in `logs\` and are not removed files.
- No report still says those removed files can be found. `33-fix-pass14.md` line 50 and the round-15 audit reports now say the pass-14 proofs were hollow and point to real pass-15 logs.

## 5. Findings

### FAIL

**F1. The strict control scan still misses 7 of the 12 licence files, and the report says all 12 are included.**
`scripts\phase2_vault_check.py:101-103` puts `"models"` in `SKIP_DIRS`; the os.walk prune at `:135` drops the `LICENSES\models` folder. `iter_public_files()` therefore yields only 5 of the 12 files under `LICENSES\`: `LICENSES\models\Ornith-1.5-9B-MIT.txt`, the 5 Qwen Apache/Embedding/Reranker `.txt` files, and `LICENSES\models\README.md` are never scanned. `GamePlan\35-fix-pass15.md:18` (item 11) says "every file under `LICENSES\`" and "12 licence files included"; `GamePlan\34-swarm-round15-b-tests.md:103` says "all 12 files under `LICENSES\`". The fresh vault run has 0 hits and 0 errors over its 251 public files and does include `LICENSE`, `NOTICE` and the 5 top-level licence files, but the 7 model-licence files are outside the scan. I scanned those 7 directly: 0 control hits and 0 decode errors, so no dirty file was found, but the coverage claim and round-15 W1 closure are false.

**F2. Wrong line reference in `35-fix-pass15.md:12`; the new checker cannot see this kind of ref.**
The report lists `guarded_unit_checks` at `scripts\phase9_service_guard_test.py:509`, `main` at `:1482`. `def main()` is at `scripts\phase9_service_guard_test.py:1484` (line 1482 is blank after `guarded_unit_checks` ends). `report_line_refs_check` (`scripts\phase2_vault_check.py:617`) only checks `file:line` refs that sit beside a backticked symbol (`REF_LINE_RE` at `:597`, pairing at `:651-665`); a bare continuation ref such as `` `main` `:1482` `` is skipped, so the check still passes 34/34 with this stale line. Round-15 item 5 asked for a checker of line refs in reports and vault notes; this ref is unchecked.

**F3. Wrong proof count in `35-fix-pass15.md:17` and `34-swarm-round15-b-tests.md:102`.**
Both lines say "the eight check-only broken proofs". The same sentence lists 5 guard cases (seed, drain, lock, sigint, live) and 5 vault cases (readme, current, decode, read, lineref), which is 10 check-only proofs, plus the 11th case `seqproc` (crash-type with real traceback). The table in `35-fix-pass15.md` section 4 has 11 rows. The behavior is right; the count is wrong.

**F4. Wrong backup number labelled "live" in `35-fix-pass15.md:9`.**
Line 9 says "live backups total 31,977,413 bytes". The live walk of `backups\` at audit time is 3,910 files / **31,977,553 bytes**; 31,977,413 is the `backups total after:` value printed in `logs\fix-pass15-backup.txt:15` (140 bytes less, the same display difference seen in earlier passes). Line 44 of the report gives 31,977,413 without calling it live, which is true of the log.

**F5. The pass-15 lock proof does not show `jspace_two_processes_seq_unique` false, but `35-fix-pass15.md:19` says it does.**
Line 19 says: "A broken lock writes during the hold and fails the check every time; the lock-broken proof `logs\fix-pass15-broken-lock.out` shows this check false with exit 1." In `logs\fixpass15-proofs\lock.fail.json`, `jspace_two_processes_seq_unique` is **true**; the only target false is `jspace_seq_lock_failure_raises` (the no-unlock timeout path). The check can go red 3/3 on a true no-lock break (my section 3 run proves that), but the pass-15 proof does not show it, so the claim is unsupported by the cited evidence.

### WARN

**W1. Cleanup count attribution in `35-fix-pass15.md:9` is incomplete.**
Line 9 says `logs\fix-pass14-cleanup.txt` "lists 142 removed: 90 old smoke stdout logs, 49 `.fail` copies, 3 development fail copies". The cleanup record lists 90 + 49 + 3 logs **plus** section 1's 12 `tmp\round13_neg` files, and says "Total removed: 151 files" (154 paths in all). 142 is the logs-only subset and is the `removed_in_pass14` value in `logs\fix-pass15-restore-attempt.json`; the record itself does not call it 142.

**W2. `report_line_refs_check` scope is narrower than "GamePlan reports and vault notes".**
`scripts\phase2_vault_check.py:636` checks only the latest three `*-fix-pass*.md` reports plus all vault notes. Older fix reports and all swarm audit reports (including this one) are outside the check unless a line carries a history word. The pass-12 lines 8, 9, 11-14 and 16 do carry the `historical pass-12` marker as the report says, so this is not a false pass for those lines, but stale refs in older reports are not guarded.

### NOTE

**N1. Public file count during the audit.** The fresh vault run counted 251 public files because the parallel audit report `GamePlan\36-swarm-round16-c-docs.md` exists as an untracked file; the committed state at `9c9d29c` has 250. This report makes the count 252. The scan still has 0 forbidden-name, drive-letter and control-character hits and 0 errors; the 7 missing licence files are F1.

**N2. Scratch-copy suite baseline.** Guard broken-copy and clean scratch runs exit 1 on the 5 vault-reset checks because the scratch copy has no logs/backups baseline. This is the limitation `35-fix-pass15.md` section 6 already states. Target checks are still isolated and the real tree run is 114/114.

**N3. Backup display difference.** The backup log total (31,977,413 bytes) differs from the live walk (31,977,553 bytes) by 140 bytes; `backups\slot4\2026-12-22` is 195 files / 4,132,268 bytes and `slot3\2026-12-22` is 195 files / 4,104,142 bytes, both matching the reports. F4 is about the report calling the log number live, not about the slot sizes.

## 6. Fresh state at audit end (item 9)

- `llama-swap -validate`: exit 0, `config is valid: 7 model(s), 0 peer(s)`.
- Ports 8080 to 8089: all closed (connect probes empty). `tasklist`: no `python` or `llama` process.
- Git: `HEAD` is `9c9d29c`; tracked tree clean. Untracked at audit end: `GamePlan\36-swarm-round16-c-docs.md` (parallel audit) and this report.
- DB SHA-256: `memory\memory.db` `6356f90ec758a688c2517d890c98c5faeead7e5a677e60c8c5d04613f1451eac`; `graph\graph.db` `03143c7154ba9a0fa6210d63bd706bcedb0fe2a8f14fab453d6662215347fdc3`. Both unchanged from round 15.
- Backups: live walk 3,910 files / 31,977,553 bytes; `slot4\2026-12-22` 195 files / 4,132,268 bytes; cap 429,496,729,600 bytes. True against the logs and disk.
- Vault check: PASS 12/12, 0 forbidden-name hits, 0 drive-letter hits, 0 control-character hits, 0 scan errors, `readme_shape` 77 lines / 6 sections / latest pass 15, `report_line_refs` 34 refs / 0 misses, 42 vault notes, 1,630 log refs / 0 missing. Public files scanned: 251 before this report (F1 and N1 apply).

## 7. What I could not check

- GPU use, a loaded llama-swap model stack, live model chat and browser UI checks (no model loads, no GPU work).
- The original pass-15 scratch harness scripts: they were deleted at commit time, so I rebuilt the same breakages from the report and code; the stored logs and fail copies were compared with the rebuilds.
- Whether `LICENSES\models` files would keep 0 hits after future edits: they are outside the current scan, so the check cannot guard them until F1 is fixed.

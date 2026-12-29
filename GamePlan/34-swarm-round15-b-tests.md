# Round 15 tests and evidence audit (b-tests)

Date: 2026-12-22. Scope: read-only audit of the fix pass 14 tests and evidence claims in `GamePlan\33-fix-pass14.md` (commit `21dae74`, author MrBubba, not pushed; vault record `Phase 9 - Log` section 33). No model loaded, no GPU work, no commit, no push. The only project file written is this report; audit outputs and scratch copies are under `logs\round15-*` and `logs\round15-scratch\`. Other round-15 auditors wrote `GamePlan\34-swarm-round15-c-docs.md` during this audit.

Verdict: **FAIL 3 / WARN 3 / NOTE 3**. Fresh counts match 418/418 exactly. All rebuilt broken checks went red. Two report/proof problems are serious: the three pass-14 "broken-copy proof" logs do not show a real suite exiting 1 with a `.fail` JSON, and the cleanup removed 49 `.fail` copies that 17 committed reports still cite by exact filename. Check-only failures also never carry a real traceback (exit code 1 plus `failure_summary` only), so the requested exit 1 + `.fail` + traceback proof can be confirmed only for a crash (the seqproc case).

## 1. Fresh counts (step 4) - PASS

All nine suites were run fresh, one at a time, `python -B` from `the project root`. Outputs: consoles `logs\round15-fresh-<suite>.out`, summary `logs\round15-fresh-summary.json`.

| Suite | Fresh | Claimed in `33-fix-pass14.md` | Match | JSON |
| --- | --- | --- | --- | --- |
| Service guard | 111/111 | 111 | yes | `logs\phase9-service-guard-test.json` |
| Graph tools | 20/20 | 20 | yes | `logs\phase9-graph-tools-test.json` |
| Memory tools | 68/68 | 68 | yes | `logs\phase9-memory-tools-test.json` |
| Config validate | 79/79 | 79 | yes | `logs\phase9-config-validate-test.json` |
| Paths web | 40/40 | 40 | yes | `logs\phase9-paths-web-test.json` |
| Stop ownership | 33/33 | 33 | yes | `logs\phase9-stop-ownership-test.json` |
| Phase 8 logic | 20/20 | 20 | yes | `logs\phase8-logic-check.json` |
| Phase 8 smoke | 36/36 | 36 | yes | `logs\phase8-smoke.json` |
| Vault check | 11/11 | 11 | yes | `logs\phase2-vault-check.json` |
| **Total** | **418/418** | 418 | yes | `logs\round15-fresh-summary.json` |

No suite left a `.fail` copy from these runs. Vault check details: 42 notes, 239 public files, 1,625 log refs, 0 missing, 0 forbidden-name hits, 0 drive-letter hits, 0 control-character hits, `readme_shape` 75 lines / 6 sections. `logs/phase9-service-guard-test.json` `deadline_live` from this run: graph 1.101 / 431 at 0.001 s / 403 at 1.008 s / 200 at 1.408 s; memory 1.081 / 0.035 / 1.015 / 1.470 s; website 1.084 / 0.002 / 1.004 / 1.200 s.

## 2. Rebuilt broken-copy proofs (steps 1, 2, 3)

Every rebuild used scratch copies under `logs\round15-scratch\`; no project code was changed. Summary files: `logs\round15-scratch\guard_neg_results.json`, `vault_neg_results.json`, `live_neg_results.json`.

| Check guarded | Break built from scratch copy | Check went red | Exit 1 + `.fail` JSON `exit_code: 1` | Real traceback |
| --- | --- | --- | --- | --- |
| `test_port_base_seed_in_range` | `cand_base = lo` in `broken_sg_seed.py` (seed ignored) | yes (`false`, only failed check) | yes (`neg_seed\seed.fail-20261222-184706-4032.json`) | no (`failure_summary` only) |
| `jspace_seq_lock_failure_raises` | lock `raise` replaced by `break` in `broken_js_lock.py` (unlocked continue) | yes (`false`) | yes (`neg_lock\lock.fail-20261222-184735-4032.json`) | no |
| `sigint_two_interrupts_recorded_as_two` | stale-copy unlink disabled in `broken_sg_sig.py` | yes (`false`; old sigint check also false) | yes (`neg_sig\sig.fail-20261222-184803-4032.json`) | no |
| `jspace_two_processes_seq_unique` | `_next_seq` returns `self.seq_counter + 1` only in `broken_js_seq.py` | yes (check raised `FileNotFoundError` on missing `.seq_counter`) | yes (`neg_seqproc\seqproc.fail-20261222-184820-4032.json`) | **yes** |
| `readme_shape` | real scratch `phase2_vault_check.py` copy pointed at 21-line fake README | yes (only failed check) | yes (`neg_vault.fail-20261222-184307-7160.json`) | no |
| `vault_current_pass_statements` | scratch copy requires "fix pass 99" / "section 99" (real vault is stale for it) | yes (only failed check) | yes (`neg_vault.fail-20261222-184312-13252.json`) | no |
| `control_scan_read_ok` (decode) | scratch copy adds bad UTF-8 file to scan list | yes (also `vault_no_control_characters` false) | yes (`neg_vault.fail-20261222-184317-12424.json`) | no |
| `control_scan_read_ok` (read) | scratch copy adds missing file to scan list | yes (also `vault_no_control_characters` false) | yes (`neg_vault.fail-20261222-184321-10320.json`) | no |
| `drain_rejected_chunked_strict_hex` | strict-hex check removed in scratch jspace service | check predicate false: 403 + `Connection: close` at **1.036 s**, old conditions pass, fast condition (`< 0.6 s`) false | not run through a suite; proof script exit 0 | no |
| `live_header_deadline_*` | dummy HTTP server that never applies the header deadline | `_trickled_header_probe` closed=false at 1.551 s, so live check is false | not run through a suite | no |

- Seed detail (step 1): the check asserts exact blocks (12345 -> 32320, 49840 -> 41840, 61202 -> 25200), so a wrong mapping fails; `cand_base = lo` (ignored OS seed) fails; the `failing_os_port` part proves missing OS binding falls back to the PID block 44040. Good.
- Drain detail (step 2): fast reply can fail on its own - the broken service got the right 403 + close but at 1.036 s, which fails only `_eldh < 0.6` (`live_neg_results.json`). Good check; the pass-14 drain log still does not show the suite going red (finding F1).
- Control scan (step 3): decode error and read error both make `control_scan_read_ok` false and fail the vault run; scan list is `iter_public_files()` (see W1 for files outside it).

## 3. Findings

### FAIL

**F1. The pass-14 "broken-copy proof" logs are hollow: no suite exit 1, no `.fail` JSON, no traceback.** `GamePlan\33-fix-pass14.md:50` lists `logs\fix-pass14-broken-seed.out`, `logs\fix-pass14-broken-drain.out` and `logs\fix-pass14-broken-vaultcheck.out` as "Broken-copy proofs"; `:20` calls the seed and drain items broken proofs. What the logs really hold:
- `logs\fix-pass14-broken-seed.out:1`: one line `BROKEN SEED PROOF: test_port_base_seed_in_range = False`. The deleted proof script called `guarded_unit_checks` directly and exited **0** on success; it did not run the guard suite, did not write a `.fail` JSON and had no traceback. The same holds for the drain log.
- `logs\fix-pass14-broken-drain.out:1-2`: `status 403 elapsed 1.045 s` and `would be False: True` - a timing demo on a scratch service, not the guard suite check result.
- `logs\fix-pass14-broken-vaultcheck.out:1-6`: six direct function calls (`readme_shape_check`, `vault_current_pass_check`, `scan_control_file`) and `BROKEN VAULT CHECK PROOF: True`; the script exited **0**, and it was not `phase2_vault_check.py` running its main and writing its failure copy.
- The rebuild in section 2 proves the checks can go red with exit 1 and `.fail` JSON `exit_code: 1` (with `failure_summary`, no traceback). The pass-14 logs do not show that and cannot support the audit standard "each check exits 1 with a `.fail` JSON holding exit_code 1 and a real traceback".

**F2. Cleanup removed cited evidence without removal notes in the reports that cite it.** `logs\fix-pass14-cleanup.txt:108-157` lists 49 removed pre-pass-13 `.fail` copies (and `logs\fix-pass14-cleanup.txt:2` states the rule). 17 committed `GamePlan` reports cite those exact filenames as existing evidence; none has a removal note. Examples: `GamePlan\20-swarm-round8-b-tests.md:63` cites `round8-neg-guard.fail-20261221-163513-12588.json`; `GamePlan\21-fix-pass8.md:42` cites `fix-pass8-neg-guard.fail-20261221-165551-2792.json`; `GamePlan\23-fix-pass9.md:19` cites `fix-pass9-neg-guard.fail-20261221-175739-11432.json` and `phase9-paths-web-test.fail-20261221-175035-9464.json`; `GamePlan\24-swarm-round10-b-tests.md:49` cites `round10-neg-checkonly.fail-20261221-182547-4964.json`; `GamePlan\27-fix-pass11.md:48` cites `fix-pass11-iso-phase9_stop_ownership_test-a.fail-20261221-203714-6128.json`; `GamePlan\29-fix-pass12.md:17` and `:48` cite `fix-pass12-neg-jspace-seq.fail-20261222-153631-10092.json`. All these files are gone (cleanup list check: 154 listed paths, 0 still exist). `GamePlan\33-fix-pass14.md:19` says only "No removed name is cited as an existing path in the vault" - true for the vault, but the same false-citation problem remains in 17 `GamePlan` reports, and the audit asks that no needed evidence was removed. This is a documentation/evidence mismatch: either the files were still evidence (must stay) or each citing report needs a removal note. (removed in the fix pass 14 log cleanup; the file no longer exists; see `logs\fix-pass14-cleanup.txt`; fix pass 15 could not restore it because backups copy only vault, scripts, config and website, not logs)

**F3. Check-only broken copies do not have a real traceback, so the requested "exit 1 + `.fail` JSON + real traceback" cannot be confirmed for 8 of the 10 rebuilt checks.** Section 2: seed, lock, two-interrupt, readme_shape, vault_current, control decode, control read, and two-process (crash) outcomes: 8 `.fail` JSONs with `exit_code: 1` and `failure_summary`, 0 `traceback` keys; only `seqproc` has a real traceback because the broken module raised `FileNotFoundError`. Cause: `scripts\phase9_service_guard_test.py:1905-1907` and `scripts\phase2_vault_check.py:405-406` set `failure_summary` only and deliberately do not add a fake traceback when no exception happened. `GamePlan\33-fix-pass14.md` does not claim tracebacks for these proofs, but the pass-14 proof logs record neither exit code nor `.fail` JSON, and the audit requirement cannot be met by check-only failures as designed. If "real traceback" is required for check-only negatives, the suites or the proof method need a change (for example a negative proof that makes the guarded code raise); otherwise the rule "check-only failure has `failure_summary`, not a fake traceback" must be stated as the accepted meaning.

### WARN

**W1. The control-character scan still does not cover every public file.** `scripts\phase2_vault_check.py:106-107` defines `ROOT_NAMES = {".gitignore"}` and `PUBLIC_DIRS = ("scripts", "GamePlan", "vault", "config", "website")`; `iter_public_files()` (`:118-145`) accepts a root file only when its suffix is in `TEXT_EXT` or its name is `.gitignore`. Root `LICENSE` and `NOTICE` have no suffix, and `LICENSES\` is not in `PUBLIC_DIRS`, so they are never scanned. Live count from `iter_public_files()` is 239 files (95 scripts, 63 GamePlan, 42 vault, 26 config, 4 website, 9 root files); `LICENSE` (1,064 bytes), `NOTICE` (5,584 bytes) and 10 files under `LICENSES\` are outside it. `GamePlan\33-fix-pass14.md:14` says "every public file from `iter_public_files()`" (true) but the item heading and the audit request say every public file; this is not true for those public licence/notice files. Read/decode failure behavior itself is correct (verified in section 2).

**W2. `jspace_two_processes_seq_unique` is race-dependent and did not catch the no-lock duplicate condition in this run.** With `_next_seq` replaced by `self.seq_counter + 1` (no lock, no shared persist) in `logs\round15-scratch\broken_js_seq.py`, the two workers still produced 24 values that passed the `sorted(proc_seqs) == 1..24` term; the check went red only at the later `.seq_counter` read (`FileNotFoundError`, `seqproc.fail-...json`). A broken lock that still writes `.seq_counter` could therefore pass if the two workers do not interleave tightly enough. `GamePlan\33-fix-pass14.md:15` presents the check as proof of two-process uniqueness; it does prove the healthy path and catches a missing counter, but it does not force contention or verify that the lock was taken.

**W3. Stale-lock reclaim (older than 30 s) is claimed but not tested.** `GamePlan\33-fix-pass14.md:15` says "A lock older than `_SEQ_LOCK_STALE_SECONDS = 30.0` is still reclaimed". The suite has no check that creates a lock with old mtime and proves reclaim: `grep` of `scripts\phase9_service_guard_test.py` finds no stale-lock / `_SEQ_LOCK_STALE` case (the only "stale" hit is `:990` about stale `.fail` copies). The code at `scripts\jspace_service.py:271` supports the claim, but under the project rule "a document must match what the tests prove" this behavior is untested.

### NOTE

**N1. Live deadline example numbers in the report are from the pass-14 run, not the current live JSON.** `GamePlan\33-fix-pass14.md:18` gives example values from the pass-14 JSON (graph 1.094 / 0.001 / 1.010 / 1.253 s; website 1.021 / 0.219 / 1.070 / 1.206 s) and points to `logs\phase9-service-guard-test.json`. The fresh round-15 run overwrote that JSON with graph 1.101 / 0.001 / 1.008 / 1.408 s and website 1.084 / 0.002 / 1.004 / 1.200 s. Both are inside the check bands; the report wording "for example" is fair, but the cited JSON no longer holds those exact numbers.

**N2. Backup total: log value vs live walk.** `GamePlan\33-fix-pass14.md:43` gives the log total 30,534,342 bytes ("in the log"), which matches `logs\fix-pass14-backup.txt:9`; the live walk now gives 3,885 files / 30,534,488 bytes (146 bytes more). Slot3 `backups\slot3\2026-12-22` is 195 files / 4,104,142 bytes, which matches the report. The report is not wrong; it omits the live total.

**N3. Cleanup record wording "kept 22" vs final 21.** `logs\fix-pass14-cleanup.txt:108` says "kept 22 .fail JSON copies that have exit_code"; section 4 (`:161-165`) then records 3 pass-14 development copies removed, and 21 remain now. `GamePlan\33-fix-pass14.md:19` correctly says 21 stay. This is consistent when read in full, but the line "kept 22" can be misread as the final count.

## 4. Cleanup, lost files and scratch (step 6)

- `logs\fix-pass14-cleanup.txt` lists 154 removed paths (12 + 90 + 49 + 3); **0 of the 154 still exist**. Counts match the record: `tmp\round13_neg\` 12 files, `phase8-smoke-website-*.stdout.log` 90, pre-pass-13 `.fail` copies without `exit_code` 49, pass-14 development fail copies 3. `tmp\round13_neg\` does not exist now.
- 21 `.fail` JSON copies remain in `logs\`; all have `exit_code`; none is from this audit (audit proof `.fail` copies are under `logs\round15-scratch\`).
- The two round-11 `.fail` copies lost in pass 13 are still recorded as lost: `GamePlan\31-fix-pass13.md:82`, `GamePlan\27-fix-pass11.md:18`, `GamePlan\25-fix-pass10.md:47` and `:51`, vault `Phase 9 - Log` lines 1445 and 1468, and `vault\80 Work on the project\Decisions\Decision - Paths and Setup.md` fix pass 14 section. True.
- Needed evidence removed: see F2 (49 cited copies).

## 5. Report honesty check (step 5)

Checked against live files and fresh logs: counts 418, suite matrix, README 75 lines / 6 sections, `scripts\phase2_vault_check.py:331` assignment, `scripts\service_guard.py:714` `test_port_base`, `:917` `_finish_guarded_fail`, `scripts\jspace_service.py:249` `_next_seq`, `GamePlan\23-fix-pass9.md:19`, `:25-fix-pass10.md:17`, `:27-fix-pass11.md:18`, `:31-fix-pass13.md:82`, Start Here line 51 / 63, vault headers and section 33 - all match. Problems: F1 (proof logs do not support the proof claim), F2 (cleanup), W1-W3, N1-N3. No wrong suite count was found.

## 6. Fresh state (step 7)

- `llama-swap -validate`: exit 0, `config is valid: 7 model(s), 0 peer(s)`.
- Ports 8080-8089: all closed (connect probes empty). `tasklist`: no `python` or `llama` process.
- Git: `HEAD` is `21dae74`; tracked tree clean. Untracked files at audit end: this report and the parallel `GamePlan\34-swarm-round15-c-docs.md` (not written by this audit).
- Backups: live walk 3,885 files / 30,534,488 bytes; `backups\slot3\2026-12-22` 195 files / 4,104,142 bytes; main backup untouched as reported. Cap 429,496,729,600 bytes.
- DB SHA-256: `memory\memory.db` `6356f90ec758a688c2517d890c98c5faeead7e5a677e60c8c5d04613f1451eac`; `graph\graph.db` `03143c7154ba9a0fa6210d63bd706bcedb0fe2a8f14fab453d6662215347fdc3`. Both match the round-14 values.

## 8. Fix pass 15 resolution (added after this audit; audit text above stays as history)

Decision B (failure-record rule) is written in `vault\80 Work on the project\Phases\Phase 9 - Tests and Benchmarks.md`, in the guard test docstring and in `check_failure_summary`: a check-only failure exits 1 with a `.fail` JSON holding `failure_summary` and `exit_code: 1`; a real traceback is required for crash-type failures. Audit wording must use that rule.

- **F1 closed:** real broken-copy suite runs replace the hollow pass-14 logs; each exits 1 with a `.fail` JSON holding `exit_code: 1` (`logs\fix-pass15-broken-seed.out`, `-drain.out`, `-vaultcheck.out` and other `logs\fix-pass15-broken-*.out`; see `GamePlan\35-fix-pass15.md`). `33-fix-pass14.md` line 50 now marks the pass-14 logs as hollow.
- **F2 closed (fallback of decision A):** restore of the 49 `.fail` copies was attempted and is impossible: `scripts\backup.py` copies only vault, scripts, config and website, not logs; 0 of 49 exist in any slot (`logs\fix-pass15-restore-attempt.json`). Every GamePlan report line that still cited a removed file now carries a removal note (60 lines in 20 reports: 56 lines in 18 reports plus 1 line in this report and 3 lines in `34-swarm-round15-c-docs.md`; fix pass 16 correction: earlier wording said 65 lines in 21 reports), including the two round-11 files lost in pass 13; zero uncited-without-note references remain.
- **F3 closed:** the ten check-only proofs (seed, drain, lock, sigint, live, and vault readme/current/decode/read/lineref) produce clean records under decision B (exit 1, `.fail` JSON with `failure_summary` and `exit_code: 1`); the crash-type seqproc proof keeps a real traceback. (Fix pass 16 correction: earlier wording said "eight check-only".)
- **W1 closed:** `iter_public_files()` includes root `LICENSE`, `NOTICE` and the `LICENSES\` folder. Fix pass 16 correction: pass 15 still skipped `LICENSES\models\` (only 5 of 12 licence files scanned); since fix pass 16 all 12 files under `LICENSES\` are covered by the strict scan and name scans.
- **W2 closed:** `jspace_two_processes_seq_unique` now synchronises both processes on a file barrier and holds a foreign lock for 0.4 s, asserting 0 workspaces during the hold; a lock that is ignored fails the check every time.
- **W3 closed:** new guard check `jspace_stale_lock_reclaimed` creates a lock older than 30 s and proves reclaim (seq 1, lock removed).
- **N1/N2/N3 answered:** the report example numbers are labelled as pass-14 examples; the live backup total is recorded beside the log total; the cleanup "kept 22" wording is explained as before the 3 development copies were removed (21 stay).

## 7. What I could not check

- GPU use, a live llama-swap model stack, model chat and browser UI (no model loads, no GPU work).
- The original pass-14 proof scripts: they were deleted, so F1 is based on the stored proof logs and on my own rebuilds, not on rerunning the deleted scripts.
- Exact duplicate detection for a lock-broken module over many timing runs (W2): one rebuild was run; the duplicate condition did not trigger before the missing-counter error.
- Anything about the parallel round-15 docs audit `GamePlan\34-swarm-round15-c-docs.md` (read-only, not mine).

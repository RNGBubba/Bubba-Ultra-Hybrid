# Round 14 tests and evidence audit (b-tests)

Date: 2026-12-22. Scope: read-only audit of the tests and evidence claims in `GamePlan\31-fix-pass13.md` (fix pass 13, commit `4052fd5`, author MrBubba, not pushed; vault record `Phase 9 - Log` section 32). No model loaded, no GPU work, no commit, no push. The only project write is this report; scratch work is under `logs\round14-*` and `logs\round14-scratch\`. Other round-14 auditors wrote `GamePlan\32-swarm-round14-a-code.md` and `GamePlan\32-swarm-round14-c-docs.md` during this audit.

Verdict: **3 FAIL / 3 WARN / 9 NOTE**. Fresh suite counts match the claim (409/409), all 23 changed checks can fail, and 11 two-copy rounds pass. Three statements in the fix report are false: the smoke stdout log claim, the deleted `tmp\round13_neg` claim, and the seed-check proof claim (the seed check cannot detect the seed bug it claims to cover).

## 1. Fresh counts (step 1)

Run one at a time with `python -B scripts\<suite>.py`, consoles `logs\round14-fresh-<suite>.out`, summary `logs\round14-fresh-summary.json`.

| Suite | Fresh | Claimed | Match |
| --- | --- | --- | --- |
| Service guard | 105/105 | 105 | yes |
| Graph tools | 20/20 | 20 | yes |
| Memory tools | 68/68 | 68 | yes |
| Config validate | 79/79 | 79 | yes |
| Paths web | 40/40 | 40 | yes |
| Stop ownership | 33/33 | 33 | yes |
| Phase 8 logic | 20/20 | 20 | yes |
| Phase 8 smoke | 36/36 | 36 | yes |
| Vault check | 8/8 | 8 | yes |
| **Total** | **409/409** | 409 | yes |

All nine logs had `exit_code: 0`. Note: the shared `logs\phase9-*.json` and `logs\phase2-vault-check.json` files were later overwritten by the two-copy runs (normal shared-log behavior); the fresh counts are held in `logs\round14-fresh-summary.json` and the console logs.

Vault details from the fresh run: 42 notes, 1,623 log refs, 0 missing, 0 control characters, backup bytes 29,700,815, **public files scanned 236** (the claim is 235). Cause: `GamePlan\32-swarm-round14-c-docs.md` (untracked, written by the parallel docs audit after pass 13) is now a public file; `logs\fix-pass13-final-vault.out` from pass 13 really shows 235, and the report already calls the public-file count live. Not a false claim.

## 2. Broken-copy proofs (step 2)

Scratch copies of the code each check watches were placed under `logs\round14-scratch\` (suite copy + broken module copy, `sys.path` pointed at the copy first, `OUT_JSON` redirected into the scratch folder). The scratch suite copy records the check results and then raises one real `RuntimeError` before writing when `pass` is false, so the `.fail` JSON has the false target check, a real `Traceback (most recent call last)` from the raise, `pass: false` and `exit_code: 1`. The real scripts were never edited. Summary `logs\round14-proofs-summary.json`, consoles `logs\round14-proof-*.out`, `.fail` copies under `logs\round14-scratch\<case>\`. Every case below exited 1; every `.fail` JSON had `exit_code: 1` and a real traceback (checked in all 7 cases).

| Case | Watched code broken | Target checks that went false |
| --- | --- | --- |
| `g1` | `install_deadline_reader` no-op; `cand_base` +1; `_pid_alive` returns True; generic/BaseException handlers `exit_code: 999`; interrupt key renamed; `_unlink_claim_if_mine` unlinks any text; `_next_seq` old per-store counter; non-object skip replaced with fake record; wiring scan pointed at service copy without the call | `header_deadline_enforced`, `handler_deadline_wiring`, `test_port_base_seed_in_range`, `_pid_alive_terminated_with_handle_false`, `run_guarded_custom_base_exception_fail_copy`, `fail_copy_has_exit_code`, `sigint_during_fail_write_recorded_per_run`, `atexit_claim_release_keeps_later_and_removes_own`, `jspace_two_stores_seq_unique`, `jspace_list_workspaces_non_object_json` (10) |
| `g2a` | service copy: `_body_incomplete` removed for bad/negative Content-Length; strict hex normalized in `_read_chunked_json` and `drain_body`; `DRAIN_WAIT_SECONDS = 5.0` | `bad_content_length_400_close_graph`, `bad_content_length_400_close_memory`, `chunked_chunk_size_strict_hex_graph`, `chunked_chunk_size_strict_hex_memory`, `rejected_post_stalled_body_fast_403` (5) |
| `g2b` | J-Space service copy: `close_reply` forced False | `drain_rejected_chunked_strict_hex` (1) |
| `stop` | `stop_bubba.py`: retry loops `range(1)`, `timeout=20` to 5, `timeout=1.5` to 0.4, closed-port log removed; `service_guard.port_owner` retry loop `range(1)` | `stop_process_info_retries_once_45s`, `stop_port_owner_retries_once_30s`, `stop_service_shutdown_allowed_retries_port_owner`, `stop_post_timeout_20_and_port_open_15`, `stop_closed_port_skip_logged` (5) |
| `smoke` | smoke copy: unlink replaced with `pass` (per-PID log left) | `smoke_stdout_log_cleaned` (1), leftover `logs\phase8-smoke-website-12116.stdout.log` shown and then deleted |
| `vault` | vault copy containing a form feed appended to `Phase 9 - Log.md` | `vault_no_control_characters` (1), `control_char_hit_count: 1` |

Totals: 16/16 new guard checks, 5/5 new stop checks, 1/1 smoke check, 1/1 vault check can fail. `.fail` copies: `logs\round14-scratch\g1\out.fail-20261222-173931-11996.json`, `logs\round14-scratch\g2a\out.fail-20261222-174116-7296.json`, `logs\round14-scratch\g2b\out.fail-20261222-174218-10684.json`, `logs\round14-scratch\stop\out.fail-20261222-174534-11840.json`, `logs\round14-scratch\smoke\out.fail-20261222-174605-12116.json`, `logs\round14-scratch\vault\out.fail-20261222-174607-9584.json`.

### Check weaknesses (proof in `logs\round14-proof-g3-seed-blind.out` and `logs\round14-proof-g2a.out`)

- **FAIL - `test_port_base_seed_in_range` cannot detect a broken OS seed.** Report line 14 says the check proves "fake OS seed 12345 gives the mapped block". The check (`scripts\phase9_service_guard_test.py:894-898`) only requires `seeded_base` in range and `(seeded_base - expected_seed_base) % 40 == 0`. Every base in the range that is a multiple of 40 satisfies the second term. Broken copy `g3` replaces the mapping in `scripts\service_guard.py:761` with `cand_base = lo` (seed ignored) and the whole suite still passes **105/105** with `test_port_base_seed_in_range: true` and no fail copy. The pre-pass-13 rounding also produced a value in the same modulo class (seed 12345 gave 20000 after `max(lo, ...)`), so the old bug would pass this check too. Real test gap and an overstated proof claim.
- **WARN - `drain_rejected_chunked_strict_hex` only checks the reply, not strict hex.** The check (`scripts\phase9_service_guard_test.py:1505-1508`) sends `+1F` from a rejected origin and asserts only `403` plus `Connection: close`. In `g2a` the broken `drain_body` accepts `+1F` as a valid size and the check is still **true**, while the graph/memory strict-hex checks correctly fail. Any drain timeout gives the same 403 close. It can fail (`g2b`), but it does not cover the strict-hex drain path that report line 17 says it covers.
- **WARN - `handler_deadline_wiring` only asserts source strings.** Lines 842-850 read the service source and look for `_request_deadline` and `install_deadline_reader(self)` in the 700 chars after `def setup(self):`. A commented-out or dead call satisfies it. It can fail (`g1`) and the J-Space probe covers runtime header deadline on J-Space, but no runtime header-deadline check exists for graph, memory or website.

## 3. Two-copy isolation and marker limits (step 3)

`logs\round14-iso.py` ran **11 rounds** of 18 processes (two copies of each of the nine suites at once), with a wrapper that logged every `test_port_base` acquire/release time per process (`logs\round14-scratch\iso_wrap.py`). Summary `logs\round14-iso-summary.json`, progress `logs\round14-iso-progress.jsonl`, per-copy consoles `logs\round14-iso-r01-*.out` to `logs\round14-iso-r11-*.out`.

- Pass count: **18/18 in all 11 rounds (198/198 process runs)**, durations 59.2, 60.5, 58.8, 62.2, 65.1, 60.8, 61.3, 64.7, 68.3, 63.9, 63.5 s.
- Port bases: 30 to 32 distinct bases per round, every base a multiple of 40 in 20000..48000 (range across all rounds: 20000..48000; per-round minimums 20000..32320, maximums 32360..48000; 279 distinct bases overall). Full per-base lists are in the summary JSON.
- Shared-port count: **0**. Measured as two distinct processes holding the same base with overlapping offsets at the same time (overlap > 0.05 s using the logged acquire/release times; remaining claims end at process exit). No overlap in any round.
- Unreleased claims: **0 after every round** and 0 at the end (`tmp\_test_port_claims` empty). No failed runs, no new `.fail` copies from the isolation run.
- Note on an earlier first attempt: the first harness build crashed on a JSON `set` after round 1 and counted any same-base reuse in a round (6), including sequential unit-check reuse after release. It was fixed to use logged intervals and rerun from round 1; the 11 rounds above are from the fixed harness.

Stop marker wait, raised 3 s to 10 s: honest. The helper writes the marker before its 200 reply (`scripts\phase9_stop_ownership_test.py:131-133`), both waits use the default 10 s (`:175`, `:373`), the docstring at `:59-69` states the change accurately and no other "3 s" limit remains, and a marker that never appears waits up to 10 s and still fails. Two stop copies passed in every one of the 11 loaded rounds (stop suite fresh duration 54 s). I could not time each marker wait directly because the suite does not log it; the source order and the 11-round result support the claim.

## 4. Probe numbers (step 4)

`logs\round14-probe.py` against real J-Space services started with config copies under `logs\round14-scratch\probe\`; results `logs\round14-probe.json`, consoles `logs\round14-probe-run.out`; slow-chunk timing re-measured with `logs\round14-probe-slowchunk.py` (`logs\round14-probe-slowchunk.json`).

| Probe | Timeout | Result | Claimed / status |
| --- | --- | --- | --- |
| Trickled headers | 1 s | closed 1.205 s | claimed 1.028 s; same behaviour, slightly slower |
| Trickled headers | 30 s | closed 30.546 s | around the 30 s deadline |
| Stalled rejected POST | 1 s | 403 + `Connection: close` at 0.989 s | consistent |
| Stalled rejected POST | 30 s | 403 + `Connection: close` at 1.008 s | claimed 1.003 s; reproducible |
| Slow chunked body (accepted origin) | 1 s | 400 at 1.014 s (first response; socket closed 1.015 s), client sender got a closed-socket error mid-send | deadline stops a trickled body near 1 s |
| Slow chunked body (accepted origin, completes in ~1.4 s) | 30 s | 200 at 1.355 s | slow chunked body under the limit is accepted |

My first slow-chunk run reported 2.803 s only because the client measured after its own 0.4 s send loop finished; the re-measured first-response time is 1.014 s.

## 5. Round-13 test notes touched by the fix pass (step 5)

- **`_pid_alive` handle case:** passes in the fresh guard run and fails in `g1` when `_pid_alive` is forced True. Independent reproduction `logs\round14-pid-alive.json`: a waited Python child (Popen handle still open here) has `poll() == 0`, `_pid_alive(child.pid) == False`, `_pid_alive(this pid) == True`. Correct.
- **`exit_code` in `.fail` JSONs:** every `.fail` JSON created after the pass-13 fresh run has `exit_code`: the 4 pass-13 proof copies (`logs\guard-exc.fail-20261222-171635-10900.json`, `logs\guard-forced.fail-20261222-171635-9572.json`, `logs\stop-forced.fail-20261222-171730-4928.json`, `logs\vault-forced.fail-20261222-171732-5980.json`), the 4 copies in `tmp\round13_neg`, the 5 `logs\round14-fail-*.fail-*.json` copies made by the parallel code audit, and all round-14 proof copies. 49 older `.fail` JSONs in `logs\` (all before 17:20) lack the field; report line 19 scopes its claim to pass-13 copies and notes the pass-12 gap elsewhere, so the claim is true. Evidence `logs\round14-evidence.json`.
- **Smoke per-PID stdout log:** the new-run behaviour works: fresh check `smoke_stdout_log_cleaned` is true, the 11 isolation rounds left no new file (none after 17:20), and the broken smoke copy shows the check false with the leftover file. **But the log file is not "gone" from `logs\`:** 91 `logs\phase8-smoke-website-*.stdout.log` files from earlier runs remain (oldest 2026-12-21 14:30, newest 2026-12-22 16:01, before pass 13). Report line 20 says "no `phase8-smoke-website-*.stdout.log` left in `logs\` after the fresh run" - **FAIL, false claim**; `scripts\phase8_smoke.py:293-300` only unlinks the current PID's file, and nothing cleaned the historical files.

## 6. Evidence trail (step 6)

- **FAIL - report line 56 says "`tmp\round13_neg\` ... are deleted".** The folder still exists with 12 files: `guard-exc.py`, `guard-forced.py`, `stop-forced.py`, `vault-forced.py` and their `.json` plus `.fail-*.json` copies (`tmp\round13_neg`; listing in `logs\round14-evidence.json`). All four `.fail` copies there carry `exit_code: 1`; only `guard-exc` has a real traceback, the other three are check-only with `failure_summary`, which matches the report table. (removed in the fix pass 14 log cleanup; the file no longer exists; see `logs\fix-pass14-cleanup.txt`; fix pass 15 could not restore it because backups copy only vault, scripts, config and website, not logs)
- **WARN - `GamePlan\27-fix-pass11.md:18` still cites the deleted `logs\phase9-service-guard-test.fail-20261221-190046-10640.json` with no removal note.** The two deleted round-11 files are correctly reported as removed at `Phase 9 - Log.md:1445` (the 185921 copy), `25-fix-pass10.md:47` and `:51`, and report line 82; `logs\` has neither file, and neither is in backups. Report line 82 says audit reports that cite them stay as history, but `27-fix-pass11.md` is a fix report and was not updated for this citation (the parallel docs audit flags the same line). Audit reports `26-swarm-round11-b-tests.md` (`:50,:54,:107,:112`) and `28-swarm-round12-*` still name them as historical evidence; left as history by the report, noted here. (lost in the fix pass 13 log cleanup; the file no longer exists; see `GamePlan\31-fix-pass13.md:82` and `logs\fix-pass14-cleanup.txt`; fix pass 15 could not restore it because backups never copied logs)
- **Numbers in pass-13 logs check out:** `logs\fix-pass13-fresh-summary.json` 409/409; `logs\fix-pass13-iso-summary.json` rounds 18/18 in 60.2, 60.5, 61.4 s with empty claim dir; `logs\fix-pass13-probe.json` 1.028 and 1.003 s; `logs\fix-pass13-neg-summary.json` `all_ok: true` with the four consoles `logs\round13-neg-*.out`; `logs\fix-pass13-llamaswap-validate.out` says `config is valid: 7 model(s), 0 peer(s)`; `logs\fix-pass13-final-vault.out` at its run says 42 notes, 235 public files, 1,623 log refs, 0 missing, backup bytes 29,700,815; `logs\fix-pass13-backup.txt` says slot2/2026-12-22, 195 files / 4,059,172 bytes, its running total line 29,700,669 while the real walk is 29,700,815 (report explains this). No pass-13-caused `.fail` copy exists after the fresh run at 17:20; the 5 new `logs\round14-fail-*.json` files are from the parallel round-14 code audit and all carry `exit_code` (1 or 130) and tracebacks.
- Report line 14's "broken-copy guard proof shows a forced false" for the seed check: the only recorded check-only forced proof (`logs\round13-neg-guard-forced.out`) forced `header_deadline_enforced`, `_pid_alive_terminated_with_handle_false` and `rejected_post_stalled_body_fast_403`, not `test_port_base_seed_in_range`. The seed check is covered by the FAIL in section 2.

## 7. Cleanliness (step 7)

Checked after all runs. Evidence `logs\round14-evidence.json` and the final check output in this audit.

- Database hashes unchanged: memory `6356f90ec758a688c2517d890c98c5faeead7e5a677e60c8c5d04613f1451eac`, graph `03143c7154ba9a0fa6210d63bd706bcedb0fe2a8f14fab453d6662215347fdc3` before and after.
- No processes left: `tasklist` shows no python.exe at the end (one transient python PID 11896 seen right after the isolation run, gone on re-check, no listening port). No listeners on 8080-8089 or 20000-48000; connect probes on 8080-8089 all closed; `tmp\_test_port_claims` empty.
- `git status --short` tracked tree is clean at `4052fd5`; untracked files are the parallel audit reports `GamePlan\32-swarm-round14-a-code.md`, `GamePlan\32-swarm-round14-c-docs.md` and this report. No commit, no push.
- Live backup sizes true: walk of `backups\` = 3,882 files / 29,700,815 bytes; `backups\slot2\2026-12-22` = 195 files / 4,059,172 bytes. Both match the report.

## 8. Findings (ranked)

| # | Rank | Finding | Proof |
| --- | --- | --- | --- |
| 1 | FAIL | `test_port_base_seed_in_range` passes 105/105 with the OS seed ignored; report line 14 overstates its proof | `logs\round14-proof-g3-seed-blind.out`, `logs\round14-scratch\g3\out.json`, `scripts\phase9_service_guard_test.py:894-898` |
| 2 | FAIL | Report line 20 says no `phase8-smoke-website-*.stdout.log` left in `logs\`; 91 remain (newest before pass 13) | `logs\round14-evidence.json`, `scripts\phase8_smoke.py:293-300` |
| 3 | FAIL | Report line 56 says `tmp\round13_neg` scripts are deleted; 12 files remain | `tmp\round13_neg`, `logs\round14-evidence.json` |
| 4 | WARN | `drain_rejected_chunked_strict_hex` only asserts 403 + close; passes with a broken drain strict-hex regex | `logs\round14-proof-g2a.out`, g2a `.fail` copy, `scripts\phase9_service_guard_test.py:1505-1508` |
| 5 | WARN | `handler_deadline_wiring` only asserts source strings; no runtime header-deadline check for graph/memory/website | `scripts\phase9_service_guard_test.py:842-850`, `logs\round14-proof-g1.out` |
| 6 | WARN | `GamePlan\27-fix-pass11.md:18` still cites a deleted round-11 `.fail` copy without a removal note | `GamePlan\27-fix-pass11.md:18`, `logs\round14-evidence.json` |
| 7 | NOTE | Fresh counts 409/409 match; vault public files 236 vs 235 is the new untracked round-14 docs report | `logs\round14-fresh-summary.json`, `logs\fix-pass13-final-vault.out` |
| 8 | NOTE | Old `.fail` JSONs without `exit_code` are 49, all before pass 13; every later copy has it | `logs\round14-evidence.json` |
| 9 | NOTE | 11 two-copy rounds 18/18, 0 shared concurrent ports, 0 unreleased claims, bases 20000..48000 step 40 | `logs\round14-iso-summary.json` |
| 10 | NOTE | Stop marker 10 s wait is honest (helper writes before 200, miss still fails); per-wait time not logged | `scripts\phase9_stop_ownership_test.py:59-69,131-133,175,373` |
| 11 | NOTE | Probe numbers reproducible within noise; slow chunked accepted at 1.355 s; 1 s timeout rejects at 1.014 s | `logs\round14-probe.json`, `logs\round14-probe-slowchunk.json` |
| 12 | NOTE | `_pid_alive` handle case reproduced independently; `fail_copy_has_exit_code` and BaseException copy fail in `g1` | `logs\round14-pid-alive.json`, `logs\round14-proof-g1.out` |
| 13 | NOTE | Pass-13 evidence logs hold the numbers the report cites (except the items above) | `logs\round14-evidence.json`, `logs\fix-pass13-*` |
| 14 | NOTE | DB hashes unchanged, no processes/ports left, tracked tree clean, backup sizes true | `logs\round14-evidence.json` |
| 15 | NOTE | Fresh suite JSONs were overwritten by the isolation runs; fresh counts are in `logs\round14-fresh-summary.json` and consoles | `logs\round14-fresh-summary.json` |

## 9. What I could not check

- GPU, the live service stack (`llama-swap`, model services on 8080-8089) and browser checks: out of scope for this read-only audit, as expected. No model was loaded.
- Exact per-wait duration of `wait_marker` under load: the suite does not log it; checked by source and by 11 passing two-copy rounds.
- The two deleted round-11 `.fail` copies cannot be restored or inspected (untracked, not in backups); only their citations and removal notes were checked.
## Fix pass 14 corrections (added in fix pass 14)

The statements checked here were correct at audit time and stay as history. Fix pass 14 changed the underlying evidence:

- **Seed proof (report item 1; `31-fix-pass13.md:14` was wrong).** `test_port_base_seed_in_range` is strengthened: it asserts the exact mapped blocks (fake seeds 12345 -> 32320, 49840 -> 41840, 61202 -> 25200) and the PID fallback after 20 caught bind `OSError`s (PID 2001 -> 44040). Proof: guard check passes; a scratch copy with the seed ignored now fails (recorded in `GamePlan\33-fix-pass14.md` and `logs\fix-pass14-broken-seed.out`).
- **Old smoke stdout logs (report item 2; `31-fix-pass13.md:20` was wrong).** 91 logs remained at the audit; 90 remained at the fix pass 14 cleanup and all 90 were removed, with the exact list and count in `logs\fix-pass14-cleanup.txt`. A fresh smoke run cleans its own per-PID log (`smoke_stdout_log_cleaned`).
- **`tmp\round13_neg\` (report item 3; `31-fix-pass13.md:56` was wrong).** The 12 files that still existed at the audit were deleted in fix pass 14; the removal is recorded in `logs\fix-pass14-cleanup.txt`.

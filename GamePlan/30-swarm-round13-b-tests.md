# Round 13 swarm audit (tests and evidence) of BubbaAI

Date: 2026-12-22, 15:43-16:30 local. Auditor: tests and evidence axis (Buffy), read-only on project files.
Baseline audited: fix pass 12 commit `4c7a0b6`. Report audited: `GamePlan\29-fix-pass12.md` and the evidence in `logs\`.
Previous tests report: `GamePlan\28-swarm-round12-b-tests.md`. No model loaded, no stack started, no GPU work. No project file was edited. Only this report and new logs under `logs\round13-*` were written. Scratch copies and probe scripts under `tmp\round13_*` were deleted. The sibling round-13 reports (`GamePlan\30-swarm-round13-a-code.md`, `30-swarm-round13-c-docs.md`) were not touched.

**Verdict: CLEAN. FAIL 0, WARN 0, NOTE 3.** Every pass-12 claim held under fresh runs. All 9 suites exited 0 with 386 true checks (the claimed total). Two full copies at once passed 11 rounds of 18/18 (198 copies). All 8 new or changed checks fail with exit 1, one `.fail` copy and a real traceback when a scratch copy is broken. The 3 NOTEs are small test-robustness observations; none breaks sharing or isolation.

Note on the run window: two sibling round-13 auditors were active earlier on the same machine (their `logs\r13-*` work and their two reports). I waited until no other Python process was running, then ran the 10 plain isolation rounds; the timed round 11 ran alone after them. The per-round foreign-process probe listed only this driver itself (it is a Python process).

## 1. Fresh run of the nine suites (counts against 386)

One at a time, `python -B` from the project root, 15:43:26-15:46:04. Pre-run canonical JSON was copied to `logs\round13-pre-<suite>.json`; fresh copies are `logs\round13-fresh-<suite>.json` and `.out`. Summary `logs\round13-fresh-summary.json`.

| Suite | rc | Result | Time | Evidence |
| --- | --- | --- | --- | --- |
| Service guard | 0 | **PASS 89/89** | 51.7 s | `logs\round13-fresh-service-guard.json`, `.out` |
| Graph tools | 0 | **PASS 20/20** | 4.3 s | `logs\round13-fresh-graph-tools.json` |
| Memory tools | 0 | **PASS 68/68** | 5.7 s | `logs\round13-fresh-memory-tools.json` |
| Config validate | 0 | **PASS 79/79** | 0.8 s | `logs\round13-fresh-config-validate.json` |
| Paths web | 0 | **PASS 40/40** | 7.8 s | `logs\round13-fresh-paths-web.json` |
| Stop ownership | 0 | **PASS 28/28** | 54.3 s | `logs\round13-fresh-stop-ownership.json` |
| Phase 8 logic | 0 | **PASS 20/20** | 0.2 s | `logs\round13-fresh-logic.json` |
| Phase 8 smoke | 0 | **PASS 35/35** | 30.9 s | `logs\round13-fresh-smoke.json` |
| Vault check | 0 | **PASS 7/7** (42 notes) | 2.1 s | `logs\round13-fresh-vault.json` |

89 + 20 + 68 + 79 + 40 + 28 + 20 + 35 + 7 = **386 true checks**, the same as `29-fix-pass12.md`. Every JSON has `pass: true`, 0 false checks, no `.fail` copy from the fresh run. The 8 new guard checks are at `scripts\phase9_service_guard_test.py:406, 634, 665, 699, 908, 928, 1249, 1260` plus the main-file hash at `:1313`.

## 2. Two full copies at once (18 processes), 11 rounds

Driver (scratch): 18 copies per round, per-copy `OUT_JSON`/`OUT_TXT`/`RESET_LOG` under `logs\round13-iso-r<round>-<suite>-<a|b>`, a claim journal in `logs\round13-claims-r<round>.jsonl`, and a pre/post snapshot of the live service logs and the live DB files plus sidecars. Vault copies were seeded from the canonical baseline so the drift check still ran. Summaries `logs\round13-iso-r1-summary.json` to `r11-summary.json`; plain rounds `logs\round13-iso-summary.json`; timed round `logs\round13-iso-timed-summary.json`.

| Round | Passed | Time | Claims logged | Overlap | Claim dir after | Live DB change |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 18/18 | 56.3 s | 34 | 0 | empty | none |
| 2 | 18/18 | 56.5 s | 34 | 0 | empty | none |
| 3 | 18/18 | 56.4 s | 34 | 0 | empty | none |
| 4 | 18/18 | 57.8 s | 32 | 0 | empty | none |
| 5 | 18/18 | 57.5 s | 33 | 0 | empty | none |
| 6 | 18/18 | 57.9 s | 34 | 0 | empty | none |
| 7 | 18/18 | 57.2 s | 34 | 0 | empty | none |
| 8 | 18/18 | 57.1 s | 34 | 0 | empty | none |
| 9 | 18/18 | 57.0 s | 34 | 0 | empty | none |
| 10 | 18/18 | 56.8 s | 34 | 0 | empty | none |
| 11 (timed) | 18/18 | 57.1 s | 34 | 0 | empty | none |

- **Total: 198/198 copies passed.** Every copy had its exact suite count (89, 20, 68, 79, 40, 28, 20, 35, 7). No `.fail` copy was created (`ls logs\round13-iso-*.fail-*` = 0). Times match the pass-12 claim (55.9-56.9 s there; 56.3-57.9 s here with the extra journaling).
- **Claim journal: 371 claims over 11 rounds, 187 different bases, 0 overlap violations, 0 unreleased claims.** Range 20480..47840; every base is a multiple of 40 and stays below the Windows dynamic range 49152..65535 (`scripts\service_guard.py:631`). Summary `logs\round13-claim-journal-summary.json`; per-round journals `logs\round13-claims-r1..r11.jsonl`. The claim lifecycle is in `scripts\service_guard.py:513` (`_claim_test_base`), `:577` (`_unlink_claim_if_mine`), `:592` (`_atexit_release_claim`), `:597` (`_release_test_base`).
- **Shared logs:** the four live service logs (`logs\phase5-memory-service.log`, `phase6-jspace-service.log`, `phase7-graph-service.log`, `phase8-website-service.log`) and the live request logs did not change (size and mtime identical before and after all 11 rounds; `logs\round13-iso-summary.json` -> `live_log_changes`, `live_log_changes_missing`). Test services use per-PID temp folders (`TEST_DIR = ..._{os.getpid()}`, e.g. `scripts\phase9_service_guard_test.py:29`). The only new files in `logs\` from the rounds are per-PID smoke stdout logs (see NOTE 3).
- **Live DBs:** `memory\memory.db` and `graph\graph.db` main files and `-wal`/`-shm` hashes were identical before and after (`logs\round13-iso-summary.json` -> `db_changes: []`, `db_before`/`db_after`). The guard now hashes the main file itself (`scripts\phase9_service_guard_test.py:1312-1313`), so another reader's sidecars cannot flip it; `live_graph_db_unchanged` and `live_memory_db_unchanged` were true in every copy.
- **Claim leftover after a hard kill** (`logs\round13-claim-kill.json`): a child that claimed a base and then died with `os._exit(9)` (exit 9, no atexit) left `tmp\_test_port_claims\base-32320.claim` with its own PID 1708 on disk; there is no startup sweep. A fresh process read the file, saw `ALIVE False` (PID 1708 gone), reclaimed the block with `_claim_test_base` (its own claim text, PID 6520), and after its normal exit the claim directory was empty. So: one leftover file after a hard kill, reclaimed on demand, never shared. The handle nuance is NOTE 1.
- Ports: test suites now use claimed low ports in paths-web (`scripts\phase9_paths_web_test.py:122, 172`), config-validate (`scripts\phase9_config_validate_test.py:321`) and smoke (`scripts\phase8_smoke.py:33-35`), below the dynamic range. No port failure occurred in any of the 198 copies.

## 3. Negative proofs for the new and changed checks

Scratch copies of `scripts\phase9_service_guard_test.py` were broken so the named check evaluates False, then the copy raises a `RuntimeError` at the check (or, for the two HTTP checks, just after the drain-probe `except` block so the error reaches the outer handler). Each run gave **rc 1, exactly one `.fail` copy and a real Python traceback** naming the check. Summary `logs\round13-neg-summary.json` (PASS 8/8); consoles `logs\round13-neg-<check>.out`.

| Check broken | How the scratch copy was broken | rc | `.fail` copy under `logs\` | Traceback |
| --- | --- | --- | --- | --- |
| `test_port_claim_release_keeps_later_owner` (`:665`) | restored old bug: `_unlink_claim_if_mine` deletes any later owner's claim | 1 | `round13-neg-test_port_claim_release_keeps_later_owner.fail-20261222-160417-5184.json` | real, names check |
| `live_graph_db_unchanged` (`:1313`) | wrong start hash (`live_graph_main = "0"*64`) | 1 | `round13-neg-live_graph_db_unchanged.fail-20261222-160510-8228.json` | real, check false in JSON |
| `request_deadline_enforced_across_reads` (`:699`) | deadline 30 s ahead so the 2.5 s slow body completes | 1 | `round13-neg-request_deadline_enforced_across_reads.fail-20261222-160531-1060.json` | real, names check |
| `bad_content_length_400_close` (`:1260`) | sends `Content-Length: 12` instead of `-1`/`abc` so the service answers 200 | 1 | `round13-neg-bad_content_length_400_close.fail-20261222-160944-3924.json` | real, check false in JSON |
| `chunked_chunk_size_strict_hex` (`:1249`) | expects status 200 for `+1F`; the service really answers 400 close | 1 | `round13-neg-chunked_chunk_size_strict_hex.fail-20261222-161032-1968.json` | real, check false in JSON |
| `jspace_seq_persists_across_restart_and_delete` (`:406`) | deletes `.seq_counter` before restart, so seq 3 is reused instead of 4 | 1 | `round13-neg-jspace_seq_persists_across_restart_and_delete.fail-20261222-160719-7636.json` | real, names check |
| `run_guarded_second_interrupt_keeps_fail_copy` (`:634`) | makes the direct fallback `.fail` write fail, so no second2 copy exists | 1 | `round13-neg-run_guarded_second_interrupt_keeps_fail_copy.fail-20261222-160736-10592.json` | real, names check |
| `vault_partial_line_not_merged` (`:908`) | disables the leading-newline prefix in the `phase2_vault_check.py` copy (`:342`), so the record merges | 1 | `round13-neg-vault_partial_line_not_merged.fail-20261222-160811-6260.json` | real, names check |

Stored round-12 proofs (re-checked, not re-run): all 8 `logs\round12-neg-*.fail-*.json` files contain a real `Traceback (most recent call last)` with frames at the scratch file and the real raise sites (for example `round12-neg-jspace_tie_order_uses_seq.fail-20261222-145206-8764.json` has `File "...\tmp\round12_neg\neg_jspace_tie_order_uses_seq.py", line 379 ... raise RuntimeError(...)`); the config copy has a real `SystemExit` traceback through `service_guard.py:726` and `test_port_base`. They are not synthetic strings. The pass-12 stored proof `logs\fix-pass12-neg-jspace-seq.fail-20261222-153631-10092.json` also has a real traceback (frame at `scripts\_p12_neg_guard.py:411`, raise inside `jspace_atomic_unit_checks`). One small gap: 7 of the 8 round-12 `.fail` JSONs have no `exit_code` field (rc 1 is in the console and the pass-12 report table); see NOTE 2. (removed in the fix pass 14 log cleanup; the file no longer exists; see `logs\fix-pass14-cleanup.txt`; fix pass 15 could not restore it because backups copy only vault, scripts, config and website, not logs)

## 4. Stop-ownership timeouts

Code limits now (pass 12 raised them from 20/15/8 s; the user prompt quotes the old numbers):

| Call | Limit | Retry | File:line |
| --- | --- | --- | --- |
| `process_info` (PowerShell) | 45 s | 2 tries -> 90 s worst case | `scripts\stop_bubba.py:80, 94, 97` |
| `port_owner` (netstat) | 30 s | 2 tries -> 60 s per call | `scripts\service_guard.py:104, 113` |
| `port_open` | 1.5 s | none | `scripts\stop_bubba.py:45` |
| shutdown POST | 20 s | none | `scripts\stop_bubba.py:53` |
| `service_shutdown_allowed` | calls `recorded_owned` then up to 2 `port_owner` calls | - | `scripts\stop_bubba.py:189, 198` |

**Real worst-case allowed check (one call): 90 + 1.5 + 2 x (60 + 1.5) = 214.5 s.** A full `request_service_shutdown` adds one `port_open` (1.5 s) and the POST (20 s): 236 s worst case. This is the arithmetic bound when every subprocess attempt times out.

**Measured under an 18-copy round** (`logs\round13-stoptime-r11-a.jsonl`, `-b.jsonl`; round 11, all 18/18 passed):

| Function | Calls logged | Max | Margin against the limit |
| --- | --- | --- | --- |
| `process_info` | 16 | **0.852 s** | about 106x one try (about 212x with retry) |
| `port_owner` | 14 | **0.077 s** | about 780x one try (about 1,560x with retry) |
| `post_shutdown` | 4 | **0.0008 s** | about 25,000x |
| `service_shutdown_allowed` | 10 | **0.852 s** | about 250x against the 214.5 s worst case |
| `request_service_shutdown` | 34 | **1.514 s** | - |

The stop-ownership marker wait is still zero on the success path (`scripts\phase9_stop_ownership_test.py:59` poll is only a safety net; helper writes the marker before its 200 reply, `:103-113`). All 28 stop checks passed in the fresh run and in all 22 stop copies (11 rounds x 2). Round-12 WARN 1 is closed.

## 5. Stress, vault, llama-swap, final state

- **Stress** (`logs\round13-stress.json`, PASS): 6 x 400 = **2,400 rejected 8 KB POSTs** (100 J-Space 403, 100 graph 403, 100 memory 403, 100 J-Space text/plain 415 with the website origin) -> 0 bad status, 0 errors, **0 `ConnectionAbortedError`**. 2 x 200 = **400 rejected chunked 8 KB POSTs** (J-Space 403 close, graph 403 close) -> 0 bad status, 0 missing `Connection: close`, 0 errors, 0 aborted. In addition, every fresh and copied guard run exercised its own 400-request reject stress (9,200 more rejected POSTs) with no failure.
- **Vault** (`logs\round13-fresh-vault.json`): **PASS 7/7**, 42 notes, 231 public files, 1,616 log refs, 0 unresolved wikilinks, 0 missing log refs, 0 forbidden-name hits, 0 C-drive ban hits. Drift floors hold: notes 42 >= 20, public files 231 >= 120, log refs 1,616 >= 500; `max_drop_share` 0.10; `baseline_updated: true`. The public-file count is live and moves with new files (logs and reports).
- **`llama-swap -validate`** (`logs\round13-llamaswap-validate.out`): exit **0**, `config is valid: 7 model(s), 0 peer(s)`.
- **Final state:** no listener on 8080 or 8084-8089; no Python or llama process left; `tmp\_test_port_claims` empty; scratch files deleted; no tracked file changed (`git status` shows only the untracked round-13 reports). A scan of all 333 `logs\round13-*` and `tmp\round13_*` files with the vault check's forbidden-name pattern (built from character codes, `scripts\phase2_vault_check.py:74`) found **0 hits**; public identity is MrBubba / MrBub only. A final vault run after this report is in `logs\round13-final-vault.json`.

## Findings

- **FAIL 0.** No suite count, exit code, isolation round, negative proof or final check failed.
- **WARN 0.** Round-12 WARN 1 (stop-ownership timeouts) and WARN 2 (two-copy isolation) are fixed and confirmed above. Round-12 NOTE 1 (stored negative proof traceback) is fixed (`logs\fix-pass12-neg-jspace-seq.fail-20261222-153631-10092.json`). (removed in the fix pass 14 log cleanup; the file no longer exists; see `logs\fix-pass14-cleanup.txt`; fix pass 15 could not restore it because backups copy only vault, scripts, config and website, not logs)
- **NOTE 1 - claim liveness treats a terminated PID with an open handle as alive.** `_pid_alive` (`scripts\service_guard.py:446-465`) only calls `OpenProcess`. If any process still holds a handle to a terminated PID (for example an inherited handle from a parent that kept the `Popen` handle after a hard kill), `OpenProcess` succeeds and the stale claim looks alive, so another copy skips that block instead of reclaiming it. Proven in `logs\round13-claim-handle-note.json`: `OpenProcess` nonzero, `GetExitCodeProcess` = 1 (not `STILL_ACTIVE` 259). In my Python probe the child process inherited that handle and `_claim_test_base` returned False; the shell-launched probe (`logs\round13-claim-kill.json`) has no inherited handle and reclaimed the leftover at once. Effect: a skipped block and a longer-lived stale file, never a shared base; the directory was empty at the end of every run. Optional fix direction: also check `GetExitCodeProcess != 259` in `_pid_alive`.
- **NOTE 2 - 7 of 8 round-12 `.fail` copies have no `exit_code` field.** `logs\round12-neg-*.fail-*.json`: the `RuntimeError` cases carry `pass: false`, a real traceback and the check name, but `exit_code` is absent (the rc 1 is in the `.out` console and the report table); only `round12-neg-config-portbase.fail-20261222-145456-1912.json` has `exit_code: 1`. The round-12 report's traceback claim is accurate; this is only evidence tidiness. The new round-13 proofs have the same shape (rc in the `.out`, traceback and `pass: false` in the `.fail` copy).
- **NOTE 3 - smoke writes one per-PID stdout log into `logs\` per run.** `scripts\phase8_smoke.py:96-97` starts the website with `phase8-smoke-website-<pid>.stdout.log`; the 10 plain rounds created 20 such files (2 per copy, unique per PID; see `logs\round13-iso-summary.json` -> `live_log_changes`) and round 11 created 2 more. They are not shared between copies, but they add to the live public-file count each round. Matches the existing per-run design; no action needed unless log noise is unwanted.

## What I checked and what I could not check

Checked fresh: all nine suites (exit codes and counts against 386); 11 two-copy rounds (198 copies) with claim journal, shared-log and live-DB watches; claim hard-kill leftover and reclaim; 8 broken-scratch negative proofs with exit 1, one `.fail` copy and a real traceback; the stored round-12 and pass-12 negative proofs; stop-ownership limits, worst-case arithmetic and measured maxima under load; 2,400 + 400 stress requests; vault result and drift floors; `llama-swap -validate`; no target ports, no leftover processes, empty claim dir, no forbidden name in the new logs, git status.

Could not check (out of scope by rule: no model load, no stack start, no browser): real model-loaded tool calls, the live llama-swap proxy with a model, website pages in a browser, the full stack start/stop through `Start-Bubba.cmd`/`Stop-Bubba.cmd`, live concurrency/crash paths, and the owner decisions (revenue cap, licence notices, CUDA EULA terms, copyright string, publish target, fresh-start proof and licence sign-off). Round-12 NOTE 2 (J-Space `.trash` orphan after hard kill) was not re-run; pass 12 closed it by a recorded decision (no startup sweep), not by code.

**Totals: FAIL 0 / WARN 0 / NOTE 3.**

Report location: `GamePlan\30-swarm-round13-b-tests.md`.

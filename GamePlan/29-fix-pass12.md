# Fix pass 12: round-12 audit fixes (code, tests, docs)

Date: 2026-12-22. Branch: `main` (no remote, nothing pushed). Author: MrBubba <mrbubba@localhost>.
No model loaded, no stack started, no GPU work. Inputs: the three round-12 reports `GamePlan\28-swarm-round12-a-code.md` (0 FAIL / 1 WARN / 7 NOTE), `28-swarm-round12-b-tests.md` (0 FAIL / 2 WARN / 3 NOTE) and `28-swarm-round12-c-docs.md` (0 FAIL / 2 WARN / 3 NOTE). Vault record: [[Phase 9 - Log]] section 31. Public files count is a live count in `logs\phase2-vault-check.json`, not a fixed number.

## 1. Items (one line each)

1. **FIXED - Test-port claim lifecycle (code W1).** A claim file now holds the owner PID, the label and a random token (`scripts\service_guard.py:513` `_claim_test_base`). Both release paths call `_unlink_claim_if_mine` (`:577`) and unlink only when the file still holds this owner's exact text (`_release_test_base` `:597`, atexit helper `_atexit_release_claim`; `_OWNED_CLAIMS` `:574`). A stale atexit handler from a released claim therefore cannot delete a later owner's claim. The reclaim path still uses a per-block lock and exact-text recheck (`_reclaim_stale_claim` `:472`). Proof: guard check `test_port_claim_release_keeps_later_owner` (`scripts\phase9_service_guard_test.py:665`) plus probe `logs\fix-pass12-probe.json` (two live processes never shared a base, a released-then-reclaimed claim survived the first process's atexit, 3 batches of 24 live processes gave 24 unique low bases each, claim dir empty at the end).
2. **FIXED - Stop-ownership allowed check timeouts (tests 1).** `process_info` timeout is 45 s with one bounded retry (`scripts\stop_bubba.py:80,94,97`), `port_owner` is 30 s with one retry (`scripts\service_guard.py:104,113`), `port_open` is 1.5 s (`stop_bubba.py:45`), and the shutdown POST is 20 s (`stop_bubba.py:53`); `service_shutdown_allowed` retries the port owner once (`stop_bubba.py:189,198`). The suite has a `wait_marker` poll as cheap safety (`scripts\phase9_stop_ownership_test.py:59`) and states the round-12 worst case (1.23 s) and the new margins in its docstring (45 s about 36x per try, about 73x with retry; port_owner about 200x+; POST about 700x). Proof: fresh stop suite 28/28; two full copies passed 3 rounds of 18/18 (`logs\fix-pass12-iso-summary.json`).
3. **FIXED - Two-copy isolation (tests 2).** The guard live-DB checks now hash the database file itself, not transient `-wal`/`-shm` sidecars (`scripts\phase9_service_guard_test.py:1312-1313`). Test ports stay in 20000..48000, below the Windows dynamic range 49152..65535 (`scripts\service_guard.py:631` and docstring). The port-0 servers in paths-web (`scripts\phase9_paths_web_test.py:122,172`) and config-validate (`scripts\phase9_config_validate_test.py:321`) now bind claimed low ports via `sg.pick_free_port`; the smoke suite uses `pick_free_port` too, so a busy dynamic port cannot fail it. Proof: fresh suites; 3 two-copy rounds of 18/18 with empty claim dir; `live_graph_db_unchanged` and `live_memory_db_unchanged` true in every copy.
4. **FIXED - Reset log (code NOTE).** Before appending, the vault check writes a leading newline when the reset log already ends in a partial line (`scripts\phase2_vault_check.py:337-345`), so the next record stays on its own line. A failed rollback truncate is recorded in `baseline_reset_rollback_error` and named in the error (`:362-365`); it fails the run loudly instead of passing silently. Proof: guard checks `vault_partial_line_not_merged` (`scripts\phase9_service_guard_test.py:908`) and `vault_failed_rollback_fails_loud` (`:928`).
5. **FIXED - Bad or negative `Content-Length` closes and lingers.** `read_json_object` marks the body incomplete for a non-integer or negative `Content-Length` (`scripts\service_guard.py:1044,1047`), so the existing 400 + `Connection: close` + `close_after_reply` linger path applies in all four services. Proof: guard check `bad_content_length_400_close` (`scripts\phase9_service_guard_test.py:1260`) and probe `negative_content_length_400_close_linger` (100 KB unread body, status 400, `Connection: close`, no client abort).
6. **FIXED - Whole-request deadline.** A deadline starts at connection setup (headers plus body) in every service Handler (`scripts\jspace_service.py:604`, `graph_service.py:895`, `memory_service.py:1315`, `website_service.py:1030`), and `request_deadline`/`_read_exact_deadline`/`_readline_deadline` (`scripts\service_guard.py:244,285,298`) check it on every read; `_read_chunked_json` (`:942`) and `read_json_object` (`:1027`) use them. Proof: guard check `request_deadline_enforced_across_reads` (`scripts\phase9_service_guard_test.py:699`) and probe `trickled_body_1s_timeout_refused` (1 s timeout; trickled body got 400 `timed out inside a chunk` at 1.5 s, body read < 2.5 s).
7. **FIXED - Chunk sizes must be plain hex digits.** `_read_chunked_json` and `drain_body` require `^[0-9A-Fa-f]+$` before `int(...,16)` (`scripts\service_guard.py` chunk parsing inside `:942` and drain loop); `+1F` and `0x1F` now get 400 with `Connection: close`. Proof: guard check `chunked_chunk_size_strict_hex` (`scripts\phase9_service_guard_test.py:1249`) and probe checks `chunk_size_plus_rejected_400_close` / `chunk_size_hexprefix_rejected_400_close`.
8. **FIXED - J-Space `seq` persisted.** The counter is saved atomically in `.seq_counter` under the data folder (`scripts\jspace_service.py:217-238`) and incremented and persisted on every open (`:446-447`); startup takes the maximum of the file and existing records. Proof: guard check `jspace_seq_persists_across_restart_and_delete` (`scripts\phase9_service_guard_test.py:406`: seqs 1,2,3, newest removed, restart gives seq 4 and keeps order) plus pass-12 negative proof below.
9. **FIXED - Second Ctrl+C while guarded failure is written.** `_finish_guarded_fail` (`scripts\service_guard.py:801`) counts extra Ctrl+C with a temporary SIGINT handler, retries each output write, and falls back to a direct `.fail` write; an interrupted run still exits 130. Proof: guard check `run_guarded_second_interrupt_keeps_fail_copy` (`scripts\phase9_service_guard_test.py:634`), including an always-raising writer fallback.
10. **FIXED - Real-traceback negative proofs stored.** See section 4: the round-12 proofs under `logs\round12-neg-*` are listed with their `.fail` copies (all have a real `Traceback (most recent call last)`), and a pass-12 proof `logs\fix-pass12-neg-jspace-seq.fail-20261222-153631-10092.json` exited 1 (`EXIT_CODE: 1` in the console; the stored `.fail` JSON has `pass: false`, a real traceback and no `exit_code` field — fix pass 13 added `exit_code` to every failure result).
11. **FIXED - J-Space `.trash` decision recorded.** Decision: a file left in `.trash` by a hard process kill is not swept at startup, because it is the only remaining copy of a workspace moved during a failed prune; it stays for manual recovery (space leak only, no data loss). Recorded in `scripts\jspace_service.py` docstring and in the vault note `vault\40 J-Space\J-Space.md` section "Fix pass 12" (and in this report). No sweep code was added.
12. **FIXED - Docs.** `27-fix-pass11.md` item 4 now cites the four header sends at `jspace:595`, `graph:911`, `memory:1331`, `website:1056` (pass-11 lines; fix pass 12 code moved the current lines to 626, 916, 1336, 1061, noted in the file). `23-fix-pass9.md:14` now cites `service_guard.py:556-763`, `:15` includes `MAX_DROP_SHARE` via `60-71`, `:20` cites the test-port reason `service_guard.py:495-511`; the repeated stale range in `25-fix-pass10.md:18` and `Phase 9 - Log.md:1468` is corrected. `Words List.md` adds plain definitions for claim file, stale-claim reclaim, seq counter (tie-breaker), linger and trailer, and each is defined at first use in the vault notes that use it (`Start Here.md`, `Server and Ports.md`, `Memory Overview.md`, `Graph and Graph RAG.md`, `J-Space.md`, `Phase 9 - Log.md`). `GamePlan\README.md` has separate loop-log rows for pass 11 and pass 12 (72 lines, six `##` sections); `27-fix-pass11.md` and `Decision - Paths and Setup.md` and `Phase 9 - Log.md` now label the public-file count as a live count.
13. **CLOSED or RE-SCOPED - Leftover items (details in section 5).** Round-4 N1, N7, N8, N18, "N14 PARTLY", "N17 PARTLY", round-2 W3 and round-8 tests NOTE 3 are each recorded with the line that covers them and why it is re-scoped.

## 2. Files changed

- Code: `scripts\service_guard.py`, `scripts\jspace_service.py`, `scripts\stop_bubba.py`, `scripts\phase2_vault_check.py`, `scripts\graph_service.py`, `scripts\memory_service.py`, `scripts\website_service.py`.
- Tests/helpers: `scripts\phase9_service_guard_test.py` (8 new checks; 81 -> 89), `scripts\phase9_stop_ownership_test.py` (`wait_marker`, margins comment), `scripts\phase9_paths_web_test.py` (claimed low ports), `scripts\phase9_config_validate_test.py` (claimed low port).
- Docs: `GamePlan\27-fix-pass11.md`, `GamePlan\23-fix-pass9.md`, `GamePlan\25-fix-pass10.md`, `GamePlan\README.md`, `GamePlan\29-fix-pass12.md` (new).
- Vault: `Start Here.md`, `Index.md`, `20 Server and engine\Server and Ports.md`, `30 Memory\Memory Overview.md`, `40 J-Space\J-Space.md`, `50 Graph\Graph and Graph RAG.md`, `80 Work on the project\Decisions\Decision - Paths and Setup.md`, `80 Work on the project\Logs\Phase 9 - Log.md` (section 31 and pointer/term fixes), `90 Reference\Words List.md`.

## 3. Backup

`python -B scripts\backup.py --label "fix pass 12 before edits" --log logs\fix-pass12-backup.txt` exited 0, `RESULT: PASS`. It chose `slot1` (rotate-oldest; the main backup `backups\main` was not touched), copied 195 files / 4,013,103 bytes (vault 46 / 1,354,567; scripts 118 / 2,493,193; config 26 / 68,257; website 4 / 94,830; `backups-README.md` 2,256), trees matched, destination `backups\slot1\2026-12-22`, backups total 49,796,278 -> 31,003,275 bytes live sum (checked in round 13; the backup log printed 31,003,129), far under the 400 GB cap in `scripts\backup.py`.

## 4. Negative proofs (real tracebacks)

Round-12 proofs already on disk (each `.fail` copy has a real `Traceback (most recent call last)`; summary `logs\round12-neg-summary.json`):

| Check broken | Console | `.fail` copy under `logs\` |
| --- | --- | --- |
| `jspace_tie_order_uses_seq` | `round12-neg-jspace_tie_order_uses_seq.out` | `round12-neg-jspace_tie_order_uses_seq.fail-20261222-145206-8764.json` |
| `test_port_base_collision_free` | `round12-neg-test_port_base_collision_free.out` | `round12-neg-test_port_base_collision_free.fail-20261222-145223-1020.json` |
| `run_guarded_unformattable_error_fail_copy` | `round12-neg-run_guarded_unformattable_error_fail_copy.out` | `round12-neg-run_guarded_unformattable_error_fail_copy.fail-20261222-145241-4228.json` |
| `chunked_oversize_header_fast_413` | `round12-neg-chunked_oversize_header_fast_413.out` | `round12-neg-chunked_oversize_header_fast_413.fail-20261222-145322-12100.json` |
| `chunked_malformed_body_400_close` | `round12-neg-chunked_malformed_body_400_close.out` | `round12-neg-chunked_malformed_body_400_close.fail-20261222-145402-4856.json` |
| `vault_reset_log_failure_fails_loud` | `round12-neg-vault_reset_log_failure_fails_loud.out` | `round12-neg-vault_reset_log_failure_fails_loud.fail-20261222-145428-5752.json` |
| `vault_corrupt_previous_fails_loud_and_reset_recovers` | `round12-neg-vault_corrupt_previous_fails_loud_and_reset_recovers.out` | `round12-neg-vault_corrupt_previous_fails_loud_and_reset_recovers.fail-20261222-145456-10768.json` |
| Broken config copy (`test_port_base(..., start=65000)`) | `round12-neg-config-portbase.out` | `round12-neg-config-portbase.fail-20261222-145456-1912.json` (real `SystemExit` traceback) |

Pass-12 negative proof: a scratch copy of the guard suite raised `RuntimeError` right after `jspace_seq_persists_across_restart_and_delete`; the run exited 1, printed `RESULT: FAIL` and `FAILED_RUN_LOG:`, and wrote `logs\fix-pass12-neg-jspace-seq.fail-20261222-153631-10092.json` with `pass: false` and a real traceback (console `logs\fix-pass12-neg-jspace-seq.out`). The scratch copy was deleted.

Other probes: `logs\fix-pass12-probe.json` and `.out` (9/9 checks true: 3 batches of 24 unique low bases, two live processes never share a base, released-then-reclaimed claim survives atexit, trickled-body deadline refusal, negative `Content-Length` 400 close linger, `+A`/`0xA` chunk sizes rejected, claim dir empty at end).

## 5. Leftover items (closed or re-scoped)

| Item | Status | Why re-scoped (line that covers it) |
| --- | --- | --- |
| Round-4 N1: router availability is config-only | Re-scoped by design | No HTTP probe by design; `scripts\router.py:137,148,310,424` (memory state comes from `load_memory_service()` and is reported as available/unavailable). |
| Round-4 N7 and round-2 W3: memory delete/update gaps and real-embed parity | Re-scoped: needs GPU/real embed model | `scripts\memory_service.py:1210-1255` `update_fact` changes facts, chunks and graph labels; `:1258-1281` `delete_fact` removes graph nodes/edges, chunks and facts; older tier rows and summary refresh need the real embed model. Round-12 stress had 0 `ConnectionAbortedError` (W3 not seen; `logs\round12-stress.json`). |
| Round-4 N8: memory search reads all chunks; no retention/pruning | Re-scoped: owner/design choice | `scripts\memory_service.py:942-1032` (search reads all chunks; no prune path added; recall parity needs real embed). |
| Round-4 N18: old Phase 2 to 6 helper scripts keep folder/model literals | Re-scoped: cleanup gap, not in Start/Stop path | `scripts\phase2_common.py:24` (`MODELS = ROOT / "models"`), `scripts\phase6_common.py:21-22` (`SERVICE_PORT = 8087`). |
| Round-4 N14 PARTLY: vault check skips unknown suffixes and scans line by line | Re-scoped: documented limitation | `scripts\phase2_vault_check.py:103` `TEXT_EXT`, `:117-140` `iter_public_files`, `:257` line-by-line scan. |
| Round-4 N17 PARTLY: old commit attribution is history | Re-scoped: history is not rewritten | New commits use `MrBubba <mrbubba@localhost>` (this pass included); old commits stay as history. |
| Round-8 tests NOTE 3: round-7 counts are history | Closed as history | `GamePlan\20-swarm-round8-b-tests.md:101` labels the older counts historical; no live count there. |
| Test-port probe/start window | Kept by design | Reason written once in `scripts\service_guard.py` `test_port_base` docstring; W1 and dynamic-range parts are closed in this pass. |
| J-Space `.trash` orphan after hard kill | Closed by recorded decision | No startup sweep; reason recorded in `scripts\jspace_service.py` docstring and `vault\40 J-Space\J-Space.md` "Fix pass 12" (item 11 above). |

## 6. Fresh checks (one at a time, `python -B` from `E:\Bubba`)

Summary `logs\fix-pass12-fresh-summary.json`; console copies `logs\fix-pass12-<suite>.out`.

| Suite | Result | Time | Log |
| --- | --- | --- | --- |
| Service guard | **PASS 89/89** (was 81) | 45.9 s | `logs\phase9-service-guard-test.json` |
| Graph tools | **PASS 20/20** | 3.9 s | `logs\phase9-graph-tools-test.json` |
| Memory tools | **PASS 68/68** | 4.9 s | `logs\phase9-memory-tools-test.json` |
| Config validate | **PASS 79/79** | 0.8 s | `logs\phase9-config-validate-test.json` |
| Paths web | **PASS 40/40** | 7.8 s | `logs\phase9-paths-web-test.json` |
| Stop ownership | **PASS 28/28** | 54.3 s | `logs\phase9-stop-ownership-test.json` |
| Phase 8 logic | **PASS 20/20** | 0.2 s | `logs\phase8-logic-check.json` |
| Phase 8 smoke | **PASS 35/35** | 30.9 s | `logs\phase8-smoke.json` |
| Vault check | **PASS 7/7** (42 notes; live public-file count in the log) | 2.0 s | `logs\phase2-vault-check.json` |

**True checks: 89 + 20 + 68 + 79 + 40 + 28 + 20 + 35 + 7 = 386.** Every suite exited 0 and every JSON has `pass: true`, 0 false checks.

**Two-copy load:** three rounds of two full copies of all nine suites at once (18 processes each) all passed: round 1 18/18 in 55.9 s, round 2 18/18 in 56.9 s, round 3 18/18 in 56.8 s; claim dir empty after every round (`logs\fix-pass12-iso-summary.json`, consoles `logs\fix-pass12-iso-r<1-3>-<suite>-<a|b>.out`).

**`llama-swap -validate`:** `tools\llama-swap\v284\llama-swap.exe -config config\llama-swap.yaml -validate` exit 0: `config is valid: 7 model(s), 0 peer(s)` (`logs\fix-pass12-llama-swap-validate.out`).

**Final vault check (after this report was written):** `python -B scripts\phase2_vault_check.py` -> `RESULT: PASS`, exit 0, 7/7; 42 notes; live public-file count in `logs\phase2-vault-check.json` (it is live and moves with untracked files); 0 unresolved wikilinks; 0 missing log refs; 0 forbidden-name hits; 0 drive-letter hits; floors 20/120/500, max drop 0.10.

**Final state:** no listener on 8080 or 8084-8089; no Python or llama process left by this pass; claim dir empty; scratch files deleted; live DBs unchanged (main file hashes checked by the guard suite); git commits made with `MrBubba <mrbubba@localhost>`; nothing pushed; no remote.

## 7. Open items and round 13

The round-12 findings (total 0 FAIL / 5 WARN / 13 NOTE) are all closed or re-scoped above. Still open and out of reach of a no-GPU pass:
- **Needs a GPU or the real embed/rerank model:** real model loads and budgets; real-embed memory edit/delete/search parity; model-driven graph and J-Space tool calls; Ornith edge prompt live rerun; Mode B budget rerun.
- **Needs the live stack, a browser or a clean copy:** real 6-step fresh start (END GOAL F2/F3); live launchers and stop path; graph chats in Modes B/C/D; crash/restart and interrupted writes; browser six-tab and Folders checks; live error paths and concurrency; RAM soak; graph capacity; optional 261k J-Space task; `phase9_jspace_fix_check.py` as a pair.
- **Needs only the owner:** revenue cap; embedding/reranker attribution wording; Ornith Qwen3.5 / Gemma 4 notices; NVIDIA CUDA EULA terms; `llama-connect.exe` copyright string; publish target; fresh-start proof and licence sign-off.

**Round 13:** not needed for the round-12 findings; all are fixed, re-scoped with lines, or closed by a recorded decision. A further audit round is optional only if the owner wants an independent check of this pass.

Totals: FAIL 0 / WARN 0 / NOTE 0 for this pass (round-12 findings closed).

Report location: `GamePlan\29-fix-pass12.md`.

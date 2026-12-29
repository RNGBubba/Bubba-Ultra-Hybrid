# Fix pass 10: round-10 audit fixes (code, tests, docs)

Date: 2026-12-21. Branch: `main` (no remote, nothing pushed). Author: MrBubba <mrbubba@localhost>.
No model loaded, no stack started, no GPU work. Decisions come from the code, the logs and the three round-10 reports: `24-swarm-round10-a-code.md` (0 FAIL / 1 WARN / 5 NOTE), `24-swarm-round10-b-tests.md` (0 FAIL / 0 WARN / 4 NOTE), `24-swarm-round10-c-docs.md` (0 FAIL / 0 WARN / 4 NOTE). Vault record: [[Phase 9 - Log]] section 29.

## Items (one line each)

1. **FIXED** - Vault baseline moves only on a passing run. **Files/lines:** `scripts/phase2_vault_check.py:164` (previous totals seeded into `details` before any failure path), `:252` (reset candidate held, not logged), `:317-318` (`details["baseline_updated"]` and the reset record + reset-log line only when `res["pass"]`), `:350` (`BASELINE RESET: not recorded (run failed; baseline kept)`); `scripts/service_guard.py:993` (`_finish_guarded_fail` merges the previous JSON `details` into a failure result that has none). Standing suite checks: `scripts/phase9_service_guard_test.py:1449` (`vault_reset_unit_checks`; checks at `:1486` `vault_reset_ok_logged`, `:1506` `vault_reset_failed_keeps_baseline`, `:1526` `vault_no_reason_keeps_baseline_and_drop_fails` - a no-reason error keeps the old totals and the next normal run still trips the 10% drop check). Probe junk `--reset-baseline` resets with no reason in the live tree were never run.
2. **FIXED** - Accepted chunked POST bodies are read and drained under the 2 MB cap. **Files/lines:** `scripts/service_guard.py:1196` (`_read_chunked_json`; raises `BodyTooLarge` at an oversized chunk header, leaving the stream for the drain), `:1281` (`read_json_object` uses it for `Transfer-Encoding: chunked`), and `:473` (`drain_body`, early returns `:425-428`, returns at once when the body was already fully read). Guard checks: `scripts/phase9_service_guard_test.py:1869` `chunked_accepted_4kb_200` (~4 KB parsed, 200) and `:1878` `chunked_accepted_over_2mb_413` (2,162,688 B chunked gets 413).
3. **FIXED** - Drain bound raised and clean close with `Connection: close`. **Files/lines:** `scripts/service_guard.py:46-47` (`DRAIN_LINGER_SECONDS = 5.0`, `DRAIN_LINGER_MAX_BYTES = 16 MB`), `:556` (`close_after_reply` uses a 0.25 s socket timeout loop bounded by that deadline, the byte cap and `_body_bytes_left`, then closes); the `Connection: close` header on rejected POST replies is sent at `scripts/jspace_service.py:562`, `scripts/graph_service.py:907`, `scripts/memory_service.py:1327`, `scripts/website_service.py:1052`. Guard checks: `phase9_service_guard_test.py:1860` `reject_reply_connection_close_header` and `:1882` `drain_slow_overflow_413_no_abort` (2.6 MB sent slowly over ~2.1 s gets 413 with no client abort). The 400-request `reject_stress` round stays and passes.
4. **FIXED** - `run_guarded` catches `KeyboardInterrupt`. **Files/lines:** `scripts/service_guard.py:1059` (writes the `.fail` copy with a real traceback, sets `checks.interrupted: false`, returns exit code 130). Guard check: `phase9_service_guard_test.py:595` `run_guarded_keyboard_interrupt_fail_copy`.
5. **FIXED** - J-Space `.trash` double faults tell the truth. **Files/lines:** `scripts/jspace_service.py:486` (`restore_moved` logs each failure and returns the stranded ids), `:513-516` (409 names the stranded ids that stay in the trash), `:517-520` (blocked trash folder named, no "workspace None"), `:541-544` (failed save + failed restore raises `RuntimeError` naming stranded ids), `:555-559` (unlink failure logged), `:583-584` (`trash_left` in the reply). Guard checks: `phase9_service_guard_test.py:423` `jspace_prune_restore_failure_named`, `:451` `jspace_prune_unlink_failure_logged`, `:467` `jspace_prune_trash_mkdir_message`.
6. **FIXED** - One shared test-port helper with one written explanation. **Files/lines:** `scripts/service_guard.py:786` (`test_port_base` docstring now holds the plain probe/start-window explanation), `:859` (`pick_free_port`); users: `scripts/phase8_smoke.py:35`, `scripts/phase9_stop_ownership_test.py:41`, `scripts/phase9_jspace_fix_check.py:54` (paths web suite already used `test_port_base`).
7. **FIXED** - New vault teaching section "Why the vault floors are low" in `vault\80 Work on the project\Decisions\Decision - Paths and Setup.md:151`; linked from `scripts/phase2_vault_check.py:22` (docstring) and `:63` (floors comment) and from the `phase2_vault_check.py` row of the suite table (`Decision - Paths and Setup.md:53`).
8. **FIXED** - `vault\80 Work on the project\Logs\Phase 9 - Log.md:1337` no longer says "test fixed at 14:31"; it now says the test was corrected after that run, no log exists for the correction itself, and it happened before the isolation copies at 14:32:39-14:34:52 that passed.
9. **FIXED** - `vault\50 Graph\Graph and Graph RAG.md` headings are now in order: Fix pass 1 (`:177`), Fix pass 7 (`:181`), Fix pass 8 (`:185`), Fix pass 9 (`:189`), Fix pass 10 (`:193`).
10. **FIXED** - `GamePlan\README.md:18` now lists the round-10 audit files and this report; the build row (`:65`) now says fix passes 1 to 17 done (re-checked in fix pass 14 after later rows were added, then re-pointed after the fix pass 17 trim; at pass 14 the file-table row was line 21 and the build row was line 71, and line 18 is still the file-table row that holds `24-swarm-round10-*.md` and `25-fix-pass10.md`).
11. **FIXED (wrong ref claim corrected in fix pass 11)** - `GamePlan\23-fix-pass9.md`: `:15` and `:58` console file `logs\fix-pass9-neg-vault-reset-no-reason.out`; item 8 row (`:20`) no longer cites `scripts\phase9_service_guard_test.py:310` (the port-pick line already belongs to item 2). The pass-10 claim that it fixed the `:14` guard range was wrong: it wrote `phase9_service_guard_test.py:233-305` and `service_guard.py:336-520`, which had already drifted. Fix pass 11 sets the true current lines; fix pass 13 re-checked them after later code edits with the function name beside each line; fix pass 15 re-pointed them to the pass-15 lines and fix pass 16 re-points them to the current lines: `guarded_unit_checks` at `scripts\phase9_service_guard_test.py:510` (last code line 1406; next function `post_reject_connection` at `:1409`), calls at `:1587-1589` in `main` (`:1562`), port call at `:1564` (in `main`), `scripts\service_guard.py:951-1127` (`_safe_text` `:951`, `_safe_format_exc` `:962`, `_guarded_plain_text` `:976`, `_finish_guarded_fail` `:993` to `run_guarded` `:1124`), vault write `scripts\phase2_vault_check.py:447,454` (`sg.write_log`) and `:1138` (`sg.run_guarded` call) (see `27-fix-pass11.md` item 8).

## Files changed

- Code: `scripts/service_guard.py`, `scripts/jspace_service.py`, `scripts/phase2_vault_check.py`, `scripts/graph_service.py`, `scripts/memory_service.py`, `scripts/website_service.py`.
- Tests/helpers: `scripts/phase9_service_guard_test.py` (12 new checks; 62 -> 74), `scripts/phase8_smoke.py`, `scripts/phase9_stop_ownership_test.py`, `scripts/phase9_jspace_fix_check.py`.
- Docs: `GamePlan\23-fix-pass9.md`, `GamePlan\README.md`, `GamePlan\25-fix-pass10.md` (new), the round-10 reports (committed as written).
- Vault: `Start Here.md`, `Index.md`, `20 Server and engine\Server and Ports.md`, `30 Memory\Memory Overview.md`, `40 J-Space\J-Space.md`, `50 Graph\Graph and Graph RAG.md`, `80 Work on the project\Decisions\Decision - Paths and Setup.md`, `80 Work on the project\Logs\Phase 9 - Log.md` (section 29).

## Backup

`scripts\backup.py --label "fix pass 10 before edits"` exited 1: `backups\slot1\2026-12-21 already exists` (every rotation slot held today's date). Manual verified copy: `backups\slot1\2026-12-21-pass10` (slot1 is the oldest slot; the main backup was not touched): 168 files / 2,957,880 bytes (vault 42 / 1,313,073; scripts 95 / 1,479,464; config 26 / 68,257; website 4 / 94,830; `backups-README.md` 2,256), trees matched. Backups total 42,921,316 -> 45,879,196 bytes, under the 400 GB cap in `scripts\backup.py`. Log `logs\fix-pass10-backup.txt` PASS.

## Fresh checks (one at a time, `python -B` from `the project root`)

| Suite | Result | Log |
| --- | --- | --- |
| Service guard | **PASS 74/74** (was 62) | `logs\phase9-service-guard-test.json`, console `logs\fix-pass10-phase9_service_guard_test.out` |
| Graph tools | **PASS 20/20** | `logs\phase9-graph-tools-test.json`, console `logs\fix-pass10-phase9_graph_tools_test.out` |
| Memory tools | **PASS 68/68** | `logs\phase9-memory-tools-test.json`, console `logs\fix-pass10-phase9_memory_tools_test.out` |
| Config validate | **PASS 79/79** | `logs\phase9-config-validate-test.json`, console `logs\fix-pass10-phase9_config_validate_test.out` |
| Paths web | **PASS 40/40** | `logs\phase9-paths-web-test.json`, console `logs\fix-pass10-phase9_paths_web_test.out` |
| Stop ownership | **PASS 28/28** | `logs\phase9-stop-ownership-test.json`, console `logs\fix-pass10-phase9_stop_ownership_test.out` |
| Phase 8 logic | **PASS 20/20** | `logs\phase8-logic-check.json`, console `logs\fix-pass10-phase8_logic_check.out` |
| Phase 8 smoke | **PASS 35/35** | `logs\phase8-smoke.json`, console `logs\fix-pass10-phase8_smoke.out` |
| Vault check | **PASS 7/7** (42 notes, 223 public files) | `logs\phase2-vault-check.json`, console `logs\fix-pass10-phase2_vault_check.out` |

`tools\llama-swap\v284\llama-swap.exe -config config\llama-swap.yaml -validate` exit 0: `config is valid: 7 model(s), 0 peer(s)`.

Broken copy: a scratch copy of the guard suite with `chunked_accepted_4kb_200` forced false exited 1, printed `RESULT: FAIL`, and kept `phase9-service-guard-test.fail-20261221-185921-5104.json` (under `logs`; that historical copy was removed by mistake in the fix pass 13 cleanup, see `31-fix-pass13.md`) with `failure_summary` (no `traceback` key); console `logs\fix-pass10-neg-guard.out`. The scratch copy was deleted.

## Round-11 notes (added in fix pass 11)

- Intermediate failed guard run: the fresh pass-10 guard run failed 2 of 74 checks (`jspace_requested_existed_before_prune`, `jspace_requested_pruned_not_reused`) and kept `phase9-service-guard-test.fail-20261221-190046-10640.json` (under `logs`; that historical copy was removed by mistake in the fix pass 13 cleanup, see `31-fix-pass13.md`); the passing run tabled above replaced it. Cause: same-second J-Space workspaces were ordered by a random id suffix. Fix pass 11 adds a monotonic `seq` counter to each workspace record (see `27-fix-pass11.md` item 2).
- Port-collision risk left open: `test_port_base` chose its base as `20000 + (pid % 700) * 40`, so two suite copies whose PIDs differed by a multiple of 700 (for example 1488 and 8488 both gave 23520) could share ports and talk to each other's services (two-copy proof 16/18, `logs\round11-b-iso-phase9_service-guard_test-a.out` and `logs\round11-b-iso-phase9_service-guard_test-b.out`). Fix pass 11 replaces this with an OS-assigned seed and an exclusive claim file; the two-copy proof is 18/18 (see `27-fix-pass11.md` item 1).

## Left open

- Test-port probe/start window kept by design; reason written once in `service_guard.test_port_base`. The PID-collision part of this risk is closed in fix pass 11 (see above).
- A hard kill between the J-Space move to `.trash` and the save still has no startup sweep.
- Round 4: N1, N7, N8, N18, "N14 PARTLY", "N17 PARTLY". Round 2: W3. Round 8 tests NOTE 3 history.
- Live/GPU/browser checks (not run in this pass by rule) and owner decisions (revenue cap, two model-licence TODOs, CUDA EULA terms, upstream copyright string, publish target, fresh-start proof and licence sign-off).

## Git

Pass commit: `88bd28f5da3cc6bc38243b08603c50d064962c70` (this report, the round-10 reports, code, tests, docs and vault; 24 files, 1,075 insertions, 85 deletions). This record commit records that hash in the report and in [[Phase 9 - Log]] section 29. Author `MrBubba <mrbubba@localhost>`; nothing pushed; no remote.

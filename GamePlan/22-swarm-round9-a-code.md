# 22. Swarm audit round 9: code (2026-12-21)

Read-only audit of `the project root` at HEAD `d228135` (fix pass 8 commits `568f88c` and `d228135`; fix pass 7 commits `8247856` and `aa82414`; tree clean except the untracked round-9 reports, no remote, nothing pushed). No GPU work, no model load, no stack start. The only project file written by this audit is this report. The only checks run were the read-only vault check and `llama-swap -validate`.

**Model and counts.** DeepSeek V4.1 Flash is my model. Any older model label in older reports is wrong, and this audit works on these numbers. Round-8 suite counts before pass 8 were guard 48, stop 28, smoke 35; after pass 8 guard is 49 (stop 28 and smoke 35 are unchanged). Older reports with 43/26/34 are round-7 history.

**Verdict: CLEAN: 0 FAIL / 3 WARN / 7 NOTE (new).**
All four pass-8 changes are present in code and the helpers work on the ordinary paths. Two claims have residual holes: the J-Space plan is all-or-nothing for the age check, but a locked victim in an over-cap prune can still leave a partial delete and a vanished file gives a spurious 409 (WARN 1); the `.fail` copy plus traceback still skips `SystemExit` from real config loaders in config, logic and paths, an import-time port-base failure, and a persistent log-write failure (WARN 2). The vault drift floors and the 10% drop rule work as specified, but they can fail a correct smaller vault (WARN 3). The `.fail` name rule holds, with one same-process edge (NOTE 1). Round-8 code WARN 3 and NOTE 1, 3 and 4 are CLOSED; NOTE 2 and 5 stay OPEN. Round-7 code W1 and N1 to N3 are CLOSED (N3 in code only); N4 stays PARTLY.

Live DB hashes before and after (17:13 and 17:20, identical; the vault check and the validator do not touch them): `memory\memory.db` 434,176 B sha256 `6356f90ec758a688c2517d890c98c5faeead7e5a677e60c8c5d04613f1451eac`; `graph\graph.db` 40,960 B sha256 `03143c7154ba9a0fa6210d63bd706bcedb0fe2a8f14fab453d6662215347fdc3`; no `-wal` or `-shm` file; no listener on 8080-8089; no Python or llama process after the checks.

This audit did not run the nine suites. A parallel round-9 audit was running them during this pass (its `tmp\` folders and Python processes were visible at 17:13, and the shared JSON logs were rewritten at 17:15 and 17:16), so every claim below is shown in code and in the retained fix pass 8 console copies, the negative fail copies and the drift test copy. I read every cited line and log in this pass.

## 1. Pass 8 claims checked against the tree

| # | Claim in `21-fix-pass8.md` and this task | State | Evidence (file:line) |
| --- | --- | --- | --- |
| 1 | `jspace_open` plans the full prune, age-checks every file it must remove, raises 409 before deleting anything, and no partial-delete path is left when a file vanishes mid-plan or is locked | **Verified in part** (new WARN 1) | Planning and age check: `scripts\jspace_service.py:243-261` `_sorted_workspaces()`; `:318-320` `need = len(files) - keep + 1` (0 below the cap); `:321-329` every victim is age-checked before any `unlink`, and a fresh one raises `WorkspaceCapBusy` at `:324-328` with "nothing was pruned"; `:330-338` unlink loop, which catches only `FileNotFoundError` (`:333-334`); `:582-583` maps `WorkspaceCapBusy` to 409; `:586-588` generic 500. Guard check: `scripts\phase9_service_guard_test.py:266-279` `jspace_overcap_refusal_deletes_nothing` (cap 1, one idle file plus the fresh workspace: 409, both files stay). Retained proof: `logs\fix-pass8-neg-guard.out` (49 checks, only `jspace_overcap_refusal_deletes_nothing: False`), `logs\fix-pass8-neg-guard.fail-20261221-165551-2792.json` (`pass: false`, 49 checks, traceback text names the check), `logs\fix-pass8-neg-guard-rerun.out` (`RESULT: PASS`). Fix pass 8 console `logs\fix-pass8-phase9_service_guard_test.out`: 49 True, 0 False. Gap: WARN 1 (locked victim in an over-cap prune; vanished file gives a spurious 409). (removed in the fix pass 14 log cleanup; the file no longer exists; see `logs\fix-pass14-cleanup.txt`; fix pass 15 could not restore it because backups copy only vault, scripts, config and website, not logs) |
| 2 | New helpers `check_failure_traceback`, `fail_traceback`, `run_guarded`, and stop, config, logic, graph, paths, smoke and vault keep a `.fail` copy plus a traceback on every failure path | **Verified in part** (new WARN 2; NOTE 2, 3) | Helpers: `scripts\service_guard.py:297-313` `check_failure_traceback`, `:316-320` `fail_traceback`, `:323-348` `run_guarded` (catches `Exception`, stores `error` and `traceback.format_exc()`, writes the JSON and a `.fail` copy for each path at `:330-347`, loop at `:337-341`, prints `FAILED_RUN_LOG`, returns 1; `SystemExit` is re-raised at `:327-328`). Stop: `phase9_stop_ownership_test.py:63-73,371`. Config: `phase9_config_validate_test.py:58-68,432`. Logic: `phase8_logic_check.py:30-50,167`. Graph: `phase9_graph_tools_test.py:163-165,181-182,195`. Paths: `phase9_paths_web_test.py:423-425,445-446,459`. Smoke: `phase8_smoke.py:278-280,297-303,311`. Vault: `phase2_vault_check.py:248-251,254-256,273,306`. Guard: `phase9_service_guard_test.py:319,358-359,372`. Memory: `phase9_memory_tools_test.py:386,414-415,428`. All nine call `sys.exit(sg.run_guarded(main, ...))`; every handled exception stores `traceback.format_exc()`, and every check-only failure stores `fail_traceback(res)` before `write_out(..., failed=not pass)`. Retained proof: `logs\fix-pass8-drift-test.out` shows `sg.run_guarded` with a deliberate `ValueError` (exit 1, fail copy, real `Traceback (most recent call last)`), and each drift trip kept a `.fail` copy with a traceback. Gap: WARN 2 (`SystemExit` and log-write failure skip the copy). |
| 3 | Vault drift floors are 40 notes, 190 public files, 1,400 refs, with a 10% drop fail, and a legitimately small but correct vault cannot trip them falsely | **Mechanism verified; second property false** (new WARN 3) | `scripts\phase2_vault_check.py:41-44` `MIN_VAULT_NOTES = 40`, `MIN_PUBLIC_FILES = 190`, `MIN_LOG_REFS = 1400`, `MAX_DROP_SHARE = 0.10`; previous totals read from `logs\phase2-vault-check.json` at `:127-132`; floor and drop loop at `:198-221`; folded into `vault_notes_found`, `vault_log_refs_exist`, `public_files_scanned` at `:236-240` (7 checks stay); details `drift_floors`, `max_drop_share`, `previous_totals`, `drift_messages` at `:222-234`; `DRIFT FAIL` print at `:280-281`. Retained proof: `logs\fix-pass8-drift-test.out` (raised floor 50: exit 1, `vault notes count 42 is below the drift floor 50`, one fail copy, traceback; fake previous run 100/400/3000: exit 1, all three checks false with `DRIFT FAIL` messages, one fail copy). Fix pass 8 console `logs\fix-pass8-phase2_vault_check.out`: PASS, 42 notes, 214 public files, 1,504 refs; final pass-8 run after its report: 215 public files, 1,519 refs (recorded in `21-fix-pass8.md` section 4). Gap: WARN 3 (floors are absolute and near the current counts). |
| 4 | The `.fail` file name is unique per run, and a passing rerun does not overwrite or delete an earlier `.fail` | **Verified** (new NOTE 1) | `scripts\service_guard.py:269-294` `write_log`: temp name `<name>.<pid>.tmp`, `os.replace` with 50 retries (`:281-288`), and only when `failed=True` a copy `<stem>.fail-<YYYYmmdd-HHMMSS>-<pid><suffix>` (`:289-293`). A passing rerun replaces only the main path and never touches existing `.fail` files; a search of `scripts\*.py` finds no delete or glob-clean of `.fail` files. Retained: `logs\fix-pass8-neg-guard.fail-20261221-165551-2792.json` is kept after the 16:56 passing rerun (`logs\fix-pass8-neg-guard-rerun.out` `RESULT: PASS`, `logs\fix-pass8-neg-guard.json` pass true, 49 checks); `logs\phase9-service-guard-test.fail-20261221-144025-6112.json` and `logs\phase9-stop-ownership-test.fail-20261221-143042-11772.json` remain. Edge: NOTE 1. (removed in the fix pass 14 log cleanup; the file no longer exists; see `logs\fix-pass14-cleanup.txt`; fix pass 15 could not restore it because backups copy only vault, scripts, config and website, not logs) |

## 2. Other pass-8 record entries

- **Backup:** `logs\fix-pass8-backup.txt` ends `RESULT: PASS`, destination `backups\slot1\2026-12-21-pass8`, 195 files / 3,724,355 bytes, total 35,430,296 to 39,154,651 bytes. Matches `21-fix-pass8.md` and the 400 GB cap in `scripts\backup.py`.
- **Counts:** the nine `logs\fix-pass8-*.out` console copies recount as guard 49/49, graph 20/20, memory 68/68, config 79/79, paths 40/40, stop 28/28, logic 20 true, smoke 35/35, vault PASS (42 notes), 346 true checks in total. Matches the record. The shared JSON logs are not cited here because the parallel round-9 audit is rewriting them.
- **Record rows 5 to 9 (docs):** the code-audit parts are checked: `19-fix-pass7.md:63` now records the 14:30 stop failure fail copy and the run order (isolation first, then the sequential pass); `19-fix-pass7.md:77,81` lists round-7 tests N4; `:30` row 10 is relabelled "Failed-run log (round-7 N2/N4)"; port-base refs at `:27` now match `phase9_service_guard_test.py:30`, `phase9_graph_tools_test.py:29`, `phase9_memory_tools_test.py:35`, `phase9_paths_web_test.py:32`. One leftover is in the Where column at `:20` (`phase6_common.py:21-22`, see NOTE 7). Vault-note and `.gitignore` edits are docs-only and outside this code audit.

## 3. Round-8 code items status

| Round-8 item | Status now | Evidence |
| --- | --- | --- |
| W1 over-cap partial prune and "nothing was pruned" wording | **CLOSED for the age-gate path; residual WARN 1** | Plan-then-delete at `jspace_service.py:318-338`; at-cap and over-cap age refusal delete nothing (`phase9_service_guard_test.py:150-166,247-279`). Locked victim and vanished file remain (WARN 1). |
| W2 `.fail` copy and traceback holes | **CLOSED for ordinary exceptions and check-only failures; residual WARN 2** | Helpers and suite wiring in section 1 row 2. `SystemExit` and persistent log-write failure remain (WARN 2). |
| W3 record left-open list missed round-7 tests N4 | **CLOSED** | `19-fix-pass7.md:77` adds round-7 tests N4; `:81` closing line reworded; `:30` row 10 relabelled. |
| NOTE 1 stale docstrings | **CLOSED** | `phase8_smoke.py:2-10` (per-run port, temp config/logs); `phase9_jspace_fix_check.py:2-14` (per-PID names, manual-only, no `.fail` copy). |
| NOTE 2 rejected bodies over 64 KB and chunked bodies | **OPEN** (NOTE 5) | `service_guard.py:223-248` unchanged; 413 path also leaves the body unread. |
| NOTE 3 record line-ref slips | **CLOSED** except one Where-column leftover (NOTE 7) | Port bases, `phase8_common.py:43-44`, `phase6_common.py:21-23` in prose, `phase2_vault_check.py:76-77` now match; `19-fix-pass7.md:20` Where column still says `:21-22`. |
| NOTE 4 earlier stop fail copy and run order | **CLOSED** | `19-fix-pass7.md:63`; fail copy `logs\phase9-stop-ownership-test.fail-20261221-143042-11772.json` exists. |
| NOTE 5 test-port race and single smoke poll | **OPEN** (NOTE 6) | `service_guard.py:251-266`; `phase8_smoke.py:33-40,94-98`. |

## 4. Round-7 and earlier items carried forward

| Item | Status | Real bug or by design | Evidence |
| --- | --- | --- | --- |
| Round-7 code W1 J-Space prune | **CLOSED** for the 409 guard; residual WARN 1 | Real bug in the locked over-cap edge; the normal path is correct | `jspace_service.py:318-338,582-583`; guard `phase9_service_guard_test.py:247-279`. |
| Round-7 code N1 `requested_workspace_existed` | **CLOSED** | By design now (flag before prune, pruned label never reused) | `jspace_service.py:305-311` flag; reply `:356-371` (`requested_workspace_existed`, `requested_workspace_pruned`, `pruned_workspaces`, `prune_idle_seconds`); guard checks `phase9_service_guard_test.py:244-252`. |
| Round-7 code N2 smoke port and log names | **CLOSED** | By design (per-run port, config, logs) | `phase8_smoke.py:2-10,27-40,79-98`; isolation pair ports 64465 and 64468 in `logs\fix-pass7-iso-smoke-a.out` and `-b.out`. |
| Round-7 code N3 J-Space fix-check port and names | **CLOSED in code**; helper still not run as a pair | By design (manual-only, per-PID files) | `phase9_jspace_fix_check.py:2-14,35-55,68-76,212-213`; plain `write_text`, no `.fail` copy by stated design. |
| Round-7 code N4 diagnostics | **PARTLY** (WARN 2, NOTE 5) | Real gap remains in the fail-copy/traceback coverage and the drain residual | `service_guard.py:223-248,297-351`; section 1 row 2. |
| Round-4 N1 router availability is config-only | **OPEN** | **By design** (documented; no HTTP probe by contract) | `router.py:40-44,67-71,97-101` docstrings; `:148-150` the three service dicts are built once at import. |
| Round-4 N7 `memory_delete` leaves rows; `memory_update` does not refresh summaries or entities | **OPEN** | **Real bug/gap**; recall parity needs the real embed model | `memory_service.py:1210-1255` `update_fact` (fact text/tags, chunk text/embedding, graph node label; no summary refresh, no entity re-extract); `:1258-1280` `delete_fact` (graph nodes/edges, chunks, fact row; `raw`, `episodes`, `summaries`, `entities`, `searches` rows stay). |
| Round-4 N8 memory search reads all chunks; no retention or prune | **OPEN** | **Real scalability gap / owner design choice** | `memory_service.py:942` `search`; `:966-970` selects every chunk joined to facts with `ORDER BY c.id` before scoring; no prune or retention path. |
| Round-4 N18 old Phase 3 to 6 scripts keep folder and model literals | **OPEN** | **Real cleanup gap, low**; not in the Start/Stop path | `phase2_common.py:22-29`; `phase6_common.py:21-23` (`SERVICE_PORT = 8087`, `MEMORY_URL` on 8084). |
| Round-4 N9 WAL read-only handling | **CLOSED** | By design (immutable read-only form) | `phase9_clean_stop_part2a.py:139-140`, `part2b.py:158-159,181`, `mem_end.py:151-152`, `jspace_fix.py:172-173,194`, `part3.py:155-156,177`, `phase9_graph.py:88`, `phase8_clean_stop.py:112-113,137-138`; static checks `phase9_stop_ownership_test.py:315,326`. |
| Round-4 N14 vault check skips unknown suffixes and scans line by line | **PARTLY** | **By design / documented limitation** | `phase2_vault_check.py:76-77` `TEXT_EXT`; `:86-87` `strip_quoted`; `:90-119` `iter_public_files`; `:189-196` line-by-line loop. |
| Round-4 N17 commit attribution mismatch (historical) | **PARTLY** | **By design / history** (old record not rewritten) | `git log` authors and committers are only `MrBubba <mrbubba@localhost>`. |
| Round-8 tests NOTE 3 counts are round-7 history | **As written** | History | `18-swarm-round7-b-tests.md:15,20,22` holds 43/43, 26/26, 34/34. |

## 5. Findings

### WARN

#### W1. WARN: A locked victim in an over-cap J-Space prune still allows a partial delete, and a vanished file gives a spurious 409

- **Where:** `scripts\jspace_service.py:318-338` (plan at `:319-329`, unlink loop at `:330-338`, only `FileNotFoundError` caught at `:333-334`, generic 500 handler at `:586-588`); `_workspace_age_seconds` at `:268-286` returns `0.0` when the file cannot be read or stat'ed (`:285-286`); `_save` at `:234-238`, called at `:347`; guard check `scripts\phase9_service_guard_test.py:266-279`.
- **Why it matters:** At the normal cap `need` is 1, so a locked file raises `PermissionError` before any delete and the request fails with 500 (no delete, but not 409). When the folder is already over the cap (`need` 2 or more, for example `max_workspaces` was lowered while files existed), the loop can unlink the first idle victims and then hit a file another process holds open. On Windows that `unlink` raises `PermissionError`, which is not caught, so the earlier files stay deleted, the reply is a 500, and the `pruned_workspaces` list never reaches the caller. This is the partial-delete path the task asked to rule out for a locked file. Separately, if a file disappears between `_sorted_workspaces()` and the age check, `_workspace_age_seconds` returns 0.0; with the default 300 s grace `0.0 < 300` raises 409 "still in use" for a file that no longer exists (nothing is deleted; with grace 0 the missing file is skipped). After all planned unlinks succeed, `self._save(rec, path)` (`jspace_service.py:234-238`, called at `:347`) can still raise (disk full or a blocked temp file), so the victims stay deleted, the reply is a 500 and `pruned_workspaces` is lost. The guard suite has no check for an over-cap all-idle prune, a locked victim, a vanished file or a failed `_save`.
- **Smallest real fix:** In `_workspace_age_seconds`, treat a file whose `stat` fails as gone (`None`) and skip it in the plan instead of age 0.0. In the unlink loop, catch `OSError`/`PermissionError`: do not raise after deleting part of the plan; either rename all victims to temporary names first and restore on error, or stop and return 409 with the ids already pruned in the message. If `_save` can fail after unlinks, prepare the new workspace file before the unlinks or restore/report the pruned ids on error. Add one guard check with `max_workspaces=1` and two idle files where the second is open (locked) and assert both stay.

#### W2. WARN: The `.fail` copy and traceback are still skipped on `SystemExit` from real config loaders, on an import-time port-base failure, and on a persistent log-write failure

- **Where:** `scripts\service_guard.py:323-348` `run_guarded` re-raises `SystemExit` at `:327-328` and calls `write_log` at `:339-341` without its own try; `write_log` at `:269-294` raises after 50 failed replaces (`:281-288`) before the `.fail` copy is written (`:289-293`). Suites that load the real configs without catching `SystemExit`: `scripts\phase9_config_validate_test.py:152,192,214,245,248,251,350,398` (`sc.load_*`, `ws.load_prompts()`, `bp.load_paths()` raise `SystemExit`; `main` catches only `Exception` at `:60`); `scripts\phase8_logic_check.py:59,156` (`WebsiteService`, `load_website`; `except Exception` at `:32`); `scripts\phase9_paths_web_test.py:114-120,422` (`WebsiteService` inside `add_unload_confirm_checks`, called at `:422`; `except Exception` at `:423`). Import-time `sg.test_port_base` in `scripts\phase9_service_guard_test.py:30`, `phase9_graph_tools_test.py:29`, `phase9_memory_tools_test.py:35`, `phase9_paths_web_test.py:32` raises `SystemExit` (`service_guard.py:266`) before `run_guarded` is reached. Vault write-error block: `scripts\phase2_vault_check.py:257-276` catches the write error and sets `pass` false without a copy or traceback.
- **Why it matters:** `SystemExit` is not an `Exception`. If the owner edits a real config badly (the exact case the config suite exists to report), `sc.load_memory` or `sc.load_website` raises `SystemExit`, the suite exits with no `.fail` copy, no `traceback`, and the shared JSON still holds the previous run. Logic and paths stop the same way when `WebsiteService` rejects the live config or prompts file. The port-base `SystemExit` at import also exits before any log write. Separately, if the shared log target cannot be replaced (a locked target or read-only file after about 9 s of retries), `write_log` raises before writing the `.fail` copy; `run_guarded` retries `write_log` in a loop with no try, so a failure on the first path aborts the rest (logic and smoke pass two paths) and escapes the handler; in the vault the write error is caught and reported as FAIL but no copy is written. Tests cover only `Exception` and check failures (`logs\fix-pass8-drift-test.out`), not these paths.
- **Smallest real fix:** In `run_guarded`, catch `SystemExit` with a non-zero/non-None code, record it as `error` with a traceback and write the fail copy (return the code); move `test_port_base` calls into `main()` or guard them; wrap each `write_log` call in `run_guarded` with try/except and, when the replace fails, write a timestamped `.fail` copy with a direct `write_text` (no replace); add the same direct copy attempt to the vault write-error block.

#### W3. WARN: The absolute vault drift floors can fail a correct but smaller vault

- **Where:** `scripts\phase2_vault_check.py:41-44` (floors 40 notes, 190 public files, 1,400 log refs, `MAX_DROP_SHARE = 0.10`); previous totals from the mutable shared log at `:127-132`; floor and drop loop at `:198-221`; folded into the three count checks at `:236-240`; `DRIFT FAIL` print at `:280-281`.
- **Why it matters:** At fix pass 8 the vault has 42 notes, 215 public files and 1,519 log refs (`logs\fix-pass8-phase2_vault_check.out` and `21-fix-pass8.md` section 4; the 17:20 run before this report had 42 notes, 216 public files and 1,519 refs). Headroom is 2 notes, 25 public files and 119 refs. Removing 3 obsolete notes in a correct cleanup is a 7.1% drop, inside the 10% limit, yet it still trips the 40-note floor. Any correct vault smaller than the floors (a fresh or trimmed vault, or a public package without the GamePlan reports: 215 minus the 39 GamePlan files is 176, below 190) fails. An intentional cleanup that removes more than 10% of notes, public files or log refs fails the drop check, and there is no override, no baseline reset and no per-tree floor. The baseline is read from `logs\phase2-vault-check.json`, which every run rewrites, so a partial or concurrent run can move it. The task's "a legitimately small but correct vault cannot trip them falsely" is therefore not true as written.
- **Smallest real fix:** Make the floors and baseline a tracked, owner-updatable policy (for example a small config or a documented command that records the new baseline after an intentional reduction), or add an explicit override for planned shrink, and say in the docstring that the floors are for this project's full vault. Keep the 10% rule.

### NOTE

#### N1. NOTE: `.fail` names are unique per run, with one same-process, same-second edge

- **Where:** `scripts\service_guard.py:289-293`.
- **Why it matters:** Two different runs have different PIDs or a later timestamp, and a passing rerun never touches an earlier `.fail` (verified; see section 1 row 4). If the same process writes a failed copy for the same path twice within one second, the name is identical and the second write overwrites the first. That is only reachable through the `run_guarded` double-write path or a second failed write in the same run.
- **Smallest real fix:** Add a random suffix or a counter to the copy name.

#### N2. NOTE: The check-only "traceback" is a synthetic summary, not a Python traceback

- **Where:** `scripts\service_guard.py:297-313` (`check_failure_traceback`).
- **Why it matters:** For a check-only failure, `res["traceback"]` holds lines such as `File "checks", line 1, in <check>` and `<check>: FAILED`. The header says no Python exception was raised, so it is honest, but "every failed run stores a traceback" should be read as "a real traceback for exceptions, a failed-check summary otherwise". A tool that parses the `traceback` key as a stack trace would get misleading file and line data (see `logs\fix-pass8-neg-guard.fail-20261221-165551-2792.json`). (removed in the fix pass 14 log cleanup; the file no longer exists; see `logs\fix-pass14-cleanup.txt`; fix pass 15 could not restore it because backups copy only vault, scripts, config and website, not logs)
- **Smallest real fix:** Store the summary under a separate key such as `failed_checks_text` and keep `traceback` for real stack traces, or use a header that does not start with `Traceback`.

#### N3. NOTE: `run_guarded` writes the JSON text into `.txt` outputs

- **Where:** `scripts\service_guard.py:337-341`; callers `scripts\phase8_logic_check.py:167` and `scripts\phase8_smoke.py:311` pass `[OUT_TXT, OUT_JSON]`.
- **Why it matters:** On an uncaught exception, both files get the JSON body, so `logs\phase8-logic-check.txt` and `logs\phase8-smoke.txt` lose their human-readable format in that path. This is a new path introduced by pass 8.
- **Smallest real fix:** Let `run_guarded` accept a text formatter per path, or write the text form to the `.txt` path and the JSON to the `.json` path.

#### N4. NOTE: `_oldest_workspace` is now unused

- **Where:** `scripts\jspace_service.py:263-266`; only `_sorted_workspaces` is called (`:319`).
- **Why it matters:** Dead code after pass 8; harmless but two sorting helpers can drift.
- **Smallest real fix:** Remove `_oldest_workspace` or keep it only if another caller needs it.

#### N5. NOTE: Rejected POST bodies over 64 KB, chunked bodies and 413 bodies are still not drained

- **Where:** `scripts\service_guard.py:223-248` `drain_body` reads `min(Content-Length, 65536)` and returns 0 when there is no `Content-Length`; `read_json_object` raises `BodyTooLarge` at `:362-363` before reading the body. Call sites of `drain_body`: `jspace_service.py:540,545,549`; `memory_service.py:1382,1387,1391`; `graph_service.py:965,970,974`; `website_service.py:1158,1162,1166`; 413 reply example `jspace_service.py:578-579`.
- **Why it matters:** The round-7 claim was "drained up to 64 KB" and that is true; the residual is a real low-priority bug: a rejected POST with a body over 64 KB (up to the 2,000,000 byte cap) or a `Transfer-Encoding: chunked` body leaves unread bytes, and the 413 path leaves the whole body unread, so the Windows abort/reset risk can still occur. The stress check still sends 8 KB bodies only (`phase9_service_guard_test.py:280-313`).
- **Smallest real fix:** Drain up to `MAX_BODY_BYTES` in the rejection path (and handle chunked bodies or close the socket deliberately), and add a 256 KB bad-Origin probe plus a chunked probe to the guard stress check. Low priority.

#### N6. NOTE: The test-port probe race and the single smoke liveness poll remain

- **Where:** `scripts\service_guard.py:251-266` `test_port_base` probes then returns a base that is bound later; `scripts\phase8_smoke.py:33-40` `pick_free_port` binds port 0, closes, then starts the service; `:94-98` one `svc.proc.poll()` check right after start; `scripts\phase9_jspace_fix_check.py:47-55` the same bind-then-start pattern.
- **Why it matters:** Very low chance; a foreign listener that takes the port in the window could answer the health check. The smoke check `website_owned_process_alive` (one poll) and the later `service == bubba-website` and `port` checks make a false PASS narrow. Known residual, unchanged.
- **Smallest real fix (optional):** Poll the smoke child again shortly after the health check (or check `proc.poll()` after a short sleep) before accepting the start.

#### N7. NOTE: One record line-ref leftover

- **Where:** `GamePlan\19-fix-pass7.md:20` Where column still says `phase6_common.py:21-22`; the file's literals are at `scripts\phase6_common.py:21-23` (`SERVICE_PORT = 8087`, `SERVICE_URL`, `MEMORY_URL`). The prose in the same row already says `:21-23`. `21-fix-pass8.md` row 1 cites `jspace_service.py:243-267`; `_oldest_workspace` ends at 266.
- **Why it matters:** Tiny drift only; every fix exists at the cited or adjacent lines.
- **Smallest real fix:** Update the Where column when the record is next touched.

## 6. Suites and live state

- **Suites run by this audit:** none. The nine suites were being run by a parallel round-9 audit during this pass (`tmp\` folders and Python processes at 17:13; shared JSON logs rewritten at 17:15 and 17:16). Evidence for the claims is the retained fix pass 8 console copies, the negative fail copies and the drift test copy, all read in this pass.
- **Read-only checks run by this audit:** (1) `python -B scripts/phase2_vault_check.py` at 17:20:44: exit 0, `RESULT: PASS`, 7/7, 42 vault notes (1,293,178 bytes), backup bytes 39,154,651, 216 public files scanned at that time (the docs sibling report existed), 0 unresolved wikilinks, 1,519 log refs checked and 0 missing, 0 forbidden name hits, 0 drive-restriction hits, floors 40/190/1400 with a 10% drop limit. The final run after this report was written scanned 218 public files (both sibling round-9 reports existed then); the count is in section 8. (2) `tools\llama-swap\v284\llama-swap.exe -config config\llama-swap.yaml -validate`: exit 0, `config is valid: 7 model(s), 0 peer(s)`.
- **Live DBs:** hashes identical before (17:13) and after (17:20), listed at the top; no sidecar files.
- **Ports and processes:** no listener on 8080-8089 at the start or the end of this pass; no Python or llama process at 17:20:44; this audit started no long-running process.
- **Git:** HEAD `d228135`, no remote, only `MrBubba <mrbubba@localhost>` authors and committers. Untracked in `GamePlan\`: the two sibling round-9 reports (`22-swarm-round9-b-tests.md` at 17:23 and `22-swarm-round9-c-docs.md` at 17:16) and this report; nothing else. No project file other than this report was written by this audit.

## 7. Still open, and what needs a GPU, the live stack or the owner

**Open code and record items:**

- **WARN 1** J-Space locked-victim partial delete in an over-cap prune and spurious 409 when a file vanishes mid-plan: real bug, edge case (over-cap plus an external lock).
- **WARN 2** `.fail` copy and traceback skipped on `SystemExit` from real config loaders, import-time port-base failure and persistent log-write failure: real gap in the claim.
- **WARN 3** vault drift floors can fail a correct smaller vault and have no override or baseline reset: real false-fail risk; a policy choice.
- **NOTE 5** rejected POST bodies over 64 KB, chunked bodies and 413 bodies not drained: real bug, low priority.
- **NOTE 6** test-port probe race and single smoke liveness poll: real race, low probability.
- **Round-4 N1** router availability is config-only: by design.
- **Round-4 N7** `memory_delete` leaves rows and `memory_update` does not refresh summaries or re-extract entities: real bug/gap; needs the real embed model for parity.
- **Round-4 N8** memory search reads all chunks and has no retention or prune policy: real gap; an owner/design choice that needs real-model recall reruns.
- **Round-4 N18** old Phase 3 to 6 helper scripts keep folder and model literals: real cleanup gap, low; not in the Start/Stop path.
- **Round-4 N14 PARTLY** vault check skips unknown suffixes and scans line by line: documented design limitation.
- **Round-4 N17 PARTLY** old pass record is history and is not rewritten: by design.
- **Round-7 code N4 PARTLY** diagnostics: drain and stress check are done; WARN 2 lists what is left.
- **Round-8 tests NOTE 3** older counts are history: stays as written.
- **`phase9_jspace_fix_check.py`** still not executed as a pair; manual-only helper, per-PID files, no `.fail` copy by stated design.

**Needs a GPU or a real model:** real model loads, GPU and RAM budgets and benchmarks; real-embed memory edit/delete/search parity and recall (round-4 N7 and N8); model-driven graph and J-Space tool calls; Ornith edge prompt live rerun; optional 261k J-Space task; graph capacity.

**Needs the live stack or a browser:** the real 6-step fresh start (END GOAL F2/F3); live launchers and the Stop path; crash/restart and interrupted writes; live error paths and concurrency; RAM soak; browser six-tab and Folders checks; live website flows; a real pair run of `phase9_jspace_fix_check.py`.

**Needs the owner:** revenue cap; embedding/reranker attribution wording; Ornith Qwen3.5 and Gemma 4 notices; NVIDIA CUDA EULA terms; upstream `llama-connect.exe` copyright string; publish target and handles; fresh-start proof and licence sign-off; vault floor and baseline policy (WARN 3).

## 8. What I wrote and what I could not verify

**What I wrote:** this report, `GamePlan\22-swarm-round9-a-code.md`, is the only project file written by this audit. No source, config, script, data file, vault note or past report was edited. No model was loaded, no stack was started, no GPU work was done, and no suite or helper was run. The vault check rewrote the ignored log `logs\phase2-vault-check.json` as usual.

**What I could not verify without a GPU, the live stack or the owner:** any real model load, llama-swap request, GPU or RAM budget and benchmark; real-embed memory edit/delete/search parity and recall (round-4 N7 and N8); live stack start and stop, launchers and crash/restart; live error paths and concurrency; the browser checks; the Ornith edge prompt; graph capacity; the owner decisions listed in section 7; and the locked-file over-cap J-Space path and the `SystemExit` config path above, which are shown from the code and not run here (the nine suites were run by the parallel round-9 audit, not by this one).

**Final vault check after this report was written** (`python -B scripts/phase2_vault_check.py`, run from `the project root`): exit 0, `RESULT: PASS`, 7/7; 42 vault notes; 218 public files scanned (includes this report and both sibling round-9 reports present at that moment); 0 unresolved wikilinks; 1,519 log refs checked, 0 missing; 0 forbidden name hits; 0 drive-restriction hits; floors 40/190/1400 with a 10% drop limit. It rewrote `logs\phase2-vault-check.json`.

The report is `GamePlan\22-swarm-round9-a-code.md`.

# 28. Swarm audit round 12 - docs and vault (read-only)

Audited: fix pass 11 (`GamePlan/27-fix-pass11.md`), pass commit `923089b7`, follow-up commit `06a1769a`, record commit `c38672af` (HEAD `c38672aff0e49b028c199004cda857cf096e741a`). Work folder `the project root`.
Read-only audit: no project file was changed except this report. No model was loaded, no stack was started, no GPU work was done. No path outside the project was read; none of the blocked external folders was touched. Git at start: branch `main`, HEAD `c38672af`, tree clean, 374 tracked files; no remote, nothing pushed. All commits are by `MrBubba <mrbubba@localhost>`.
Line numbers are current at audit time (machine clock 2026-12-22). A report is data; the file, the code and the logs win.

## Verdict

**NOT CLEAN: FAIL 0 / WARN 2 / NOTE 3.**

- Ten of the twelve pass-11 items are true in the files, code and logs. Item 4 has stale line numbers for the four `Connection: close` header sends (WARN 1). Item 8 is only partly true: `23-fix-pass9.md:14` still cites a wrong `service_guard.py` range, `:20` still cites a stale `service_guard.py` range, and `25-fix-pass10.md:18` and `Phase 9 - Log.md:1468` repeat the wrong range (WARN 2).
- Code and tests are right: the four services do send `Connection: close` and do linger on the 400; all nine suite logs are `pass: true` with 0 false checks, 378 true checks in total.
- Fresh vault check: `RESULT: PASS`, exit 0, 7/7; 42 notes, 227 public files before this report, 1,613 log refs, 0 missing, 0 unresolved wikilinks, 0 forbidden-name hits, 0 drive-rule hits. `llama-swap -validate`: exit 0, `config is valid: 7 model(s), 0 peer(s)`.
- The vault is current: "fix passes 1 to 11" and "current counts ... section 30" are fixed everywhere the pass named; old figures that remain are labelled as history.
- NOTES: new pass-11 terms are not in `Words List` and several are not put in plain words (NOTE 1); the fresh vault check rewrites the shared log and this report moves the public count to 228 (NOTE 2); the GamePlan README has no separate loop-log row for pass 11, one shared row covers passes 1 to 11 (NOTE 3).

## 1. Pass-11 item checks

| # | Claim in `27-fix-pass11.md` | Evidence (current lines) | Result |
| --- | --- | --- | --- |
| 1 | Test ports collision-free: OS seed, claim file under `tmp/_test_port_claims`, reclaim lock, guard check, two-copy proof | `scripts/service_guard.py`: `_os_free_port` `:352`, `_pid_alive` `:359`, `_reclaim_stale_claim` `:386`, `_claim_test_base` `:427`, `_release_test_base` `:481`, `test_port_base` `:488`, `pick_free_port` `:545`. Guard check `test_port_base_collision_free` at `scripts/phase9_service_guard_test.py:499`. `logs/fix-pass11-isolation-summary.json`: `result` PASS, 18 of 18 copies, `left_reset_logs` []. During this audit a concurrent Python run (PIDs 11956/12036) created and released claim files under `tmp/_test_port_claims` and left none behind; `tmp/` is ignored and not public. | **PASS.** |
| 2 | J-Space same-second order: monotonic `seq` restored from disk, sort by `(updated_at, seq)`, guard check, 300-pair probe | `scripts/jspace_service.py`: `seq_counter` restore `:208-216`, `_sorted_workspaces` `:271` (reads `seq` at `:288`), new record field `:422-424`, `list_workspaces` `:521` (reads `seq` at `:529`). Guard check `jspace_tie_order_uses_seq` at `scripts/phase9_service_guard_test.py:373`. Probe `logs/fix-pass11-jspace-300-pairs.json` and old probe `logs/round11-b-jspace-tie.json` exist. | **PASS.** |
| 3 | `run_guarded` handlers never raise while formatting; `_safe_text`, `_safe_format_exc`, all handlers write the `.fail` copy, Ctrl+C exits 130 | `scripts/service_guard.py`: `_safe_text` `:633`, `_safe_format_exc` `:644`, `_guarded_plain_text` `:658`, `_finish_guarded_fail` `:673`, `run_guarded` `:713-763`. Guard check `run_guarded_unformattable_error_fail_copy` at `scripts/phase9_service_guard_test.py:550`. Probe `logs/fix-pass11-guarded.json` exists. | **PASS.** |
| 4 | Chunked edge cases; four services send `Connection: close`, close and linger after the incomplete-body 400; refs `jspace:590,609`, `graph:906,924`, `memory:1326,1346`, `website:1051,1068` | Code is right: `drain_body` `:235`, `close_after_reply` `:307`, `_read_chunked_json` `:765`, trailer loop `:802-816`, `read_json_object` `:846`; guard checks `chunked_oversize_header_fast_413` at `:1046` and `chunked_malformed_body_400_close` at `:1050`; probes `logs/fix-pass11-edges.json` exists. Actual `send_header("Connection", "close")` lines: `scripts/jspace_service.py:595`, `graph_service.py:911`, `memory_service.py:1331`, `website_service.py:1056`; the report cites `:590`, `:906`, `:1326`, `:1051`, which now hold the comment `# Fix pass 11: a 400 for an incomplete chunked body also closes.` The linger calls `:609`, `:924`, `:1346`, `:1068` are right. | **Code PASS; refs WARN 1.** |
| 5 | Vault check fails loudly on an unreadable previous run or a failed reset-log append; `.fail` copy, baseline kept, `--reset-baseline` recovers | `scripts/phase2_vault_check.py`: `main` `:149`, reset handling `:179-205`, reset-log append and rollback `:329-354`, kept totals `:357-377`, console `:399-403` (`BASELINE RESET LOG ERROR:`, `PREVIOUS RUN WARNING/ERROR`), write/fail copy `:380-391`, `FAILED_RUN_LOG:` `:431`. Guard checks `vault_reset_log_failure_fails_loud` at `:702` and `vault_corrupt_previous_fails_loud_and_reset_recovers` at `:734`. Probe `logs/fix-pass11-vault-probe.json` exists. | **PASS.** |
| 6 | Standing vault checks derive the live note count | `scripts/phase9_service_guard_test.py`: `live_notes = len(list(bp.VAULT.rglob("*.md")))` at `:608`; used at `:646-647`, `:667`, `:747`. | **PASS.** |
| 7 | Stale counts and section pointers now say fix passes 1 to 11 and point at section 30 | `Decision - Paths and Setup.md`: title `:1`, status `:3`, rows `:25`, `:83`, `:141`, pass-8 to pass-11 count rows `:142-145`, pass-11 heading `:156`. `Phase 9 - Log.md`: `:3`, `:812`, `:914`, `:1101`, `:1203`, `:1245` all say current counts in section 30 with section 29/28/27/26/25 labelled for older passes; section 30 starts at `:1455`. `Index.md`: `:23` (passes list ends 10 and 11), `:103` ("fix passes 1 to 11 done"), `:106` (adds fix pass 11). `Start Here.md`: `:3` (list includes 10 and 11), `:26`, `:49`, `:61`. `GamePlan\README.md`: `:21` lists `26-swarm-round11-*.md` and `27-fix-pass11.md`; `:70` says fix passes 1 to 11 done. | **PASS.** |
| 8 | Drifted line refs in `23-fix-pass9.md` rows 2 and 3 and the wrong pass-10 claim in `25-fix-pass10.md:18` fixed | `23-fix-pass9.md:14` now cites `phase9_service_guard_test.py:381-605,773-775` (def at `:381`, `guarded_unit_checks(checks)` call at `:774`), port calls `:756`, `phase9_graph_tools_test.py:67`, `phase9_memory_tools_test.py:104`, `phase9_paths_web_test.py:243` (all hold `test_port_base`), vault write `phase2_vault_check.py:383-390,431` (all right). But `scripts\service_guard.py:509-716` is wrong: `:509` is inside the `test_port_base` docstring and `:716` is inside the `run_guarded` docstring; `write_log` is `:556-607` and `run_guarded` is `:713-763`. `:15` cites `phase2_vault_check.py:13-40,60-70,149-205,270-377,383-390,431`; `60-70` misses `MAX_DROP_SHARE` at `:71`. `:20` still cites `scripts\service_guard.py:320-334`, now inside `close_after_reply`; the test-port reason is in the `test_port_base` docstring `:495-511`. `25-fix-pass10.md:18` and `Phase 9 - Log.md:1468` repeat `service_guard.py:509-716`. | **PARTLY PASS; WARN 2.** |
| 9 | Words List has "Baseline reset" and "Drift floor" with plain meanings | `vault\90 Reference\Terms\Words List.md:18` (Baseline reset) and `:19` (Drift floor); both give plain words and link [[Decision - Paths and Setup]]. | **PASS.** |
| 10 | Broken config-suite copy proof exists and `Phase 9 - Log.md:1445` names it | `vault\80 Work on the project\Logs\Phase 9 - Log.md:1445` now says the pass-10 run kept no log for that copy and that fix pass 11 re-ran the proof, naming exit 1, real traceback, `.fail` copy `logs\fix-pass11-neg-config-portbase.fail-20261221-201345-8968.json`, console `logs\fix-pass11-neg-config-portbase.out`, summary `logs\fix-pass11-neg-config-portbase.json` (all three files exist; the `.out` shows `SystemExit: [FAIL] no free test port base found near 65000`, `FAILED_RUN_LOG:` and `RESULT: FAIL`). | **PASS.** |
| 11 | `25-fix-pass10.md` Round-11 notes name the failed guard run and port-collision risk | `GamePlan\25-fix-pass10.md:49-53`; failed log `logs\phase9-service-guard-test.fail-20261221-190046-10640.json` and round-11 consoles `logs\round11-b-iso-phase9_service_guard_test-a.out`, `-b.out` exist. | **PASS.** (lost in the fix pass 13 log cleanup; the file no longer exists; see `GamePlan\31-fix-pass13.md:82` and `logs\fix-pass14-cleanup.txt`; fix pass 15 could not restore it because backups never copied logs) |
| 12 | Scratch cleanup and three round-11 reports committed; public files 226 before the pass-11 report and 227 after | `scripts\_r11_neg_guard.py` is absent; no `_p11*` or `_r11*` file exists in `scripts\`; `git show --stat 923089b7` lists the three `26-swarm-round11-*.md` reports as added. Fresh vault check before this report reads 227 public files (226 before `27-fix-pass11.md` + that report). | **PASS.** |

## 2. Findings

### FAIL

None.

### WARN 1 - `27-fix-pass11.md` item 4 gives stale line numbers for the four `Connection: close` header sends

- **Where:** `GamePlan\27-fix-pass11.md:11` (item 4) cites `jspace_service.py:590`, `graph_service.py:906`, `memory_service.py:1326`, `website_service.py:1051`.
- **What is there now:** each of those lines holds the comment `# Fix pass 11: a 400 for an incomplete chunked body also closes.` The `send_header("Connection", "close")` lines are `scripts/jspace_service.py:595`, `scripts/graph_service.py:911`, `scripts/memory_service.py:1331`, `scripts/website_service.py:1056` (5 lines later). The audit-follow-up commit `06a1769a` added lines above them and the report refs were not updated.
- **Which is wrong:** the report line numbers only. The four services are correct, and the linger lines `:609`, `:924`, `:1346`, `:1068` match.
- **Fix:** change the four numbers to 595, 911, 1331, 1056.

### WARN 2 - `23-fix-pass9.md:14` and `:20` still cite stale `service_guard.py` lines, and two other files repeat the wrong range

- **Where:** `GamePlan\23-fix-pass9.md:14` (`scripts\service_guard.py:509-716`), `:15` (`scripts\phase2_vault_check.py:13-40,60-70,...`), `:20` (`scripts\service_guard.py:320-334`); `GamePlan\25-fix-pass10.md:18` (item 11); `vault\80 Work on the project\Logs\Phase 9 - Log.md:1468`.
- **How proved:**
  - `scripts/service_guard.py:509` is inside the `test_port_base` docstring (`:495-511`); `:716` is the blank line inside the `run_guarded` docstring. `write_log` is `:556-607`, `check_failure_summary` `:608`, `fail_traceback` `:626`, `_finish_guarded_fail` `:673-710`, `run_guarded` `:713-763`. Row 2's code (SystemExit, locked target, plain text, unique names, vault write) lives at `:556-763`, so `509-716` starts at the wrong function and cuts off the `run_guarded` handlers.
  - `scripts/service_guard.py:320-334` is inside `close_after_reply` (flush, shutdown, linger loop). Row 8's test-port reason is the `test_port_base` docstring `:495-511` (function at `:488`).
  - `scripts/phase2_vault_check.py` has `MAX_DROP_SHARE = 0.10` at `:71`; the cited range `60-70` stops one line before it (floors at `:68-70`).
  - `phase9_service_guard_test.py:381-605,773-775` is a fair citation (`guarded_unit_checks` def `:381`, call at `:774`; the range includes the `jspace_atomic_unit_checks` call at `:773` and the `vault_reset_unit_checks` call at `:775`).
- **Which is wrong:** the four cited line ranges, not the code or the tests. Pass 11 item 8 says "rows 2 and 3 now cite the true current lines", so that claim is over-stated.
- **Fix:** `23-fix-pass9.md:14` -> `service_guard.py:556-763` (or `:488-763` if the port helper is included); `:15` -> `phase2_vault_check.py:13-40,60-71,149-205,266-377,383-390,431`; `:20` -> `service_guard.py:495-511`; then repeat the same numbers in `25-fix-pass10.md:18` and `Phase 9 - Log.md:1468`.

### NOTE 1 - Pass-11 terms are not in `Words List` and several are not put in plain words

- **Where:** `vault\Start Here.md:49`, `vault\20 Server and engine\Server and Ports.md:41`, `vault\30 Memory\Memory Overview.md:122`, `vault\50 Graph\Graph and Graph RAG.md:199`, `vault\80 Work on the project\Decisions\Decision - Paths and Setup.md:158`, `vault\40 J-Space\J-Space.md:284-286`, `vault\80 Work on the project\Logs\Phase 9 - Log.md:1460,1463,1490`.
- **What is used:** "exclusive claim file", "monotonic `seq` counter", "tie-breakers", "linger", "trailer section", "stale-claim reclaim". `Words List.md` has no entry for any of these (only "Baseline reset" `:18` and "Drift floor" `:19` were added by pass 11). `vault\Start Here.md:46` and the `Words List.md:3` rule say every technical word has a plain meaning in `Words List` or in the note that uses it.
- **Why it is a NOTE:** the notes explain the effect in context (for example "so two suite copies cannot collide", "gets 400 (not 200)"), so a reader can follow the result. The plain word for each is still missing. Add short `Words List` rows in a later docs pass.

### NOTE 2 - Fresh vault check rewrites the shared log; public count moves to 228 after this report

- **What was seen:** the fresh run by this audit gave `RESULT: PASS`, exit 0, 7/7; 42 notes; 227 public files; 1,613 log refs; and rewrote `logs/phase2-vault-check.json`. With this report added the public set becomes 228. The pass-11 figure "226 before this report and 227 after it" matches the logs and the fresh run.
- **Why it is only a NOTE:** `logs/` is ignored and mutable; the number is a live count, not a contradiction.

### NOTE 3 - No separate GamePlan README loop-log row for pass 11

- **What was seen:** `GamePlan\README.md:21` lists `26-swarm-round11-*.md` and `27-fix-pass11.md`, and the loop-log row `:70` says "fix passes 1 to 11 done". There is no row that names pass 11 alone; the one "build 0–9 + fixes" row covers all fix passes 1 to 11, the same pattern as passes 1 to 10.
- **Why it is only a NOTE:** the pass is recorded and the README stays 70 lines with six sections. Add a row only if the owner wants one row per fix pass.

## 3. Counts and stale figures

- **Current figures, checked against the logs:** 42 vault notes (`find vault -name '*.md'`), 227 public files before this report (fresh vault check), 1,613 log refs (fresh vault check, 0 missing), 378 true checks (81 + 20 + 68 + 79 + 40 + 28 + 20 + 35 = 371, plus 7 vault checks), section 30 at `Phase 9 - Log.md:1455`, fix passes 1 to 11.
- **Suite logs read now (`logs\*.json`, all `pass: true`, 0 false):** guard 81/81, graph 20/20, memory 68/68, config 79/79, paths web 40/40, stop 28/28, logic 20/20, smoke 35/35, vault 7/7. Matches `27-fix-pass11.md:36-44` and section 30 `:1476-1484`.
- **Old figures that stay and read as history:** `Phase 9 - Log.md:1201,1277,1316,1355,1389,1397,1434,1442,1444` (pass-4 to pass-10 counts, each under its dated section heading), `:1203`, `:1245` ("Counts at fix pass 6/7 ... current in section 30"), `Start Here.md:50-51` ("Counts at fix pass 10/9"), `Index.md:106` ("No-model logs after fix pass 6 ... section 25"), `Decision - Paths and Setup.md:25,83,141` ("Counts at fix pass 5", pass-3A record), `23-fix-pass9.md:74` ("359 true checks"), `24-swarm-round10-*.md` and `26-swarm-round11-*.md` (their audit-time counts).
- **Pointers:** no live line says "current counts ... section 28" or "section 29" any more; every "section 28/29" mention sits beside "section 30" or names the pass it holds (for example `Phase 9 - Log.md:3,812,914,1101,1203,1245`; `Decision - Paths and Setup.md:3,25,83`). No live line says "fix passes 1 to 9" or "1 to 10 done".

## 4. README and GamePlan README

- Root `README.md`: 70 lines; six `##` sections at `:7` (What BubbaAI is), `:14` (What you need), `:20` (Install), `:26` (Run), `:31` (Check it works), `:39` (Results, licence and links); unchanged since pass 10 (`git diff 42303ab..HEAD` on root docs and licences is empty).
- `GamePlan\README.md`: 70 lines; six `##` sections at `:10`, `:24`, `:31`, `:43`, `:54`, `:60`. Line `:21` lists `26-swarm-round11-*.md` and closes "`27-fix-pass11.md` is the fix pass 11 report"; `:70` says fix passes 1 to 11 done. Every listed file exists in `GamePlan\` (51 `.md` files including this report). The audit row header "after fix passes 1 to 10 (rounds 1 to 11, three files each)" is correct: round 11 audited fix pass 10. See NOTE 3 for the single shared loop-log row.

## 5. Vault structure, links and licences

- **Tree:** 42 `.md` notes; vault root holds only `Start Here.md` and `Index.md` plus hidden `.obsidian/`, ignored at `.gitignore:21` (`git check-ignore -v` matches `vault/.obsidian/`); numbered folders `00`, `10`, `20`, `30`, `40`, `50`, `60`, `70`, `80`, `90` with `Sidecars`, `Decisions`, `Logs`, `Phases` subfolders.
- **Reachability:** link walk from `Index` reaches 42 of 42 notes; 0 unreachable; fresh vault check reports 0 unresolved wikilinks.
- **Safety scans (fresh vault check):** 0 forbidden personal-name hits, 0 drive-letter restriction hits; floors 20/120/500 met; `baseline_reset` null.
- **Licences and root docs:** `git diff 42303ab..HEAD -- README.md LICENSE LICENSES NOTICE MODEL-LICENCES.md START.md` is empty (no change in pass 11).
- **Git:** 374 tracked files (370 at round 11 plus three round-11 reports and `27-fix-pass11.md`); one author identity; no remote; tree clean before this report.

## 6. Teaching style for pass-11 terms

- New sections exist in `J-Space.md:284-286`, `Server and Ports.md:41`, `Memory Overview.md:120-122`, `Graph and Graph RAG.md:197-199`, `Decision - Paths and Setup.md:156-158`, `Phase 9 - Log.md:1455-1496`.
- The pass-11 note that uses `seq` (`J-Space.md:286`) explains the problem and the new order in mostly plain words, but "monotonic" and "tie-breaker" are not defined. The notes that use "claim file" (`Start Here.md:49`, `Server and Ports.md:41`, `Memory Overview.md:122`, `Graph and Graph RAG.md:199`, `Decision - Paths and Setup.md:158`, `Phase 9 - Log.md:1460`) say what the claim file does but not what a claim file is. "Linger" and "trailer" appear only in `Phase 9 - Log.md:1463,1490`, not defined. "Reclaim" appears once (`Phase 9 - Log.md:1490`, "stale-claim reclaim could race"). A "lease lock" wording is not used in the vault. See NOTE 1.
- `Words List.md:18-19` entries are plain and accurate; `Start Here.md:46` and the `Words List.md:3` rule are met only for those two words.

## 7. Checks run (read-only) and final state

- Git: HEAD `c38672aff0e49b028c199004cda857cf096e741a`; commits inspected: `923089b7` (23 files, 1,182 insertions, 104 deletions), `06a1769a` (8 files, 127 insertions, 30 deletions), `c38672af` (2 files, 2 insertions, 2 deletions); 374 tracked files; tree clean before this report.
- `python -B scripts\phase2_vault_check.py` (run alone from `the project root`): `RESULT: PASS`, exit 0, 7/7; drift floors 20/120/500 and max drop share 0.1; 42 notes, 1,346,206 bytes; backup bytes 49,796,278; 227 public files scanned; 0 unresolved wikilinks; 1,613 log refs checked, 0 missing; 0 forbidden personal name hits; 0 drive-letter restriction hits. It rewrote `logs\phase2-vault-check.json`.
- Suite logs read, all `pass: true`, 0 false: guard 81/81, graph 20/20, memory 68/68, config 79/79, paths web 40/40, stop 28/28, logic 20/20, smoke 35/35, vault 7/7.
- `tools\llama-swap\v284\llama-swap.exe -config config\llama-swap.yaml -validate`: exit 0, `config is valid: 7 model(s), 0 peer(s)`.
- Proof logs claimed by the report exist: `logs\fix-pass11-isolation-summary.json` (PASS 18/18), `fix-pass11-jspace-300-pairs.json`, `round11-b-jspace-tie.json`, `fix-pass11-guarded.json`, `fix-pass11-edges.json`, `fix-pass11-vault-probe.json`, `fix-pass11-neg-config-portbase.out/.json/.fail-...json`, the seven guard negative `.fail` copies (8 `fix-pass11-neg-*.fail-*.json` files in total), the two intermediate stop-ownership `.fail` copies, `fix-pass11-fresh-driver.out`, `fix-pass11-backup-attempt.out`, `fix-pass11-backup.txt`, the failed guard run log, and the round-11 two-copy consoles.
- A concurrent Python run was active during the audit (PIDs 11956 and 12036, started 14:37 and 14:38); it created and released claim files under `tmp/_test_port_claims` and was not touched. No listener on 8080-8089 was checked this round; no model, stack or GPU command was run.

## 8. Open items for pass 12

1. Fix the four `Connection: close` line refs in `27-fix-pass11.md` item 4 (595, 911, 1331, 1056).
2. Fix `23-fix-pass9.md:14` (`service_guard.py:509-716` -> `:556-763` or `:488-763`), `:15` (`60-70` -> `60-71`), `:20` (`service_guard.py:320-334` -> `:495-511`), and repeat the corrected numbers in `25-fix-pass10.md:18` and `Phase 9 - Log.md:1468`.
3. Add `Words List` entries, or plain-word definitions in the notes, for "claim file", "seq counter" / "tie-breaker" / "monotonic", "linger", "trailer", "stale-claim reclaim".
4. Optional: a separate pass-11 loop-log row in `GamePlan\README.md` if the owner wants one row per fix pass.
5. Carry-open from pass 11: stop-ownership marker timing under a loaded 18-process run (a longer marker wait); no startup sweep for a hard kill between the J-Space `.trash` move and the save; round-4 N1, N7, N8, N18, "N14 PARTLY", "N17 PARTLY"; round-2 W3; round-8 tests NOTE 3 history.
6. Needs a GPU or the real embed/rerank model: real model loads and budgets; real-embed memory edit/delete/search parity; model-driven graph and J-Space tool calls; Ornith edge prompt live rerun; Mode B budget rerun.
7. Needs the live stack, a browser or a clean copy: real 6-step fresh start (END GOAL F2/F3); live launchers and stop path; graph chats in Modes B/C/D; crash/restart and interrupted writes; browser six-tab and Folders checks; live error paths and concurrency; RAM soak; graph capacity; optional 261k J-Space task; `phase9_jspace_fix_check.py` as a pair.
8. Needs only the owner (unchanged): revenue cap; embedding/reranker attribution wording; Ornith Qwen3.5 / Gemma 4 notices; NVIDIA CUDA EULA terms; `llama-connect.exe` copyright string; publish target; fresh-start proof and licence sign-off.

## 9. What this audit wrote

- Wrote only this report: `GamePlan\28-swarm-round12-c-docs.md`.
- The vault check rewrote only the gitignored log `logs\phase2-vault-check.json`.
- Changed no project file, config, vault note, script, licence, backup or git state. The concurrent runner's transient claim files under `tmp/` were not touched. Nothing was committed or pushed.

Totals: FAIL 0 / WARN 2 / NOTE 3.

Report location: `GamePlan\28-swarm-round12-c-docs.md`.

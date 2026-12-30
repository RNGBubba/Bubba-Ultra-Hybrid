# 30. Swarm audit round 13 - docs and vault (read-only)

Date: 2026-12-22. Audited fix pass 12 (`GamePlan/29-fix-pass12.md`, commit `4c7a0b6478c673be1b8953f7e0c091f58d1e0cd9`). Work folder `the project root`.
Read-only audit: wrote only this report; no code, config, vault note or existing report was changed; no commit or push. The vault check rewrote only `logs/phase2-vault-check.json` (gitignored).

## Verdict

**NOT CLEAN: FAIL 2 / WARN 2 / NOTE 4.**

## FAIL

1. **`vault/80 Work on the project/Logs/Phase 9 - Log.md` section 31 is damaged by control characters and broken paths.**
   - **Where:** physical lines `1501`, `1505`, `1507`, `1509` and `1511` (the file has 1512 physical LF lines). Section 31 starts at `:1499`; report `GamePlan/29-fix-pass12.md:19` marks docs/vault FIXED and `:27` lists `Phase 9 - Log.md` section 31 as changed.
   - **Evidence:** 10 control characters in 5 physical lines (byte scan) and wrong path text:
     - `:1501` has `GamePlan<0x02>8-swarm-round12-a-code.md` and `GamePlan<0x02>9-fix-pass12.md`; `0x02` replaced the `\2` of `GamePlan\28...` and `GamePlan\29...` (bytes `47 61 6d 65 50 6c 61 6e 02 38`).
     - `:1505` has `` `backups\slot1<U+0082>6-12-22` `` (bytes `73 6c 6f 74 31 c2 82 36`; expected `backups\slot1\2026-12-22`) and `logs<0x0c>ix-pass12-backup.txt` (formfeed `0x0c` where `\f` was meant; expected `logs\fix-pass12-backup.txt`).
     - `:1507` has `logs<0x0c>ix-pass12-probe.json`, `logs<0x0d>ound12-neg-*` (CR `0x0d`; expected `logs\round12-neg-*`) and `logs<0x0c>ix-pass12-neg-jspace-seq.fail-...json`.
     - `:1509` has four `logs<0x0c>ix-pass12-*` strings (fresh summary, suite out, iso summary, llama-swap log).
     - `:1511` has `GamePlan<0x02>9-fix-pass12.md`.
   - Because `str.splitlines()` treats `0x0c` and `0x0d` as line breaks, these strings are also split into false extra lines (for example `ix-pass12-probe.json` starts a new visual line). The vault check still prints `RESULT: PASS` because it has no control-character rule; this is a FAIL in the note and in the claim that the vault update is complete.

2. **The earlier round-12 line-ref findings are not really closed in the current tree: the cited ranges now point at different functions after the pass-12 code edits.**
   - **Where:** `GamePlan/23-fix-pass9.md:14`, `:15`, `:20`; `GamePlan/25-fix-pass10.md:18`; `vault/80 Work on the project/Logs/Phase 9 - Log.md:1468`. Report `GamePlan/29-fix-pass12.md:19` says these refs are corrected/FIXED.
   - **Evidence (current files):**
     - `23-fix-pass9.md:14` cites `scripts\service_guard.py:556-763`. Now `:556` is `with os.fdopen(fd, "w", encoding="utf-8") as f:` inside `_claim_test_base`, and `:763` is `def _safe_format_exc():`. The row-2 guarded code is at `write_log` `:675`, `check_failure_summary` `:727`, `fail_traceback` `:745`, `_finish_guarded_fail` `:801`, `run_guarded` `:890-941`; the cited range starts too early and ends before the handlers.
     - `23-fix-pass9.md:20` cites `scripts\service_guard.py:495-511` for the test-port reason. Now `:495` is the claim lock file write inside `_reclaim_stale_claim`, `:505` is `finally:`, `:511` is blank. `test_port_base` is now `:605-663`; its probe-then-start prose is `:622-630`.
     - `23-fix-pass9.md:15` cites `scripts\phase2_vault_check.py:13-40,60-71,149-205,270-377,383-390,431`. `:60-71` does include `MAX_DROP_SHARE = 0.10` at `:71` (this part is right), but `:383-390` is the baseline-keep loop, `:400-409` holds `sg.write_log` calls, `:431` prints `unresolved wikilinks:`, and `:451` prints `FAILED_RUN_LOG:`.
     - `25-fix-pass10.md:18` repeats `service_guard.py:556-763` and `phase2_vault_check.py:383-390,431`; `Phase 9 - Log.md:1468` repeats the same wrong numbers.
   - The required text strings were inserted, but the citations are stale at HEAD.

## WARN

1. **Stale pass numbers and a stale counts pointer remain in live vault notes.**
   - `vault/Start Here.md:26` starts `fix passes 1, 2, 3A, 3B, 4A, 4B, 5, 6, 7, 8, 9, 10 and 11 done 2026-12-21` (later on the same line it does include fix pass 12 and section 31; `:3` is updated to 12).
   - `vault/Index.md:23` says `fix passes 1, 2, 3A, 3B, 4A, 4B, 5, 6, 7, 8, 9, 10 and 11 done 2026-12-21`, while `:103` says `fix passes 1 to 12 done (2026-12-22)`.
   - `vault/Start Here.md:61` (fix pass 2 bullet) says `current counts are in the fix pass 6 line above`, although current counts are in the fix pass 12 line `:49`.
   - Report `GamePlan/29-fix-pass12.md:19` says stale docs and pointers are fixed; these live lines were missed.

2. **The claim that each new term is defined at first use in the vault note that uses it is only partly true.**
   - The plain-word entries exist at `vault/90 Reference/Terms/Words List.md:20-24` (Claim file, Stale-claim reclaim, Seq counter, Linger, Trailer); `Server and Ports.md:41`, `Memory Overview.md:122`, `Graph and Graph RAG.md:199`, `J-Space.md:286` and `Phase 9 - Log.md:1463` define the terms they use in context. Report `:19` says every note defines them at first use.
   - **Counter-evidence:** `Phase 9 - Log.md:1460` uses `exclusive claim file` without a definition (the first definition is in section 31 at `:1503`); `Decision - Paths and Setup.md:159` uses `exclusive claim file` and `monotonic seq counter` with no inline definition, and `:163` uses `the bounded linger` without an inline definition; `Start Here.md:49` uses `seq` and `the linger` before the seq definition at `:50`, and Start Here has no linger definition. The Words List entry covers lookup, so this is a WARN, not a hard FAIL.

## NOTE

1. **`27-fix-pass11.md:11` note wording contradicts itself.** It calls `jspace_service.py:595`, `graph_service.py:911`, `memory_service.py:1331`, `website_service.py:1056` `(fix pass 12 lines; the code edits of fix pass 12 moved them, current lines are in 29-fix-pass12.md)`. Those are the pass-11 audit lines (as the round-12 docs report says), and the current code lines are indeed `scripts/jspace_service.py:626`, `graph_service.py:916`, `memory_service.py:1336`, `website_service.py:1061` (grep `Connection.*close`), which report `29-fix-pass12.md:19` states correctly. The parenthetical should say pass-11 lines, not fix pass 12 lines.

2. **Report `29-fix-pass12.md:17` says the pass-12 negative proof "has exit 1"; the stored proof does not record an exit code.** `logs/fix-pass12-neg-jspace-seq.fail-20261222-153631-10092.json` has keys `started, finished, checks, error, traceback, pass, details_note` and no `exit_code`; `pass` is false and `traceback` contains a real `Traceback (most recent call last)` (checked). The console `logs/fix-pass12-neg-jspace-seq.out` has `RESULT: FAIL` and `FAILED_RUN_LOG:` but no exit-code line. The traceback proof is real; the exit-1 claim is not stored in the proof files. (removed in the fix pass 14 log cleanup; the file no longer exists; see `logs\fix-pass14-cleanup.txt`; fix pass 15 could not restore it because backups copy only vault, scripts, config and website, not logs)

3. **`GamePlan/README.md` is 72 lines and has six `##` sections** (lines `:10`, `:24`, `:31`, `:43`, `:54`, `:60`), with separate pass-11 and pass-12 loop rows at `:71` and `:72`, so report `:19` is true. But `GamePlan/README.md:50` says `Keep this README 50–70 lines`, which conflicts with the current 72 lines.

4. **Backup total differs between the backup log and the current folder.** Report `:31` and `logs/fix-pass12-backup.txt:15` say `backups total after: 31003129 bytes`; summing all files under `backups` now gives 4,015 files / 31,003,275 bytes, and the fresh vault check prints `backup bytes: 31003275` (146 bytes more). The report is faithful to its log, but the live figure moved.

## Checked and passed (with evidence)

- **Backup:** `logs/fix-pass12-backup.txt` says `RESULT: PASS`, `destination: backups\slot1\2026-12-22`, `195 files / 4013103 bytes`; `backups/slot1/2026-12-22` exists and sums to 4,013,103 bytes. Report `:31` matches except the live total note above.
- **Pass-12 items 1-9 and 11 (spot checks at current lines):**
  - Item 1: `service_guard.py:513` `_claim_test_base`, `:574` `_OWNED_CLAIMS`, `:577` `_unlink_claim_if_mine`, `:592` `_atexit_release_claim`, `:597` `_release_test_base`, `:472` `_reclaim_stale_claim`; guard check at `phase9_service_guard_test.py:665`; `logs/fix-pass12-probe.json` checks all true, details show 3 batches of 24 unique bases, `two_live_bases` [41440, 20320], survived claim text, `claim_dir_left: []`.
  - Item 2: `stop_bubba.py:45` (port_open timeout 1.5), `:53` (POST 20), `:80,94,97` (process_info 45, retry), `:189,198`; `phase9_stop_ownership_test.py:59-70` has `wait_marker` and the 1.23 s / margins note.
  - Item 3: `phase9_service_guard_test.py:1312-1313` hashes `memory.db`/`graph.db` main files; `service_guard.py:631` `lo, hi = 20000, 48000 - max(offsets)`; `phase9_paths_web_test.py:122,172` and `phase9_config_validate_test.py:321` use `sg.pick_free_port`; `phase8_smoke.py:35` uses `sg.pick_free_port`. Two-copy JSON `logs/fix-pass12-iso-summary.json` shows 3 rounds, 18 copies, no failures, empty claim dirs.
  - Item 4: `phase2_vault_check.py:337-345` writes the leading newline; `:362-365` records `baseline_reset_rollback_error`; guard checks `phase9_service_guard_test.py:908,928`.
  - Item 5: `service_guard.py:1044,1047` set `_body_incomplete` for bad/negative length; guard check `phase9_service_guard_test.py:1260`; probe details show negative Content-Length status 400, connection close, `aborted: null`.
  - Item 6: `jspace_service.py:604-608`, `graph_service.py:895-898`, `memory_service.py:1315-1318`, `website_service.py:1030-1033` set `_request_deadline` in `setup()`; `service_guard.py:244,285,298,942,1027`; guard check `phase9_service_guard_test.py:699`; probe `trickle` gives 400 at 1.5 s.
  - Item 7: `service_guard.py:348,976` use `re.fullmatch(rb"[0-9A-Fa-f]+", ...)`; guard check `phase9_service_guard_test.py:1249`; probe keys `chunk_size_plus_rejected_400_close` and `chunk_size_hexprefix_rejected_400_close` true (status 400, close).
  - Item 8: `jspace_service.py:217-238` reads/writes `.seq_counter` atomically, `:446-447` increments and persists; guard check `phase9_service_guard_test.py:406`.
  - Item 9: `service_guard.py:801` `_finish_guarded_fail`, `:795` `_record_failure_interrupt`; guard check `phase9_service_guard_test.py:634`.
  - Item 11: `jspace_service.py:47-50` docstring records the `.trash` no-sweep decision; `vault/40 J-Space/J-Space.md:288-290` has the Fix pass 12 section and decision.
- **Item 12 positive parts:** `Words List.md:20-24` rows are plain and accurate; `GamePlan/README.md` 72 lines/six sections and rows `:71-72` (row 11 says guard 81/81, 378 true checks; 81+20+68+79+40+28+20+35+7=378); `27-fix-pass11.md:44` says `live public-file count 227 at that run`; `Decision - Paths and Setup.md:145-146` labels the count live and adds pass-12 counts; `Phase 9 - Log.md:3,1457,1484,1496` label the public count live before the corrupted section 31.
- **Item 13 lines exist:** `router.py:137,148,310,424`; `memory_service.py:942,1210,1258`; `phase2_common.py:24` `MODELS = ROOT / "models"`; `phase6_common.py:21-22` port 8087; `phase2_vault_check.py:103,117-140,257`; `GamePlan/20-swarm-round8-b-tests.md:101` is the historical-counts row.
- **Logs and counts:** all nine suite JSON logs are `pass: true` with 0 false: guard 89, graph 20, memory 68, config 79, paths web 40, stop ownership 28, logic 20, smoke 35, vault 7 = **386 true checks**; `logs/fix-pass12-fresh-summary.json` has the same counts and times as report `:72-80`. `logs/fix-pass12-iso-summary.json` matches report `:84` (3 rounds, 55.9/56.9/56.8 s, `failed: []`, `claim_dir_left: []`). `logs/fix-pass12-probe.json` has 9 true checks. `logs/fix-pass12-llama-swap-validate.out` says `config is valid: 7 model(s), 0 peer(s)`.
- **Round-12 negative proofs:** 8 `logs/round12-neg-*.fail-*.json` files exist; all have `pass: false` and a real `Traceback (most recent call last)`. The config proof has `exit_code: 1`; the other seven have no `exit_code`, which matches the report's "real traceback" claim (it does not claim exit 1 for them).
- **Fresh vault check (run alone before this report):** `RESULT: PASS`, exit 0; JSON checks 7/7, `pass: true`; `vault notes: 42` (1,358,693 bytes); `public files scanned: 231`; `unresolved wikilinks: 0`; `log refs checked: 1616 missing: 0`; `forbidden personal name hits: 0`; `drive-letter restriction hits: 0`; floors 20/120/500, max drop share 0.1. Report `:88` claims 42/231/1616/PASS 7/7 and matches this run. With this report added, a rerun gave `RESULT: PASS`, exit 0, 7/7, 42 notes, 232 public files, 1,616 refs, 0 unresolved wikilinks, 0 forbidden-name hits, 0 drive-letter hits.
- **Identity:** vault check finds 0 forbidden-name hits; a scan with the vault-check pattern found 0 hits in 2,365 text files under `logs/`, 0 hits in tracked text files, and 0 hits in all commit messages. Git author and committer are only `MrBubba <mrbubba@localhost>`; the only other identity text in commits is the trailer `Co-Authored-By: Freebuff <noreply@freebuff.com>` (tool attribution, not a person). Public prose uses `MrBubba` / `mrbubba` only.
- **Git state at audit start:** HEAD `4c7a0b6478c673be1b8953f7e0c091f58d1e0cd9`; no scratch `scripts/_p12*` or `_r12*`; no remote; no listener test was run this round.

## What this audit could not check

- It did not rerun the nine suites or the two-copy load; it read their saved logs and summaries. It did not load a model, start the stack, use the GPU, or open a browser.
- It could not verify the historical shell exit code of the pass-12 negative proof because the `.fail` JSON and console `.out` do not store it.
- It did not inspect paths outside `the project root` or private machine rules; it used the vault check's own forbidden-name and drive-letter checks plus separate count-only scans.

Report location: `GamePlan/30-swarm-round13-c-docs.md`.

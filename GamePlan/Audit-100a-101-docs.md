# Audit of docs and vault: passes 100a, 100b and 101

Date: 2026-12-27. Repo: `the project root`. HEAD: `9b477e3`. Scope: docs and vault only.

This audit is read-only. I did not run `scripts/phase2_vault_check.py`, because it writes `logs/phase2-vault-check.json`. I used the last run saved in that file (finished 2026-12-26 23:15, FAIL) and `logs/pass101-vault-check.txt` (RESULT: FAIL). I also checked the claims against the code and the git history at HEAD. The only file I wrote is this report.

## Verdict

- **Truth:** almost all claims in the three pass reports match the code. The five thinking tiers, their rounds, tokens, history and search widths, the three approval modes and the `ask` default, the `medium` thinking default, the nine mission statuses, the five mission budgets, the six mission routes, the 127 colour variables, the contrast numbers and the 28/28 theme test all match. The gaps are listed below (checkpoint rule, wording that says more than the code, one wrong backup count).
- **Vault check:** **FAIL**. 40 stale line refs and 1 drive-letter phrase. See B1.
- **Root `README.md`:** 70 lines and six sections. One idea per line. No vault-level detail. It says "nine tabs" and is still correct at overview level. No change needed.
- **`GamePlan/README.md`:** 80 lines and six sections. The three newest report paths are present and correct. Two problems on line 80 (M1, M2).
- **Vault rules:** numbered folders only (00 to 90), root has only `Index.md` and `Start Here.md` plus `.obsidian`, no flat notes. All wikilinks resolve (0 unresolved). `VaultTeaching.md` is quoted by the vault rules note. The new words are almost all in the Words List; two small gaps (m12, m13).
- **Public wording:** no other coding product is named, there is no "like X" product comparison, there is no private hardware-modification text, and the only person's name is MrBubba / Mr Bubba.
- **Out-of-date docs not touched:** `vault/20 Server and engine/Server and Ports.md` (M4), parts of `vault/60 Website/Trainer Website.md` (M5), and both config comments (m6 to m9).

## Findings

### Blocker

**B1. The vault check still exits 1.**
- **Where:** 40 old line refs in `GamePlan/13-fix-pass4-a-code-tests.md` (1), `89-closing-audit-code.md` (3), `90-closing-audit-integrity.md` (2), `92-code-fix-pass.md` (3), `93-code-fix-pass-2.md` (1) and `98-coding-workspace.md` (30), plus `GamePlan/100b-long-missions.md` line 3.
- **What is wrong:** the check reports `report_line_refs: FAILED` (40 misses, all "claimed text not at line") and `public_no_c_drive_ban: FAILED` (1 hit at `GamePlan/100b-long-missions.md` line 3, rule 1). Line 3 has a drive-letter phrase in its last sentence. The pass 100a vault run was PASS (`logs/pass100a-vault-check.txt`), so the refs were valid then. They moved when pass 100a added 176 lines to `scripts/website_service.py` and 388 lines to `scripts/coding_workspace.py`, and when pass 100b added lines to `scripts/coding_workspace.py` and `scripts/benchmark_service.py`. No later pass re-pointed the old reports. Pass 101 then ran the check and it failed.
- **Fix:** apply the ready-to-apply list at the end of this report. Then re-run the vault check.

### Major

**M1. `GamePlan/README.md` line 80 says "vault check PASS" for pass 101. That is false now.**
- **Where:** `GamePlan/README.md` line 80, last part (the 101 text).
- **Evidence:** `logs/pass101-vault-check.txt` says RESULT: FAIL. `logs/phase2-vault-check.json` has `pass: false`. The pass 101 report does not claim a vault pass; only this README row does.
- **Fix:** after B1 is fixed and the check passes, keep the words. Until then, replace "vault check PASS" in the 101 part with "vault check open (40 line refs and 1 drive phrase to fix)".

**M2. `GamePlan/README.md` line 80 is not one row per report.**
- **Where:** `GamePlan/README.md` line 80.
- **What is wrong:** the line is one row for six reports: 98, 99, 99b, 100a, 100b and 101. The Pass cell names only "coding workspace 98, coding chat 99, no-caps 99b, modes 100a and long missions 100b"; the 101 text is added to the same "What changed" cell. The file has 80 lines and six sections; the three newest report paths are correct.
- **Note:** older loop rows also group reports (for example lines 72 and 75), and `scripts/phase2_vault_check.py` only enforces 50 to 80 lines, six sections, and loop rows for the latest three fix passes. It does not check one row per report.
- **Fix:** follow the one-row-per-report rule. Give 100a, 100b and 101 their own rows and trim or merge old grouped rows so the file stays at exactly 80 lines. If the rule is meant as "one row per loop", write that rule in the README so later passes know.

**M3. The checkpoint rule is stated too narrowly.**
- **Where:** `GamePlan/100b-long-missions.md` line 8; `vault/60 Website/Coding Workspace.md` line 130; `vault/90 Reference/Terms/Words List.md` line 256.
- **What is wrong:** all three say the checkpoint file is written after a passing check. The code also writes it in ask mode when the mission moves to `waiting_user`: the call is at `scripts/coding_mission.py` line 767 and the log event is at line 768. The passing-check write is at line 959. The same report says so at line 47 ("writes a progress checkpoint").
- **Fix:** change all four places (and the report at line 8) to: "The checkpoint is written after a passing step check, and in ask mode when the mission waits at `waiting_user`."

**M4. `vault/20 Server and engine/Server and Ports.md` is out of date and was not touched.**
- **Where:** lines 3 and 35 of `vault/20 Server and engine/Server and Ports.md`.
- **What is wrong:** the 8089 row says the data folder is empty, the site has 4 static files (85,611 bytes), and the endpoints stop at `/admin/shutdown`. The status line stops at Phase 8. The site now has nine tabs, `website\theme-boot.js`, the coding workspace and chat routes, the six mission routes, and data under `website\data\coding\` (projects, chats, missions).
- **Fix:** add a dated update line (passes 98 to 101) to the 8089 row with the current file list, route groups and data folders, and point to `[[Trainer Website]]` and `[[Coding Workspace]]` for details. Mark the old Phase 8 numbers as history.

**M5. `vault/60 Website/Trainer Website.md` is stale for the coding passes (it was touched for 101 themes only).**
- **Where:** lines 285 to 304, 32, 52 to 66, and 56.
- **What is wrong:** the "Coding workspace tab (pass 98)" and "Coding chat, file tools and change log (pass 99)" sections stop at pass 99. They list six file tools and say "No delete, no rename", but pass 100a added `rename_file` and `delete_file`, the Approval select and the Thinking select, and pass 100b added missions, the Mission panel and the mission routes. The API table has no `/api/coding/...` or `/api/coding/mission/...` rows. The static list still names four files and leaves out `theme-boot.js`; line 32 says "4 files, 94,830 bytes" (dated history, but the note header makes it read as current).
- **Fix:** add short "Updated in pass 100a" and "Updated in pass 100b" notes in the two coding sections (link `[[Coding Workspace]]`), add the coding and mission route rows to the API table, and update the static file line or mark it clearly as Phase 8 history.

### Minor

**m1. Wrong backup file count in the 100a report.**
- **Where:** `GamePlan/100a-approval-and-thinking-modes.md` line 13.
- **What is wrong:** it says 287 files copied. `logs/pass100a-backup.txt` line 14 says 289 files / 16,655,938 bytes. The total (240,527,021 bytes) matches.
- **Fix:** "289 files copied, 16,655,938 bytes".

**m2. The 100a Files changed list omits a changed file.**
- **Where:** `GamePlan/100a-approval-and-thinking-modes.md` lines 56 to 62.
- **What is wrong:** commit `3ce8396` also changed `GamePlan/98-coding-workspace.md` (22 lines). The list does not name it.
- **Fix:** add `GamePlan/98-coding-workspace.md` (line refs re-pointed for pass 100a) to the list.

**m3. `appliedAt` wording.**
- **Where:** `GamePlan/100a-approval-and-thinking-modes.md` line 24.
- **What is wrong:** it says change records gain `appliedAt`. The code sets it only when Keep applies the change (`scripts/coding_workspace.py` lines 1685 and 1879). A pending record has no `appliedAt`.
- **Fix:** add "`appliedAt` is set when Keep applies the change".

**m4. Screenshot wording contradicts itself.**
- **Where:** `GamePlan/101-themes-and-dark-mode.md` lines 11 and 51.
- **What is wrong:** line 11 says "old replaced screenshots deleted". Line 51 says "No old screenshots were replaced" and all old pass images stay. The repo has 40 `pass101-*` images plus the old QA images.
- **Fix:** in line 11, write "no old screenshots were replaced or deleted".

**m5. "only remaining literal" sentence in the 101 report.**
- **Where:** `GamePlan/101-themes-and-dark-mode.md` line 36.
- **What is wrong:** it says "0 hardcoded colour literals" and then "the only remaining literal is the data variable value passed into the chart from JS". `website/app.js` has no hex or rgba colour literal. The chart sets `--pb-bench` from run data (`website/app.js` lines 3005 and 3087), and the CSS fallback uses variables (`website/styles.css` line 1682).
- **Fix:** "no colour literal remains in `app.js`, `index.html` or the theme-driven CSS; `--pb-bench` is set from run data with a variable fallback".

**m6. Stale header in the coding config comment.**
- **Where:** `config/coding.json` line 2.
- **What is wrong:** the comment starts "(pass 99b + 100a)" but its text ends with Pass 100b details.
- **Fix:** change the header to "(pass 99b + 100a + 100b)".

**m7. Stale comment in the website config.**
- **Where:** `config/website.json` line 2.
- **What is wrong:** the `_comment` text ends at pass 100a. It has no note for the pass 100b mission keys or the pass 101 theme keys.
- **Fix:** add one short sentence for pass 100b and one for pass 101.

**m8. `thinkingTiers` comment names a key that does not exist.**
- **Where:** `config/coding.json` line 2.
- **What is wrong:** it says `thinkingTiers` sets "the memory search width (k and candidate_k)". The only key is `memoryWidth`. `candidate_k` is computed as `min(50, memoryWidth * 2)` in `scripts/website_service.py` line 3156.
- **Fix:** "memory search width (`memoryWidth`; `candidate_k` is 2 times it, max 50)".

**m9. `selfCheck` and `reviewPass` comment hides the precedence.**
- **Where:** `config/coding.json` line 2.
- **What is wrong:** the comment reads as if both checks can run. The code runs the review pass when `reviewPass` is true, else the self check (`scripts/website_service.py` lines 3199 to 3200). Bubba sets both true (`scripts/coding_workspace.py` lines 90 to 91), so only the review pass runs. The 100a report table is correct.
- **Fix:** add "`reviewPass` wins over `selfCheck` when both are true; Bubba runs the review pass".

**m10. "the report and log say so" for the Low planning tier.**
- **Where:** `GamePlan/100b-long-missions.md` line 50.
- **What is wrong:** the mission event log for planning says only "Planning started: asking the model for a step plan." and "Plan ready..." (`scripts/coding_mission.py` lines 800 and 818). It does not record the tier. The Low tier is in the call at line 808.
- **Fix:** write "the planning call uses the Low tier" (drop "and log"), or add the tier to the planning start event.

**m11. Restart wording in pass 100b.**
- **Where:** `GamePlan/100b-long-missions.md` line 9 and `vault/60 Website/Coding Workspace.md` line 135.
- **What is wrong:** they say any mission that "was running" becomes paused. The recovery code pauses any active mission in `queued`, `planning`, `running`, `waiting_user` or `verifying`; the 100b report line 24 lists the same five active statuses.
- **Fix:** "any active mission becomes `paused`".

**m12. Two site state labels are not in the Words List.**
- **Where:** `vault/90 Reference/Terms/Words List.md` lines 236, 243 and 259.
- **What is wrong:** the page shows "pending approval" and "applied · undoable" (`website/app.js` line 6936; 100a report line 24) and "Waiting for you" for `waiting_user` (`website/app.js` line 6736). These labels are not in the Words List. The audit rule says every new word used by the site is in the Words List.
- **Fix:** add those labels to the Change log, Keep and `waiting_user` rows (or add a row for each).

**m13. Theme terms lack a plain meaning in the glossary.**
- **Where:** `vault/90 Reference/Terms/Words List.md` lines 268 and 270; `vault/60 Website/Trainer Website.md` lines 295 and 311.
- **What is wrong:** `aria-pressed` and `prefers-color-scheme` have no plain meaning in the glossary, and CSP is used in the vault without a plain meaning anywhere (the words "Content Security Policy" appear in no vault note). `VaultTeaching.md` asks for a plain meaning at first use.
- **Fix:** add short plain meanings, for example: "`aria-pressed` tells a screen reader whether a button is on"; "`prefers-color-scheme` is the browser's report of the system light or dark setting"; "CSP (Content Security Policy) is the browser rule list that says which sources the page may load".

### Note

**n1. Other old line refs on the same report lines are stale but do not fail the check.**
The vault check only pairs a line ref with a backticked symbol next to it. These extra refs are old and should be re-pointed in a separate sweep if the old reports must be exact:
- `GamePlan/13-fix-pass4-a-code-tests.md` line 13: shorthand refs 495 (blank line now), 542 (llama-swap status text) and 937 (taskkill call) no longer point to "status swap check", "tool-service status" or "unload".
- `GamePlan/89-closing-audit-code.md` line 46: the ref to lines 5293 to 5298 of `scripts/benchmark_service.py` now holds `all_calls` and `total_elapsed`, not the item-loop except.
- `GamePlan/90-closing-audit-integrity.md` line 73: `_judge_saved_run_on_disk` has no line ref; it is at `scripts/benchmark_service.py` line 4239.
- `GamePlan/92-code-fix-pass.md` line 12: old refs 3708 to 3721 and 3723 to 3741 now hold other code; `_diag_scorer_result` is at line 3947 and `_diag_make_failed_row` is at line 3962. Line 15: old ref 548 now holds other code; `RunProgress.seed_prior` is at line 583.
- `GamePlan/93-code-fix-pass-2.md` line 14: old refs 4154 and 4156 to 4160 now hold other code; `key = run_id + "-judge"` is at line 4393 and the busy answer is at lines 4395 to 4400. In `website/app.js`, `dgJudgeBusy` is at line 129, `startDiagJudge` at line 4273 and the disabled button at line 4200.

## Checked and correct

- **Approval modes (100a):** `ask` (default), `ask_once` and `auto` in the select and in `config/coding.json`; asks gate write, create, rename, delete and make folder; Keep applies the change and Undo rejects an unapplied change.
- **Thinking tiers (100a):** Low 2/512/4/3/6/2/1, Medium 4/1024/8/5/10/3/1, High 6/1536/12/8/16/4/2, Ultra 10/2048/16/10/20/5/2 with one self check, Bubba 16/4096/20/12/24/5/3 with a review pass; default `medium`. Bubba falls back to Ultra on a non-stack endpoint and the meta line says so.
- **Long missions (100b):** six routes (`GET /api/coding/mission/state` and `POST` start, pause, stop, resume, clear), nine statuses, budgets 30 steps soft plus 15 allowed, 60 hard, 600 s per call, 14,400 s per mission, 0.25 s poll; one mission per project and the shared GPU lock; the mission lock reports the GPU busy to benchmark runs and fine-tune exports; the 2 s page poll runs only on the Coding tab (`website/app.js` lines 7297 to 7300).
- **Themes (101):** 127 colour variables in light and dark, contrast 4.84 light and 5.03 dark, 28/28 theme checks, `theme-boot.js` before the stylesheet, CSP unchanged, all nine tabs covered; `node --check` passes on `website/app.js`, `website/theme-boot.js` and `website/vendor/codemirror.bundle.js`.
- **Logs and backups:** pass 100a chat 100/100 and workspace 118/118; pass 100b chat 103/103, workspace 119/119 and mission 33/33; pass 101 theme 28/28, chat 103/103, workspace 119/119 and mission 33/33. The 100b and 101 backup logs match the reports (289 files / 16,799,164 bytes / total 240,670,382; 296 files / 17,153,102 bytes / total 241,024,589). The report backup path check found 0 missing paths.
- **Git:** HEAD `9b477e3`, clean worktree before this report; pass commits `3ce8396` (100a), `1cc2c75` (100b), `9b477e3` (101). `scripts/phase2_vault_check.py` checks pass for readme shape, backup paths, wikilinks, forbidden names and vault statements.
- **Words and names:** the touched docs name no other coding product, have no "like X" product phrase, no unlock wording, and no person name other than MrBubba / Mr Bubba.

## Count by rank

| Rank | Count |
| --- | --- |
| Blocker | 1 |
| Major | 5 |
| Minor | 13 |
| Note | 1 |
| **Total** | **20** |

## Ready-to-apply fixes

### 1. Drive-letter phrase in `GamePlan/100b-long-missions.md` line 3

In the final sentence of line 3, replace the words from "Nothing was written to" through "removed after the run." with:

> No files were written outside the project folders; all test and QA files lived under `tmp\` and were removed after the run.

This removes the two drive-letter mentions and keeps the meaning. Keep the rest of line 3 as it is.

### 2. Forty line refs (these close `report_line_refs`)

In each report row listed below, change the line number in the backticked ref for the named target file from **Old line** to **New line**. The symbol column shows the text that is now at the new line. Keep any range ends that still hold the end of the same function.

| Report file in `GamePlan/` | Report line | Target file | Old line | New line | Symbol |
| --- | --- | --- | --- | --- | --- |
| `13-fix-pass4-a-code-tests.md` | 13 | `scripts\website_service.py` | 367 (range 367-389) | 391 (range 391-413) | `health_payload_ok`, `swap_health_ok` |
| `89-closing-audit-code.md` | 46 | `scripts\benchmark_service.py` | 3932 (range 3932-3950) | 3962 (range 3962-3980) | `_diag_make_failed_row` |
| `89-closing-audit-code.md` | 55 | `scripts\benchmark_service.py` | 5569 (range 5569-5573) | 5599 (range 5599-5602) | `add_checks` |
| `89-closing-audit-code.md` | 55 | `scripts\benchmark_service.py` | 5650 | 5680 | `prog.finish` |
| `90-closing-audit-integrity.md` | 73 | `scripts/benchmark_service.py` | 4031 (range 4031-4085) | 4105 (range 4105-4160) | `_diag_judge_config` |
| `90-closing-audit-integrity.md` | 90 | `scripts/benchmark_service.py` | 3909 (range 3909-3958) | 3982 (range 3982-4031) | `diagnostic_bench_state` |
| `92-code-fix-pass.md` | 11 | `scripts\benchmark_service.py` | 4570 (range 4570-4580) | 4601 (range 4601-4610) | `self_test_s2_items`, `self_test_s3_items` |
| `92-code-fix-pass.md` | 12 | `scripts\benchmark_service.py` | 5502 (range 5502-5507) | 5536 | `_diag_scorer_result` |
| `92-code-fix-pass.md` | 15 | `scripts\benchmark_service.py` | 5090 | 5120 | `seed_prior` |
| `93-code-fix-pass-2.md` | 14 | `scripts\benchmark_service.py` | 4383 | 4413 | `_active.discard` |
| `98-coding-workspace.md` | 36 | `scripts\coding_workspace.py` | 279 | 294 | `validate_name` |
| `98-coding-workspace.md` | 36 | `scripts\coding_workspace.py` | 305 | 320 | `split_globs` |
| `98-coding-workspace.md` | 36 | `scripts\coding_workspace.py` | 332 | 347 | `glob_to_regex` |
| `98-coding-workspace.md` | 36 | `scripts\coding_workspace.py` | 366 | 381 | `glob_matches` |
| `98-coding-workspace.md` | 36 | `scripts\coding_workspace.py` | 373 | 388 | `fuzzy_score` |
| `98-coding-workspace.md` | 36 | `scripts\coding_workspace.py` | 418 | 433 | `rg_args` |
| `98-coding-workspace.md` | 36 | `scripts\coding_workspace.py` | 541 | 556 | `CodingWorkspace` |
| `98-coding-workspace.md` | 37 | `scripts\coding_workspace.py` | 721 | 736 | `create_project` |
| `98-coding-workspace.md` | 37 | `scripts\coding_workspace.py` | 773 | 788 | `open_project` |
| `98-coding-workspace.md` | 37 | `scripts\coding_workspace.py` | 812 | 827 | `forget_project` |
| `98-coding-workspace.md` | 38 | `scripts\coding_workspace.py` | 832 | 847 | `_tree_walk` |
| `98-coding-workspace.md` | 38 | `scripts\coding_workspace.py` | 628 | 643 | `_entry_is_link` |
| `98-coding-workspace.md` | 39 | `scripts\coding_workspace.py` | 940 | 955 | `read_file` |
| `98-coding-workspace.md` | 39 | `scripts\coding_workspace.py` | 1008 | 1023 | `write_file` |
| `98-coding-workspace.md` | 39 | `scripts\coding_workspace.py` | 1030 | 1045 | `create_entry` |
| `98-coding-workspace.md` | 39 | `scripts\coding_workspace.py` | 1056 | 1071 | `rename_entry` |
| `98-coding-workspace.md` | 39 | `scripts\coding_workspace.py` | 1081 | 1096 | `delete_entry` |
| `98-coding-workspace.md` | 40 | `scripts\coding_workspace.py` | 648 | 663 | `_rel_parts` |
| `98-coding-workspace.md` | 40 | `scripts\coding_workspace.py` | 676 | 691 | `_resolve` |
| `98-coding-workspace.md` | 41 | `scripts\coding_workspace.py` | 1355 | 1370 | `get_state` |
| `98-coding-workspace.md` | 41 | `scripts\coding_workspace.py` | 1365 | 1380 | `save_state` |
| `98-coding-workspace.md` | 46 | `scripts\coding_workspace.py` | 1146 | 1161 | `search_files` |
| `98-coding-workspace.md` | 46 | `scripts\coding_workspace.py` | 1106 | 1121 | `_iter_files` |
| `98-coding-workspace.md` | 47 | `scripts\coding_workspace.py` | 1189 | 1204 | `search_content` |
| `98-coding-workspace.md` | 48 | `scripts\coding_workspace.py` | 418 | 433 | `rg_args` |
| `98-coding-workspace.md` | 48 | `scripts\coding_workspace.py` | 1302 | 1317 | `_search_with_rg` |
| `98-coding-workspace.md` | 48 | `scripts\coding_workspace.py` | 1240 | 1255 | `_search_with_python` |
| `98-coding-workspace.md` | 53 | `scripts\coding_workspace.py` | 1438 | 1453 | `read_memory` |
| `98-coding-workspace.md` | 54 | `scripts\coding_workspace.py` | 1456 | 1471 | `save_memory` |
| `98-coding-workspace.md` | 54 | `scripts\coding_workspace.py` | 1415 | 1430 | `_memory_post` |

After the 40 edits and the line 3 edit, run `python -B scripts/phase2_vault_check.py`. Then fix M1 in `GamePlan/README.md` line 80 if the check passes (or replace the PASS words as M1 says if it still fails).

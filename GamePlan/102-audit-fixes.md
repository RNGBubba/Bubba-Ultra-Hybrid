# Pass 102: audit fixes for passes 100a, 100b and 101

Date: 2026-12-27. Repo: `the project root`. Status: done. Committed locally, nothing pushed. The live stack on ports 8080, 8084, 8087, 8088 and 8089 was not stopped, restarted or called. No model was loaded and no GPU work ran. Backup first: `logs\pass102-backup.txt`, PASS, slot1/2026-12-26, 296 files / 17,158,411 bytes, total backups 241,030,037 bytes (main backup kept, under the 400 GB cap). Temp QA and patch files lived under `tmp\` and in the system temp folder (browser profile) and were removed after the run.

Sources read first: `GamePlan\Audit-100a-101-code.md` (1 blocker, 4 major, 11 minor, 6 note), `GamePlan\Audit-100a-101-tests.md` (2 blockers, 9 major, 9 minor, 5 note) and `GamePlan\Audit-100a-101-docs.md` (1 blocker, 5 major, 13 minor, 1 note), then the code they name.

## 1. Code audit items

| Item | Status | What was done |
| --- | --- | --- |
| B1 read-only still allowed all ten file tools with auto approval | FIXED | A read-only turn now offers only the five read tools (`list_files`, `read_file`, `file_info`, `search_in_file`, `search_files`) and the dispatch refuses any other file tool with the plain sentence `tool is not allowed in a read-only call`. Proved by mission checks `mission_planning_and_check_read_only_tools` and `mission_read_only_write_refused`. |
| M1 mission chat id leaked into the user's coding chat; `get_coding_chat` picked it | FIXED | Mission chat records live in their own store `website\data\coding\missions_chat\<project id>.jsonl`; the user chat picker skips `mission-` ids and an explicit mission chat id returns empty. Proved by `mission_chat_kept_out_of_user_chat`. |
| M2 fine-tune start and export did not take the shared lock | FIXED | `start_run` and `export_run` take `BenchmarkService.acquire_service_lock` in `WebsiteService.do_POST`; a busy lock answers 409 with a plain sentence; the lock is released in `finally`. |
| M3 4-hour budget only checked at step boundaries | FIXED | A deadline timestamp is passed to each check call and each model round of `coding_chat` and to the mission check; a missed deadline ends the mission with the budget line. Proved by `mission_budget_overrun_mid_call_uses_budget_line`. |
| M4 page abort at 305 s against long tier replies | FIXED | `website\app.js` computes the coding chat abort timer from the tier: `(rounds + 2) * 300000 + 15000` ms (High, Ultra and Bubba wait long enough; server and page agree). |
| m1 rejected pending change left snapshots and added empty undo snapshots | FIXED | Rejection drops the before/after snapshots and uses a folder-only undo entry. Proved by `rejected change snapshots/reject twice` checks. |
| m2 waiting checkpoint overwrote `last_good_state` | FIXED | The `waiting_user` checkpoint keeps the existing last good state; only a passing check replaces it. |
| m3 soft cap note said 15 but code allowed 30; hard cap 60 unreachable | FIXED | Soft-cap stop is `min(hard_cap, soft_cap + extra_steps)` = 45 by default, with a `Step cap reached` budget line; the hard cap is checked first; the plan cap is 40 steps. |
| m4 stop or pause during the final check still marked done | FIXED | Final check goes through `_mark_done` only when no stop or pause is pending; a last step that is done resumes correctly. |
| m5 mission lock owner put into benchmark `_active` | FIXED | Lock owners live only in `_active_gpu`; `_active` holds only benchmark run ids. |
| m6 corrupt mission record vanished and could not be cleared | FIXED | The unreadable file is logged with its name and `clear` removes it; active missions are kept. |
| m7 `mission_id` validation only blocked slashes | FIXED | `_read_record` accepts `[A-Za-z0-9._-]+` only and rejects `..`. |
| m8 Ultra and Bubba read-only checks attached memory and graph tools | FIXED | Read-only turns attach no memory or graph tools (`and not read_only`). |
| m9 newest-mission pick could take the older of two in the same second | FIXED | `created` uses a microsecond timestamp. |
| m10 chart bar colours fixed hex from Python, low contrast in dark | FIXED | `public_bench.BENCH_COLORS` returns `var(--bench-...)`; 19 `--bench-*` variables exist in both themes; all 19 pass 4.5:1 in light and dark (theme check `chart_bar_contrast_both_themes`). |
| m11 light CodeMirror syntax colours under 4.5:1 | FIXED | Light syntax colours darkened to `#c23a00`, `#006b44` and `#c00000`; minimum syntax contrast is 5.03 in light (check `contrast_light_syntax`). |
| n1 settings record saved before model validation | FIXED | The settings record is written only after the model value is checked. |
| n2 Keep of a pending write with missing after snapshot wrote an empty file | FIXED | A missing after snapshot is refused with a plain sentence; no empty file is written. |
| n3 Undo of an applied delete or write skipped free-space check | FIXED | Undo writes check free space first and refuse plainly when the drive cannot fit the file. |
| n4 `waiting_user` holds the shared GPU lock while the user decides | OPEN (not changed) | Deliberate: a mission owns the one machine lock for its whole run, so another mission stays `queued` and nothing changes the project while the user reviews. Releasing it would let a benchmark or fine-tune start and then block the mission on resume. Recorded as a design choice, not a defect. |
| n5 missing change id counted as resolved without a count | FIXED | A missing change id counts as rejected in the waiting summary. |
| n6 pause during planning is honoured only after the plan call returns | OPEN (not changed) | Pause and Stop land at the step boundary and never mid-call; the planning call is capped by the 10-minute call timeout. This is documented in `100b-long-missions.md`; a hard cancel of an in-flight HTTP call was not added because it would leave the model call running on the server anyway. |

## 2. Tests audit items

| Item | Status | What was done |
| --- | --- | --- |
| B1 vault check exits 1 (40 line refs + one drive phrase) | FIXED | 40 rows applied and the 6 refs that shifted from pass 102 edits re-pointed; `scripts\phase2_vault_check.py` now PASS. |
| B2 guard test failed 5 vault-reset checks | FIXED | Guard now PASS (194 true, 0 false) once the vault check passes. |
| M1 `ask_once` scoping not proven | FIXED | New check drives a real `ask_once` chat: first kind asks, same kind applies, another chat asks again. |
| M2 tier widths self-referential | FIXED | `memoryWidth`, `graphWidth` and `graphHops` pinned to fixed numbers (3/2/1 low up to 12/5/3 bubba). |
| M3 Keep safety and repeat Keep untested | FIXED | Checks: Keep twice refused; Keep refused after an outside edit; Keep refused when a file appeared at a new path. |
| M4 mission planning and check read-only tools untested | FIXED | Checks assert only the five read tools are attached to planning and check calls and that a write call from a read-only turn is refused with a plain sentence. |
| M5 mission timeout and per-step rounds untested | FIXED | `mission_model_call_timeout_fails_plainly` plus `mission_budget_overrun_mid_call_uses_budget_line`; tier rounds set the step budget. |
| M6 resume, rejection and recovery paths untested | FIXED | Checks: all five active statuses turn `paused` on restart; resume with a corrupt checkpoint uses the plan; resume from `failed` runs to `done`; pause releases the lock for a queued mission. |
| M7 theme missing-variable and hardcoded-colour gaps | FIXED | Checks: every used variable defined, missing-var and named-colour sabotage caught, chart bar contrast, syntax contrast, named-colour scan. |
| M8 theme saved choice, selector and page coverage weaker than report says | PARTLY FIXED | A real Node selector-click save-path check now runs (`theme_selector_click_saves_and_moves_pressed`), plus saved-choice respected and boot script order. The Node-absent fallback can still pass without Node; a browser QA run also checked the click and reload path (38 screenshots, 0 console errors). |
| M9 clear-keeps-active and stop-keeps-files unproven | FIXED | Checks: clear keeps an active mission; stop keeps the file and leaves no temp files. |
| m1 stale docstrings and log names in test scripts | PARTLY FIXED | The pass 102 runs are saved under `logs\pass102-*.txt`; the script docstring first lines and fixed `OUT_TXT` names still say pass 99/100b/101. Not renamed because every script writes its own historical log name; touching them is a separate cleanup. |
| m2 check-call token caps and fields not asserted | OPEN | Self-check 512 and review-pass 1024 caps are not asserted in the test; the code was not changed. Small test-only gap. |
| m3 UI claims checked by strings only | PARTLY FIXED | The real browser QA confirmed `pending approval`, `applied · undoable` and the meta line; the string-only assertions in the script were not rewritten. |
| m4 record fields not asserted | PARTLY FIXED | Mission start bad values, created/updated fields and state count fields are covered; `appliedAt` is still not read by a test. |
| m5 mission route validation untested | FIXED | `mission_start_bad_values_refused` covers bad `acceptance`, `thinking`, `model` and an over-long goal. |
| m6 plan parsing and append-only not proven | FIXED | `parse_plan_fallback_rules` and `event_log_append_only_records`. |
| m7 loose poll marker and page behaviour | OPEN | Poll marker remains a loose match; page never starts work itself is by code review and the live QA, not a new automated check. |
| m8 small theme check gaps | OPEN | Boot "before paint" is script order only (as before); CodeMirror bracket theme block not separately asserted. Accepted as low value. |
| m9 one settings check cannot tell reuse from default | OPEN | The older check still sends no `acceptance`/`thinking`; new settings checks cover save order and round-trip elsewhere. |
| n1 `phase8_logic_check.py` has no pass 100a/100b/101 checks | NOTE | Unchanged; it still covers tool precedence, Auto rule, graph path and config guards and passes. |
| n2 launcher 26/27 known false | NOTE | Confirmed 26/27, only `live_website_data_untouched` false. |
| n3 guard 185/190 from vault | FIXED | Guard PASS 194 true / 0 false. |
| n4 run hygiene | NOTE | One run of each script; temp projects removed by the scripts and by this pass. |
| n5 40 pass 101 screenshots exist | NOTE | Left in place; new pass 102 images use `pass102-*` names. |

## 3. Docs audit items

| Item | Status | What was done |
| --- | --- | --- |
| B1 vault check FAIL (40 refs + drive phrase) | FIXED | Line table applied, line 3 rewritten, refs shifted by pass 102 edits re-pointed; `phase2_vault_check.py` PASS (1801 log refs, 0 missing; 49 vault notes; 0 forbidden name, drive-letter and control hits). |
| M1 README row said "vault check PASS" for pass 101 when it failed | FIXED | The check now really passes; the 101 row keeps the true words and the new 102 row records PASS with the real numbers. |
| M2 README row 80 grouped six reports | FIXED | Rows 98, 99, 99b, 100a, 100b, 101 and 102 now have their own rows; old diagnostic-suite rows and the two 93 rows were merged to stay at exactly 80 lines; the Rules section now states one row per fix pass and one row for each new report. |
| M3 checkpoint rule stated too narrowly | FIXED | `100b-long-missions.md`, `Coding Workspace.md` and `Words List.md` now say: written after a passing step check and in ask mode when the mission waits at `waiting_user`; a failed check never overwrites the last good state. |
| M4 `Server and Ports.md` out of date | FIXED | Dated pass 98 to 102 update in the Status line and the 8089 row: nine tabs, `theme-boot.js`, CodeMirror bundle, route groups (chat, votes, fine-tuner, benchmarks, `/api/coding/`, six mission routes), data folders under `website\data\`, old Phase 8 numbers marked as history, links to `Trainer Website` and `Coding Workspace`. |
| M5 `Trainer Website.md` stale for the coding passes | FIXED | Pass 100a/100b/101/102 update notes in both coding sections, the ten tools corrrection, the coding and mission route rows in the API table, static-file line marked as Phase 8 history with the newer files, data folder row, theme counts updated. |
| m1 wrong backup count in 100a | FIXED | 289 files, 16,655,938 bytes. |
| m2 100a Files changed omitted `98-coding-workspace.md` | FIXED | Added with the line-ref note. |
| m3 `appliedAt` wording | FIXED | Says it is set only when Keep applies the change. |
| m4 contradictory screenshot wording in 101 | FIXED | "no old screenshots were replaced or deleted". |
| m5 "only remaining literal" sentence in 101 | FIXED | Says no colour literal remains in `app.js`, `index.html` or theme-driven CSS; `--pb-bench` is set from run data with a variable fallback. |
| m6 stale `config\coding.json` comment header | FIXED | Now "(pass 99b + 100a + 100b + 102)" with a pass 102 sentence. |
| m7 stale `config\website.json` comment | FIXED | Added pass 100b, pass 101 and pass 102 sentences. |
| m8 `thinkingTiers` comment named `candidate_k` as a key | FIXED | Says `memoryWidth`; `candidate_k` is 2 times it, max 50. |
| m9 `selfCheck`/`reviewPass` precedence hidden | FIXED | Comment says `reviewPass` wins when both are true; Bubba runs the review pass. |
| m10 "report and log say so" for Low planning tier | FIXED | 100b now says the planning call uses the Low tier only (the event log does not record the tier). |
| m11 restart wording in 100b and Coding Workspace | FIXED | "any active mission becomes `paused`". |
| m12 site state labels missing from Words List | FIXED | `pending approval`, `applied · undoable` and `Waiting for you` added to the Change log and `waiting_user` rows. |
| m13 theme terms lack plain meanings | FIXED | Words List rows for `aria-pressed`, `prefers-color-scheme` and CSP (Content Security Policy); CSP plain meaning also in `Trainer Website.md`. |
| n1 other old unpaired line refs on report lines | PARTLY FIXED | The refs listed for `93-code-fix-pass-2.md` line 14 and the flagged `89`/`92` refs were re-pointed; the remaining unpaired old refs in `13`, `89`, `90` and `92` (free-text refs the check does not pair) stay as dated history. |

### Report claims corrected to match the code

- `100a`: Keep free-space check applies to write, create and edit only (rename, delete and make folder need none); `appliedAt` set only when Keep applies; backup count 289 files.
- `100b`: read-only planning and check calls offer and allow only the five read tools and attach no memory or graph tools; fine-tune start and export take the shared lock (409 when busy); 4-hour budget checked before every step and model round; checkpoint written after a passing check and at `waiting_user`, never overwritten by a failed check; soft cap stops at 45 steps, hard cap 60 is a ceiling; planning Low tier not logged; any active mission becomes paused on restart.
- `101`: 146 colour variables (127 + 19 `--bench-*`), chart bar colours are variables, syntax colours pass 4.5:1, theme test 35/35, no colour literal left, no old screenshots replaced or deleted.

## 4. Checks (real numbers, pass 102)

| Check | Result | Log |
| --- | --- | --- |
| `scripts\coding_chat_test.py` | 108/108 PASS | `logs\pass102-coding-chat-test.txt` |
| `scripts\coding_workspace_test.py` | 119/119 PASS | `logs\pass102-coding-workspace-test.txt` |
| `scripts\coding_mission_test.py` | 46/46 PASS | `logs\pass102-coding-mission-test.txt` |
| `scripts\website_theme_test.py` | 35/35 PASS; 19 chart colours; min text contrast 4.84 light / 5.03 dark; min syntax 5.03 light; Node selector click save path PASS | `logs\pass102-website-theme-test.txt`, `logs\pass101-website-theme-test.json` |
| `scripts\phase8_logic_check.py` | PASS | `logs\pass102-phase8-logic.txt` |
| `scripts\phase9_service_guard_test.py` | PASS (194 true, 0 false) | `logs\pass102-phase9-guard.txt` |
| `scripts\phase2_vault_check.py` | PASS (1801 log refs, 0 missing; 49 vault notes; 0 bad names/drive/control hits) | `logs\phase2-vault-check.json` |
| `scripts\launcher_check.py` | 26/27, only known false `live_website_data_untouched` | `logs\pass102-launcher-check.txt` |
| `py_compile` (10 scripts) | PASS | terminal output exit 0 |
| `node --check` (`app.js`, `theme-boot.js`, `codemirror.bundle.js`) | PASS | terminal output exit 0 |

Deferred as told: `scripts\finetune_bench_test.py` and `scripts\phase8_smoke.py`; no model load, no GPU work, no fine-tune run.

## 5. Browser QA

- Temp site copy under `tmp\qa102\site`, temp data folder under `tmp\qa102\data`, temp project with sample files, two seeded changes (one pending approval, one applied undoable), dead upstream ports (19980/19984/19987/19988) so the live stack was never called, headless Chromium from the local ms-playwright folder.
- 38 screenshots in `logs\qa\` with `pass102-` names: all nine tabs in Light and Dark at 1920x1080 and 1366x768 (36), plus the Coding Change log view at 1920x1080 in both themes (2). Result record: `logs\qa\pass102-qa-result.json`.
- Result: 0 horizontal-overflow cases, 0 console errors, theme and choice correct on every shot (light/light, dark/dark), selector click saved `dark` to `bubba-theme`, reload restored dark, `aria-pressed` moved, click back to light restored light. Change log showed `pending approval` and `applied · undoable` in both themes.
- Viewed screenshots: Overview light and dark, Chat dark, Coding light and dark at both sizes, Coding Change log light and dark, Benchmarks dark at both sizes, Fine-tuner dark 1366, Models light 1366. No fault was seen: dark pages have no light patches, light editor syntax colours are readable, buttons/badges/status bars/toasts match the theme. The remaining 30 images were not opened by eye; they were checked by the automated theme, overflow and console checks above.
- One QA-script fault found and fixed during the run: the first dark pass and the light Change log shot were taken without setting the theme, so they were light; the script now clicks the real selector per theme before each shot and the final set is correct.

## 6. Still open and why

- Code n4 (`waiting_user` holds the lock) and n6 (pause during planning waits for the call): deliberate design, not changed.
- Tests m1 docstrings and log names, m2 check-call token-cap assertions, m3 string-only UI assertions, m4 `appliedAt` assertion, m7 poll marker, m8 boot-order depth, m9 old settings check: small test-only gaps left open; none hides a code defect, and the real browser QA covers the UI path.
- Docs n1 remaining unpaired old refs in `13`, `89`, `90`, `92`: history only; the refs the vault check reads are all valid.

## 7. What the owner must do

- Nothing for the code. The live stack was not touched; restart it only when convenient to pick up the pass 102 server changes (read-only mission turns, separate mission chat store, fine-tune lock, deadline checks).
- If the owner wants the two open design points changed (release the lock while a mission waits for Keep/Undo, or cancel an in-flight planning call), say so in a later pass.
- Full bench and the offline smoke test stay for a quiet-machine run as before.

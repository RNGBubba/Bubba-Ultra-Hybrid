# Pass 142i-fixes: five breaks from the user-test walk

Date: 2026-12-29. Repo: `the project root`, branch `main`, start HEAD `600833c`. Local only, never pushed. Commit on `main` as MrBubba; pushed: no.

## Outcome

Pass 142i-fixes fixes exactly the five breaks found in the row 12 to 27 user-test walk (`GamePlan/142i-usertest-rows19-27.md`) and leaves every other behavior alone. A user theme activated in the theme list now keeps its colours on every tab after a tab switch with no refresh. The Services Memory card shows `memory models idle` when no memory model is loaded. Agent Hub Reset to template restores the create-time role and job for custom agents, so the confirm text "Your edits are lost" is true. The example theme download note names the example pack, not Sepia. Bad settings JSON clears and hides the old dry-run preview rows, and the single 400 network log line is the only console noise. Port 8090 was down at pass start with a stale pid record; the start code does not let a stale pid record block a start, the cause of FreeDive exiting was not proven, and no code was changed for it. The owner stack was stopped and started cleanly to load the Python changes, the owner data was restored from a pre-walk snapshot, and the stack is left running and healthy on 8080, 8084, 8087, 8088, 8089 and 8090 with no model loaded and no GPU work done.

## Backup

`python -B scripts/backup.py --label "pre-142i-fixes"` printed `RESULT: PASS`. Log printed at start: backup `backups/slot1/2026-12-29`, 606 files / 30,787,732 bytes; backups total after = 254,666,774 bytes. The slot held the same-day pass 142i walk backup, so the old slot copy was rotated after the verified copy.

## What changed

- Theme preview after Activate (`website/theme-editor.js` line 1197, `hashchange` listener): the listener now calls `themeClearPreview()` and returns when `themeIsDirty()` is false, and only calls `themeApplyPreview(...)` for a dirty draft. After activating a theme the editor draft is clean, so a tab switch no longer re-applies the old draft preview over the active theme CSS.
- Example theme note (`website/theme-editor.js` line 1106): the note now reads `Downloaded the example theme pack (based on Sepia). Edit theme.json in it, then import the pack.`
- Memory manager flag (`scripts/memory_service.py` line 713, `manager_state`): returns `"gpu_pair_loaded": len(loaded) == 0` beside `loaded`.
- Memory card (`website/app.js` lines 2037 to 2039, `renderServices`): normalizes an object `loaded` map to its keys, so loaded models show as `models loaded: ...` when children are up. When the list is empty and the manager has the `gpu_pair_loaded` key, the foot line shows `memory models idle`. A true value from `len(loaded) == 0` means the pair is not loaded, so the card checks the key and the normalized empty list, not the old `=== false` test.
- Agent Hub create-time values (`scripts/agent_hub.py` lines 522, 680 and 750 to 751): `create` stores `template_role` and `template_job` for custom agents; `_read_meta` reads both keys back; `reset` restores `meta["role"]` and `meta["job"]` from them before rebuilding `agents.md` with `_template_for`. For older custom agents with no stored create-time values, reset keeps the current role and job as a safe fallback.
- Bad settings JSON (`website/app.js` line 13710, `initSettings` import catch): before setting the error note, the catch empties `#settings-import-preview` and sets `hidden = true`. The server still answers 400 for bad JSON, so the browser logs one 400 resource line by design; there are zero page or script errors.

## Stale pid record and port 8090

What was seen in the pass 142i walk: port 8090 refused connections while `logs/bubba-pids.json` named a FreeDive pid that was not alive, and a fresh start fixed it. What this pass checked and found:

- `scripts/start_bubba.py` reads `logs/bubba-pids.json` only to keep the record map. For each service a stale entry for a dead PID with a closed port is not trusted: the start sees the port closed, launches the service and overwrites `pids[name]`. If a service already answers `/health` with its own name, `record_skipped` records the real port owner or clears the entry. A stale pid record therefore cannot block a start with the current code; a foreign open port still fails the start on purpose.
- `scripts/stop_bubba.py` checks the exact PID, image and script before any kill or shutdown POST. In this pass the stop step printed `[skip] freedive on 127.0.0.1:8090 already stopped (process is gone); skipped`, so a stale dead entry does not block a stop either.
- Fresh observation this pass: before the first stop of this pass, the `freedive` record from the previous clean start (pid 4008) also pointed at a process that was already gone, so 8090 was down again. The cause of FreeDive exiting after a healthy start was not proven from the available logs or code; the start brought FreeDive back and `/health` answered 200 on 8090. No code was changed for this observation.

## Live checks (33/33 PASS, 0 page/script console errors)

Command: `python -B scripts/qa_142i_fixes_browser.py` against the real site on `http://127.0.0.1:8089`, new headless browser walk at 1366x768 and 390x844. Evidence: `logs/pass142i-fixes-browser.json` and screenshots `logs/qa/142i/fix-*.png`. The walk also confirms the captured stale draft preview is present before Activate and is cleared on every tab after Activate.

| User-test row | Scope re-walked this pass | Result | Proof in the walk |
| --- | --- | --- | --- |
| Row 12a Memory card | The failed Memory card idle text | **PASS** for this step | Card foot reads `health 200 · ... · memory models idle · ...` at both widths; `/stats` `manager` has `loaded: {}` and `gpu_pair_loaded: true`. |
| Row 18a Agent reset | The failed Reset to template step | **PASS** for this step | Created `QA 142i Agent` with role `Brain` and job `Plan QA work`, edited role to `QA Tester Walk` and the text, pressed Reset to template; confirm text says edits are lost; after reset the role is `Brain`, the job is `Plan QA work`, the text has no `QA Tester Walk`, and `is_template` is true. Test agent deleted. |
| Row 22 Theme list and Activate | The failed Activate plus tab switch step | **PASS** for this step | Activated user theme `QA 142i Theme` with paper `#e8e8e8` and accent `#2a5d9e`; across Overview, Chat, Coding, Models, Agents and Settings with no refresh every tab computes `#e8e8e8` and `#2a5d9e` and has no inline preview variable. Other row 22 steps (top-bar buttons, F5, active delete, restart) passed in the pass 142i walk and were not re-walked here. |
| Row 24 Export example note | The example theme note defect | **PASS** for this step | Download example theme note reads `Downloaded the example theme pack (based on Sepia)...`, not the old Sepia sentence. |
| Row 25 Import bad JSON | The bad JSON preview defect | **PASS** for this error path | A valid export preview first shows rows; then bad JSON shows `That file is not valid JSON...`, preview `hidden` is true, visible is false, rows 0 and text empty. Exactly one network log line: 400 on `/api/settings/import`; page/script errors 0. |

A temporary store check (`logs/pass142i-agent-store-check.txt`) proves the `template_job` restore path directly: it created a custom agent with role `Brain` and job `Plan QA work`, edited the stored meta role and job to `Edited Role` and `Edited job text`, called `AgentHub.reset`, and got back role `Brain`, job `Plan QA work` and template text with no edited values (`RESULT: PASS`).

Screenshots viewed: `logs/qa/142i/fix-row22-overview-1366x768.png` and `fix-row22-settings-1366x768.png` (user theme accent and paper), `fix-row12-memory-1366x768.png` and `fix-row12-memory-390x844.png` (Memory card with `memory models idle`), `fix-row18-agent-reset-1366x768.png` (role `Brain` and job `Plan QA work` in the editor), `fix-row24-example-note-1366x768.png` (example pack note), `fix-row25-bad-json-1366x768.png` and `fix-row25-bad-json-390x844.png` (error note with no preview rows). No sideways scroll at 390.

## Test suites (real counts)

| Suite | Result |
| --- | --- |
| `scripts/qa_142i_fixes_browser.py` (live) | PASS 33/33, 0 page/script console errors, 1 expected 400 network log |
| `scripts/pass142e_test.py` | PASS 24/24 |
| `scripts/pass142f_test.py` | PASS 19/19 |
| `scripts/pass142g_test.py` | PASS 31/31 |
| `scripts/pass142h_test.py` | PASS 30/30 |
| `scripts/qa_142e_browser.py` (live rerun) | PASS 85/85, 0 console errors |
| `scripts/qa_142f_browser.py` (live rerun) | PASS 93/93, 0 console errors |
| `scripts/qa_142g_browser.py` (live rerun) | PASS 85/85, 0 console errors |
| `scripts/qa_142h_browser.py` (live rerun) | PASS 91/91, 0 console errors |
| `scripts/website_theme_test.py` | PASS 39/39 |
| `scripts/website_theme_v2_test.py` | PASS 44/44 |
| `scripts/website_agents_test.py` | PASS 28/28 |
| `scripts/website_settings_test.py` | PASS 27/27 |
| `scripts/website_settings_v2_test.py` | PASS 48/48 |
| `scripts/website_attachments_test.py` | PASS 27/27 |
| `node --check website/app.js` and `node --check website/theme-editor.js` | PASS |
| `python -m py_compile scripts/memory_service.py scripts/agent_hub.py` | PASS |

The retained older script `scripts/qa_132c_theme_browser.py` printed `BROWSER QA: FAIL` (11 of 17 checks). Six light-mode checks failed because this machine's page opens in dark mode and the script reads and edits `.light` values without selecting Light mode first; the theme product suites `website_theme_test.py` and `website_theme_v2_test.py` and the new theme live walk all pass. This old script was not changed in this pass.

## Review and Doc Auditor

- Review sub-agent: done before the Doc Auditor (scores: spec 8, design 6, correctness 8, quality 8). It confirmed the five fixes and evidence counts are sound. Fixes made: the row table now states the exact re-walked scope for each row and says the other row 22 steps were not re-walked here; added `logs/pass142i-agent-store-check.txt` to prove the `template_job` restore path when the stored meta job is edited; removed the two debug fields from the walk script and reran it 33/33; kept the requested `gpu_pair_loaded: len(loaded) == 0` expression and documented that its true value means idle and the card checks the key with the normalized empty list; the older custom agent fallback (no stored create-time role or job) is stated as a remaining limit. Not changed: the compact one-line edits keep existing line numbers for older reports; the retained `qa_132c_theme_browser.py` dark-mode assumption is stated in the suite table and limits, not touched.
- Doc Auditor: `python -B scripts/phase2_vault_check.py` printed `RESULT: PASS` after the fixes (unresolved wikilinks 0, log refs missing 0, forbidden personal name hits 0, drive-letter hits 0, control character hits 0); `doc_test_counts_check` passed with 34 counts checked and 0 issues; `GamePlan/README.md` is 80 lines and `README.md` is 77 lines.

## Limits and what was not tested

- No model was loaded and no GPU work ran. Memory idle was proven with no model loaded; the `models loaded: ...` branch when embed or rerank children are up was not run because it needs a model load.
- Rows 12b, 12c, 13c, 14, 15 memory save, 16 Keep/Undo, 17 and 18b still need a model and were not tested in this pass.
- The live browser was headless at 1366x768 and 390x844. No physical phone, touch keyboard, or second browser engine was tested.
- Custom agents created before this fix have no stored create-time role and job; Reset keeps their current role and job as the plain fallback.
- Bad settings JSON still logs one 400 network line from the server refusal; the preview rows and all page script errors are clean. Applying a real settings import was not done.
- The cause of the port 8090 FreeDive exit was not proven; only the stale-pid safety of start and stop was verified. No code was changed for it.
- Owner data was restored from a pre-walk snapshot and the stack was restarted clean; the temporary QA theme, agent, endpoint, chats and project folders were removed.

## Owner items

- Nothing is needed to use the build. Start the stack and open the site: Activate a user theme and move across tabs, check Settings > Services for `memory models idle`, edit a custom agent and press Reset to template, download the example theme, and try bad settings JSON.

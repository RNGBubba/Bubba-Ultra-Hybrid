# Pass 133 — QA swarm fixes

Date: 2026-12-28. Base commit: `6ed2a4afa0ae7a1bf43da551fc7fde9454475a61`. Backup before edits: `logs/pass133-backup.txt` (main backup + slot `2026-12-28`, 532 files, 24,269,264 bytes, PASS; backups total about 248 MB, cap 400 GB). Sources: `GamePlan/Audit-SWARM-1-code.md`, `GamePlan/Audit-SWARM-2-user.md`, and the install traps in the pass brief. `plans/qa-swarm-fixes.md` does not exist in this repo; work used the two audits and the brief.

Tests for this pass were added to `scripts/launcher_check.py` (install traps and UI markers), `scripts/website_agents_test.py` (Agent Hub prompt, ids, history, defaults, Stop, Clear, acceptance), `scripts/website_settings_v2_test.py` (restart note, removed no-op keys, theme example/slot markers), `scripts/website_concurrency_test.py` (maxTurns cap), `scripts/walkthrough_fixes_test.py` (neutral badge), and existing `website_settings_test.py` key list.

## Audit SWARM 1 — code and features

### B1 — BLOCKER — `agents.md` text never reaches the model — FIXED
- What was wrong: the System prompt for Agent Hub chat and sub-agent picks used only the agent name, model and reasoning; its saved text was ignored.
- Change: `scripts/website_service.py:6722` (`_agent_prompt_prefix`) builds `Agent instructions (<name>):` plus the saved text; it is prepended in `_chat_impl` at `scripts/website_service.py:5086` and in `_coding_chat_impl` at `scripts/website_service.py:6024`; `agent_chat` now passes `req["subagent"] = aid` at `scripts/website_service.py:6766`.
- Test: `scripts/website_agents_test.py` check `agent_chat_prompt_includes_agent_text` (inspects the real outgoing model request).

### M1 — MAJOR — Agent Hub chats pollute Chat history and overwrite Chat defaults — FIXED
- Change: one stable id per agent (`agent-<id>`) at `scripts/website_service.py:6753`; `list_chats` skips `agent-` ids at `scripts/website_service.py:4288`, and chat search skips them too; `_write_defaults("chat", ...)` is skipped for `usage_source == "Agents"` at `scripts/website_service.py:4972`. Client loads the saved agent chat (`website/app.js:10234`, `loadAgentChat`).
- Test: `scripts/website_agents_test.py` checks `agent_chat_stable_id_history_and_defaults` and `agent_chat_clear_deletes_history`.

### M2 — MAJOR — Project-linked Chat cannot show or approve file changes; no approval picker — FIXED
- Change: `#chat-acceptance` picker in `website/index.html:228` (ask / ask_once / auto), saved with chat picks in `website/app.js`; `_normalize_prefs` accepts `acceptance` for Chat too at `scripts/website_service.py:4219`, and chat defaults start with `acceptance: "ask"`. `appendChatChanges` at `website/app.js:2399` renders pending changes in a Chat reply with Keep/Undo (calls `/api/coding/changes/keep|undo`) and an Open Coding > Changes link.
- Test: `scripts/website_agents_test.py` check `chat_acceptance_pref_accepted`; `scripts/launcher_check.py` check `pass133_ui_markers_present`.

### M3 — MAJOR — Main Chat has no Stop — ALREADY FIXED (pass 131b)
- Stop button `#chat-stop`, `stopChatTurn`, streaming `/api/chat/stream` and `/api/chat/stop` already exist; no second fix. Note kept in the report.

### M4 — MAJOR — Main Chat does not stream — ALREADY FIXED (pass 131b)
- `runChatStream` and NDJSON `/api/chat/stream` already exist; no second fix.

### M5 — MAJOR — FreeDive settings saved but never read — FIXED
- Change: removed no-op `enabledDefault` and `orchestratorHook` from `config/freedive.json`; `maxTurns` is now read by `scripts/freedive_orchestrator.py:138` and cuts a task's step list to that number. `scripts/website_settings_test.py` key list now names `freedive.json::maxActionsInARow`.
- Test: `scripts/website_concurrency_test.py` check `orchestrator_max_turns_caps_steps`; `scripts/website_settings_v2_test.py` check `settings_restart_note_and_noop_keys`.

### M6 — MAJOR — Coding-chat Stop only aborts the page — ALREADY FIXED (pass 131c), client improved
- Server cancel token and `/api/coding/chat/stop` already exist. This pass waits for the server `ended` reply before aborting the page (with an 8 s fallback) and says "Stopped by you. The server turn ended and the text so far is kept in History." at `website/app.js:9277` area.
- Test: covered by `scripts/stop_tool_cancel_test.py` and `scripts/coding_chat_test.py`; text marker in `scripts/launcher_check.py` (`pass133_ui_markers_present`).

### M7 — MAJOR — Agent Hub chat: no Stop, no durable history — FIXED (timeout unchanged)
- Change: `#agents-chat-stop` at `website/index.html:940` aborts the page request and calls `/api/chat/stop`; history loads from the stable agent chat id; AbortController added in the Agent Hub form. The 10-minute timeout value stays (Stop now ends a long turn).
- Test: `scripts/website_agents_test.py` checks `agent_chat_stop_route_ok`, `agent_chat_stable_id_history_and_defaults`, `neutral_template_ui_markers`.

### m1 — MINOR — No temperature/seed control — LEFT
- Needs new prefs, composer controls and payload fields in both Chat and Coding; not a clean small edit. Listed for a later pass.

### m2 — MINOR — No retry/regenerate — LEFT
- Needs a new last-message action that re-sends without a duplicate user bubble; left for a later UI pass.

### m3 — MINOR — Dead diagnostics Refresh binding — FIXED
- Change: added the missing `id="dg-refresh"` button in the Diagnostic card head at `website/index.html:1533`.
- Test: `scripts/launcher_check.py` check `pass133_ui_markers_present`.

### m4 — MINOR — Chat cannot attach files — FIXED as an honest note
- Change: Chat empty state now says "Chat is text-only; use Coding for file context." (`website/index.html`, `website/app.js` reset text).
- Test: `scripts/launcher_check.py` check `pass133_ui_markers_present`.

### m5 — MINOR — Source-string tests instead of behavior — LEFT (partly)
- Added the real prompt-content assertion for `agents.md` (proves B1). Converting the other node/UI checks to a DOM harness is a larger change, left for later.

### m6 — MINOR — Compare blocks always shown — FIXED
- Change: `syncBmKind` in `website/app.js` now hides `#bm-part-compare-block` for full runs and `#bm-full-compare-block` for part runs.
- Test: marker/behavior check in `scripts/launcher_check.py`; `scripts/website_concurrency_test.py` not affected.

### m7 — MINOR — Agent Hub Clear does not clear saved data — FIXED
- Change: Clear asks for confirm, posts `/api/chat/delete` with `{tab:'chat', chat_id:'agent-<id>', confirm:'DELETE'}`, then empties the view.
- Test: `scripts/website_agents_test.py` check `agent_chat_clear_deletes_history`.

## Audit SWARM 2 — first-time user walk

1. **blocker — Chat has no Stop** — ALREADY FIXED (pass 131b). No second fix.
2. **major — `download-bubba.cmd` window closes before the result is read** — FIXED. Added `:maybe_pause` at `download-bubba.cmd:68`; it pauses only when launched from Explorer (command line has `/c ""`) and is called before every error exit and before RESULT PASS/FAIL. `download-bubba.sh` notes to run from a terminal. Test: `scripts/launcher_check.py` check `download_scripts_keep_result_readable`; `scripts/test_download_scripts.py` PASS.
3. **major — Python 3.11 vs 3.12 mismatch** — ALREADY FIXED; verified. `Start-Bubba.cmd` already says "Python 3.12 or newer"; test assertion added in `scripts/launcher_check.py` (`install_docs_are_consistent`).
4. **major — one-time `phase3_slot_config.py` rule unclear** — FIXED. README and START now say the same rule for any fresh copy, clone or moved folder; START step 7.3 has the Auto line; the launcher fails early with a plain line when `config/llama-swap.yaml` is missing and names `python -B scripts/phase3_slot_config.py` (`scripts/start_bubba.py:254`). Test: `scripts/launcher_check.py` checks `install_docs_are_consistent` and `start_bubba_lfs_and_config_guidance`.
5. **major — Git LFS pointer files pass the launcher check** — FIXED. Added `is_lfs_pointer` at `scripts/start_bubba.py:158` and `file_problem` at `:170`; `missing_files` at `:189` reports pointer files and the launcher prints `git lfs install` plus the release-archive rule. Test: `scripts/launcher_check.py` checks `lfs_pointer_detected_as_not_real_file` and `start_bubba_lfs_and_config_guidance`.
6. **major — port-in-use message has no next step** — FIXED. Both messages now print "Close the program using this port (or run Stop-Bubba.cmd), then run Start-Bubba.cmd again." at `scripts/start_bubba.py:276` and `:335`. Test: `scripts/launcher_check.py` check `start_bubba_lfs_and_config_guidance`.
7. **major — Services lede says "Folders tab"** — FIXED. Now "Settings > Folders" in `website/index.html`. Test: `scripts/launcher_check.py` check `pass133_ui_markers_present`.
8. **minor — START memory recall uses fragile curl JSON** — LEFT. The curl form with escaped JSON is already present and works in cmd.exe; a click-path walk needs a UI check that this pass did not run. Listed.
9. **major — llama-swap down message has no next step** — FIXED. `_model_down_message` now adds "Start the stack with Start-Bubba.cmd, then send again." for local (`scripts/website_service.py:4003`) and a Models-tab next step for endpoints (`:4001`). Test: `scripts/launcher_check.py` check `model_down_messages_give_next_step`.
10. **major — raw HTTP 500 instead of a plain model-load message** — FIXED (plain error added pass 131c; next step improved now). `scripts/model_sources.py:165` now says to check the models folder (`download-bubba.cmd`), run `python -B scripts/phase3_slot_config.py`, and check GPU memory, with raw server text kept in `details`. Test: `scripts/launcher_check.py` check `model_down_messages_give_next_step`; `scripts/model_sources_test.py` and `scripts/modes_test.py` PASS.
11. **minor — Chat empty state says "when you pick a local model"** — FIXED. Now "Auto picks a local model for you; you can change it in the Model list." in `website/index.html` and `website/app.js`. Test: `scripts/launcher_check.py` check `pass133_ui_markers_present`.
12. **minor — "Clear chat" reads like delete** — FIXED. Button is now "New chat", title says the old chat stays in History, and the status line says the same. Test: `scripts/launcher_check.py` check `pass133_ui_markers_present`.
13. **minor — reasoning failure reason only in tooltip** — FIXED. `refreshReasoning` (`website/app.js:11717`) shows a visible `#chat-reasoning-note` under the picker (`website/index.html:223`). Test: markers in `scripts/launcher_check.py`.
14. **minor — START step 3 tells user to pick a model though Auto is selected** — FIXED. START step 3 now says "Auto is fine; leave it or pick bubba-4b by hand." Test: `scripts/launcher_check.py` check `install_docs_are_consistent`.
15. **major — Coding Send with no project does nothing** — FIXED. `cwSendCodingChat` shows the note and toast "Press New project or Open folder first." (`website/app.js:9194`) and the Coding empty state says the same. Test: marker in `scripts/launcher_check.py`.
16. **major — linked-project Chat has no change controls** — FIXED (same fix as SWARM-1 M2). `appendChatChanges` at `website/app.js:2399`; test markers and acceptance check as above.
17. **minor — Change-log note wording wrong for pending changes** — FIXED. Now "Keep applies a pending change; Undo rejects it or puts the old text back." in `website/index.html`. Test: marker in `scripts/launcher_check.py`.
18. **major — Coding Stop does not confirm server stop** — ALREADY FIXED server side (pass 131c); client improved this pass to wait for `ended` and show what stayed (see SWARM-1 M6).
19. **major — editor opens whole large file with no warning** — FIXED. `cwOpenFile` adds a plain size note and toast above 2 MiB (`website/app.js:8291`); the footnote now says the model's `read_file` pages while the editor opens a whole file. Test: marker in `scripts/launcher_check.py`.
20. No defect found in the audit; no action.
21. **major — Settings restart note never shown** — FIXED. `restart_note` helper at `scripts/website_settings.py:817`, returned on save (`:1023`) and reset (`:1059`) as `restart_note`; `renderSettings` shows it in `#settings-note` (`website/app.js:10841` and `:10859`). Test: `scripts/website_settings_v2_test.py` check `settings_restart_note_and_noop_keys`.
22. **minor — Reset to default has no confirm** — FIXED. Confirm added at `website/app.js:10847`. Test: `scripts/website_settings_v2_test.py` check `settings_restart_note_and_noop_keys`.
23. **polish — hero link label does not name Settings > Graph** — FIXED. Label now "Open the graph (Settings > Graph)". Test: `scripts/launcher_check.py` check `pass133_ui_markers_present`.
24. **major — Appearance has no slot list or example theme** — FIXED. Added the slot-list/example line and a "Download example theme" button (`website/index.html:993`) wired at `website/theme-editor.js:952` to `/api/themes/export?id=sepia`. Test: `scripts/launcher_check.py` markers and `scripts/website_settings_v2_test.py` check `settings_restart_note_and_noop_keys`.
25. **minor — phone top bar grid has 4 columns for 5 tabs** — FIXED. `website/styles.css:1420` is now `repeat(5, minmax(0, 1fr))`. Test: `scripts/launcher_check.py` check `pass133_ui_markers_present`.
26. **minor — no visible Overview entry** — FIXED. Brand small text is now "Overview · Local model room". Test: marker in `scripts/launcher_check.py`.
27. **minor — Agents "!" badge and "not customized yet" sound like an error** — FIXED. Badge is hidden and empty, tag says "Template", header count says "N on template" or "All edited" (`website/app.js`). Test: `scripts/website_agents_test.py` check `neutral_template_ui_markers`; `scripts/walkthrough_fixes_test.py` check `agents_badge_label_matches_tooltip`.
28. **minor — Models heading hard-codes "Seven models"** — FIXED. Now "Local models, one front door." Test: marker in `scripts/launcher_check.py`.
29. **polish — owner TODO in START** — FIXED. Removed the TODO sentence from START requirements. Test: `scripts/launcher_check.py` check `install_docs_are_consistent`.

## Left on purpose
- SWARM-1 m1 temperature/seed control, m2 retry/regenerate: real features, not clean small edits.
- SWARM-1 m5 full DOM harness for source-string checks: bigger test change; the B1 prompt assertion was added.
- SWARM-2 #8 PowerShell-safe/click-path memory recall in START: needs a UI walk that was not part of this pass.
- Audit "Suggestions" extras (chat export, running-turn hint after reload, server-valued agent history limit): not requested as defects.

## Suite results (2026-12-28)
All named suites ran with temporary fake tool stubs on 127.0.0.1:8084, 8087, 8088 for the live-service suites (browser_service, coding_mission, mcp, skills, phase9 guard), then the stubs were stopped and the ports checked closed. No model load, no GPU, no `C:` writes except Windows temp logs from tools. Logs are under `logs/pass133-*.txt`.

- model_sources_test PASS, modes_test PASS, stop_tool_cancel_test PASS, website_commands_test 51/51, website_history_test 44/44, coding_chat_test 112/112, coding_workspace_test 128/128, website_settings_test 25/25, website_settings_v2_test 39/39, website_theme_test 38/38, website_theme_v2_test 36/36, walkthrough_fixes_test 18/18, website_reasoning_test 13/13, website_limits_test 14/14, website_usage_test 28/28, website_agents_test 28/28, website_concurrency_test 17/17, website_data_check_test 6/6, browser_service_test 33/33, coding_mission_test 46/46, website_mcp_test 27/27, website_skills_test 22/22, do_not_touch_test 327/327, computer_use_extras_test 18/18, notices_test 16/16, freedive_test 14/14, public_bench_controls_test 10/10, public_suites_test 9/9, no_hardcoded_pc_test 4/4, launcher_check 33/33, phase2_vault_check PASS, phase9_config_validate_test PASS, phase9_service_guard_test PASS, py_compile PASS, `node --check website/app.js` and `website/theme-editor.js` PASS. `scripts/test_download_scripts.py` PASS.
- No file covered by `finetune_bench_test.py` changed, so it was not rerun.

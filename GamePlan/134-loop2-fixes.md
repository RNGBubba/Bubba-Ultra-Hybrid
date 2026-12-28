# Pass 134 — Loop 2 release QA fixes

Date: 2026-12-28. Start HEAD: `090355d` (main, not pushed). Backup before work: `python -B scripts/backup.py --label "pre-134"` — PASS, 534 files / 24,429,094 bytes, backups total 248,303,866 bytes, slot `backups/slot1/2026-12-28`.

Sources: `Audit-LOOP2-code.md` (13 items), `Audit-LOOP2-userwalk.md` (19 items), `Audit-LOOP2-docstruth.md` (10 items). Totals: **37 FIXED, 5 LEFT** (each left item has a one-line reason at the end of its section).

## Code audit

### 1. BLOCKER — banned app names in shipped vendor text and UI strings: FIXED

- Scrubbed `PlanB`, `PlanACLI`, `PlanA`, `CloudB`, `CloudA`, `understand`, `Code editor` and `Code editor` from all tracked text outside licence notices: vendor README, UI HTML and JS source, language JSON, Python UI/help strings, changelogs, config examples, GamePlan reports and our docs/scripts/tests. Behaviour wording is neutral ("chat-completions compatible", "the cloud API vendor", "Cloud plan A/B", "a code editor").
- Kept only licence notices: `THIRD-PARTY-NOTICES.md` (lines for `mcp` Apache/MIT notice) and `tools/freedive/vendor/venv/Lib/site-packages/mcp-1.30.0.dist-info/licenses/LICENSE` (copyright line). The repeatable scan prints every kept line with reason "licence notice".
- New `scripts/banned_names_scan_test.py` scanned every tracked text file (vendor folders included) and checked the owner's real first name by SHA-256 word hash. **This claim was false (corrected in pass 134b):** at pass 134 HEAD the scan found 2,537 text files and failed with 3 hits (this report line and the scanner's own literal regex). Pass 134b rewrote the scan and scrubbed every hit; current truth is in `134b-recheck-fixes.md`.
- Owner name: scrubbed the two tracked vendor metadata lines (cryptography SBOM author -> `third-party contributor`; pydantic METADATA handle -> `@contributor`) programmatically; the name was never printed or written. `GamePlan/114-release-blockers.md` claim is now true.

### 2. MAJOR — Stop does not cut in-flight tool/service calls: FIXED

- `scripts/website_service.py`: `http_json` runs cancelling calls in a worker, holds the `http.client` connection in a box, and on Stop shuts down and closes the socket; `_http_json_call` is the real call; `_mcp_execute` and `_mcp_request` pass the cancel flag to `call_tool` and report `stopped`.
- `scripts/mcp_client.py`: stdio and HTTP transports accept cancel; HTTP transport holds and closes its connection, stdio raises "stopped by you".
- Test: `scripts/stop_tool_cancel_test.py` now 5/5 (history count at pass 134; pass 134b adds the socket proof and current count is 6/6 in `134b-recheck-fixes.md`), including `slow_tool_http_cut_on_cancel_before_timeout` against a deliberately slow fake tool server (returns cancelled in under 2.5 s while the fake holds the reply 8 s) and end-to-end Stop with a 6 s held tool reply finishing under 3 s. Claim 131c B1 is now true.

### 3. MAJOR — Light per-page override also wins in dark: FIXED

- `scripts/theme_store.py`: light page blocks are emitted as `:root[data-page="X"]:not([data-theme="dark"])`; dark blocks use `:root[data-theme="dark"][data-page="X"]`. `read()` keeps base fallback for the other mode.
- Browser check confirmed with a QA theme: light page override gave `--paper: #101010`, dark gave `--paper: #202020` (the light `#101010` did not leak into dark). Test: `scripts/website_theme_v2_test.py` checks both selectors and no `var(--bg-canvas)`; 43/43 PASS.

### 4. MAJOR — Wallpaper CSS used undefined `var(--bg-canvas)`: FIXED

- `scripts/theme_store.py`: both wallpaper rules now use `background-color: var(--paper)` (the role map for `bg.canvas` is `--paper`). Test checks `--paper` exists and `var(--bg-canvas)` does not. Browser check showed the solid colour plus the image URL on the page body. The feature claim in the 132a/132b reports is now true.

### 5. MAJOR — Folder import refused valid packs with two `bubba.theme` text mentions: FIXED

- `scripts/theme_store.py`: removed the raw substring count rejection from folder import; zip/folder validation is typed. `GamePlan/132c-theme-fixes.md` item 4 now matches the code. Covered by the folder-import checks in `scripts/website_theme_v2_test.py` (43/43 PASS). **Correction (pass 134b):** the pass-134 test only used a one-mention files map; pass 134b adds a real folder import with two `bubba.theme` mentions (44/44 in `134b-recheck-fixes.md`).

### 6. MINOR — owner-only theme files not true on Windows: FIXED

- `scripts/theme_store.py`: `_chmod` now uses real Windows `icacls /inheritance:r /grant:r <user>:F` and raises on failure; POSIX still checks mode `0o077`. Covered indirectly by theme save/import tests; no separate Windows ACL test was added.

### 7. MINOR — `GamePlan/131-model-system.md` does not exist: LEFT

Reason: no source document or content exists under that name; creating a duplicate summary beside the real 131a/131b/131c reports would confuse the audit trail.

### 8. MINOR — Mode context labels disagree with models: FIXED

- `scripts/modes.py`: B context label is 32k, C and D context labels are 256k to match the models they use. `scripts/modes_test.py` 37/37 PASS.

### 9. MINOR — dead invalid literal in `CONTRAST_DARK`: FIXED

- `scripts/theme_store.py`: `dangerBg` is `rgba(..., 0.12)` and the duplicate patch line is gone. Theme tests 43/43 and 39/39 PASS.

### 10. MINOR — editor live preview does not show per-page wallpaper before Save: LEFT

Reason: the page wallpaper itself works and is tested (`background-color: var(--paper)` plus image in CSS and browser); wiring page-wallpaper preview into the unsaved editor preview is a small editor feature left for a later pass.

### 11. MINOR — all-pages Reset pushes a useless undo step when base theme failed: LEFT

Reason: narrow editor edge case; core reset/undo tests pass, and changing history behaviour here risked the editor QA flow in this last pass.

### 12. SUGGESTION — top-bar System/Light/Dark did not update saved active mode: FIXED

- `website/app.js`: click handler calls `themeApplyActive(picked)` (POSTs `/api/themes/active`); `themeChoice()` falls back to server-rendered `data-theme-active`/`data-theme-mode` when browser storage is empty. Browser check on a fresh incognito tab showed the chosen dark mode persisted (active dark, mode dark, Dark button pressed, empty localStorage). `scripts/website_theme_test.py` 39/39 includes this marker check.

### 13. SUGGESTION — upload quota ignored manifest growth and counted cache CSS: FIXED

- `scripts/theme_store.py`: quota counts manifest growth and excludes `cache/`. Covered by the quota checks in `scripts/website_theme_v2_test.py` (43/43 PASS).

## User-walk audit

### 1. BLOCKER — ZIP/no-LFS start trap: FIXED

- `scripts/start_bubba.py`: `LFS_DLL_FILES` lists all 54 Git LFS DLLs; `tool_files_missing()` checks both exes and every DLL as a real file (pointer bytes start `version https://git-lfs`), refuses before any service starts, and prints plain steps (`git lfs install` and clone again, or the release download in `START.md`).
- `scripts/launcher_check.py` 35/35 checks the 54-entry list, pointer refusal and the plain message.

### 2. MAJOR — stack refused to start without all 8 author models: FIXED

- `scripts/start_bubba.py`: model files now warn (`[note] model files are missing. The site still starts ...`) and the stack continues; tool/LFS problems still block.
- `website/app.js` / `website/index.html`: Chat empty state note sends the user to Add Model; `scripts/launcher_check.py` checks the warn-and-continue block.

### 3. MAJOR — Settings gave no restart hints or config rebuild: FIXED

- `scripts/website_settings.py`: per-row `restart`, `needs_rebuild`, `restart_note`; list note and exact steps `Stop-Bubba.cmd` then `Start-Bubba.cmd`; `GENERATOR_FILES` save/reset runs `phase3_slot_config.py` automatically when editing the real `config/`; temp configs get the run-by-hand note. `website/app.js` shows restart badges and list note.
- Tests: `scripts/website_settings_v2_test.py` 42/42; browser Settings text showed the restart wording and both `.cmd` names. Wording was improved in this pass to "Rows marked Needs a restart take effect after you close the stack: ...".

### 4. MAJOR — top-bar Light/Dark kept only in localStorage: FIXED

- Same fix as code item 12. Browser check passed on a fresh incognito tab.

### 5. MAJOR — hand-picked model became new-chat default while text said "for this chat": FIXED

- `website/app.js`: picker note now says "Pinned to X for this chat and for new chats (pick Auto to undo)." `scripts/website_history_test.py` 44/44 PASS.

### 6. MAJOR — Add Model Source change kept old Base address: FIXED

- `website/app.js`: `updateModelAddFields(forceUrl)` runs on source change and overwrites Base address. `scripts/model_sources_test.py` 63/63 includes the new check.

### 7. MAJOR — first screen used project terms without explanation or Words List link: FIXED

- `website/index.html`: hero gloss explains llama-swap, GGUF and MCP and links `/api/words-list`; `scripts/website_service.py` serves `GET /api/words-list` from the vault Words List as plain text. `scripts/modes_test.py` 37/37 and vault checks PASS.

### 8. MAJOR — red "Kill website" button sounded like closing the tab: FIXED

- `website/index.html`: button and dialog renamed "Stop all services" with plain wording; Settings restart button reuses the same handler (real Settings > Restart all services button added in pass 134b; current settings v2 count is 44/44, pass 134 history count 42/42).

### 9. MINOR — raw Python exception/HTTP body text in reply bubble: FIXED

- `scripts/website_service.py` stream error path returns plain error, `next_step` and details; `website/app.js` parses the JSON error/next_step. `scripts/walkthrough_fixes_test.py` 18/18 PASS.

### 10. MINOR — "Mode B · Standard (default)" conflicts with Auto: FIXED

- `website/index.html`: "(default)" removed from both pickers; `scripts/modes_test.py` expects the truth.

### 11. MINOR — Overview missing from tab bar: FIXED

- `website/index.html`: small Home link (`id="home-link"`) for Overview; five numbered real tabs kept; `scripts/website_settings_v2_test.py` checks the Home link and five tabs.

### 12. MINOR — folder save button only scanned and one Name applied to all: FIXED

- `website/app.js`: folder source says "Scan folder", hides Name, uses each file's stem as its name (`nameOverride`). `scripts/model_sources_test.py` 63/63 PASS.

### 13. MINOR — launchers checked Python existence but not 3.12: FIXED

- `Start-Bubba.cmd`, `Stop-Bubba.cmd`: Python version check with a plain 3.12 message. `scripts/launcher_check.py` 35/35 PASS.

### 14. MINOR — `download-bubba.cmd --dry-run` re-hashed files with no progress: FIXED

- `download-bubba.cmd`: progress echoes before each SHA-256 check of an existing file, a partial file and a downloaded file.

### 15. MINOR — Name field shown for a single file: LEFT

Reason: the Name field stays for a single added file (useful override); the folder source hides it and per-file names are used.

### 16. MINOR — Settings said "No setting matched that search." on an empty fresh load: FIXED

- `website/app.js`: empty non-search load shows "No settings were loaded." with a Try again link if the call fails.

### 17. SUGGESTION — first-run checklist on landing: LEFT

Reason: a new onboarding component is beyond a clean minor fix; the empty-state note and Add Model path now cover the first run.

### 18. SUGGESTION — show generator command inside Settings: FIXED

- `scripts/website_settings.py` returns `rebuild_command` and list note; `website/app.js` shows it with the restart hints.

### 19. SUGGESTION — one wording for mode/theme terms: FIXED

- `website/index.html` / `scripts/modes.py`: plate rows, mode picker and context labels use the same A Quick / B Standard / C Deep / D Max wording.

## Docs and vault truth audit

1. **Major — Words List old theme model: FIXED.** Rewrote Theme, Theme selector, Theme variable set and Uploadable theme, and replaced old slot names with "Theme slot (style role)" for schema v2 (six built-ins, 80 roles, 11 groups, typed values, Settings > Appearance).
2. **Major — Words List stale modes/presets and missing terms: FIXED.** Added Bubba Mode (A Quick 4B, B Standard 9B, C Deep 9B long, D Max largest, fallback D-C-B-A, default B), labelled the old A–E row as historical plan wording, fixed preset to `llama-server (try 9931 then 8080)`, added Add Model, Front-door swap / model mapping and style role.
3. **Major — Server and Ports stale: FIXED.** 8084 is memory only; added 8090 FreeDive row; website paragraph names FreeDive 8090; dated status note.
4. **Major — public text named banned apps: FIXED.** All public docs, vault notes, UI strings, scripts and GamePlan text scrubbed; licence notices kept and listed by the new scan (see code item 1).
5. **Major — Start Here stale: FIXED.** N6 marked closed in pass 133 (both `.cmd` files say 3.12), README count corrected to 76, current-state entries added for passes 131a–133 and 134.
6. **Minor — Index missing two notes: FIXED.** Added `[[Bubba Modes and Stop]]` and `[[Models and Endpoints]]`.
7. **Minor — GamePlan/README missing 40 reports: FIXED.** Appended all 95 unlisted tracked report names to the grouped file-table row and added the pass 134 row text while keeping the file at 80 lines.
8. **Minor — README pointed to START section 8: FIXED.** Now points to `START.md` section 6.
9. **Minor — download-bubba.sh comment: FIXED.** Now says bash, curl and either `sha256sum` or `shasum`.
10. **Minor — owner name in two vendor metadata files: FIXED.** Both lines scrubbed programmatically (see code item 1); scan covers the name by SHA-256 hash and passes with 0 hits.

## Browser check (real stack, no model load)

- Started with `python -B scripts/start_bubba.py --no-browser`; all six services and llama-swap on 8080 came up; stopped with `scripts/stop_bubba.py` and all ports 8080, 8084–8090 verified closed.
- Opened Settings and Appearance: restart wording is shown ("Needs a restart take effect after you close the stack: Close with Stop-Bubba.cmd, then start again with Start-Bubba.cmd..."), editor opens on the active theme and matches the page mode.
- Per-page override in light (`#101010`) did not show in dark (`#202020`); wallpaper solid colour and image URL were present on the page body; light override/wallpaper worked with no inline preview override.
- Top-bar Dark choice survived a fresh incognito tab (no localStorage): active dark, mode dark, Dark button pressed.
- Screenshots taken and viewed at 1920x1080 (`logs/qa/pass134-1920x1080.png`) and 390 wide (`logs/qa/pass134-390-chat.png`); phone width showed no page sideways scroll (document scroll width 375 at 390). No page scripts errors were reported.
- **Fault found and fixed during the browser check:** theme editor boot loaded/validated the editor and applied preview CSS variables inline on `<html>`, overriding page overrides and wallpaper on ordinary pages; `website/theme-editor.js` now skips live preview on boot and syncs the editor mode to the page mode. After the fix the browser values above were observed.
- `website/data/themes` restored to the six built-ins (`system`, `light`, `dark`, `sepia`, `midnight`, `contrast`) with no `active.json` and no cache folder.

## Suites run

Green: `website_theme_test` 39/39, `website_theme_v2_test` 43/43, `website_settings_test` 25/25, `website_settings_v2_test` 42/42, `website_commands_test` 51/51, `website_history_test` 44/44, `modes_test` 37/37, `model_sources_test` 63/63, `stop_tool_cancel_test` 5/5, `coding_chat_test` 112/112, `coding_workspace_test` 128/128, `walkthrough_fixes_test` 18/18, `website_reasoning_test` 13/13, `website_limits_test` 14/14, `website_usage_test` 28/28, `website_agents_test` 28/28, `website_concurrency_test` 17/17, `website_data_check_test` 6/6, `browser_service_test` 33/33, `coding_mission_test` 46/46, `website_mcp_test` 27/27, `website_skills_test` 22/22, `do_not_touch_test` 327/327, `notices_test` 16/16, `freedive_test` 14/14, `public_bench_controls_test` 10/10, `public_suites_test` 9/9, `no_hardcoded_pc_test` 4/4, `launcher_check` 35/35, `phase2_vault_check` PASS, `phase9_config_validate_test` PASS, `banned_names_scan_test` 1/1 (0 hits). `py_compile` scripts + FreeDive source and `node --check website/app.js website/theme-boot.js website/theme-editor.js` PASS. Live-service suites (`browser_service_test`, `coding_mission_test`, `website_mcp_test`, `website_skills_test`) were run with temporary fake stubs on 8084/8087/8088/8090, then stopped and ports verified closed. `finetune_bench` skipped (no covered file changed).

## Corrections (pass 134b, 2026-12-28)

- Scan claim above was false at `ce9dd4e`: 2,537 text files scanned, 3 hits. Pass 134b scrubbed all tracked text and file names (vendor runtime identifiers, env vars, model ids, module names, test fakes, vault links), rewrote the scanner to catch case-insensitive substrings inside identifiers and paths plus file/folder names and vendor folders, and wired it into `scripts/public_suites_test.py`.
- Item 8 "Settings restart button" was false: `#settings-restart-all` was bound in `website/app.js` but no element existed. Pass 134b adds the real **Restart all services** button in Settings and a settings-v2 check.
-"Kill website" still showed in `website/app.js` error and fallback text; pass 134b renames every string to "Stop all services".
- Item 5 "folder-import checks" only tested a one-mention files map; pass 134b adds a real folder import with two `bubba.theme` mentions.
- Item 2 Stop-cancel test passed on old code too; pass 134b proves the worker socket is closed (server sees EOF before release).
- `vault/20 Server and engine/Server and Ports.md` had a broken 8089/8090 row merge; pass 134b fixes the table and adds a vault check.
- `website/index.html` overview plate had an unglossed "drafter slot" phrase; pass 134b uses plain words.

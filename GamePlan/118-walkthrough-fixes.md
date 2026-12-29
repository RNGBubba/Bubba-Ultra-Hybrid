# 118 — Walkthrough fixes (pass 113 follow-up)

- Repo: `the project root`, started 2026-12-27 after pass 117, working tree had the pass 113 report and logs.
- Source list: `GamePlan/113-user-walkthrough.md` (0 blocker, 4 major, 11 minor, 7 polish in its counts table; 22 counted items plus item 20, which the 113 counts table missed, and item 3 which was an observation).
- Backup first: `backups/slot1/2026-12-27/pass118/` (backup rotated out in pass 127) holds `website/`, `scripts/`, `vault/`, `config/`, and `GamePlan/113-user-walkthrough.md` plus `GamePlan/README.md` as they were before this pass.
- Scope kept: website page files (`website/index.html`, `website/app.js`, `website/styles.css`), the coding workspace and tool-client services used by those fixes (`scripts/coding_workspace.py`, `scripts/website_service.py`, `scripts/website_settings.py`, `scripts/mcp_client.py`), my new test, this report and the website vault note. `LICENSES/`, `THIRD-PARTY-NOTICES.md`, `llama-connect.exe` and the licence chat's files were not touched.
- No model was loaded and no training run was started. Every `/api/chat`, `/api/coding/chat` and `/api/agents/chat` POST in the browser test was intercepted and answered with a fake 503.

## Decisions where the fix needed a choice

- **Rule 4 (item 1) — revised scope applied.** Removed the one chat-model product name from public text: the Benchmarks judge placeholder `gpt-5-mini` is now `e.g. bubba-9b`. Kept the names the revised rule allows and a user needs: base model families (Qwen3.5-*, Qwen3-4B-2507, Ornith-1.5-9B), model files (GGUF), local server programs (Ollama, LM Studio, llama.cpp, vLLM, llama-swap), the model hub (Hugging Face) and the code host (GitHub), plus the "chat-completions compatible" API format label that describes how to point an endpoint at the site. Grepped `website/` for other AI vendors' chat and coding tool names: none remain.
- **Item 11 — plain refusal before anything is written.** New project checks the built-in and owner do-not-touch rules on the parent folder and the target folder before `os.mkdir` and before writing `BUBBA.md` or a project record. Refusal text: "This folder is protected (do-not-touch rule DEF-APPDATA). Pick another parent folder." It shows inline in the New project dialog and the dialog stays open. Open folder gets the same check, so a protected folder cannot become a dead project either.
- **Item 4 — unknown slash command.** Enter on `/doesnotexist` with no matching command now sends the text as a plain chat message and closes the command menu, instead of doing nothing.
- **Item 6 — helper models.** `bubba-slot` and `bubba-slot-256k` (Drafter slot, Slot router) stay on the Models page but no longer appear in the Chat, Coding or Agent model pickers; they are not chat picks.
- **Item 8 — duplicate New chat.** Hid the toolbar "New chat" button; the history panel's "New chat" stays as the single visible button. Both element ids remain in the markup so scripts and shortcuts keep working.
- **Item 9 — empty computer log.** The browser refuses to save when the action log has no rows ("No computer actions to save yet.") and does not call the route; a real save toast now shows only the file name, not a full local path. The server route itself is unchanged so existing tests and manual saves still work.
- **Item 13 — API key.** The key field is a masked password field by default with a Show/Hide toggle next to Copy key and New key. Copy still copies the full key while masked.
- **Item 17 — reset agent.** Uses the shared confirm dialog (moved out of the Coding section so it works on Agents too): "Reset this agent to the shipped template?" with Cancel and Reset to template.
- **Item 20 — local server presets.** Kept the preset names because local server programs are on the allowed list. A click on a preset with no server listening now fails in about 0.2 s with a plain message ("No local server answered on port 11434. Start it first, or type a model id and add it again.") instead of a raw URLError after a wait.
- **Item 23 — phone header.** Chose smaller wrapping over a hamburger menu: brand, theme, status and tabs now take 111 px (3 rows) at 390 px instead of about 230 px (4 rows).

## Every item from 113

| # | Severity | Item | Result | What changed |
| --- | --- | --- | --- | --- |
| 1 | major | Public text names other vendors/products | **Fixed (revised rule 4)** | Removed `gpt-5-mini` placeholder; kept the allowed model families, local server programs, model hub, code host and chat-completions compatible format label; banned chat/coding tool names grep clean. |
| 2 | minor | Developer words in public footnotes | **Fixed** | Chat, Coding, Models, Fine-tuner and Benchmarks footnotes now lead with one plain sentence; the technical detail sits in a folded "More details" block. |
| 3 | observation | No Data tab | **Not counted / no change** | Observation only, not a defect in 113's counts. |
| 4 | minor | Unknown slash command + Enter does nothing | **Fixed** | Enter with no matching command sends the text as a plain message and closes the menu. |
| 5 | minor | Agent picker shows name twice | **Fixed** | Option label is the name alone when role equals name, otherwise "Name · role". |
| 6 | minor | Helper models in the chat model picker | **Fixed** | Drafter slot and Slot router filtered from Chat/Coding/Agent pickers; still listed on Models. |
| 7 | polish | One-letter history search note | **Fixed** | Shows "Type at least 2 letters to search." for a 1-letter query; clearing the box clears the note. |
| 8 | polish | Two New chat buttons | **Fixed** | Toolbar duplicate hidden; history panel button remains. |
| 9 | polish | Empty computer log still written | **Fixed** | Refuses with "No computer actions to save yet." and no request; toast shows file name only. |
| 10 | major | Coding composer overlapping/clipped | **Fixed** | Controls use a 2-column grid, FreeDive/Orchestrate buttons fill their cells, actions wrap, the reasoning hint gets its own unclipped line, and the token limit label stays on one line. Phone Chat composer picks go full width. Measured at 1440, 1366, 768 and 390 in both themes: no clipped label, select or hint; selects 199/199 px at 1440, 356 px at 768, 170 px at 390. |
| 11 | major | New project accepts protected folder then leaves dead project | **Fixed** | Guard check before mkdir/write/record for New project and Open folder; plain refusal inside the dialog; no folder or project record is left behind. |
| 12 | minor | Browser/Computer buttons hidden on Computer tab | **Fixed** | Computer tab empty state has its own Browser and Computer Use buttons and says it can also be opened from the Chat tab composer. |
| 13 | minor | API key shown in full | **Fixed** | Masked field plus Show/Hide toggle. |
| 14 | minor | Disabled Unload has no reason | **Fixed** | Tooltip on the disabled button: "No models are loaded, so there is nothing to unload."; enabled tooltip says what it does. |
| 15 | minor | Raw Python/WinError text shown | **Fixed** | Dead endpoint fetch, preset click, MCP test and bad settings import now show short plain sentences; raw URLError/WinError/JSON detail is logged on the server for endpoints instead of shown on the page. |
| 16 | minor | "Template text" wording and "!" unclear | **Fixed** | Badge, tag and counts say "Not customized yet" / "not customized yet"; badge tooltip and an inline hint say "Edit this text and press Save to make it yours." |
| 17 | minor | Reset to template overwrites without asking | **Fixed** | Confirm dialog opens first; Cancel leaves the agent text unchanged. |
| 18 | polish | Agent chat errors terse | **Fixed** | Bubble meta reads "not sent · error", status line says "Not sent: <reason>", and an error toast is shown like Chat and Coding. |
| 19 | major | Reset to default fails after whole-number save into float setting | **Fixed** | Reset validates the shipped default against its own saved shape, not the value last saved. Saving 3 into `service.status_cache_s` and pressing Reset returns 2.0 and writes 2.0 back to `config/website.json` (the value is back to the shipped 2.0 after the test). |
| 20 | minor | "Add a local server" presets vendor names / click adds nothing | **Fixed per decision** | Preset names kept as allowed local server programs; dead-port click now gives a quick plain message instead of a raw URL error; custom entry unchanged. |
| 21 | polish | Settings pages very long and wordy | **Fixed** | Built-in do-not-touch rule list is inside a closed "Show built-in default rules (read-only)" block; long footnotes are folded behind "More details". Controls stay first. |
| 22 | minor | First Tab skips header and skip link | **Fixed** | Initial load no longer adds `#overview` to the address bar and any panel focus is released after tab sync; pressing Tab once on a fresh load focuses "Skip to content". |
| 23 | polish | Phone top bar takes a quarter of screen | **Fixed** | Compact phone header: 5 tabs in one row, smaller brand and buttons, 111 px tall at 390 px. |
| 24 | polish | Phone Chat model select cuts label | **Fixed** | Phone Chat picks use the 2-column full-width grid; "Auto · uses the model's default" measures 150 px in a 152 px box at 390 px, so the full label shows. |

Count: 22 of 22 counted items fixed, and item 20 (missed by the 113 counts table) also fixed; 23 numbered items in the report plus the uncounted observation item 3. Not fixed: none. Item 3 needed no change.

## Regression tests for the majors

New file `scripts/walkthrough_fixes_test.py` (3 checks, writes `logs/pass118-walkthrough-fixes-test.txt` and `.json`; temp config and data under `tmp/`, removed at the end):

1. `composer_layout_css_grid_and_wrap` — fails if the Coding composer goes back to the nowrap single row, the `flex: 1 1 0` pick squash, full-width selects, unclipped hint or phone full-width pick rule disappears. It checks the served stylesheet and page markers.
2. `settings_reset_after_whole_number_save` — starts the real website handler on a temp port and config, loads `/api/settings` (which seeds the shipped defaults), saves `3` into `service.status_cache_s`, resets it, and requires HTTP 200, `ok: true`, row value 2.0 and `2.0` written in the temp `website.json`. It fails with "saved default is not valid" on the old code.
3. `protected_parent_project_refused_plainly` — posts New project with a built-in protected parent (the per-user Temp folder on Windows) and Open folder on the same folder; requires HTTP 400, the plain "protected … Pick another parent folder" message, no "Blocked by Do-Not-Touch" text, no folder created on disk and an empty project list.

## Re-test after fixes (Playwright, same walk)

- Browser: Playwright (Node, `playwright-core` 1.66.1 driving the installed Chromium 1255), headless, `http://127.0.0.1:8089`, no model loaded by the test.
- Widths and themes: 1440×900, 1366×768, 768×1024 and 390×844, light and dark on all six top-level views. Screenshots: `logs/113-walkthrough/after/` (48 page screenshots, 8 composer close-ups, 11 targeted fix screenshots, plus `results-pass118.json`).
- Result: 36 of 36 browser checks passed, no page errors. Composer checks passed at all four widths in both themes; first Tab reaches the skip link; phone top bar 111 px; phone reasoning select not clipped; unknown slash command sent; one visible New chat; agent labels clean; helper models absent; 1-letter search hint shown; empty computer log refused with no POST; key mask toggles; unload tooltip set; dead endpoint/preset/MCP/import plain messages; agents wording, reset confirm and error toast; settings reset path returns 2.0; protected folder refused in the dialog with nothing created; Computer tab buttons open their panels.
- The live website service on 8089 was restarted once (same command, `python -B scripts/website_service.py --config config/website.json`) so the changed Python routes were loaded; static page files were read fresh on every load. No other service was restarted. After the walk `config/website.json` still has `"status_cache_s": 2.0`, `config/computer-scope.json` is unchanged, no project folder was created under Temp and `website/data` has no new files (the created `action-log-all.txt` from an early attempt was removed).

## Test runs

- `python -B scripts/do_not_touch_test.py` — 327/327 checks passed.
- `python -B scripts/coding_workspace_test.py` — 128/128 checks passed.
- `python -B scripts/website_settings_v2_test.py` — 35/35 checks passed.
- `python -B scripts/website_settings_test.py` — 27/27 checks passed.
- `python -B scripts/freedive_test.py` — 14/14 checks passed.
- `python -B scripts/computer_use_extras_test.py` — 18/18 checks passed.
- `python -B scripts/walkthrough_fixes_test.py` — 3/3 checks passed (new, pass 118).
- `python -B scripts/phase2_vault_check.py` — ran after the report and vault note; result in `logs/phase2-vault-check.json`.
- `node --check website/app.js` — OK (only changed JS file; `website/theme-boot.js` was not changed).

Logs: `logs/pass118-settings.txt`, `logs/pass118-settings-v2.txt`, `logs/pass118-freedive.txt`, `logs/pass118-computer.txt`, `logs/pass118-coding-workspace.txt`, `logs/pass118-do-not-touch.txt`, `logs/pass118-walkthrough-fixes-test.txt`, `logs/113-walkthrough/after/results-pass118.json`.

## Files changed

- `website/index.html`, `website/app.js`, `website/styles.css`
- `scripts/website_settings.py` (reset validation, plain import and preset errors)
- `scripts/website_service.py` (plain endpoint fetch error)
- `scripts/mcp_client.py` (plain tool-server reach error)
- `scripts/coding_workspace.py` (do-not-touch guard before creating/opening a project)
- `scripts/walkthrough_fixes_test.py` (new regression test)
- `GamePlan/118-walkthrough-fixes.md` (this report), `vault/60 Website/Trainer Website.md` (pass 118 section)
- `logs/...` test output and `logs/113-walkthrough/after/` screenshots

Commit: local commit as MrBubba, message "118: fix walkthrough issues". Not pushed.

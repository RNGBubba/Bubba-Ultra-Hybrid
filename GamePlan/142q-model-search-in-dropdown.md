# Pass 142q-model-search-in-dropdown: model search inside the model dropdown

Date: 2026-12-29. Branch `main`, start HEAD `7b1c856`. Local only, never pushed. Commit on `main` as MrBubba; pushed: no.

## Outcome

The separate `Search models` box is gone from every model picker. Each model picker now opens a dropdown with a small search input at the top, already focused with the cursor in it, so typing on the keyboard filters the model list straight away without clicking a search box. Arrow keys move the highlight through the filtered list, Enter picks the highlight, Escape closes the dropdown, and a query with no match shows `No models match` inside the dropdown. Clearing the text shows all models again. The real `<select>` keeps every option at all times, so the model name, `% trained` text, context size, Add Model and the saved pick work as before. The picker appears in Chat, Coding, the Agents editor pick, the new-agent pick, and the Models Swap dialog. The reasoning picker never had a search box, so it stays a plain select and is unchanged. No model was loaded and no GPU work ran.

## Backup

`python -B scripts/backup.py --label "pre-142q-model-search"` printed `RESULT: PASS`. Backup `backups/slot1/2026-12-29`, 610 files / 30,941,916 bytes; backups total after = 254,822,111 bytes. The old same-day slot copy was rotated after the verified copy.

## What changed

1. **Separate search fields removed.** The five external inputs `chat-model-search`, `cw-chat-model-search`, `agents-model-search`, `agents-new-model-search` and `swap-target-search` are gone from `website/index.html`. The five real selects remain at `website/index.html:238` (`chat-model`), `website/index.html:608` (`cw-chat-model`), `website/index.html:965` (`agents-new-model`), `website/index.html:993` (`agents-model`) and `website/index.html:2024` (`swap-target`).
2. **Inside-dropdown widget.** `modelPickEnsure` (`website/app.js:2871`) hides the real select with the `model-pick-native` class and inserts a wrapper after it with a trigger button (`role="combobox"`, `aria-expanded`, `aria-controls`, `aria-activedescendant`), a panel, a search input (`class="model-pick-search"`) and a list (`role="listbox"`). The trigger shows the selected option text. `openModelPick` (`website/app.js:2817`) opens the panel, clears the filter, renders the filtered list first, then positions the panel and focuses the input with the cursor at the end, so a reopen after a no-match close places the full list inside the viewport; `closeModelPick` (`website/app.js:2807`) hides it, clears the filter and returns focus to the trigger on Escape. `modelPickPosition` (`website/app.js:2790`) places the panel with fixed coordinates so it never changes the chat box height or pushes layout.
3. **Filter keeps the real select intact.** `modelSearchSnapshot` (`website/app.js:2690`) stores the select options as plain groups and never writes to the select. `modelPickMatch` (`website/app.js:2675`) matches the option text or value, case-insensitive. `modelPickFilterGroups` (`website/app.js:2681`) filters the groups and drops empty groups. `modelSearchApply` (`website/app.js:2734`) renders the filtered groups, marks the current pick with `aria-selected`, highlights the active row, and shows `No models match` when no row matches. Clearing the input re-renders all groups. `modelSearchSync` (`website/app.js:2781`) re-snapshots and refreshes the trigger after every repopulate. `modelPickChoose` (`website/app.js:2851`) sets the real select value, closes the panel, and sends a real `change` event so the existing Chat, Coding, Agents and Swap handlers run as before. `initModelSearch` (`website/app.js:2937`) wires the triggers, input, keyboard and outside-click close for all five pickers.
4. **Keyboard and mouse.** Typing in the focused filter runs the filter on `input`. ArrowDown and ArrowUp move the active row and wrap; Enter picks the active row; Escape closes and returns focus to the trigger; Tab closes the panel. A click on an option picks it. Clicking the label text or trigger opens the dropdown, and clicking outside closes it. Opening on a printable key from the focused trigger starts the filter with that key. All five pickers share the same widget.
5. **Picker behaviour kept.** `populateModelSelects` still builds `auto`, `Local models`, `Your local GGUF models`, endpoint groups and `Add Model...` with `ctxSuffixForSelect`; `fillAgentModelSelect` does the same for both agent pickers; `openSwapDialog` still fills shipped, local and endpoint groups and calls `modelSearchSync('swap-target')`. `histApplySelect` (`website/app.js:4316`) and `cwSetSelectValue` (`website/app.js:11265`) call `modelPickRefresh` so the trigger text follows restored history picks. The Agents and Swap context text stays in the select options and shows in the dropdown rows. Add Model still opens the same popup because `modelPickChoose` dispatches `change` with the real option value.
6. **Reasoning picker.** `chat-reasoning`, `cw-chat-thinking`, `agents-reasoning` and `agents-new-reasoning` stay native selects. They never had a search box and do not share the model search behaviour, so the browser walk checks that no search box was added there.
7. **Look and layout.** `website/styles.css:3589` replaces the old `.model-search` rules with the new `.model-pick`, `.model-pick-btn`, `.model-pick-panel`, `.model-pick-search`, `.model-pick-list`, `.model-pick-group`, `.model-pick-option`, `.model-pick-empty` rules using the existing paper, field, line, vermilion, mono and sans theme variables. The panel is `position: fixed` with `max-height` on the list, so opening it causes no layout jump. The trigger matches the old select size and focus ring in the composer row and in the Swap dialog.
8. **Tests.** `scripts/qa_142e_browser.py` now drives the real dropdown with real mouse clicks, real typed text, arrow keys, Enter, Ctrl+A plus Backspace and Escape in Chat and Coding, checks no layout jump, tests Agents pick, new-agent pick and Swap, and checks that the five old search inputs and the reasoning search box are absent. `scripts/pass142e_test.py` checks the new inside-dropdown widget contract and the new browser walk keys, keeping its 24/24 total. New `scripts/pass142q_test.py` checks the HTML/CSS/JS contract and runs the pure `modelPickMatch` and `modelPickFilterGroups` functions in Node with model groups, case-insensitive name and value matches, a display-name match, an endpoint match, an empty query and a no-match query.

## Places with a model picker

| Place | Select | Trigger and filter inside the dropdown |
| --- | --- | --- |
| Chat composer | `chat-model` | `chat-model-pick` / `chat-model-filter` |
| Coding composer | `cw-chat-model` | `cw-chat-model-pick` / `cw-chat-model-filter` |
| Agents editor | `agents-model` | `agents-model-pick` / `agents-model-filter` |
| Agents create | `agents-new-model` | `agents-new-model-pick` / `agents-new-model-filter` |
| Models Swap dialog | `swap-target` | `swap-target-pick` / `swap-target-filter` |

Other model selects on the site (`ft-model`, `bm-model`, `pb-run-model`, `dg-model`) are fine-tune and benchmark pickers, not the chat model picker, and were not changed.

## Live browser walk (real stack, no model load)

`python -B scripts/qa_142e_browser.py` on the running stack at `http://127.0.0.1:8089` passed 101/101 checks with 0 console errors. The picker checks covered:
- all five old separate search inputs absent and all five inside-dropdown filter inputs present (`inside_dropdown_search_all_pickers`);
- Chat: click opens the dropdown with focus in the filter, the chat form height and top do not change (`chat_picker_no_layout_jump`), typing `bubba` filters 13 rows to 9 matching rows while the real select value stays unchanged, ArrowDown/ArrowUp move the highlight, Enter picks `bubba-4b-256k` without sending a message or loading a model, `zzzz-no-model` shows `No models match`, Ctrl+A plus Backspace restores all 13 rows, Escape closes and returns focus to the trigger;
- Chat reopen after a no-match close: the full list renders and the reopened panel stays inside the viewport (`chat_picker_reopen_after_no_match_fits_viewport`);
- Coding: the same typing, arrow, Enter, no-match, clear and Escape checks pass;
- Agents editor and new-agent pick: inside filter exists, context text still present, `bubba-9b` filters to the matching rows; a real click on the Agents picker, typing `bubba` and Escape closes it and returns focus (`agents_picker_typing_escape_real`);
- Swap dialog: inside filter exists, context text still present, `QA 142e` filters to the local and endpoint rows; a real click, typing `QA 142e` and Escape closes only the picker and leaves the dialog open (`swap_picker_typing_escape_in_dialog`);
- reasoning picker has no search box.

Screenshot: `logs/qa/pass142e/swap-search-1366.png`. Full walk results: `logs/pass142e-browser.json`.

## Test suites (real counts)

| Suite | Result |
| --- | --- |
| `scripts/website_settings_v2_test.py` | PASS 48/48 (exit 0) |
| `scripts/website_theme_test.py` | PASS 39/39 (exit 0) |
| `scripts/website_theme_v2_test.py` | PASS 44/44 (exit 0) |
| `scripts/pass142e_test.py` | PASS 24/24 (exit 0) |
| `scripts/pass142f_test.py` | PASS 19/19 (exit 0) |
| `scripts/pass142g_test.py` | PASS 31/31 (exit 0) |
| `scripts/pass142h_test.py` | PASS 30/30 (exit 0) |
| `scripts/website_attachments_test.py` | PASS 27/27 (exit 0) |
| `scripts/pass142o_safety_polish_test.py` | PASS 9/9 (exit 0) |
| `scripts/banned_names_scan_test.py` | PASS 1/1 (exit 0) |
| `scripts/no_hardcoded_pc_test.py` | PASS 4/4 (exit 0) |
| `scripts/notices_test.py` | PASS 16/16 (exit 0) |
| `scripts/pass142q_test.py` (new filter test) | PASS 7/7 (exit 0) |
| `scripts/phase2_vault_check.py` | PASS (exit 0) |

`phase2_vault_check.py` detail: 67 vault notes, 631 public files scanned, 1,880 log refs with 0 missing and 1 local-only expected, 0 unresolved wikilinks, 0 forbidden personal name hits, 0 drive-letter restriction hits, 0 control characters; `readme_shape` 80 lines / 6 sections / order ok / latest pass 19; `report_line_refs` 2,068 refs / 0 misses; `report_line_refs_past_end` 6,418 refs / 0 misses; `doc_test_counts` 34 counts / 0 issues; `server_ports_table` ok; `report_backup_paths` 187 paths / 0 missing. Counts are saved in `logs/phase2-vault-check.json`.

## Other checks

- `node --check website/app.js`: exit 0.
- `python -m py_compile` on the edited and new scripts: exit 0.
- All six stack ports (8080, 8084, 8087, 8088, 8089, 8090) answered 200 and stayed up; no service restart was needed because the website serves the static files from disk.
- The owner data under `website/data` was restored byte-identical to the pre-pass backup `backups/slot1/2026-12-29/website/data` after the browser walks and tests (the QA walk adds a fake endpoint, a local model entry, chats, usage and context-limit rows); `diff -rq` reports no difference.
- No model was loaded and no GPU work ran.

## Review and Doc Auditor

- Review sub-agent (read-only, run before the Doc Auditor): scores spec 7, design 5, correctness 6, quality 6. It confirmed the main Chat and Coding flows in the 98/98 walk at that time and named real gaps: the QA walk left `website/data` dirty (defaults pointed at the deleted fake endpoint) while the vault said owner data was restored; `GamePlan/README.md` merged the recent `142o` and `142p` rows, breaking its own rule; opening after a no-match close positioned the panel from the old short filtered list before the full list rendered; Agents and Swap were opened only by script; Swap Escape in the dialog was untested; and there was dead code (`_modelPickBase`, the no-op Ctrl+A branch and the ADD_MODEL_VALUE fallback). Fixed: `openModelPick` now renders before `modelPickPosition`; dead code removed; the browser walk now adds a reopen-in-viewport check, a real Agents click/type/Escape check and a real Swap click/type/Escape-in-dialog check (101/101); `website/data` restored identical to the backup; `GamePlan/README.md` split `142o` and `142p` back to their own rows, merged two old historical grouped rows to stay at 80 lines, and added the separate `142q` row.
- Doc Auditor (read-only, run after the Review sub-agent): scores spec 8, design 5, correctness 7, quality 6. It confirmed the backup size, `website/data` identical to the backup, the 101/101 walk with 0 console errors and the new reopen/Agents/Swap-dialog checks, every report line ref, every test count in the logs, README 77 lines, `GamePlan/README.md` 80 lines with separate 142o/142p/142q rows, the vault note, all six ports 200, and no forbidden name, machine name, personal drive path or owner name hits. It required two doc-truth fixes before commit: fill this Doc Auditor line and correct the stale Limits sentence; both are done. No blocker remains.

## Limits and what was not tested

- No model was loaded, no chat message was sent to a real model, and no GPU work ran.
- The browser walk used the existing fake local endpoint and a small local model entry; no real llama-swap model was started.
- The arrow, Enter and Escape checks were run at 1366x900 in Chat and Coding. The Agents picker and the Swap picker were checked with a real click, real typing and Escape (the Swap Escape check leaves the dialog open), and their full lists were checked through the filter script; clicking every option row, clicking outside to close, clicking label text and the Add Model popup path through the new picker were not separately exercised in the live walk.
- The model lists on the benchmark and fine-tune screens were not changed because they are not the chat model picker.
- The reasoning picker was not given a search box because it has no search today and does not share the model search.
- No push was done.

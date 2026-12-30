# Pass 103b: history and search

Date: 2026-12-27. Repo: `the project root`. Status: done. Committed locally, nothing pushed. The live stack on ports 8080, 8084, 8087, 8088 and 8089 was not stopped, restarted or called. No model was loaded and no GPU work ran. Backup first: `logs\pass103b-backup.txt`, PASS, `backups\slot1\2026-12-27`, 306 files / 17,519,551 bytes, total backups 241,391,467 bytes (main backup kept, under the 400 GB cap). Temp QA files lived under `tmp\qa103b\` and were removed after the run.

Sources read first: `GamePlan\103a-composer-and-commands.md`, `website\index.html`, `website\app.js`, `website\styles.css`, `scripts\website_service.py`, `scripts\coding_workspace.py`, `scripts\coding_mission.py`, `scripts\memory_service.py` and the existing chat tests. Build base: HEAD `85c720c` (pass 103a).

## 1. What changed

| Item | Status | What was done |
| --- | --- | --- |
| History list on 02 Chat | DONE | Left column `#chat-hist` shows every saved chat, newest first, grouped Pinned, Today, Yesterday, Previous 7 days, Older. Each row shows the title and a small time; the active chat is marked with `is-active` and `aria-current`. A **New chat** button sits at the top and an **Archived** toggle swaps the list to archived chats. The list survives a reload and updates from the first message or `/rename` without a full reload. |
| Paging | DONE | Server pages chats and coding chats in pages of 50 (`limit=50&offset=...`, pinned first then updated descending). **Show older** loads the next 50 and only shows while more remain. A thousand chats never draw all rows at once. |
| Coding history, two levels | DONE | `#cw-hist` in 03 Coding lists projects at the top, each with its own **New chat** button, then the open project's chats with the same grouping and row actions. The existing project create, open, rename and file tree are unchanged; the first visible chat opens on project load so the active row matches the chat. |
| Row actions | DONE | A small "..." menu on every row: **Rename** (inline box, Enter saves, Esc cancels, empty refused), **Pin/Unpin**, **Archive/Restore** and **Delete**. Archive hides the row from the normal list and keeps every message and memory row; the Archived view restores it. The menu flips upward when it would pass the bottom of the window. |
| Delete guard and erase | DONE | Delete opens a dialog that first asks the server what will be erased and lists: chat file and message count, votes, change-log entries, mission records and memory namespaces. The typed word `DELETE` is required (`confirm` must be exactly `DELETE`). Then the server erases the chat file/records, vote rows, matching change-log rows and snapshot files (all projects for 02 tab-chat rows), mission records with that chat ID and calls memory `/tools/memory_delete_session` for its namespaces. Refused with 409 while a turn runs (`_active_turns` wrapped around chat and coding chat), and refused with 400 without `DELETE`. |
| Search | DONE | One **Search all chats** box at the top of each list. Two or more characters run a plain case-insensitive keyword search over all saved chat messages in both tabs (projects included, archived included). Each result shows the chat name, where it is from, which message matched with the words marked in `<mark>`, and a click opens the chat and jumps to that message (`message_id`, `is-jump` highlight). No model, no index files; limit 200 results. |
| Per-chat picks and new-chat defaults | DONE | Model, Reasoning, Tool service and linked project are stored with each chat (`prefs` records in the chat file; 02 Chat and coding). Reopening a chat restores its picks. The last picks are also saved as new-chat defaults (`website\data\chat\defaults.json`, `website\data\coding\chat_defaults.json`), so a new chat starts on Auto/Default/None until the user changes a pick, then remembers the last change. |
| Keyboard | DONE | Ctrl+K (Cmd+K on Mac) focuses the search box for the active tab; Ctrl+N (Cmd+N) starts a new chat (02 Chat or coding project chat). Ignored while typing in inputs except that Ctrl+K moves to search; existing shortcuts keep working. |
| Existing behaviour kept | DONE | CSP `script-src 'self'`, no inline script or handler, `textContent` only, loopback only, `website\data` never served, both themes use existing colour variables (minimum contrast 4.84 light / 5.03 dark), linked 02 chat memory search stays `project:<pid>`, project `BUBBA.md` memory stays `project:<pid>`. |

## 2. Files changed

- `scripts\website_service.py`: chat meta/pinned/archived/prefs/defaults helpers; `get_chat_prefs`, `save_chat_prefs`, paged `list_chats`, `list_coding_chats`; `chat_action`, `chat_delete_info`, `delete_chat`, `search_chats`, `_delete_memory_session`; turn wrappers `chat`/`_chat_impl` and `coding_chat`/`_coding_chat_impl`; per-chat memory namespaces; routes `GET /api/chat/prefs`, `GET /api/chat/search`, `GET /api/chat/delete-info`, `GET /api/coding/chats`, `POST /api/chat/action`, `POST /api/chat/prefs`, `POST /api/chat/delete`, query params on `GET /api/chat/list`; docs route list updated.
- `scripts\memory_service.py`: `delete_session(req)` and route `/tools/memory_delete_session`.
- `scripts\coding_workspace.py`: `count_chat_changes(project_id, chat_id)` and `delete_chat_changes(project_id, chat_id)` with snapshot removal.
- `scripts\coding_mission.py`: `count_for_chat(pid, chat_id)` and `delete_for_chat(pid, chat_id)`.
- `website\index.html`: 02 Chat history panel and delete dialog; 03 Coding history panel with projects, search, list and more.
- `website\app.js`: shared history engine (buckets, rows, inline rename, pin/unpin, archive/restore, delete dialog, search with `<mark>` highlight and jump), coding two-level history, prefs/defaults load and save, Ctrl+K/Ctrl+N, active chat matching.
- `website\styles.css`: pass 103b history/list/menu/results/delete styles using existing theme variables; 02 Chat two-column layout with grid areas; compact coding history panel and scrollable coding chat column.
- `scripts\website_history_test.py` (new): 44 checks covering grouping/order, paging at 50, rename save/cancel, pin/unpin, archive/restore with messages and memory intact, delete refuse/erase (file, votes, change log, missions, memory), search across both tabs with jump message IDs, per-chat picks after reload, running-turn guards and static markers.
- `scripts\coding_chat_test.py`: extended to 112 checks with 4 pass 103b checks for the coding history list, picks, pin/archive/restore, rename and delete.
- Docs: this report, `GamePlan\README.md` (still 80 lines, one new row), `vault\60 Website\Chat Model Choice Votes Panels.md`, `vault\60 Website\Coding Workspace.md`, `vault\60 Website\Trainer Website.md`, `vault\90 Reference\Terms\Words List.md`.

## 3. Checks (real numbers, pass 103b)

| Check | Result | Log |
| --- | --- | --- |
| `scripts\coding_chat_test.py` | 112/112 PASS | `logs\pass103b-coding_chat_test.txt` |
| `scripts\coding_workspace_test.py` | 119/119 PASS | `logs\pass103b-coding_workspace_test.txt` |
| `scripts\coding_mission_test.py` | 46/46 PASS | `logs\pass103b-coding_mission_test.txt` |
| `scripts\website_theme_test.py` | 35/35 PASS; contrast minimum 4.84 light / 5.03 dark | `logs\pass103b-website_theme_test.txt` |
| `scripts\website_commands_test.py` | 46/46 PASS | `logs\pass103b-website_commands_test.txt` |
| `scripts\website_history_test.py` | 44/44 PASS | `logs\pass103b-website-history-test.txt`, `logs\pass103b-website-history-test.json` |
| `scripts\phase8_logic_check.py` | PASS | `logs\pass103b-phase8_logic_check.txt` |
| `scripts\phase9_service_guard_test.py` | PASS, 190/190 checks true, 0 false | `logs\pass103b-phase9_service_guard_test.txt`, `logs\phase9-service-guard-test.json` |
| `scripts\phase2_vault_check.py` | PASS, 14/14 checks; 49 notes; 1804 log refs checked, 0 missing; 387 public files; 0 bad names, 0 drive-letter hits, 0 control hits | `logs\pass103b-phase2_vault_check.txt`, `logs\phase2-vault-check.json` |
| `scripts\launcher_check.py` | 26/27, only known false `live_website_data_untouched` | `logs\pass103b-launcher_check.txt` |
| `py_compile` (changed scripts) | PASS, exit 0 | `logs\pass103b-py_compile.txt` |
| `node --check website\app.js` | PASS, exit 0 | `logs\pass103b-node-check.txt` |

Deferred as told: `scripts\finetune_bench_test.py` and `scripts\phase8_smoke.py`; no model load, no GPU work, no fine-tune run.

## 4. Browser QA

- Temp site copy under `tmp\qa103b\site`, temp data under `tmp\qa103b\data`, two temp projects `Alpha Desk` and `Beta Notes` with `BUBBA.md` and `main.py`, 12 seeded 02 chats across Pinned/Today/Yesterday/Previous 7 days/Older and 6 seeded coding chats, fake upstream servers on free loopback ports outside 8080-8089. The live stack was never called.
- 24 headless Chromium screenshots in `logs\qa\` with `pass103b-` names, at 1920x1080 and 1366x768 in Light and Dark: `chat-list` (loaded history list), `chat-pinned` (pinned chat on top), `chat-menu` ("..." menu open), `chat-delete` (delete dialog with report and DELETE typed), `chat-search` (search results with marks and jumped message), `coding-levels` (03 Coding projects at top with New chat and project chats grouped). Result record: `logs\qa\pass103b-qa-result.json`.
- Automated shot record: 24/24 shots, 0 console errors, 0 horizontal overflow, theme correct (light/dark) on every shot, 12 rows grouped in all five buckets, search 5 hits / 5 marks / jumped message role You, coding list 6 rows in all five groups with 2 project New chat buttons.
- Viewed by eye: all 24 images (light and dark, both sizes, all six scenarios). Faults found and fixed during QA: the 02 Chat panel fell below the history list because `.chat-panel` had `grid-area: panel` with no named grid areas (fixed with `grid-template-areas: "hist panel"`), the coding history panel clipped its rows and pushed the composer out of view (fixed by removing its outer scroll cap, compacting padding/list height and making the coding chat column scrollable with a 100 px message minimum), the coding project opened its oldest chat instead of the first visible chat (now opens the first list row), and the row menu ran off the bottom at 1366x768 (now flips upward). After the fixes all 24 shots show the intended layout with no clipped menu.

## 5. Still open and why

- No known code fault. Full browser end-to-end chat calls against real local models were not run (live stack in use); the fake model and fake memory calls in `website_history_test.py` cover the server paths and the QA page covered the UI with fake data.
- At 1366x768 the coding chat column scrolls when history, mission and messages need more room than the workspace height; the history panel and project list are visible at the top and the composer is reachable by scrolling.

## 6. What the owner must do

- Nothing for the code. The live stack was not touched; restart it when convenient to pick up the pass 103b server changes (paged history, search, row actions, delete and memory session removal, per-chat picks and defaults).
- Existing chats open as before. Archive keeps messages and memory rows; Delete needs the word `DELETE` typed and refuses while a turn runs. New chats use Auto/Default/None until you change a pick, then the last picks become the new-chat default.
- Full bench and the offline smoke test stay for a quiet-machine run as before.

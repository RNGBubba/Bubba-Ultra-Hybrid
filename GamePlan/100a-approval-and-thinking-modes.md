# Pass 100a: approval modes and thinking modes on the coding chat

Date: 2026-12-27. Status: done. Commit locally, nothing pushed. The live stack on ports 8080, 8084, 8087, 8088 and 8089 was not stopped, restarted or touched. No model was loaded, no GPU test ran, and the full benchmark and offline smoke scripts stay deferred.

## What the owner asked for

1. An approval select in the coding chat header with three modes: user approval needed every time (default), user approval needed once per action type in that chat, and autonomous mode (auto approval). The choice is saved with the chat, the project default lives in `config/coding.json`, and a small badge says which mode is on.
2. A thinking select in the coding chat header: Low, Medium, High, Ultra and Bubba. Each tier sets the tool rounds, the max output tokens per round, how much chat history the model sees, and the memory and graph search width. Ultra adds one short self check. Bubba adds a review pass and works only on our own stack endpoint; on any other endpoint it falls back to Ultra and the reply meta line says so in plain words. Every tier keeps memory, J-Space, graph and the tools on when they help. The tier shows in the reply meta line and is never dropped silently.
3. The rest of the coding chat keeps working as before: model picker with Auto, votes, Details panels, resizable column, paged reads, file tools, Keep and Undo.

## Backup

`python -B scripts/backup.py --label pass100a` passed first: `logs/pass100a-backup.txt`, slot1, 289 files copied, 16,655,938 bytes (the slot rotated as designed), total backup size 240,527,021 bytes against the 429,496,729,600-byte cap. Nothing was written outside the project folders.

## Approval modes

- The header now has an **Approval** select with exactly these choices: `User approval needed every time` (`ask`, default), `User approval needed once per action type` (`ask_once`), and `Autonomous mode (auto approval)` (`auto`). The **Thinking** select sits next to it. A small line under the title badge reads e.g. `Approval: every time · Thinking: High` and has a tooltip that explains the mode.
- `ask`: every model file action is recorded in the Change log as pending with `applied: false` and its before/after diff, and **nothing touches disk**. **Keep** applies the action to disk, marks it kept and drops the snapshots. **Undo** rejects it: it changes no file and marks it undone with its own undo entry. This applies to write, create, rename, delete and make folder.
- `ask_once`: the first action of each kind in one chat (write, create, rename, delete, make folder) waits the same way. After the user keeps one change of that kind in that chat, later actions of that same kind in that same chat apply straight away (recorded as pending with `applied: true`, undoable). A new kind asks again. Another chat asks again for every kind.
- `auto`: all model file actions apply straight away, show in the Change log as applied (pending, undoable), and **Undo**, **Keep all** and **Undo all** work as before.
- New model tools `rename_file` (`path`, `new_path`) and `delete_file` (`path`) complete the five action kinds. Rename supports a file or folder; delete supports a UTF-8 text file and keeps the whole before text so Undo restores it. The file tool list is now ten: `list_files`, `read_file`, `file_info`, `search_in_file`, `search_files`, `write_file`, `edit_file`, `create_folder`, `rename_file`, `delete_file`.
- A kept or undone not-yet-applied change never refers back to a partially written file: Keep checks the disk first (a file that appeared or changed on disk is refused with a plain sentence), then writes through the same temp-file swap and free-space check (write, create and edit need free space; rename, delete and make folder do not). Undo of an applied rename moves the path back; Undo of an applied delete writes the saved before text back.
- Storage: each `POST /api/coding/chat` appends a `settings` record `{type: "settings", chat_id, acceptance, thinking, created}` to `website\data\coding\chat\<project_id>.jsonl`. A request without `acceptance` or `thinking` reuses the saved chat choice, and a new chat starts from `defaultAcceptanceMode` / `defaultThinkingMode` in `config\coding.json`. `GET /api/coding/chat/history` returns the saved `acceptance` and `thinking` for the chat, plus `defaults`.
- Change records gain `action` (write, create, rename, delete, make_folder), `applied` (true/false), `oldPath` (rename), `appliedAt` (set only when Keep applies the change), and the public change list carries them. The Changes view shows `pending approval` for a change that has not touched disk and `applied · undoable` for one that has. Keeping a change now also refreshes the tree and open tabs, because Keep can be the moment a file is written.

## Thinking tiers

All numbers live in `config\coding.json` under `thinkingTiers`, so they can be tuned without touching code.

| Tier | Tool rounds | Max output tokens per round | History messages | Memory search width (k / candidate_k) | Graph search width (k / hops) | Extra work |
| --- | --- | --- | --- | --- | --- | --- |
| Low | 2 | 512 | 4 | 3 / 6 | 2 / 1 | none |
| Medium (default) | 4 | 1024 | 8 | 5 / 10 | 3 / 1 | none |
| High | 6 | 1536 | 12 | 8 / 16 | 4 / 2 | wider memory search |
| Ultra | 10 | 2048 | 16 | 10 / 20 | 5 / 2 | memory and graph search together; one short self check before the reply |
| Bubba | 16 | 4096 | 20 | 12 / 24 | 5 / 3 | memory and graph search together; a review pass against the request before the reply is shown |

- The loop uses the tier rounds and `max_tokens` per model round; the tier history count trims the chat history sent to the model. The tier widths are filled in as tool arguments only when the model did not send its own: `memory_search` gets `k` and `candidate_k`, `graph_search` gets `k` and `hops`. The model can still pick wider or narrower values itself.
- Every tier keeps memory, J-Space, graph and the file tools on when they help. Memory, J-Space and graph selection is unchanged from pass 99 (Auto keyword rule or an explicit Tools pick); on Ultra and Bubba an **Auto** Tools pick turns on memory and graph together, and the response reports `tool_service: "memory+graph"`. Tiers never remove the file tools.
- Ultra runs one short self-check model call after the draft answer; Bubba runs a review pass with its own instruction that checks the work against the request. If the check returns text, that text is the final reply; the call has no tools and is capped at 512 tokens (Ultra) or 1024 tokens (Bubba). The response carries `self_check` (`ran`, `kind`, `used`, chars, time) and `review_pass`.
- Bubba is marked `ourStackOnly`. The server decides "our own stack endpoint" by the loopback llama-swap address on stack port 8080 (`WebsiteService.own_stack_ports`). On any other endpoint Bubba falls back to Ultra: `thinking_requested: "bubba"`, `thinking_mode: "ultra"`, `thinking_fallback: true`, and `thinking_note: "Bubba thinking needs our own stack endpoint, so Ultra was used."`. The note is shown in the reply meta line. The tier is also shown in the meta line as `thinking: <tier>`, next to `approval: <mode>`.
- `POST /api/coding/chat` takes optional `acceptance` and `thinking`; an unknown value is refused with HTTP 400 and the allowed list in plain words.

## Checks run

- `scripts\coding_chat_test.py`: **100/100 PASS** (`logs\pass100a-coding-chat-test.txt` and `.json`). Old 63 checks still pass; 37 new checks cover: config defaults, the three approval behaviours (ask pending not on disk, diff stored, Keep applies, Undo rejects; ask_once first-of-kind asks, same kind applies, new kind asks again, keeps stay chat-scoped; auto rename/delete apply and Undo restores them), `ask_once` approval scoped to its chat, settings saved with the chat and restored from history, bad values refused, the five tier budgets (real model call counts 2/4/6/10+1/16+1, max tokens 512/1024/1536/2048/4096, history windows 4/8/12/16/20), Ultra self check, Bubba review pass, Bubba fallback to Ultra on a non-stack endpoint (11 model calls and the plain note), memory on in every tier with that tier's width (k 3/5/8/10/12), Ultra and Bubba memory+graph tools, and page and JS markers.
- `scripts\coding_workspace_test.py`: **118/118 PASS** (`logs\pass100a-coding-workspace-test.txt`); the pass 99b checks (40 MB read/write, real 25,000-file tree, 5,000 matches, paged reads, binary and free-space refusals) still pass.
- `py_compile` on the changed Python files: exit 0. `node --check website/app.js`: exit 0. `config\coding.json` parses.
- Logs: `logs\pass100a-backup.txt`, `logs\pass100a-coding-chat-test.txt/.json`, `logs\pass100a-coding-workspace-test.txt/.json`, `logs\pass100a-qa-result.json`.
- Deferred, as asked: full `scripts\finetune_bench_test.py` and `scripts\phase8_smoke.py` (stack is up), and real model calls through the coding chat.

## Browser QA

Headless Chromium on a temporary site copy with a temporary data folder and a fake model server on a temporary port (the live stack was not called). The page opened the Coding tab, created a project, ran one coding chat turn in approval mode `ask` and thinking tier `High`, and switched the left pane to the Change log. Screenshots `logs\qa\pass100a-1920x1080.png` and `logs\qa\pass100a-1366x768.png` were taken and viewed. Both show the Approval select (User approval needed every time), the Thinking select (High), the mode badge `Approval: every time · Thinking: High`, the reply meta line `thinking: high · approval: every time`, and the Change log with `hello.py`, `write_file`, `pending approval`, `+2 -0`, Keep and Undo buttons plus Keep all / Undo all. Both layouts fit with no overflow or overlap. QA driver title in both runs: `QA-OK changes=1 waiting=1 acc=ask think=high`. Not clicked in the browser: votes, Details, diff view, Keep/Undo buttons, rename/delete tools, other tiers (all covered by the API tests).

## Files changed

- `config\coding.json`: `defaultAcceptanceMode`, `defaultThinkingMode`, `thinkingTiers` with the five tiers, and an updated comment.
- `scripts\coding_workspace.py`: config loading for the new keys, `thinking_tier`, `rename_file` and `delete_file` tools, approval gating helpers, applying pending changes on Keep, rejecting unapplied changes on Undo, undo for rename and delete, change record fields `action`, `applied`, `oldPath`, `appliedAt`.
- `scripts\website_service.py`: settings per chat, validation, tier resolution, Bubba fallback, history trimming per tier, tier max tokens and rounds, memory/graph width injection, Ultra self check, Bubba review pass, memory+graph tools on Auto for Ultra/Bubba, response and saved message fields, history settings and defaults.
- `website\index.html`, `website\styles.css`, `website\app.js`: two new selects, mode badge, meta line tier and note, payload fields, 20-message client history window, change state words (`pending approval`, `applied · undoable`), tree and tab refresh after Keep, restore and reset of selects per chat.
- `GamePlan\98-coding-workspace.md`: line refs re-pointed for pass 100a.
- `scripts\coding_chat_test.py`: fake graph server, `acceptance: "auto"` on the old write tests, 37 new checks, logs renamed to `logs\pass100a-*`.
- `vault\60 Website\Coding Workspace.md`, `vault\90 Reference\Terms\Words List.md`, `GamePlan\README.md`, `config\website.json` comment: updated for pass 100a.

## What the owner must do

- Restart the website service (port 8089) when convenient so the running site picks up the new page, API and config. Until then the live site keeps the pass 99b page.
- Try the new selects by hand in the Coding tab: pick each approval mode, ask the model to write, rename and delete a file, press Keep and Undo, then try each thinking tier on the real coding model (Bubba should say Ultra was used if the endpoint is not our stack endpoint).
- When convenient, stop the stack and run the two deferred scripts.

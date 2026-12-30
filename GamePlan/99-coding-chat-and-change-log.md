# 99 — Coding chat and change log

Date: 2026-12-27. Pass 99. Builds on pass 98 (`f0e639a`, `GamePlan\98-coding-workspace.md`). No training, no real model call, no benchmark run and no heavy CPU suite. The local stack was already running (started by the owner, who was playing a game on the PC), so it was left running: nothing was stopped, restarted, unloaded or loaded.

**Deferred:** the full `scripts/finetune_bench_test.py` run, the offline smoke test `scripts/phase8_smoke.py` and every test that needs a real model call (see section 10).

## 1. Backup first

- Standing rule: one main backup never deleted, 5 rotating slots, hard cap 400 GB.
- Command: `python -B scripts/backup.py --label pass99`; log `logs\pass99-backup.txt`.
- Result: PASS. Slot1, date folder `2026-12-26`: 286 files, 240,118,645 bytes. Backups total stay far under the 400 GB cap. Nothing was written outside the project folders.

## 2. Live stack note

- The live services on 8080, 8084, 8087, 8088 and 8089 were never called by this pass: no stop, no restart, no model load or unload, no live data change.
- Every test ran on a temp data folder under `tmp\`, a temp site port picked outside 8080–8089 and (inside the tests) fake model and fake memory servers on other temp ports. Test projects were made under `website\data\coding\test-projects` and removed after the run; the empty `test-projects` folder was removed too.
- **Deferred because the stack was up with the owner playing:** `scripts/finetune_bench_test.py` (full run) and `scripts/phase8_smoke.py` (offline smoke). No real model call was made; the coding chat loop was exercised only with the fake model server.

## 3. Coding chat backend and routes

- **Backend, `scripts\coding_workspace.py`:** constants for the pass: `CHANGE_SNAPSHOT_MAX_BYTES` (512,000), `CONTEXT_OPEN_FILE_MAX_CHARS` (12,000), `CONTEXT_SELECTION_MAX_CHARS` (4,000), `CONTEXT_MEMORY_MAX_CHARS` (4,000), `TOOL_LIST_MAX` (200), `TOOL_SEARCH_MAX_HITS` (60), `TOOL_READ_MAX_CHARS` (12,000); `FILE_TOOLS` (the six tool schemas); helpers `diff_line_counts`, `chat_context`; change-log helpers `_record_change`, `list_changes`, `get_change`, `keep_change`, `_undo_one`, `undo_change`, `change_public`; file tool dispatch `run_file_tool` with `_tool_list_files`, `_tool_read_file`, `_tool_search_files`, `_tool_write_file`, `_tool_edit_file`, `_tool_create_folder`; `project_record`; per-project state field `chatWidth`.
- **Website service, `scripts\website_service.py`:** `CODING_SYSTEM_PROMPT`, `auto_route_coding` (Auto in coding chat always picks the coding role `bubba-4b-coding` for project work, pins that pick for the chat, and falls back to the general model only when the coding model is missing), `coding_chat` (one reply path shared with the Chat tab helpers: the same tool loop of up to 8 rounds and 300 s per model call, one service tool set at most, plus the file tools unless the tool picker is `no tools`), `get_coding_chat` (newest chat or one chat by `chat_id`, with active votes and pin), JSONL helpers for `website\data\coding\chat\<project id>.jsonl`, and the `vote` change for `tab: "coding"` with `project_id`.
- **Routes on 8089** (loopback only, same Host, Origin and JSON guards, all listed in `/docs`): `POST /api/coding/chat`, `GET /api/coding/chat/history?id=<project id>[&chat_id=<id>]`, `GET /api/coding/changes?id=<project id>`, `GET /api/coding/changes/get?id=<project id>&change_id=<id>`, `POST /api/coding/changes/keep`, `POST /api/coding/changes/undo`. `POST /api/chat/vote` keeps its old shape and now also accepts `tab` and `project_id`; the vote row gains `tab: "coding"`, `coding: true`, `project_id`. `POST /api/coding/state` keeps `chatWidth` (clamped 280 to 640, default 380).
- **Context:** `chat_context` builds the capped open-file text, selected lines (from the open file, `startLine` to `endLine`), and `BUBBA.md` text, each with its cap note; `coding_chat` puts them into the prompt and returns the exact `context` block in the reply, saved with the assistant message. A selection that cannot be read falls back to no selection with a note.
- **History:** each chat stores user and assistant records (model, route reason, route role, tool calls with tool, path, sizes before and after, ok, error, chat id and change id, the list of changes, context, `reply_details`), plus pin records. The newest chat is restored when the project opens; `New chat` starts a fresh chat id and the old chat stays saved.

## 4. File tools

- Six tools only: `list_files`, `read_file`, `search_files`, `write_file` (whole file, makes it if missing), `edit_file` (replace one exact string) and `create_folder`. No delete, no rename and no command execution from the model.
- Every call uses the pass 98 path safety (`_rel_parts`, `_resolve`, real path inside the project root, link and junction escape refused, binary refusal, size caps). `edit_file` refuses 0 matches ("the old text was not found in <path>. Read the file again and copy the exact text to replace.") and more than 1 match ("the old text appears N times in <path>. Add more surrounding text so it matches exactly once."). Errors are plain sentences the model can act on, and the reply adds a plain notice line for each refused call.
- `No tools` attaches no tools at all, so the model cannot write. A full write over the snapshot cap is refused before the file is changed, and the reply says why.
- The turn record (`tool_calls`) logs tool, path, sizes before and after, result size and preview, ok and error for every call; the test checks those fields.

## 5. Change log, Keep and Undo

- Records: `id`, `project_id`, `chat_id`, `message_id`, `path`, `kind` (`created` or `modified`), `before` snapshot, `after` snapshot, `added`, `removed`, `tool`, `createdAt`, `state` (`pending`, `kept`, `undone`). Snapshot cap 512,000 bytes per snapshot.
- Storage: `website\data\coding\changes\<project id>\changes.jsonl` plus `<change id>.before` and `<change id>.after`. Never served; `/data/...` stays 404. A change record is written before the undo entry, and an undo entry carries `state: "undone"`, `isUndo: true`, `tool: "undo"` and `undoes: <change id>`.
- `list_changes` returns newest first with `pending` count. `get_change` returns the change with before and after text (or a plain line saying the snapshot was dropped when kept). `keep_change` marks `kept` and deletes the snapshot files; a kept change refuses Undo because its snapshot is gone. `undo_change` takes one change or a `message_id` group: a single Undo restores the before text, deletes a file the model created, or removes an empty folder the model created, then records the undo entry; a group Undo runs newest first and reports any refusal while the other rows still undo.
- **Undo refuses after an outside edit:** before restoring, the current text on disk is compared with the after snapshot; a different text gives a plain sentence refusing the undo. Undo twice is refused the same way. `Undo all` on a message group and `Keep all` on a message group use the same endpoints with `message_id`.

## 6. Page work

- **Layout (`website\index.html`, `website\styles.css`):** the Coding panel gains the 380 px chat column on the right with a drag resizer on its left edge, the chat header (title, **New chat**, Model picker, Tools picker), message list, empty hint, context chip row with **x**, **Details** toggle with its context box, input box, **Send** and **Stop** buttons and a note line. The left icon strip gains a third button, **Changes**, with a count badge. The Changes pane holds the list, **Refresh** and a note. The editor host gains a diff view (`#cw-diff`) with a heading, state pill and **Close diff**. Styles are one pass-99 block in `website\styles.css` (`.cw-tool-badge`, `.cw-changes-*`, `.cw-change-*`, `.cw-add`, `.cw-del`, `.cw-chat*`, `.cw-diff*`) plus small-screen rules under 860 px. No inline script, no inline handler, no model or file text through `innerHTML`; CSP is unchanged.
- **Shared chat code (`website\app.js`):** the pass 97 page functions were refactored, not copied: `appendUserMessage`, `appendAssistantMessage`, `appendTyping` and `wireReplyFoot` now take options (`ctx` with `getChatId`, `tab`, `projectId`, `votes`, `summaryElId`); the Chat tab and the coding chat both call them. Votes use the shared Good / Bad / Clear buttons and Bad reason chips; the folded Memory, J-Space and Graph panels under each reply are the same renderers.
- **Coding chat page code:** `cwSendCodingChat` (sends `POST /api/coding/chat` with `project_id`, `message`, `model` (`auto` or a model id), `chat_id`, `open_file`, `selection`, `tool`, `history`; Stop uses its `AbortController`), `cwLoadCodingChat`, `cwNewCodingChat`, `cwContextChip` / `cwContextMaybeChanged` (open file plus selected line range from the editor or textarea), `cwRenderContextDetails`, `cwApplyChatWidth` and `cwStartChatResize`, `cwLoadChanges`, `cwRenderChanges`, `cwChangeAction`, `cwGroupAction`, `cwOpenChange`, `cwCloseDiff`, `cwDiffOps` (LCS line diff with a block fallback for very large files) and `cwRenderDiff` (additions green with `+`, removals red with `-`, unchanged lines no sign). `initCoding` wires every control.
- **Model and tool pickers:** the coding Model picker has `Auto (picks for me)` first, then the same five chat models, defaulting to `bubba-4b-coding`. The Tools picker has `Auto · file tools`, `Memory + file tools`, `J-Space + file tools`, `Graph + file tools`, `No tools · plain chat`.

## 7. Browser QA

- Tool: the same headless Chromium build as pass 98 (`chromium_headless_shell-1255`), driven by a temp script under `tmp\` (not committed) against a temp site port, temp data and a fake model server. The temp page copy added one same-origin driver script that fills the input, submits the form, waits for the reply, clicks **Changes**, clicks the change row and waits for the diff view. The fake model called `write_file` on `src/app.py` and then answered in words. Test project removed after the run.
- Screenshots: `logs\qa\pass99-1920x1080.png` and `logs\qa\pass99-1366x768.png`. Both were opened and checked.
- What the screenshots show: the Coding tab with the chat column on the right (380 px), the user message, the model reply with the `+ write_file ok` tool line, the meta line with the answering model, tool set, seconds, rounds and tokens, Good / Bad buttons, the context chip `src/app.py`, the **Changes** view open with the grouped change row (`src/app.py`, `+2 -1`, time, `write_file`, `pending`, Keep / Undo), and the diff open in the editor area with a red `-` line and two green `+` lines, each with a sign and a colour. The 1366 shot shows the restored earlier chat and two grouped messages, the editor area at 629 px wide (above 600 px), and the chat column readable.
- Fault found in the screenshots and fixed: the `Changes` label on the left icon strip wrapped under its badge at 48 px; the strip buttons are now 44 px and the label no longer wraps. A second fault found from the 1366 shot: restored coding replies showed the chat-tab tool line ("tool: none called"); assistant records now store `"tab": "coding"` and the history read marks them as coding.
- **Only code-reviewed, not clicked in the browser:** the context chip **x** and selection range, the **Details** toggle, **Stop**, **Keep**, **Undo**, **Keep all**, **Undo all**, **New chat**, the chat resizer drag, the mobile layout under 860 px, and the LCS diff fallback. The backend paths for those actions are covered by `scripts\coding_chat_test.py`; the page event wiring for them was checked by reading and by `node --check`.

## 8. Checks run

- `python -B scripts\coding_chat_test.py`: **62/62 passed** (`logs\pass99-coding-chat-test.txt` and `.json`). Uses a fake model server and a fake memory server, a temp site port and temp data; covers page markers, CSP, nine tabs and old ids, tool loop with write, edit and create, read and list tool results, turn log fields, snapshots, path escape refused, snapshot size cap refused, `edit_file` 0-match and 2-match refusals, history saved and restored, newest chat, changes newest first, get change with diff text, Undo restores before text, Undo adds its own entry, Undo twice refused, Undo deletes a created file, Undo removes an empty created folder, Undo refuses after an outside edit, Keep drops the snapshot, Undo after Keep refused, Keep all and Undo all for one message, `No tools` sends no file tools and writes nothing, Auto picks the coding role, one service tool set plus file tools, votes carry the coding marker and replaced-row audit, Chat tab votes still work, context caps for open file, selection and memory, selection read from the open file, new chat saved, `chatWidth` clamped and minimum.
- `python -B scripts\coding_workspace_test.py`: **105/105 passed** (log `logs\pass99-coding-workspace-test.txt`); all old pass 98 ids, tabs and workspace behaviour still pass.
- `python -B scripts\phase8_logic_check.py`: **PASS** (log `logs\pass99-phase8-logic.txt`).
- `python -B scripts\phase9_service_guard_test.py`: **PASS** (log `logs\pass99-service-guard.txt`); its vault reset unit checks run a copy of the vault checker and pass with the vault refs below fixed.
- `python -B scripts\launcher_check.py`: **26/27**, the only false is the known `live_website_data_untouched` (log `logs\pass99-launcher-check.txt`).
- `python -B scripts\phase2_vault_check.py`: **PASS** (log `logs\pass99-vault-check.txt`). It found stale line references in `GamePlan\98-coding-workspace.md` to functions in `scripts\coding_workspace.py` that moved when pass 99 added code; every one was re-pointed to the current line with its function name and the constants range was corrected. This report has no line references of its own; it names functions only.
- `python -m py_compile` on `scripts\coding_workspace.py`, `scripts\website_service.py` and `scripts\coding_chat_test.py`: exit 0 (log `logs\pass99-py-compile.txt`). `node --check website\app.js`: exit 0 (log `logs\pass99-node-check.txt`).

## 9. Docs updated

- `vault\60 Website\Coding Workspace.md`: new word rows (coding chat, context chip, file tool, change log, snapshot, Keep, Undo, diff) and sections on the coding chat, file tools, change log with Keep and Undo, and the diff view.
- `vault\60 Website\Trainer Website.md`: pass 99 section on the right chat column, Auto rule, shared reply foot, context chip, file tools, change log, Keep and Undo, diff and limits.
- `vault\20 Server and engine\Server and Ports.md`: pass 99 routes, changed routes, prompt caps, file tools and on-disk folders.
- `vault\90 Reference\Terms\Words List.md`: coding chat, context chip, file tool, change log, snapshot, Keep, Undo, diff.
- `GamePlan\README.md`: loop-log row for pass 99, merged with the pass 98 row so the file stays at 80 lines. Root `README.md`: Coding bullet now names the coding chat and the Change log with Keep and Undo, still about 70 lines. `config\website.json` `_comment`: pass 99 note.

## 10. Deferred and next

- Full `scripts\finetune_bench_test.py` run: deferred, needs the stack stopped and real models.
- `scripts\phase8_smoke.py`: deferred, would reach the live services.
- Any real model call through the coding chat (Auto routing to `bubba-4b-coding`, real tool calling, real votes through the memory, J-Space and graph services): deferred while the stack is in use. Next time the stack is free: open the 03 Coding tab, send one message that changes a file with `Auto`, then press Keep on one change and Undo on another, and run the full bench and smoke test.
- A browser click pass over the code-reviewed controls in section 7 can be done on the next headless QA run.

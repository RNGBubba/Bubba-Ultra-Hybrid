# Coding Workspace

Part: Website. Folder: `60 Website\`. Built in pass 98 (2026-12-27). No model was loaded and no training ran for this pass. The full benchmark suite and the offline website smoke test were not run clean, because the live stack was up with the owner playing; they are listed under "to run next" in `GamePlan\98-coding-workspace.md`.

This note explains the **03 Coding** tab in plain words. It is a small local coding workspace inside the website on `127.0.0.1:8089`: you pick a project folder, look at its files, edit them in tabs, save them, search file names and file contents, keep a short memory file for each project, and talk to a coding model that can read and change the project files through tools. Every change the model makes lands in a **Change log** where you can read it, **Keep** it or **Undo** it. Pass 99 (2026-12-27) added the coding chat, the file tools, the Change log and the diff view; the Chat tab passed 97 code (votes and reply panels) is shared, not copied. Pass 99b removed every coding size cap and paged the model reads. Pass 100a added the approval select (every time, once per action type, auto approval), the thinking select (Low, Medium, High, Ultra, Bubba), the mode badge and the `rename_file` and `delete_file` tools.

## Tab numbers moved by one

Pass 98 put the new Coding tab in position 03. The tabs are now: 01 Overview, 02 Chat, **03 Coding**, 04 Models, 05 Services, 06 Graph, 07 Folders, 08 Fine-tuner, 09 Benchmarks. Models through Benchmarks each moved up by one. Vault notes and reports written before pass 98 keep the old numbers in their dated sections (03 Models, 04 Services, 05 Graph, 06 Folders, 07 Fine-tuner, 08 Benchmarks).

## Words used in this note

| Word | Plain meaning |
| --- | --- |
| Coding workspace | The whole 03 Coding tab: project picker, file tree, editor tabs, search panels and the project memory button. |
| Project | One folder on disk that you chose for coding. The website keeps one small record for it in `website\data\coding\projects.json` and a state file for it in `website\data\coding\state\<id>.json`. |
| File tree | The list of folders and files inside the project folder, shown in the left sidebar. Folders are listed first. |
| Tab (editor tab) | One open file in the editor area, shown as a small label with a close **x**. A dot on the label means the file has unsaved changes. This is different from the nine page tabs in the top bar. |
| Editor | The large area where the text of the open file is shown and changed. It is a real text editor built from the CodeMirror 6 library, saved in the project as a plain script file. |
| Unsaved marker | The small dot on an editor tab that appears after a change and goes away after a save. Closing a tab with unsaved changes asks first. |
| Status bar | The thin dark line (22 px) at the bottom of the workspace: file path, line and column, size and file type word. |
| File-name search | A search over the names (and folder paths) of files in the project. It matches letters in order, not only whole words. |
| Content search | A search for text inside files. It can be a plain text match or a regular expression, and it can be limited to file patterns. |
| Find in file | A small bar inside the editor that finds text in the open file only. It is a simple find, not part of content search. |
| Ignored folder | One of `node_modules`, `.git`, `__pycache__`, `.venv`. It is listed in the tree with an **ignored** badge but the website does not walk inside it, to keep the tree fast. |
| Hidden file | A file or folder whose name starts with a dot. Hidden items are listed only when **Show hidden files** is ticked. |
| Project memory | The short memory of one project, kept in the file `BUBBA.md` at the top of the project folder. Bubba reads it before helping with that project. |
| BUBBA.md | The project memory file itself. The first time a folder becomes a project, a short template is written into it if the file is missing. |
| Project state | Small settings kept per project: open tabs, active tab, sidebar width, sidebar collapsed, hidden-file toggle and the memory row ID. It lives outside the project folder, under `website\data\coding\state\`. |
| CodeMirror | The open-source text editor library used for the editor area (CodeMirror 6). Its bundle is stored inside the project at `website\vendor\codemirror.bundle.js`, with licence texts in `website\vendor\LICENSES.txt`. |
| Fallback editor | A plain text box with line numbers and Tab handling that the page uses if the CodeMirror bundle fails to load. |
| Coding chat | The chat column on the right of the Coding tab (pass 99). You type a message, pick a model and a tool option, and the model answers about the open project. Its messages are saved per project. |
| Context chip | The small label above the chat input that names the open file (and the selected line range when text is selected). The small **x** on it drops the context for the next message. |
| File tool | One of the ten actions the coding model may call inside the project only: `list_files`, `read_file`, `file_info`, `search_in_file`, `search_files`, `write_file`, `edit_file`, `create_folder`, `rename_file`, `delete_file`. There is no command run. |
| Approval mode | The setting in the coding chat header that says when a model file action may touch disk (pass 100a): user approval needed every time (`ask`, default), user approval needed once per action type in that chat (`ask_once`), or autonomous mode (auto approval, `auto`). The choice is saved with the chat. |
| Action kind | One of the five model file actions that approval counts by: write (change an existing file), create (new file), rename, delete, make folder. |
| Thinking tier | The setting in the coding chat header that says how hard the model works (pass 100a): Low, Medium, High, Ultra or Bubba. Each tier sets its tool rounds, max output tokens per round, chat history size and memory and graph search width from `config\coding.json`. |
| Self check | One short model call Ultra makes after the draft answer, with no tools, to fix mistakes or missing parts before the reply is shown. |
| Review pass | The model call Bubba makes before the reply is shown: it checks its work against the request and the project. Bubba works only on our own stack endpoint; on any other endpoint Ultra is used and the reply meta line says so in plain words. |
| Paged read | Reading a huge file a range of lines at a time with the model tool `read_file` (`offset`/`limit`, or `start_line`/`end_line`). Every reply says how many lines the file has and which range was returned, so the model can ask for the next page. |
| Read window | The default number of lines one paged read returns when the model sends no `limit` (400 lines; `modelReadWindowLines` in `config/coding.json`). |
| file_info | Model tool that reports a file's size in bytes, line count, language guess and whether it is binary, without reading the whole text. |
| search_in_file | Model tool that finds lines in one file and returns line numbers, the matching line and a few lines of context around each match. |
| Free-space check | Before a write, the server checks free space on the target drive and refuses with a plain sentence when the write would not fit (it keeps a small reserve free; `minFreeBytesReserve` in `config/coding.json`). |
| Streaming write | Writing through a temp file in the same folder and swapping it in, and streaming a coding write request body to disk in chunks so the server does not hold two full copies of a huge file in memory. |
| Change log | The list of file changes the model made in one project, newest first, grouped by chat message. Each row shows the path, `+added -removed` line counts, the time, the state and **Keep** / **Undo** buttons. It lives in the **Changes** view on the left icon strip with a count badge for unreviewed changes. |
| Snapshot | The saved whole before and after text of one model change, stored under `website\data\coding\changes\<project id>\`. There is no size cap. Snapshots are kept so Undo can put the old text back, and are dropped when you press Keep. |
| Keep | Accept one change (or every pending change of one message with **Keep all**). If the change has not touched disk yet (approval mode every time, or a first action under once per action type), Keep applies it to disk first. The change is marked `kept` and its snapshots are deleted. A kept change cannot be undone. |
| Undo | Put the before text back, reverse a rename, delete a file the model created, or remove an empty created folder. On a change that never touched disk, Undo rejects it and changes no file; on a deleted file it writes the saved before text back. The change is marked `undone` and the undo adds its own entry so it is visible. Undo refuses when the file changed on disk since the model wrote it. |
| Diff | A line-by-line comparison of the before and after text. The diff view opens in the editor area when you click a change. Added lines are green and start with `+`; removed lines are red and start with `-`; unchanged lines have no sign. Colour is never the only sign. |

## What the tab looks like

- A narrow **48 px icon strip** on the far left with two tools: **Files** (the project and file tree) and **Search** (file-name and content search).
- A **260 px sidebar** (default; drag the thin edge between 200 and 560 px): the project picker, **New project**, **Open folder**, the file tree, **Show hidden files**, and small row buttons for new file, new folder, rename and delete. The chevron button folds the sidebar away.
- The **tabbed editor** on the right: editor tabs with a close **x** and unsaved dot, a toolbar with the file path, **Find in file** and **Save**, then the editor itself.
- A **22 px status bar** at the bottom: file path, `Ln` and `Col`, size in bytes, and the file type word (for example Python or Markdown).
- A **Project memory** button in the page heading opens the memory dialog for the current project.

## Projects: new, open and forget

- **New project** asks for a parent folder and a project name (the name box has a **Browse** picker). The website makes a new folder inside that parent, writes the `BUBBA.md` template into it, adds one record to `website\data\coding\projects.json` and creates the state file. Names are checked: no `..`, no slash, no characters that Windows does not allow, no reserved device names such as `CON` or `NUL`, no leading or trailing space, no trailing dot.
- **Open folder** asks for an existing folder. The same folder always maps to the same project record (Windows letter case does not matter). If `BUBBA.md` is missing it is added from the template.
- **Forget** (the small trash button beside a project) removes the record and its state file only. The folder and every file in it stay untouched.
- The project list sits under the project picker; picking another project switches the tree, tabs and status bar to that project.

## File actions and safety

- **Open:** click a file in the tree, or a file-name or content search result. A content result opens the file at the matching line and column.
- **Create:** **+ File** and **+ Folder** make an entry in the project root; the row buttons make an entry inside a folder.
- **Rename:** the pencil button, the tree's rename key (F2) or right actions; folders move with their children. The project root itself cannot be renamed or deleted.
- **Delete:** the trash button or the Delete key; deleting a folder removes the folder and everything in it. A confirm dialog comes first.
- **Save:** **Save** or Ctrl+S. The tab's unsaved dot clears and the status bar size updates.
- **Path safety:** every path a browser sends is checked. A path with `..`, an absolute path, a drive letter or colon, a null byte, a trailing dot or space, or a reserved Windows name is refused with a plain message (HTTP 400). The final path is resolved on disk and must stay inside the project folder; a symbolic link or junction that points outside the project is refused and not listed in the tree, and the tree and searches never walk into a linked folder.
- **No size caps (pass 99b):** read and save handle a file of any size; the tree lists every entry; content search returns every match; file-name search returns every name; change snapshots store the whole before and after text; a model `list_files` lists every entry. There is no arbitrary size wall. The safety that stays is not a cap: UTF-8 text only (a binary or non-UTF-8 file is refused with a plain sentence that says what happened), the same path safety, and a free-space check before every write (the write is refused with a clear sentence when the target drive cannot fit it plus a small reserve). A very large write goes through a temp file in the same folder and is swapped in, and the server streams the write request body to a temp file instead of holding it in memory.
- **Where the numbers live:** every byte size, entry count and timeout for the Coding tab is in one file, `config\coding.json`. The shipped default for every file, tree, search and snapshot limit is `0`, which means no limit. `maxBodyBytes` (2,147,483,648 = 2 GiB) is the JSON body limit for the coding write routes (`/api/coding/write` and `/api/coding/memory`), and `writeRouteTimeoutS` (3600 s) is their handler timeout; other website routes keep the `request_timeout_s` from `config\website.json`. Pass 100a keeps `defaultAcceptanceMode`, `defaultThinkingMode` and the `thinkingTiers` table (rounds, maxTokens, historyMessages, memoryWidth, graphWidth, graphHops and the self check and review flags) in the same file. Change the numbers in `config\coding.json` and restart the website service.

## Search

- **File-name search** (Search tool, "File names"): type letters in order, for example `srcapp` finds `src/app.py`. It looks at the file name and the folder path. Hidden files and ignored folders are skipped. Results show the path with the matched letters marked; Enter or a click opens the file.
- **Content search** (Search tool, "File contents"): type text and press Enter or **Search**. Options: **Match case** and **Regular expression**. Two boxes narrow the search: **Include** and **Exclude** take comma-separated file patterns, for example `*.py, *.md` or `src/**` or `{py,md}`. A new search cancels the one before it; **Stop** cancels a running search. Results show the path, line number and the line text; a click opens the file at that place.
- Content search skips ignored folders, hidden files and binary files (a file with a zero byte near the start). It shows one result per matching line and returns every match; the results list shows the true total (for example "4500 matches in 3 files") and renders 2,000 at a time as you scroll down the list.
- If the `rg` search program is on the PATH, the server runs it as a subprocess with an argument list (never a shell string); otherwise it uses a pure Python scan. On this PC `rg` is not on the PATH, so the Python scan does the work.

## Project memory

- The memory file is `BUBBA.md` at the top of the project folder. The dialog (**Project memory**) shows its text; **Save memory** writes the file and then saves one row in the memory service on port 8084.
- The row is saved through the memory service's own tools: `POST /tools/memory_save` the first time (the answer gives a fact ID, kept in the project state), then `POST /tools/memory_update` with that fact ID on later saves. If the update fails because the row is gone, one new row is saved instead. The session label is `project:<project id>` and the source is `coding-memory`.
- The memory service caps a fact at 2,000 characters and a raw text at 8,000 characters; the website clips the text to fit before sending.
- If the memory service is not running, `BUBBA.md` is still saved and the dialog says plainly that the memory row was not saved. Pass 98 only stores the row; nothing reads it yet.

## Editor and files

- The editor is a CodeMirror 6 bundle built once with pinned package versions and kept in the project at `website\vendor\codemirror.bundle.js` (about 603 KB; 209.6 KB gzip), with licence texts for its 29 packages in `website\vendor\LICENSES.txt`. The page loads it with a plain `<script src>` tag and exposes one global name, `BubbaCM`. Languages: JavaScript and TypeScript, Python, Markdown, JSON, CSS and HTML. The rest of the site is unchanged and there are no external links or content delivery networks.
- If the bundle is missing or fails to load, the page falls back to a plain text box with line numbers, Tab handling and the same status bar, tabs and save path.
- The editor keeps each project's state under `website\data\coding\state\<id>.json`: open tabs (up to 40), active tab, sidebar width (200 to 560), sidebar collapsed, show hidden files, memory row ID, memory session and save time.
- Records under `website\data\` are never served by the website; `/data/...` returns 404.

## Coding chat (pass 99)

- The chat column sits on the right of the workspace, 380 px wide by default. Drag its left edge (280 to 640 px) to resize it; the width is saved in the project state. The editor keeps at least about 600 px at 1366 px and wider.
- The header has a **Model** picker in the same shape as the 02 Chat tab: `Auto (picks for me)` first, then the same five models, with the coding model (`bubba-4b-coding`) selected by default. **Auto** in the coding chat always picks the **coding role** for project work and pins that pick for the chat. The answer meta line shows the answering model and the route reason, exactly like the Chat tab.
- The **Tools** picker has `Auto · file tools`, `Memory + file tools`, `J-Space + file tools`, `Graph + file tools` and `No tools · plain chat`. At most one service tool set is attached with the file tools; in the Ultra and Bubba thinking tiers an Auto Tools pick turns on memory and graph together. `No tools` sends no tools at all, so the model cannot write a file.
- Two more selects sit in the header (pass 100a): **Approval** (`User approval needed every time`, `User approval needed once per action type`, `Autonomous mode (auto approval)`) and **Thinking** (`Low`, `Medium`, `High`, `Ultra`, `Bubba`). A small badge under the title says which pair is on (for example `Approval: every time · Thinking: High`). Both choices are saved with the chat; a new chat starts from `defaultAcceptanceMode` (`ask`) and `defaultThinkingMode` (`medium`) in `config\coding.json`. The reply meta line shows the model, the thinking tier, the approval mode and any Bubba fallback note.
- Messages, an input box, **Send**, Ctrl+Enter to send and a **Stop** button while a reply runs. **New chat** clears the page; the old chat stays saved. The newest chat for the project is restored when the project opens.
- A **context chip** above the input names the open file, and its line range when text is selected; the **x** drops that context for the next message. The server puts the open file, the selected lines and the project memory file `BUBBA.md` into the prompt, each capped: open file 12,000 characters, selection 4,000 characters, `BUBBA.md` 4,000 characters. The cap sizes are in `CONTEXT_OPEN_FILE_MAX_CHARS`, `CONTEXT_SELECTION_MAX_CHARS` and `CONTEXT_MEMORY_MAX_CHARS` in `scripts\coding_workspace.py`. A **Details** toggle shows the exact text that was sent with the last reply and the cap notes.
- Each reply uses the pass 97 reply foot: Good / Bad / Clear votes with the Bad reason chips, written to the same votes log with `tab: "coding"`, `coding: true` and the project id, and the folded Memory, J-Space and Graph panels from `reply_details` (the shared page functions, not a copy).
- Server route: `POST /api/coding/chat` takes `project_id`, `message`, `model` (`auto` or a model id), `chat_id`, `open_file`, `selection` (`startLine`, `endLine`, `text`), `tool`, `history` and (pass 100a) optional `acceptance` and `thinking`; an unknown value is refused with HTTP 400. The tool loop has up to 8 rounds by default and 300 s per model call; the thinking tier sets the round count (2 to 16), the max output tokens per round (512 to 4096) and how many chat history messages the model sees (4 to 20). Each tool call is logged in the turn record (tool, path, sizes before and after, ok, error, result preview, change id).
- History is saved per project in `website\data\coding\chat\<project id>.jsonl` (user message, assistant reply, model, route reason, tool calls, changes, context, `reply_details`, pin records and `settings` records with the approval mode and thinking tier) and read back with `GET /api/coding/chat/history?id=<project id>` (newest chat, or `&chat_id=`), which also returns the saved `acceptance` and `thinking` and the config `defaults`.

## File tools

- The model may call ten tools: `list_files` (names and folders), `read_file` (paged by lines with optional `offset` and `limit`, or `start_line` and `end_line`; default window 400 lines; every reply states the file line count and the range returned, e.g. "lines 1-400 of 1000. Use offset=401 to read the next page."), `file_info` (size, line count, language guess, binary flag), `search_in_file` (pattern, line numbers, a few lines of context), `search_files` (text inside files, every match), `write_file` (whole file at any size; makes it if missing), `edit_file` (replace one exact text at any file size; must match exactly once), `create_folder`, `rename_file` (move a file or folder to a new path that does not exist yet) and `delete_file` (delete one UTF-8 text file; Undo restores its whole text). There is no command run from the model.
- Every call uses the pass 98 path safety: relative path only, no `..`, no absolute path, no drive letter or colon, no null byte, reserved names refused; the resolved path must stay inside the project folder, so a link that points out is refused. The UTF-8 text rule, the binary refusal and the free-space check apply too. There are no read, write, snapshot or tool-result size caps; a huge file is worked through in pages with `read_file` and `search_in_file`.
- `edit_file` refuses 0 matches with "the old text was not found in <path>. Read the file again and copy the exact text to replace." and more than 1 match with "the old text appears N times in <path>. Add more surrounding text so it matches exactly once."
- Every error is plain text the model can act on, and the reply shows a plain notice line for a refused call.

## Change log, Keep and Undo

- Every model `write_file`, `edit_file`, `create_folder`, `rename_file` or `delete_file` records one change: `id`, `project_id`, `chat_id`, `message_id`, `path`, `kind` (`created`, `modified`, `renamed` or `deleted`), the before and after snapshots, `added` and `removed` line counts, `tool`, `createdAt`, `state` (`pending`, `kept`, `undone`) and (pass 100a) `action` (`write`, `create`, `rename`, `delete`, `make_folder`), `applied` (true when the change is on disk) and `oldPath` for a rename. Pass 99b removed the snapshot size cap: the snapshots store the whole before and after text at any size. For very large files the added/removed line counts use a fast common-prefix and common-suffix trim instead of a full matcher.
- Snapshots and records live under `website\data\coding\changes\<project id>\` (`changes.jsonl` plus `<change id>.before` and `<change id>.after`). They are never served by the website.
- **Changes** view (third button on the left icon strip, with a count badge for pending changes): the project's changes newest first, grouped by chat message, each row with path, `+n -n`, time, tool and state, plus **Keep** and **Undo**. A group offers **Keep all** and **Undo all** for that one message. **Undo all** works newest first so several edits of the same file undo in the right order; a refusal on any row is shown and the other rows still undo.
- **Undo** restores the before text, reverses a rename, deletes a file the model created, restores a file the model deleted, or removes an empty folder the model created. On a change that never touched disk it rejects the change and touches no file. It marks the change `undone` and adds its own entry (`tool: "undo"`, `isUndo: true`) so the undo is visible in the list. Undo refuses when the file text on disk no longer matches the after snapshot ("the file changed on disk since the model wrote it, so Undo was refused"), and refuses a kept change because its snapshot was dropped.
- **Keep** applies a not-yet-applied pending change to disk first (with the same free-space check and temp-file swap), then marks the change `kept` and drops its snapshot files. `GET /api/coding/changes?id=<project id>` lists changes; `GET /api/coding/changes/get?id=<project id>&change_id=<change id>` returns one change with its before and after text; `POST /api/coding/changes/keep` and `POST /api/coding/changes/undo` take `change_id` or `message_id`.
- **Diff view:** click a change row to open a hand-made line diff in the editor area (the vendored editor bundle has no merge view, so the diff is built in the page). It shows a sign and a colour: green `+` added lines, red `-` removed lines, unchanged lines with no sign. **Close diff** returns to the file editor.

## Files and tests

- Backend: `scripts\coding_workspace.py` (projects, file tree, file actions, search, state, memory row, file tools, change log, chat context). Website chat loop and routes: `scripts\website_service.py` (all under `/api/coding/`).
- Page: `website\index.html` (section `#coding`, dialogs, arrow icon set), `website\styles.css` (`.cw-*` rules), `website\app.js` (`cw*` functions, `initCoding`), `website\vendor\codemirror.bundle.js` and `website\vendor\LICENSES.txt`.
- Tests: `scripts\coding_workspace_test.py` (118 checks on a temp data folder and a temp port with a fake memory service; includes a 40 MB read and write, a real 25,000-file tree, 5,000 content matches, paged reads, `file_info`, `search_in_file`, `edit_file` on a large file, binary and free-space refusals; test projects under `website\data\coding\test-projects` are removed after the run) and `scripts\coding_chat_test.py` (100 checks with a fake model server, a fake memory server and a fake graph server; no real model call; pass 100a adds the three approval behaviours, the five thinking tier budgets, Ultra self check, Bubba review pass, the Bubba fallback on a non-stack endpoint and memory on in every tier). Logs: `logs\pass100a-coding-workspace-test.txt`, `logs\pass100a-coding-chat-test.txt` and `.json`. Browser screenshots: `logs\qa\pass98-*.png`, `logs\qa\pass99-*.png`, `logs\qa\pass99b-*.png`, `logs\qa\pass100a-1920x1080.png` and `logs\qa\pass100a-1366x768.png`.
- Reports: `GamePlan\98-coding-workspace.md`, `GamePlan\99-coding-chat-and-change-log.md`, `GamePlan\99b-no-caps-paged-reads.md`, `GamePlan\100a-approval-and-thinking-modes.md`.

## Related notes

- [[Trainer Website]]
- [[Words List]]
- [[Server and Ports]]
- [[Chat Model Choice Votes Panels]]
- [[Start Here]]
- [[Index]]

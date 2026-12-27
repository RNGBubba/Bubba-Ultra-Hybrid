# Coding Workspace

Part: Website. Folder: `60 Website\`. Built in pass 98 (2026-12-27). No model was loaded and no training ran for this pass. The full benchmark suite and the offline website smoke test were not run clean, because the live stack was up with the owner playing; they are listed under "to run next" in `GamePlan\98-coding-workspace.md`.

This note explains the **03 Coding** tab in plain words. It is a small local coding workspace inside the website on `127.0.0.1:8089`: you pick a project folder, look at its files, edit them in tabs, save them, search file names and file contents, and keep a short memory file for each project.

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
- **Limits:** open (read) a file up to 1 MB (1,048,576 bytes); save (write) up to 2 MB (2,000,000 bytes), and the shared HTTP request body cap is also 2,000,000 bytes; content search reads files up to 1 MB each; the tree shows at most 20,000 entries; content search returns at most 2,000 matches; file-name search returns at most 200 names. Each cap has a plain message.

## Search

- **File-name search** (Search tool, "File names"): type letters in order, for example `srcapp` finds `src/app.py`. It looks at the file name and the folder path. Hidden files and ignored folders are skipped. Results show the path with the matched letters marked; Enter or a click opens the file.
- **Content search** (Search tool, "File contents"): type text and press Enter or **Search**. Options: **Match case** and **Regular expression**. Two boxes narrow the search: **Include** and **Exclude** take comma-separated file patterns, for example `*.py, *.md` or `src/**` or `{py,md}`. A new search cancels the one before it; **Stop** cancels a running search. Results show the path, line number and the line text; a click opens the file at that place.
- Content search skips ignored folders, hidden files, binary files (a file with a zero byte near the start) and files larger than 1 MB. It shows one result per matching line. When more than 2,000 lines match it says "Showing the first 2000 matches."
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

## Files and tests

- Backend: `scripts\coding_workspace.py` (projects, file tree, file actions, search, state, memory row). Website routes: `scripts\website_service.py` (all under `/api/coding/`).
- Page: `website\index.html` (section `#coding`, dialogs, arrow icon set), `website\styles.css` (`.cw-*` rules), `website\app.js` (`cw*` functions, `initCoding`), `website\vendor\codemirror.bundle.js` and `website\vendor\LICENSES.txt`.
- Test: `scripts\coding_workspace_test.py` (105 checks on a temp data folder and a temp port with a fake memory service; test projects under `website\data\coding\test-projects` are removed after the run). Logs: `logs\pass98-coding-workspace-test.txt` and `.json`. Browser screenshots: `logs\qa\pass98-1920x1080.png` and `logs\qa\pass98-1366x768.png`.
- Report: `GamePlan\98-coding-workspace.md`.

## Related notes

- [[Trainer Website]]
- [[Words List]]
- [[Server and Ports]]
- [[Chat Model Choice Votes Panels]]
- [[Start Here]]
- [[Index]]

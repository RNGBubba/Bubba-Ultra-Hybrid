# Coding Projects and File Tree

Part: Website. Folder: `60 Website\Coding workspace\`. Written for vault batch 1 (2026-12-29) from `scripts\coding_workspace.py`, `scripts\website_service.py` and `website\app.js`. No model was loaded for this note.

The **02 Coding** tab works on projects. A project is one folder on this PC that you chose for coding. Inside it the site shows a file tree, opens files in editor tabs, saves changes, and runs file-name and content searches. This note explains the project record, the file tree, the safety checks on every path, and the pinned folder flag. Read [[Coding Workspace]] for the whole tab and [[Coding Tools, Paged Reads and API]] for the tool side.

## Words used here

| Word | Plain meaning |
| --- | --- |
| Project | One folder on disk chosen for coding, with one record in `website\data\coding\projects.json`. |
| Project state | A small JSON file per project under `website\data\coding\state\<id>.json` that remembers open tabs and picks. |
| File tree | The left sidebar list of folders and files inside the project folder, folders first. |
| Relative path | A path written from the project folder, such as `src/app.py`, never from the drive root. |
| Path check | The rule that a relative path has no drive letter, no leading slash, no `..`, no colon and no control character, and its resolved real path stays inside the project folder. |
| Ignored folder | A folder the tree hides or marks by default (for example a build or cache folder) with a badge. |
| Pinned folder | A project marked to stay at the top of the project list; saved as `pinned` in the project record. |
| Symlink | A file or folder that points to another place on disk. A link that leads outside the project folder is refused. |

## Project records

`website\data\coding\projects.json` holds a small list of projects. Each record keeps the project id, its display name, the folder path, when it was added, and the `pinned` flag. Adding a project checks that the folder exists and is a folder. Forgetting a project removes only the record: the folder and every file stay untouched.

| Route | What it does |
| --- | --- |
| `GET /api/coding/projects` | Lists saved projects. |
| `POST /api/coding/projects/create` | Adds a folder as a project. |
| `POST /api/coding/projects/open` | Opens a saved project. |
| `POST /api/coding/projects/forget` | Removes the record only. |
| `POST /api/coding/projects/pin` | Pins or unpins a project; replies with the updated project. |
| `GET /api/coding/state` | Returns the saved state for the open project. |
| `POST /api/coding/tree` | Returns the folder and file list for a path in the project (the only tree route; `state` answers both GET and POST). |

The page shows the Pin/Unpin button beside each project row. A pinned project keeps the top spot and the toast reads "Pinned folder: <name>". See [[Chat History, Projects and Pins]] for how pinned folders sit beside chat pins.

## File tree and editor

The tree loads one folder at a time through `/api/coding/tree`. Folders come before files, sorted by name. Ignored folders carry a badge; hidden files appear only when you turn on the hidden-files toggle. Clicking a file opens it in an editor tab: a label with a close **x** and a dot that marks unsaved changes. The status bar at the bottom shows path, line and column, size and file type.

The editor is built from the CodeMirror 6 bundle at `website\vendor\codemirror.bundle.js`, served from the same site. If that bundle fails to load, the page falls back to a plain text box with line numbers. Editing a file does not write it by itself: the page calls `/api/coding/write` when you save, and the answer says plainly if the write was refused or the disk ran low.

- **File-name search** matches letters in order in file names and folder paths, not only whole words.
- **Content search** looks inside files. It accepts plain text or a regular expression, can be limited to file patterns, and shows a short snippet around each hit (context 2 lines, up to 2000 characters per snippet, from `config\coding.json`).
- **Find in file** is a simple bar inside the open editor for the file in front of you only.

When the external search tool `rg` (ripgrep) is on the PATH, the workspace uses it for speed; otherwise it falls back to a Python scan with the same filters. Both paths respect the same ignored folders and file size caps.

## Flow from project to open file

```mermaid
flowchart LR
    A[Choose a folder] --> B[projects.json record<br/>plus pin flag]
    B --> C[POST /api/coding/tree]
    C --> D[File tree: folders first,<br/>ignored badges, hidden toggle]
    D --> E[Open a file in an editor tab]
    E --> F[CodeMirror 6 bundle<br/>or plain text box fallback]
    E --> G[POST /api/coding/write on Save]
    G --> H[Path check: inside the project folder]
```

## Path safety and limits

Every request that names a file sends a relative path. The workspace checks it before touching disk:

1. The text has no null byte and no control character.
2. It has no drive letter, no leading slash, no colon and no `..` path piece.
3. The path is joined to the project folder and resolved to its real path. The result must still be inside the project folder; a symlink that points outside is refused.
4. The file size and tree size stay inside the caps in `config\coding.json` (`maxReadBytes`, `maxWriteBytes`, `maxContentFileBytes`, `maxTreeEntries`, `maxSearchHits`; a value of 0 means no limit).
5. Free disk space is checked before a write: the drive must keep at least `minFreeBytesReserve` (16 MiB) free.

The workspace runs no shell commands. It reads and writes text files only; it never starts a program from the project folder. See [[Coding Tools, Paged Reads and API]] for the write path in detail.

## Worked example

1. You open 02 Coding and add the folder `toy-app`. The site writes one record to `projects.json`.
2. You press the pin on the row. The project goes to the top and the page shows "Pinned folder: toy-app".
3. The tree shows `src\app.py` and `README.md`. You click `src\app.py`; it opens in a tab. You type `# note` and the tab shows its unsaved dot. You press Save; `/api/coding/write` writes the file and the dot clears.
4. You search content for `TODO` with the pattern `*.py`. One hit shows in `src\app.py` with two lines of context. A search for `..\outside.txt` by a crafted request is refused by the path check and the file outside the folder is never read.

## Practical notes

- A project's open tabs and picks live in its state file, not in the chat file. Two projects keep separate states.
- Forgetting a project is safe: the folder stays. Deleting files is a separate action and has its own confirm.
- The file tree is read through the website service on `127.0.0.1:8089`; the browser never reads the disk directly.
- A hidden-files toggle only changes what the tree shows; it does not change what the path check allows.

## Links

- Parent hub: [[Coding Workspace]]
- Siblings: [[Coding Chat and Change Log]], [[Coding Missions]], [[Coding Tools, Paged Reads and API]]
- Related: [[Trainer Website]], [[Chat History, Projects and Pins]], [[Settings]], [[Server and Ports]], [[Index]]

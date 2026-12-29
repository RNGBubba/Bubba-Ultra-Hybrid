# Coding Tools, Paged Reads and API

Part: Website. Folder: `60 Website\Coding workspace\`. Written for vault batch 1 (2026-12-29) from `scripts\coding_workspace.py`, `scripts\website_service.py` and `config\coding.json`. No model was loaded for this note.

The coding workspace gives the model ten file tools and exposes the same work as JSON routes under `/api/coding/`. This note lists the tools, explains how paged reads keep big files small, and follows one save request through the guards to the disk. Read [[Coding Projects and File Tree]] for the project side and [[Coding Chat and Change Log]] for how changes are approved and undone.

## Words used here

| Word | Plain meaning |
| --- | --- |
| File tool | One named action the model may call on a project file, such as `read_file` or `edit_file`. |
| Read-only tool | A tool that only reads: `list_files`, `read_file`, `file_info`, `search_in_file`, `search_files`. |
| Paged read | Reading a file in slices of lines instead of all at once. A slice is set by `offset` (first line) and `limit` (line count). |
| Window | The slice size the model gets when it does not ask for a size: `modelReadWindowLines`, 400 lines. |
| Snapshot | A copy of a file before and after a change, kept so the change can be undone. |
| Guard | The shared request checks in `scripts\service_guard.py`: Host, Origin, Content-Type and the body size cap. |
| Atomic replace | Writing new text to a temporary file in the same folder, then renaming it over the old file so a crash cannot leave half a file. |
| Streaming body | Reading a large request body in small pieces and writing each piece straight to disk instead of holding the whole body in memory. |

## The ten file tools

`FILE_TOOL_NAMES` in `scripts\coding_workspace.py` holds, in order:

| Tool | Kind | What it does |
| --- | --- | --- |
| `list_files` | read-only | Lists a folder in the project (one level or a small tree). |
| `read_file` | read-only | Reads a slice of lines from a text file. |
| `file_info` | read-only | Reports size, line count, type and changed time for one file or folder. |
| `search_in_file` | read-only | Finds text or a pattern inside one file. |
| `search_files` | read-only | Finds file names or content across the project with filters. |
| `write_file` | write | Writes full text to a file (creates it when missing). |
| `edit_file` | write | Replaces one exact piece of text (`old_text` -> `new_text`) in a file; the old text must match exactly once. |
| `create_folder` | write | Makes one folder (and missing parents) inside the project. |
| `rename_file` | write | Renames or moves a file or folder inside the project. |
| `delete_file` | write | Deletes a file inside the project. A folder path is refused with "path is a folder, not a file: … delete_file removes files only"; the page route `/api/coding/delete` removes an empty folder. |

The first five never touch disk contents. The last five are recorded in the change log with before and after snapshots; see [[Coding Chat and Change Log]]. No tool runs a shell command.

## Paged reads

A model cannot read a 20,000-line file in one answer. `read_file` takes `offset` and `limit`:

- `offset` is the first line to return, starting at 1. A missing offset starts at line 1.
- `limit` is the number of lines. When it is missing, the server uses `modelReadWindowLines` (400 in `config\coding.json`).
- The answer includes a short plain line such as "lines 401-800 of 2310" so the model knows where it is and whether it should read the next slice.
- A missing file or an offset past the last line gives a plain error, not an empty success.
- `search_files` returns short snippets (context 2 lines, at most 2000 characters each) instead of whole files, so a search stays small.

```mermaid
flowchart LR
    A[read_file offset 401 limit 400] --> B[Path check inside project]
    B --> C[Open text file]
    C --> D[Slice lines 401-800]
    D --> E[Result: lines 401-800 of 2310 + text]
    E --> F{Model needs more?}
    F -->|yes| A
    F -->|no| G[Answer or edit]
```

## The coding routes

The website service exposes these routes under `/api/coding/` (every POST uses the shared Host, Origin, Content-Type and body guards):

| Route | Purpose |
| --- | --- |
| `projects`, `projects/create`, `projects/open`, `projects/forget`, `projects/pin` | Project list and records. |
| `tree`, `read`, `write`, `create`, `rename`, `delete` | File tree and file actions from the page. |
| `search/files`, `search/content` | File-name and content search. |
| `state`, `memory` | Saved workspace state and the project memory file `BUBBA.md`. |
| `chat`, `chat/history`, `chat/stop`, `chats` | Coding chat turns, history and stop. |
| `changes`, `changes/get`, `changes/keep`, `changes/undo` | Change log review, Keep and Undo. |
| `mission/state`, `mission/start`, `mission/pause`, `mission/resume`, `mission/stop`, `mission/clear` | Missions; see [[Coding Missions]]. |

## The save path

A save is deliberately boring and careful. The default body cap for normal routes is 2,000,000 bytes from the shared guard. Coding writes are the one exception: `POST /api/coding/write` (and the memory save route) accept up to `maxBodyBytes` (2,147,483,648 bytes, 2 GiB) and use `writeRouteTimeoutS` (3600 seconds). That lets a large file be saved without timing out.

1. Guard: Host must be `127.0.0.1` and Origin must be the site page. POST needs `Content-Type: application/json`.
2. Parse the small JSON envelope that carries the project id, the relative path and the body size.
3. Path check: no drive letter, no colon, no `..`, no leading slash, no control character; the resolved path must stay inside the project folder (symlinks that point outside are refused).
4. Free space check: the drive must keep at least `minFreeBytesReserve` (16,777,216 bytes, 16 MiB) free.
5. Stream the body to a temporary file in the same folder, then atomically replace the target. A crash leaves the old file intact.
6. Record the before and after snapshot in the change log.

## Write path diagram

```mermaid
flowchart LR
    A[POST /api/coding/write<br/>or POST /api/coding/memory] --> B[Shared guard: Host, Origin, JSON,<br/>body cap up to 2 GiB]
    B --> C[Path check: relative, no drive letter,<br/>no .., real path inside project]
    C --> D[Free space check:<br/>keep 16 MiB free]
    D --> E[Stream body to a temp file<br/>in the same folder]
    E --> F[Atomic replace over the target]
    F --> G[Record before and after snapshot<br/>in the Change log]
```

## Worked example

1. The model wants to change one function in `src\math.py` (2,310 lines). It calls `read_file` with `{"path":"src/math.py","offset":401,"limit":400}` and sees lines 401-800 with the size line.
2. It calls `edit_file` with the exact old text and the new text. The tool checks that the old text appears once, records the snapshot and stages the change.
3. With approval mode `ask`, the change waits under Change log as Pending. You press **Keep**; `POST /api/coding/changes/keep` applies it to disk and removes the snapshot. If you press **Undo** instead, the before text is put back.
4. A later request names `..\..\secret.txt`. Step 3 of the path check refuses it before any file is opened.

## Caps and practical notes

- `config\coding.json` holds all caps. Most legacy caps are `0`, which means no limit; `maxBodyBytes`, `writeRouteTimeoutS`, `minFreeBytesReserve`, `modelReadWindowLines`, `modelSearchContextLines` (2) and `maxSnippetChars` (2000) have the values above.
- The project memory file is `BUBBA.md` at the project top. Memory tools keep it under the session name `project:<project id>`; the model may read it through `read_file`.
- The page and the model tools share one workspace object, so a file saved in the editor and a file written by a tool go through the same checks.

## Links

- Parent hub: [[Coding Workspace]]
- Siblings: [[Coding Projects and File Tree]], [[Coding Chat and Change Log]], [[Coding Missions]]
- Related: [[Trainer Website]], [[Chat Loop and Streaming]], [[Server and Ports]], [[Memory Overview]], [[Settings]], [[Index]]

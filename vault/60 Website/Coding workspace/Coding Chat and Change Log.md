# Coding Chat and Change Log

Part: Website. Folder: `60 Website\Coding workspace\`. Written for vault batch 1 (2026-12-29) from `scripts\website_service.py`, `scripts\coding_workspace.py` and `config\coding.json`. No model was loaded for this note.

Coding chat is the conversation panel inside **02 Coding**. It sends your request to the model with the project's ten file tools attached, applies or stages the file changes the model asks for, and records every change so you can inspect it, keep it or undo it. This note explains the three approval modes, the project memory file and the change log. Read [[Coding Projects and File Tree]] for the project and [[Coding Tools, Paged Reads and API]] for the tools.

## Words used here

| Word | Plain meaning |
| --- | --- |
| Coding chat | The chat panel of 02 Coding. One chat belongs to one project and has its own chat file under `website\data\coding\chat\`. |
| Approval mode (acceptance mode) | The rule for file changes: `ask`, `ask_once` or `auto`. |
| Pending change | A file change recorded in the change log that has not been written to disk yet. |
| Snapshot | A copy of the before and after text kept beside a change so it can be applied or undone. |
| Keep | Write the pending change to disk and close it out. |
| Undo | Cancel a pending change before it touches disk, or put a pending file change back the way it was. |
| Diff | A line-by-line view of a change: `-` lines removed, `+` lines added, shown with colours. |
| BUBBA.md | The project memory file at the project top. The model can read it and the memory tools keep it under the session name `project:<project id>`. |

## Approval modes

`ACCEPTANCE_MODES` in `scripts\coding_workspace.py` is `("ask", "ask_once", "auto")`. The default comes from `config\coding.json`: `defaultAcceptanceMode` is `"ask"`.

| Mode | What happens to a write, edit, create-folder, rename or delete |
| --- | --- |
| `ask` | Every change waits in the Change log as Pending. The disk is not touched until you press **Keep**. |
| `ask_once` | The first change of a given action waits. Once you approve that action for this chat, later changes of the same action in the same chat are applied without asking again. |
| `auto` | Changes are applied at once and recorded in the change log, so you can still inspect and undo them. |

Thinking depth is a separate picker. `defaultThinkingMode` is `"medium"`; tiers in `config\coding.json` are `low`, `medium`, `high`, `ultra` and `bubba`, each with its own rounds, token limits, history size, memory width, graph width, graph hops and self-check switches. See [[Model Reasoning Levels]] for the general idea.

## The chat routes and flow

| Route | What it does |
| --- | --- |
| `POST /api/coding/chat` | Sends one coding message. The body carries the project id, chat id, message and picks; the reply carries text, tool calls, rounds and change ids. |
| `GET /api/coding/chat/history` | Loads one coding chat with its messages and reply versions. |
| `POST /api/coding/chat/stop` | Stops the running coding turn. |
| `GET /api/coding/chats` | Lists the chats of a project. |
| `POST /api/coding/memory` | Reads or writes the project memory file `BUBBA.md`. |

The turn runs the same chat loop as normal chat (up to 8 rounds, memory > J-Space > graph precedence), but the tool list is the ten coding file tools. Each tool runs inside the workspace with the path checks; the model never receives a shell. The page shows the change count next to the Change log and opens a Change log panel for the project. Reply versions and chat branches work like normal chat; see [[Edit Resend, Branches and Reply Versions]].

## More coding chat controls

- **Attachments:** 02 Coding uses the same attachment bar as 02 Chat, with the same limits and the same stored folders under `website\data\attachments\`; see [[Chat Attachments and Images]].
- **Search and shortcuts:** **Ctrl+K** focuses the coding history search box and **Ctrl+N** starts a new coding chat in the open project. The history list groups chats the same way as 02 Chat and has an **Archived** toggle; see [[Chat History, Projects and Pins]].
- **Pinned folders:** each project row has a Pin/Unpin button (`POST /api/coding/projects/pin`) that keeps a project at the top of the folder list.
- **Edit, branches and reply versions:** coding chat has the same Edit and Regenerate buttons as 02 Chat. Coding branch files live under `website\data\coding\chat\branches\<project id>\`; see [[Edit Resend, Branches and Reply Versions]].

## The change log on disk

Each project keeps its change log in `website\data\coding\changes\<project id>\changes.jsonl`, one JSON line per change. A change record has an id, the chat and message that asked for it, the file's relative path, the kind of change (`write`, `edit`, `create_folder`, `rename` or `delete`), the state and the snapshot names. Snapshots keep the before and after text. A FreeDive action that changes a project file is recorded in the same log too.

The routes are `GET /api/coding/changes` (list), `POST /api/coding/changes/get` (one change with its diff), `POST /api/coding/changes/keep` and `POST /api/coding/changes/undo`.

- **Keep** writes the pending change to disk, marks it kept and removes the snapshot copies. A kept change cannot be undone through the change log (its snapshot is gone); a second Keep is refused.
- **Undo** acts on a pending change only. It drops that staged change without writing it: a write or edit never reaches disk, a rename is never done, and a delete never happens. A kept change is refused with a plain message ("this change was kept, so its snapshot was dropped and it cannot be undone"), and an undone change is refused as already undone. You can undo one change by id or every pending change of one message, newest first.
- **Diff** shows the change line by line with `+` and `-` lines and colours in the page. A change with no text difference says so plainly.

```mermaid
flowchart LR
    A[Model asks edit_file] --> B{Approval mode}
    B -->|ask| C[Pending change + snapshot]
    B -->|ask_once| D{Action approved in this chat?}
    D -->|no| C
    D -->|yes| E[Applied to disk]
    B -->|auto| E
    C --> F{User choice}
    F -->|Keep| E
    F -->|Undo| G[Staged change dropped, disk never touched]
    E --> H[Change log keeps the record; kept cannot be undone]
```

## Worked example

1. You ask "Add a `safe_div` function to `src\math.py` that returns None on zero." The mode is `ask`.
2. The model reads the file in pages, then calls `edit_file`. The tool stages a Pending change with a before and after snapshot and records it in `changes.jsonl`.
3. The Change log shows one Pending row. You open it and see the diff (`+ def safe_div...`). If you press **Undo**, the Pending change is dropped, the file is never touched and the row is marked undone.
4. Instead you press **Keep**. `POST /api/coding/changes/keep` writes the file, marks the change kept and removes its snapshots. After Keep, Undo on that change is refused with the plain sentence above; to remove the function you would edit the file again.

## Practical rules

- A delete never runs silently in `ask` or `ask_once` mode; it waits in the change log like a write.
- The change log sits inside the data folder, which the site never serves.
- The project memory file `BUBBA.md` is plain Markdown in the project folder; the memory service session `project:<project id>` keeps its notes, so memory tools and coding chat share it.
- Stopping a coding turn stops the model call, not a change already kept; a Pending change stays pending.

## Links

- Parent hub: [[Coding Workspace]]
- Siblings: [[Coding Projects and File Tree]], [[Coding Missions]], [[Coding Tools, Paged Reads and API]]
- Related: [[Trainer Website]], [[Chat Loop and Streaming]], [[Edit Resend, Branches and Reply Versions]], [[Model Reasoning Levels]], [[Memory Overview]], [[Index]]

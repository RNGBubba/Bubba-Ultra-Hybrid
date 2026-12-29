# Chat History, Projects and Pins

Part: Website. Folder: `60 Website\Chat and controls\`. Written for vault batch 1 (2026-12-29) from `scripts\website_service.py` and `website\app.js`. No model was loaded for this note.

This note explains where saved chats live, how the Recent chats list is built and ordered, what **Pin** and **Unpin** do, and how a coding project folder can be pinned to the top of the list. Read [[Chat Loop and Streaming]] for the turn itself and [[Trainer Website]] for the whole site.

## Words used here

| Word | Plain meaning |
| --- | --- |
| Chat | One conversation between you and the model. It has an id like `chat-20261229-101530-a1b2`. |
| Chat file | The JSONL file for one chat under `website\data\chat\<chat_id>.jsonl`. One JSON object is written per line. |
| JSONL | JSON Lines: a text file where every line is one small JSON object. It is easy to append to and easy to read back line by line. |
| Record | One JSON object in a chat file: a user message, an assistant message, a pin, an unpin or a saved setting. |
| History list | The **Recent chats** list in the 02 Chat toolbar. `GET /api/chat/list` returns it, newest first. |
| Bucket | One group in the history list: Pinned, Today, Yesterday, Previous 7 days, or Older. |
| Pin (chat) | A mark that keeps a chat in the Pinned group at the top. Pin and Unpin are saved in the chat file. |
| Pinned folder | A coding project folder marked to stay at the top of the project list. The pin is a field in the project record. The page shows the notice "Pinned folder: <name>". |
| Project | A folder on disk that you chose for coding. The website keeps one record in `website\data\coding\projects.json`. |

## Where chats live

Every chat is one file under `website\data\chat\`. The `data` folder is never served: the static file guard refuses any path whose first part is `data`, so the browser cannot download a chat file directly. The server validates the chat id shape before it builds a path, so a crafted id cannot reach outside the chat folder.

A chat file holds a mix of records:

- `type: "message"`, `role: "user"`: the user text, a message id starting with `u-`, the time, the requested model, the tool setting and the reasoning setting.
- `type: "message"`, `role: "assistant"`: the reply text, a message id starting with `m-`, the model that answered, route reason, tool calls, rounds, timings, token usage and the reply panels block.
- `pin` and `unpin` records: what Auto chose for the chat, and when the user cleared it.
- Saved settings and project links added by later passes: the model, reasoning and tool picks, and the coding project tied to the chat.

An error reply is shown on the page but does not add an assistant record, because no model answer exists. Failed turns therefore do not grow the history.

## Routes that read and change history

All routes are loopback-only, and every POST goes through the same Host, Origin and JSON checks as chat.

| Route | What it does |
| --- | --- |
| `GET /api/chat/list` | Returns recent chats newest first, each with chat id, title, created and updated times and message count. |
| `GET /api/chat/history?chat_id=<id>` | Returns one chat with ready-to-draw messages, the active vote map, the Auto pin and reply versions. |
| `POST /api/chat/rename` | Saves a new title for one chat. |
| `POST /api/chat/action` | Saves a mark on one chat: pin, unpin, archive or unarchive. |
| `GET /api/chat/search?q=<text>` | Finds chats whose text matches a query. |
| `GET /api/chat/delete-info?tab=<chat>&chat_id=<id>` | Reports what a delete would remove, such as the chat and its attachments. |
| `POST /api/chat/delete` | Deletes one chat and cleans up its attachments. |
| `POST /api/chat/prefs` | Saves the picked model, reasoning, tool and project for the chat. |
| `POST /api/chat/project` | Links the chat to a coding project, or clears the link. |

## How the page draws the list

`initChat` in `website\app.js` loads the list on page open. When at least one chat exists, it opens the newest chat through `GET /api/chat/history` and redraws every saved message. A browser refresh therefore keeps the conversation on screen.

The list sorts chats into five buckets in this order: **Pinned**, **Today**, **Yesterday**, **Previous 7 days**, **Older**. Each row has the title, a short time line and small buttons: open, Pin or Unpin, Rename, Delete, and Archive (an archived row shows **Restore** instead). Pinning a chat moves it to the top group at once; unpinning returns it to its time bucket. The list requests `GET /api/chat/list` with `archived=0` normally; an **Archived** toggle flips to `archived=1` and shows the archived chats, where **Restore** sends the `unarchive` action.

Titles come from the first user message, cut to a short length. **New chat** starts a fresh chat id; the old chat stays on disk. **Clear chat** starts a new chat too, it does not erase the old file. Two shortcuts work in 02 Chat and 02 Coding: **Ctrl+K** focuses the history search box, and **Ctrl+N** starts a new chat. Editing and resending a message is described in [[Edit Resend, Branches and Reply Versions]]; the earlier version is saved as a branch rather than thrown away.

```mermaid
flowchart LR
    A[User message and reply] --> B[Chat JSONL:<br/>website/data/chat/chat-id.jsonl]
    B --> C[GET /api/chat/list<br/>limit, offset, archived=0 or 1]
    C --> D[History list buckets:<br/>Pinned, Today, Yesterday, Previous 7 days, Older]
    D --> E[Row buttons: open, Pin or Unpin, Rename, Delete, Archive or Restore]
    F[POST /api/coding/projects/pin] --> G[projects.json pinned flag]
    G --> H[Pinned folder stays at the top of the project list]
```

## Projects and pinned folders

A coding project is one folder on disk plus one record in `website\data\coding\projects.json`. The record keeps the name, the folder path, when it was added, and a `pinned` flag. The 02 Coding history panel shows project rows with a Pin or Unpin button. The button posts `{"id": <project id>, "pinned": true|false}` to `POST /api/coding/projects/pin`. The reply carries the updated project, and the page shows a toast: "Pinned folder: <name>" or "Unpinned folder: <name>". A pinned project keeps its place at the top of the folder list, so you do not have to hunt for it in long lists.

Forgetting a project removes only the record. The folder and its files stay on disk. See [[Coding Projects and File Tree]] for the full project record and file rules.

## Worked example

1. You finish a chat about a crawler bug. You press **Rename**, type "Crawler fix notes" and save. `POST /api/chat/rename` writes a title record; the history list shows the new name.
2. You press **Pin**. The chat moves from Today to the Pinned group. The next day it still sits first.
3. You open 02 Coding and pin the folder `crawler-tools`. The list now shows that folder at the top with a filled pin, and the page shows "Pinned folder: crawler-tools".
4. You press **Unpin** on the chat. It drops back into Yesterday's group, still saved, with the same messages and votes.

## Limits and practical notes

- Chats are stored per data folder. If you choose a different data folder on first start, the history list shows the chats in that folder only.
- The history list shows the newest batch returned by the server; older chats are not deleted, they are simply not all shown at once.
- Message queue entries are kept in the browser, not in the chat file; see [[Message Queue]]. Chat edits are kept in separate branch files; see [[Edit Resend, Branches and Reply Versions]].

## Links

- Parent hub: [[Trainer Website]]
- Siblings: [[Chat Loop and Streaming]], [[Chat Composer and Controls]], [[Edit Resend, Branches and Reply Versions]], [[Model Picker and Search]], [[Chat Attachments and Images]]
- Hub: [[Chat Model Choice Votes Panels]]
- Related: [[Coding Projects and File Tree]], [[Coding Workspace]], [[Token Limits and Resume]], [[Settings]], [[Index]]

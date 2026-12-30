# J-Space Tools and Workspace Format

Status: written 2026-12-29 for vault batch 2. Level: Builder. Path: P3.
Folder: `40 J-Space\`.

**J-Space** is a local notebook for the model. A **workspace** is one named notebook page stored as
a JSON file. The model writes numbered steps into a workspace and reads them back later in the
same task or in a later session. J-Space runs as an HTTP service on `127.0.0.1:8087`
(`scripts\jspace_service.py`) and uses no model weights.

## The four tools

`GET /tools` returns the function schemas for four tools. A **function schema** describes a tool
name and its input fields to the language model.

| Tool | Route | Input | What it does |
| --- | --- | --- | --- |
| `jspace_open` | `POST /tools/jspace_open` | `task` (text) | Always creates a fresh workspace. It never reopens an old one. |
| `jspace_write_step` | `POST /tools/jspace_write_step` | `workspace`, `text` | Adds one numbered step to a workspace. |
| `jspace_read` | `POST /tools/jspace_read` | `workspace` | Returns the workspace task and its numbered steps. |
| `jspace_list` | `POST /tools/jspace_list` | `{}` | Lists the saved workspaces with short details. |

Aliases: `/jspace/open`, `/jspace/write_step`, `/jspace/read`, `/jspace/list`. Admin routes:
`GET /health`, `GET /stats`, `POST /admin/shutdown`.

## Workspace file format

One workspace is one JSON file, `<workspace-id>.json`, in the folder from `config\paths.json`
(default `jspace\`). The id looks like `ws-20261220-183306-1fee`: a date, time and short random
part. The record holds:

| Field | Meaning |
| --- | --- |
| `id` | The workspace id. |
| `task` | The task text given to `jspace_open`. |
| `created`, `updated` | Timestamps. |
| `seq` | A counter that only goes up, saved in each record. It breaks ties when two records share a timestamp. |
| `steps` | An ordered list of numbered steps. Each step has its number, text and time. |

The counter itself is kept in `.seq_counter` under the data folder, with a lock file
`.seq_counter.lock`, so a restart cannot reuse a value. See [[J-Space Retention and Pruning]].

## Limits

From `config\jspace.json`:

- `max_text_chars` 8000: task and step texts over this are refused with HTTP 400. The service does
  not cut them silently.
- `max_steps_per_workspace` 200: hard cap on numbered steps in one workspace.
- `max_workspaces` 200: cap on workspace files. The prune rules are in
  [[J-Space Retention and Pruning]].

## Safe writes

Each save writes a temporary file in the same folder and then swaps it in with `os.replace`. A
crash during a write cannot leave a half-written workspace file. A lock in the service serializes
writes and the sequence counter.

## Worked example: open, write, read

```
POST /tools/jspace_open {"task": "Find the number of seats in 3 rooms of 12 seats."}
-> {"ok": true, "workspace": "ws-20261230-101500-a1b2", "task": "...", "steps": []}

POST /tools/jspace_write_step
{"workspace": "ws-20261230-101500-a1b2", "text": "3 x 12 = 36 seats"}
-> {"ok": true, "workspace": "ws-20261230-101500-a1b2", "step": 1, "steps": 1}

POST /tools/jspace_read {"workspace": "ws-20261230-101500-a1b2"}
-> {"ok": true, "workspace": "ws-20261230-101500-a1b2",
    "task": "Find the number of seats in 3 rooms of 12 seats.",
    "steps": [{"step": 1, "text": "3 x 12 = 36 seats", "ts": "..."}]}
```

`jspace_open` always returns a new id, even if you pass a `workspace` label that already exists. The
model-facing schema does not offer a workspace name at all.

## Tool call and file lifecycle

```
model asks for a tool call
        |
        v
caller sends POST /tools/jspace_open {"task": "..."}
        |
        v
service picks next id, saves jspace\<id>.json atomically, returns id
        |
        v
caller sends POST /tools/jspace_write_step {"workspace": "<id>", "text": "..."}
        |
        v
service loads file under lock, appends numbered step, writes temp file, os.replace
        |
        v
caller sends POST /tools/jspace_read {"workspace": "<id>"} -> steps returned to the model
```

## Links

- [[J-Space]]
- [[J-Space Retention and Pruning]]
- [[Memory Service API and Tools]]
- [[Chat Loop and Streaming]]
- [[Paths and Portability]]
- [[Index]]

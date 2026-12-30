# Paths and Portability

Status: written 2026-12-29 for vault batch 2. Level: Beginner and Builder. Path: P1 and P3.
Folder: `20 Server and engine\`.

**Portability** means the project still works when you copy it to another folder or another
computer. BubbaAI gets that from one small file: `config\paths.json`. Every script and service
reads this file through `scripts\bubba_paths.py`, so no script needs a hard-coded location.

## The keys

`config\paths.json` is a JSON object. Each key names one folder. A value is either a folder name
relative to the root or a full local path.

| Key | Default | What lives there |
| --- | --- | --- |
| `root` | `.` | The **root**: the project folder that holds `scripts\` and `config\`. A dot means the folder itself. |
| `models` | `models` | The 8 model files (`.gguf`) and the MTP head and vision projector. |
| `tools` | `tools` | llama.cpp b13435, llama-swap v284 and the FreeDive runtime. |
| `data` | `data` | Service data that is not tied to one database. |
| `memory` | `memory` | `memory\memory.db`, the memory database. |
| `jspace` | `jspace` | J-Space workspace JSON files. |
| `graph` | `graph` | `graph\graph.db`, the graph database. |
| `logs` | `logs` | Service and test logs. |
| `backups` | `backups` | Backup copies in the main slot and slots 1 to 5. |
| `vault` | `vault` | This teaching vault. |
| `website` | `website` | Static site files. |
| `temp` | `tmp` | Scratch files. |

## The chosen data folder

First start can set a **data folder** for files you want outside the program folder. It writes the
folder to `data_root` in `config\paths.json`. The writable folders (`models`, `logs`, `data`,
`memory`, `jspace`, `graph`, `backups`, `temp`) are then created inside that folder. The shipped
program folders (`tools`, `website`, `vault`) stay where they were unpacked. See
[[First Start Walkthrough]].

`scripts\bubba_paths.py` also reads four environment variables:

| Variable | Effect |
| --- | --- |
| `BUBBA_ROOT` | Overrides the root folder for tests. |
| `BUBBA_PATHS` | Points to a different paths file. |
| `BUBBA_DATA_ROOT` | Overrides the data folder for tests. |
| `BUBBA_PORT_BASE` | Moves the fixed port set by one offset (see [[Server and Ports]]). |

## Safety rules

- A network path (UNC, a path that starts with two backslashes) is refused for the root and for
  `data_root`. All folders stay on a local disk.
- A value with `..` is refused, so a folder key cannot climb out of its parent.
- When `data_root` is set, a folder key may sit inside the root or inside the data folder, and
  nowhere else.
- No script or config hard-codes a drive letter. All commands in `config\finetune.json` use
  `{python}` and relative script paths.

## Worked example: two folders

A user keeps the program in one folder and the large model files in another:

```
<project folder>/
  scripts/            program files (stay here)
  config/paths.json   root = ".", data_root = "<data folder>"
  tools/              shipped tools (stay here)
  website/            static site (stay here)
  vault/              this vault (stay here)

<data folder>/        (the chosen data_root)
  models/             8 model files
  memory/             memory.db
  graph/              graph.db
  jspace/             workspace JSON files
  logs/               service logs
  backups/            backup slots
  tmp/                scratch
```

The paths file then looks like this (folders filled by first start):

```
{
  "root": ".",
  "data_root": "<data folder>",
  "models": "models",
  "tools": "tools",
  "data": "data",
  "memory": "memory",
  "jspace": "jspace",
  "graph": "graph",
  "logs": "logs",
  "backups": "backups",
  "vault": "vault",
  "website": "website",
  "temp": "tmp"
}
```

## Flow

```
config/paths.json
     |
     v
scripts/bubba_paths.py  (reads root, data_root, folder keys; refuses UNC and "..")
     |
     +--> each service: memory.db, graph.db, jspace folder, logs
     +--> website: static files and website/data
     +--> launchers: tools, models, PID file
     +--> config generator and first start: validate and rewrite paths
```

## Links

- [[First Start Walkthrough]]
- [[Launchers and Start Stop Flow]]
- [[Server and Ports]]
- [[Decision - Paths and Setup]]
- [[Fresh Project - Stack]]
- [[Index]]

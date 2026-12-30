# Daily Use Guide

Status: written 2026-12-30 for vault batch 3. Level: Beginner. Path: P1 and P2.
Folder: `00 Start here\`.

This note shows a normal day with BubbaAI: start it, open the site, use a tab, stop it
cleanly and keep a backup. A **service** is a small program that runs on this PC and waits
for requests on a port (a numbered door). All services listen on `127.0.0.1` only, which
means this PC only. The one exception is the optional FreeDive helper while its switch is on.
See [[Words - Website, Chat and Coding]] and [[Words - Models and Engine]].

## Start and stop

1. Double-click `Start-BubbaAI.cmd` or `Start-Bubba.cmd`. They are the same start file, and
   both run the first-start wizard on the first run (see [[First Start Walkthrough]]). Later
   runs ask nothing. From Git Bash on Windows use `bash Start-BubbaAI.sh` or
   `bash Start-Bubba.sh`.
2. The launcher starts the local services and then opens `http://127.0.0.1:8089/` in your
   default browser. Add `--no-browser` to skip the browser open; the address is still printed.
3. To stop, double-click `Stop-Bubba.cmd`. It stops only the process IDs that the start
   script recorded, checks that those processes own the ports, and exits with an error if a
   stack port is still open. See [[Launchers and Start Stop Flow]].

## The page at a glance

The top bar has a **Home** link and **five numbered tabs**: 01 Chat, 02 Coding, 03 Models,
04 Agents and 05 Settings. Settings holds the Services, Modes, Models, Graph, Folders,
Fine-tuner and Benchmarks pages, plus the Usage, Appearance, Do-not-touch, Skills and MCP
cards. Use the tabs like this:

| Tab | What you do there |
| --- | --- |
| 01 Chat | Ask questions, attach files, pick a mode or model, queue messages, edit and resend. |
| 02 Coding | Open a project folder, read and edit files, run a coding chat or a long mission. |
| 03 Models | See live model state, unload a model, start or stop serving, add a model source. |
| 04 Agents | Pick a preset agent or add your own agent with its own text file and model. |
| 05 Settings | Change settings, themes, Fine-tuner and Benchmarks, and check token usage. |

The full map is in [[Trainer Website]]. The page has no login, so keep it local.

## Where your data lives

Every folder comes from `config/paths.json`. By default it points inside the project folder.
First start can set a separate data folder (`data_root`). Chats, votes, usage, uploads,
commands, themes and run records live under `website/data/`. The memory and graph services
keep SQLite database files in `memory/memory.db` and `graph/graph.db`. J-Space keeps JSON
workspace files in the `jspace` folder. Model files live in the `models` folder and are not
in git. These files never leave this PC unless you add a remote endpoint or turn on an
optional helper. See [[Paths and Portability]].

## A normal day

- Morning: run `Start-BubbaAI.cmd`. The page opens on Home. Live model and service state
  shows whether memory (8084), J-Space (8087), graph (8088) and the website (8089) answer.
- Ask a short question in 01 Chat. The first answer loads `bubba-4b` through llama-swap on
  port 8080. A heavy coding request can swap in `bubba-9b`.
- Open 02 Coding to read or change files in a project. Changes are saved as snapshots that
  you can Keep or Undo.
- Open 05 Settings to change a theme or check token usage.
- Evening: run `Stop-Bubba.cmd`. The llama-swap child servers stop and the GPU memory comes
  back to its idle level.

## Six-service layout

```
browser  ->  website 8089
                 |-- llama-swap 8080 --> model servers 8081, 8082, 8083
                 |-- memory 8084      --> embed 8085, rerank 8086 (on demand)
                 |-- J-Space 8087
                 |-- graph 8088
                 '-- FreeDive 8090 (optional, off by default)
```

## Backups

Run `python -B scripts/backup.py --label "short reason"` before a risky change. The backup
tool copies the vault, scripts, config and website folders into a dated slot. It never
deletes the main backup. See [[Backups and Restore]].

## Links

- Hub: [[Fresh Project - Stack]], [[First Start Walkthrough]]
- Siblings: [[Troubleshooting Basics]], [[Python Requirements]]
- Related: [[Launchers and Start Stop Flow]], [[Server and Ports]], [[Paths and Portability]], [[Trainer Website]], [[Backups and Restore]]
- [[Index]]

# Environment Variables and Launch Flags

Status: written 2026-12-30 for vault batch 3. Level: User and Maintainer. Path: P2 and P4.
Folder: `90 Reference\Technical reference\`.

An **environment variable** is a named value that a terminal or launcher sets before a program starts, for example `BUBBA_NO_BROWSER=1`. A **launch flag** is an option typed after a script name, for example `--no-browser`. A **test seam** is a flag or variable used by tests to point a script at temporary folders or ports. Plain words are in [[Words - Models and Engine]].

## Environment variables

| Name | Used by | What it does |
| --- | --- | --- |
| `BUBBA_ROOT` | `scripts\bubba_paths.py` | Overrides the install root folder, mostly for tests. |
| `BUBBA_PATHS` | `scripts\bubba_paths.py`, `scripts\first_start.py` | Selects another paths file instead of `config\paths.json`. |
| `BUBBA_DATA_ROOT` | `scripts\bubba_paths.py` | Overrides the chosen data folder for tests. A network UNC path is refused. |
| `BUBBA_PORT_BASE` | `scripts\start_bubba.py`, `scripts\memory_service.py` and services | Moves the whole 8080 to 8090 port block together, for a second test copy in one session. |
| `BUBBA_NO_BROWSER` | `scripts\start_bubba.py`, `scripts\launcher_check.py` | Set to `1` to skip opening the browser after start. The address is still printed. |
| `BUBBA_LAUNCHER` | `scripts\first_start.py` | Names the launcher that called setup, for messages. |
| `BUBBA_FIRST_START_JUST_RAN` | `scripts\start_bubba.py`, `scripts\first_start.py` | Internal marker set after setup ran inside this start. |
| `BUBBA_START_LOCK_HELD` | `scripts\start_bubba.py` | Internal marker passed to a child start so one start lock is held. |
| `BUBBA_TRAINING_DIR` | `scripts\export_trainer_target.py` and tests | Points the local training folder at a test fixture. |
| `BUBBA_BENCHMARK_DATA_DIR` | Benchmark data guard tests | Points benchmark data at a test fixture. |
| `BUBBA_ENDPOINT_KEY` | `scripts\endpoint_bridge.py` | API key for one remote endpoint. The launcher sets it for the bridge child from the owner-only key store. |
| `BUBBA_SWAP_EP_<hash>` | Generated runtime config from `scripts\front_door_config.py` | Holds an endpoint key variable name. llama-swap expands it into the bridge child, so the key never lands in YAML. |

## Launch flags

| Script | Flags | What they do |
| --- | --- | --- |
| `scripts\start_bubba.py` | `--no-browser`, `--first-start` / `--setup`, `--models-dir PATH` | Skip the browser, run the setup questions again, or pick a new data and models folder and rerun setup. |
| `scripts\first_start.py` | `--first-start` / `--setup`, `--models-dir PATH` | Ask the setup questions again, or choose a new folder. |
| `scripts\memory_service.py` | `--config`, `--host`, `--port` | Config file and loopback host and port overrides. |
| `scripts\jspace_service.py` | `--config`, `--host`, `--port`, `--data-dir`, `--log-file` | Config file, host and port, data folder and log file overrides. |
| `scripts\graph_service.py` | `--config`, `--host`, `--port`, `--data-dir`, `--database`, `--log-file` | Config file, host and port, data folder, database file and log file overrides. |
| `scripts\website_service.py` | `--config`, `--host`, `--port`, `--static-dir`, `--data-dir`, `--log-file`, `--request-log` | Normal overrides plus test seams such as `--pid-file`, `--children-file`, `--site-kill-log`, `--front-door-port`, `--auth-dir` and `--swap-config`. |
| `scripts\freedive_service.py` | `--config` (required), `--port`, `--helper-script`, `--python-exe` | FreeDive bridge service config and overrides. |
| `scripts\router.py` | `--tag`, `--text`, `--ctx-tokens`, `--flags`, `--prompt-file`, `--no-model` | One routing call, or a fixed prompt file run; `--no-model` skips the slot model. |
| `scripts\backup.py` | `--label`, `--date`, `--log`, `--record-db-hashes` | Backup label, date folder, log file, and optional database hash record. |
| `scripts\phase2_vault_check.py` | `--reset-baseline REASON` | Starts a new vault-check baseline after an intended shrink. |
| `scripts\phase3_slot_config.py` | run with no flag | Writes and validates `config\llama-swap.yaml`. |

## Precedence

1. A command line flag overrides the value in the config file.
2. An environment variable set for the process overrides defaults. `BUBBA_PATHS` chooses another paths file, then `BUBBA_ROOT` sets the root inside it.
3. Otherwise the service reads its `--config` file, which defaults to `config\<name>.json`.
4. Ports come from the shared map in `scripts\service_guard.py`, shifted together when `BUBBA_PORT_BASE` is set.

## Worked example: start without a browser

```
python -B scripts\start_bubba.py --no-browser
```

The same result with the environment variable:

```
BUBBA_NO_BROWSER=1 python -B scripts\start_bubba.py
```

In Git Bash, set the variable on the same line as the command. On Windows cmd, use `set BUBBA_NO_BROWSER=1` first on its own line.

A test copy on another port block:

```
BUBBA_PORT_BASE=18080 python -B scripts\start_bubba.py --no-browser
```

Check the ports on the start output before using the copy. See [[Server and Ports]] for the full 8080 to 8090 map.

```
Terminal or launcher
   |
   +--> environment variables (BUBBA_*)
   +--> launch flags (--no-browser, --config, --port, ...)
   |
   v
script reads config file from --config, else config\<name>.json
   |
   v
folders from config\paths.json (or BUBBA_PATHS), ports from service_guard PORTS
```

## Links

- Glossary: [[Words - Models and Engine]]

- Hub: [[Config Reference]]
- Siblings: [[Script Catalog - Model, Server and Services]], [[Script Catalog - Training, Data and Release]], [[File and Folder Map]], [[Data Formats and Schemas]]
- Related: [[Paths and Portability]], [[Launchers and Start Stop Flow]], [[Server and Ports]], [[First Start Walkthrough]], [[Index]]

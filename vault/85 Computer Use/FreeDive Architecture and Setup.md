# FreeDive Architecture and Setup

Status: written 2026-12-30 for vault batch 3. Level: User and Builder. Path: P2 and P3.
Folder: `85 Computer Use\`.

**FreeDive** is a separate optional computer-use program. It can look at the screen, move the real mouse, type on the real keyboard and open apps. In this project a **wrapper** owns it: our own service and bridge start a small **helper** process under FreeDive's own Python runtime and send it one JSON request at a time. A **bridge** here means the code inside the website server that holds the on/off state, the consent record and the approval logic. Terms: [[Words - Website, Chat and Coding]], [[Words - Models and Engine]].

Feature view: [[FreeDive Computer Use]]. Safety and stop: [[Computer Use Scope and Stop]]. This note covers the parts and the setup.

## Parts and data flow

```mermaid
flowchart LR
    A[Browser page on 8089] -->|/api/freedive and /api/computer| B[website_service bridge]
    B -->|token header| C[freedive_service.py on 8090 to 8092]
    C -->|JSON line on stdin| D[freedive_helper.py under vendored Python]
    D --> E[FreeDive source tools/freedive]
    D --> F[desktop screen, mouse, keyboard]
    C --> G[data/freedive shots and token]
    B --> H[website/data/freedive/state.json]
```

| Part | File | Job |
| --- | --- | --- |
| Bridge | `scripts/freedive_bridge.py` | Holds `on`, `consent`, `whole_screen_consent`, model, approval mode, deny list check, pending actions, action log and screenshot index. |
| Service | `scripts/freedive_service.py` | Loopback HTTP service on a free port from `portCandidates` (8090, 8091, 8092). Every route except `GET /health` needs the per-run token from `data/freedive/service-token.txt` in the `X-Bubba-Token` header. |
| Helper | `scripts/freedive_helper.py` | Runs under FreeDive's runtime Python. Reads one JSON request per line on stdin. Calls FreeDive's capture and input code. |
| Vendored source | `tools/freedive/` | Our copy of the FreeDive source, version 0.6.2. No install-time download. |
| Vendored runtime | `tools/freedive/vendor/` | Python 3.12.10, 35 pinned wheel files and a ready venv built offline. |
| Config | `config/freedive.json` | Settings read by the service and bridge. |

## Config fields

| Key | Value in the shipped file | Meaning |
| --- | --- | --- |
| `installHome` | `tools/freedive` | Source folder. |
| `pythonExe` | `tools/freedive/vendor/venv/python.exe` | Runtime Python for the helper. |
| `helperScript` | `scripts/freedive_helper.py` | Helper entry script. |
| `dataDir` | `data/freedive` | Parent of `homeDir`, `cacheDir`, `tempDir`, `modelsDir` and `shotsDir`. |
| `denyListFile` | `config/computer-scope.json` | Your own do-not-touch entries. Ships empty. |
| `browserPath` | empty | Optional browser path for FreeDive. When empty, the first existing path in `browserCandidates` is used (Edge, Chrome, Chromium or Brave). |
| `portCandidates` | 8090, 8091, 8092 | Allowed loopback ports. Fixed stack ports 8080 and 8084 to 8089 are refused. |
| `helperTimeoutS` / `callTimeoutS` | 15 / 12 | Start timeout and one-call timeout in seconds. |
| `idleStopS` | 120 | Stop the helper after this many idle seconds. |
| `maxTurns` | 8 | Most steps one orchestrated task may take. |
| `maxActionsPerTurn` | 12 | Action cap for one model turn. |
| `maxActionsInARow` | 10 | Limit before the user must press Carry on. |
| `readOnlyMode` | false | When true, acting tools are refused; screenshots still work. |
| `maxShotsPerChat` / `minShotIntervalS` | 20 / 2 | Screenshot count cap per chat and minimum seconds between shots. |
| `maxShotBytes` / `screenshotMaxEdge` | 400000 / 1280 | Largest saved JPEG and largest picture edge. |
| `requireWholeScreenConsent` | true | Acting tools need the second consent line. |
| `maxTypeChars` | 4000 | Longest text the helper may type. |

## How it starts

The normal stack launcher `scripts/start_bubba.py` starts memory on 8084, J-Space on 8087, graph on 8088, website on 8089, the FreeDive service on its guarded port, then llama-swap on 8080. The service and bridge start **off**. A fresh install has no saved state, and the toggle needs the user's consent before it turns on. The helper starts lazily on the first tool call and stops after `idleStopS`. See [[Launchers and Start Stop Flow]] and [[Server and Ports]].

`GET /health` on the FreeDive service reports `runtime_ready: true` only when the vendored runtime imports FreeDive's modules and a browser path resolves. The helper has a harmless `selfcheck` op that imports modules, lists the detected browser and checks the data paths. It takes no screenshot and moves no input. Rebuild the runtime offline with `tools/freedive/vendor/install-offline.cmd` or `.sh`.

## Licence and the local-only exception

FreeDive is a separate MIT program. Its vendored source and wheel licences are listed in `NOTICE`, and the Python licence sits under `LICENSES/`. BubbaAI's own models and services stay on `127.0.0.1`. FreeDive is the one optional exception: while it is on, screen pictures and requests go to the AI service chosen in FreeDive. The consent box and the `LOCAL ONLY*` badge say so.

## Setup checklist

1. Keep the vendored runtime and pinned wheels in `tools/freedive/vendor/`.
2. Check `config/freedive.json` paths point inside the project or data folder.
3. Start the stack with the normal launcher; confirm `GET /health` on the FreeDive service.
4. Turn FreeDive on at the toggle only after reading the consent box.
5. Read [[Computer Use Safety, Consent and Emergency Stop]] before the first use.

## Links

- Hub: [[Computer Use Scope and Stop]]
- Siblings: [[FreeDive Orchestrator and Modes]], [[Computer Use Safety, Consent and Emergency Stop]], [[POSIX Do-Not-Touch Rules]], [[Computer Use API, UI and Testing]]
- Related: [[FreeDive Computer Use]], [[Do-Not-Touch List]], [[Launchers and Start Stop Flow]], [[Server and Ports]], [[Paths and Portability]], [[Words - Website, Chat and Coding]], [[Index]]

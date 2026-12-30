# J-Space Tests and Proofs

Status: written 2026-12-30 for vault batch 3. Level: Builder and Maintainer. Path: P3 and P4.
Folder: `40 J-Space\`.

This note collects the tests that prove J-Space works and the failures kept as evidence. **J-Space** is the local tool service on `127.0.0.1:8087` that gives the model a named **workspace**: a small JSON file where the model writes numbered **steps** and reads them back. A **client-side tool** means the chat caller sends the tool list to the model, runs the tool call against the J-Space service, and sends the result back to the model. Terms: [[Words - Memory, J-Space and Graph]].

The service code lives in `scripts/jspace_service.py`, the settings in `config/jspace.json`, and the workspace files under the J-Space folder from `config/paths.json`. For the tool formats see [[J-Space Tools and Workspace Format]]; for the file cap and prune rules see [[J-Space Retention and Pruning]].

## Test flow

```mermaid
flowchart LR
    A[Test script] --> B[llama-swap 8080]
    B --> C[Model in Mode A, B, C or D]
    A --> D[J-Space service 8087]
    D --> E[Workspace JSON files]
    A --> F[logs result JSON and text]
```

The test scripts start J-Space on a temporary or real config, run a task through the model, and check the saved file. They write one JSON result and one text result under `logs/`. The live memory and graph databases are hashed before and after so a test cannot quietly change them.

## Main test groups

| Group | What it checks | Script | Evidence |
| --- | --- | --- | --- |
| Smoke | Health, 4 tools listed, open, 2 writes, read, list, missing id 404, stats, shutdown | `scripts/phase6_smoke.py` | `logs/phase6-smoke.json` |
| Mode A matrix | 4 variants (thinking off/on, prompt cache off/on) x 3 runs of the library workshop task, plus a fresh read-back session | `scripts/phase6_matrix.py` | `logs/phase6-matrix.json` |
| Recall with J-Space live | Memory recall stays correct beside J-Space; direct J-Space cycles stay fast | `scripts/phase6_recall.py` | `logs/phase6-recall.json` |
| Mode budgets | J-Space costs 0 MiB VRAM and about 0.01 to 0.03 GB RAM in Modes A to D | `scripts/phase6_modes.py` | `logs/phase6-modes.json` |
| Phase 9 full set | Mode A matrix, J-Space chats in Modes B, C and D, direct service checks | `scripts/phase9_jspace.py` | `logs/phase9-jspace-matrix-fix2.json`, `logs/phase9-jspace-modes-fix2.json` |
| Near-capacity | 200 workspaces, 200 steps in one workspace, an 8,000 character text | `scripts/phase9_part3_opt.py` | `logs/phase9-part3-opt-jspace-cap.json` |
| Service check | Tools, fresh workspace ids, neutral model-facing schema text, shutdown | `scripts/phase9_jspace_fix_check.py` | `logs/phase9-jspace-fix2-service-check.json` |
| Request guard | Host, Origin, JSON type and body cap checks shared by all local services | `scripts/phase9_service_guard_test.py` | `logs/phase9-service-guard-test.json` |

## Example checked row

The Phase 9 final retest did all of these checks and passed:

| Check | Reading in the final retest |
| --- | --- |
| Mode A matrix | All 12 runs passed with 12 fresh workspaces. Fastest mean was thinking off with prompt cache on (about 2.9 s write, 0.74 s read-back). |
| Modes B, C and D | All 9 chats passed with 9 fresh workspaces. Every workspace was new. |
| Saved value | The model saved the computed result, not the task wording, in every checked run. |
| Service check | Direct service checks passed: health, four tools, `jspace_open` schema only `task`, write schema asks for the computed result, three opens give distinct ids, shutdown exit 0. |

The evidence files show the same shape: a list of runs, each with `wrapper_exit`, `checks` true or false, the workspace id, step count and timings. Start with the top-level `pass` field in the JSON, then look for any false check. A failed run keeps its own `.fail` copy so a later passing overwrite cannot hide it.

## Failures found and fixes kept

- **Workspace reuse.** In an early Phase 9 run the model reused a named workspace three times and the file grew from 3 to 6 to 9 steps. The service now always creates a fresh workspace; `jspace_open` has only the `task` field, and a direct HTTP label that already exists gets a new unique id instead. See [[J-Space Tools and Workspace Format]].
- **Saved task wording instead of a result.** In 4 of 15 write sessions before the fix, the model saved the expression instead of the answer. The `jspace_write_step` schema now asks for the computed value in neutral words, with no test numbers. The server still stores what the model sends; it cannot judge text, so the test check stays.
- **A schema example that used test numbers.** The first fix example mentioned the test answer. An audit caught it, and the neutral wording replaced it. Both the first fix evidence and the final retest evidence are kept.
- **Prune errors and ties.** An in-use workspace now gets HTTP 409 and nothing is deleted. The prune is all or nothing and moves files through a `.trash` folder first. A stored `seq` counter keeps creation order when timestamps tie. See [[J-Space Retention and Pruning]].
- **Step text over the cap.** Text over `max_text_chars` (8,000) returns HTTP 400 and writes nothing.

## How to read the results

1. Open the text log first. The last line says PASS or FAIL and names the check that failed.
2. Open the JSON log and find `checks`. A false check names the exact fault.
3. Compare the library workshop task facts: the model must pick the Oak Room and state the total seats, and a second fresh chat must read the workspace back.
4. Check GPU and RAM readings in the same JSON. J-Space itself must add no VRAM.

Full pass details: [[Phase 6 - Log]], [[Phase 9 - Log]], [[Benchmarks]]. Script list: [[Script Catalog - Tests, QA and Proofs]].

## Limits

- The evidence proves small and medium counts (up to 200 workspaces and 200 steps). A long multi-day store with hundreds of workspaces is untested.
- Model behaviour is not fixed by the service. A future model could still write poor step text.

## Links

- Hub: [[J-Space]]
- Siblings: [[J-Space Tools and Workspace Format]], [[J-Space Retention and Pruning]]
- Related: [[Phase 6 - Log]], [[Phase 9 - Log]], [[Benchmarks]], [[Memory Service API and Tools]], [[Script Catalog - Tests, QA and Proofs]], [[Server and Ports]], [[Words - Memory, J-Space and Graph]], [[Index]]

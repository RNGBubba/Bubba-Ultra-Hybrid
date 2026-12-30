# J-Space

Status: **done in Phase 6** (2026-12-18; machine log times 10:09–10:20). J-Space is built, validated in the generator, wired into the router, tested with the real 4B model in Mode A and checked in Modes A–D. **Phase 7 regression (same day, 10:44–10:47):** J-Space still passes with the graph service live; service unchanged. **Phase 9 Part 2B (2026-12-20, final build b13435):** full J-Space test set rerun on the final config — pre-fix Mode A matrix **11/12 runs PASS** (1 FAIL kept: `off_off` run 2 saved the task wording, no computed 36), J-Space tool chats in Modes B, C and D **9/9 PASS**, J-Space tool pick among 12 attached tools **3/3 PASS** but saved-value check **0/3 FAIL** (workspace held task wording `3 x 12`, no 36). **Fix retest:** first fix pass 17:10:56–17:19:12 (tool contract + always-fresh workspaces; direct 11/11, pick saved-value 3/3, matrix 12/12, Modes B/C/D 9/9, clean stop 17:19:12). **Audit fix and final retest (fix2, same day 17:42:50–17:48:19):** the one audit found the first fix pass `jspace_write_step` example used the test's numbers (`'36 seats', not '3 x 12'`); it was replaced with neutral wording (no test numbers or task words), and all tests reran on the final config: direct service check **12/12 PASS**, Mode A matrix **12/12 PASS** (12 fresh workspaces; direct checks 7/7 once at start), J-Space tool chats in Modes B/C/D **9/9 PASS** (9 fresh workspaces), 12-tool pick J-Space tool pick **3/3** and saved-value **3/3 PASS** (3 fresh workspaces). J-Space now holds 133 JSON files / 89,008 bytes. Final clean stop PASS at 2026-12-20 18:15:19 (section 11.23 in [[Phase 9 - Log]]): 0 llama/python processes, ports 8080–8089 free, no llama/python compute app (GPU reading 755 MiB from desktop Discord/Brave/Freebuff apps; start baseline 270), RAM 5.8 GB, live memory and graph DBs unchanged. Pre-fix and first-fix logs are kept. Evidence fix2: `logs/phase9-jspace-matrix-fix2.*`, `logs/phase9-jspace-modes-fix2.*`, `logs/phase9-graph-pick-fix2.*`, `logs/phase9-jspace-fix2-service-check.*`; first fix: `logs/phase9-jspace-matrix-fix.*`, `logs/phase9-jspace-modes-fix.*`, `logs/phase9-graph-pick-fix.*`, `logs/phase9-jspace-fix-service-check.*`; pre-fix: `logs/phase9-jspace-matrix.*`, `logs/phase9-jspace-modes.*`, `logs/phase9-graph-pick.*`.
Part: J-Space. Folder: `40 J-Space\`.

## What J-Space is

**J-Space** is the project's local workspace tool service. It gives the model a named workspace where it can write numbered steps or scratch notes and read them back later in the same task or in a later session. In plain words: it is an explicit notebook the model can use with tools, not a hidden part of the model.

From the plan (`<project folder>\GamePlan\01-gameplan.md` §5, §7 Phase 6):

- J-Space runs as a local tool service over the server. It adds **no large model weights**; it costs RAM and disk only.
- Workspaces and session files go on the local project drive, under `<project folder>\jspace\`.
- Plan test: a multi-step task uses J-Space with a few simple tools; the saved workspace is read back; **Bubba 4B answers from it**; record the **attach way** and the **tool-call count**; test with **thinking on** and **prompt cache on/off**.

## Decisions and design

| Choice | What was decided | Why |
| --- | --- | --- |
| Port | **8087** on `127.0.0.1` only | Phase 5 gave the plan's single "tool services" port 8084 to the memory service. The plan allows new ports 8087 and up, so J-Space takes the next free one. Port 8088 stays free for the Phase 7 graph service. |
| Data path | `<project folder>\jspace\` | Plan §5 disk table; one JSON file per workspace, stored under the J-Space folder from config/paths.json. |
| Service shape | Python standard-library HTTP server (`scripts\jspace_service.py`) with no child `llama-server` and no model files | J-Space needs no model. It runs on CPU/RAM only and adds 0 MiB VRAM and about 0.01–0.03 GB RAM. |
| Attach way | **Client-side tools** over `/v1/chat/completions` through llama-swap on port 8080 | The caller sends the tool schemas in `tools`, the model replies with `tool_calls`, the caller executes them against `http://127.0.0.1:8087/tools/...`, and sends each tool result back as a `role: "tool"` message. This is the proven Phase 5 way and the plan's base way. MCP stdio was not used. |
| Storage | One JSON file per workspace; write to a temporary file in the same folder, then `os.replace` | A crash cannot leave a half-written workspace file. No database is needed for J-Space. |
| Files kept | All 28 test workspaces were kept under `<project folder>\jspace\` (16,910 bytes total) | They are small and serve as test evidence. |

## Config: `config\jspace.json`

One settings file, like `config\memory.json`, `config\drafter.json` and `config\ornith.json`. `scripts\jspace_service.py` reads it; `scripts\phase3_slot_config.py` validates it.

| Field | Value | Meaning |
| --- | --- | --- |
| `service.name` | `bubba-jspace` | Service name shown in `/health` and `/stats`. |
| `service.host` | `127.0.0.1` | Loopback only; other computers cannot connect. |
| `service.port` | `8087` | New tool-service port after memory's 8084. |
| `service.data_dir` | `<project folder>\jspace` | Folder for one JSON file per workspace. |
| `service.ram_limit_gb` | `19.2` | The project RAM limit (60% of 32 GB), recorded in `/stats`. |
| `service.max_workspaces` | `200` | Cap on workspace files. When full, `jspace_open` deletes the oldest workspace file (least recently updated) only when it has been idle for `workspace_idle_seconds`; otherwise it returns HTTP 409 and deletes nothing (fix pass 7). Removed ids are listed in `pruned_workspaces` (fix pass 6). |
| `service.workspace_idle_seconds` | `300` (default) | Grace time in seconds since a workspace was last updated. A workspace younger than this is still in use and is not pruned; `0` disables the grace time (used only by the guard test's prune-path service). |
| `service.max_steps_per_workspace` | `200` | Hard cap on numbered steps in one workspace. |
| `service.max_text_chars` | `8000` | Task text and step text over this are rejected with HTTP 400 (fix pass 6 stopped silent cutting). |
| `service.request_timeout_s` | `30` | HTTP request/socket timeout in seconds, applied as the handler socket timeout (a stalled client connection is dropped). |
| `service.log_file` | `<project folder>\logs\phase6-jspace-service.log` | Service log lines. |
| `service.request_log` | `<project folder>\logs\phase6-jspace-requests.jsonl` | One JSON line per HTTP request. |
| `tools` | `jspace_open`, `jspace_write_step`, `jspace_read`, `jspace_list` | The four tools offered to the model. |

The config comment records the port decision: memory owns 8084; J-Space uses 8087.

## Service: `scripts\jspace_service.py`

Run:
```
python -B <project folder>\scripts\jspace_service.py
```
Optional flags: `--config PATH`, `--host`, `--port`, `--data-dir`, `--log-file` (used by the smoke test for a temporary folder). It binds `127.0.0.1:8087`, prints a one-line JSON start summary, and answers JSON.

### Tools

`GET /tools` returns the the cloud API vendor function schemas sent in the chat request's `tools` list.

| Tool | HTTP endpoint | Input | Result |
| --- | --- | --- | --- |
| `jspace_open` | `POST /tools/jspace_open` (`/jspace/open`, `/open`) | Model schema: `{"task": "..."}` only (no workspace name). Direct HTTP may also pass `"workspace"` as a label for a new workspace. | **Always creates a new workspace** and returns `workspace`, `task`, `created: true`, `fresh_workspace: true`, `step_count`, `steps`, timestamps and file path. Unique id like `ws-20261220-171057-9bc5`. If a direct HTTP label already exists, a fresh unique id is made instead; it never reopens an existing workspace. |
| `jspace_write_step` | `POST /tools/jspace_write_step` (`/jspace/write_step`, `/jspace/step`, `/step`) | `{"workspace": "...", "text": "..."}` (also accepts `step` or `content`). Schema: save the computed result or answer of the step, not the task wording or instruction text (neutral wording; no test numbers or task words, after the audit fix). | Appends one numbered step `{n, text, ts}` and saves the file. The server stores what the model sends; it does not compute step answers. |
| `jspace_read` | `POST /tools/jspace_read` (`/jspace/read`, `/read`) | `{"workspace": "..."}` | Returns the task and every numbered step. |
| `jspace_list` | `POST /tools/jspace_list` (`/jspace/list`, `/list`) | `{}` or optional body | Lists workspaces with id, task, step count and update time, newest first. |

Admin and info endpoints: `GET /health`, `GET /tools` (also `/v1/tools`), `GET /stats` (also `/jspace/stats`), `GET /` (also `/docs`), and `POST /admin/shutdown` (stops the service; used by tests and clean stop). Errors return JSON `{"ok": false, "error": "..."}` with HTTP 400 for bad input or 404 for a missing workspace. **Phase 9 fix (2026-12-20):** `jspace_open` now always creates a fresh workspace; the model-facing schema has only `task`; the `jspace_write_step` schema states that each step must save the computed result or answer, not the task wording. After the audit, the first fix pass example with test numbers was replaced with neutral wording. `config\jspace.json` has no prompt wording (service settings and the four tool names only); the schema text lives in `scripts\jspace_service.py`.

### How a workspace file looks

`<project folder>\jspace\<workspace>.json`:
```json
{
  "workspace": "ws-20261218-101514-bf3c",
  "task": "Plan a small library workshop with J-Space...",
  "created": "2026-12-18T10:15:14...",
  "updated": "2026-12-18T10:15:18...",
  "steps": [
    {"n": 1, "text": "Pick the Oak Room because it seats 30 people...", "ts": "..."}
  ]
}
```
Workspace ids must match `[a-z0-9][a-z0-9._-]{0,63}` so a model cannot use `..` or slashes to escape the data folder. A lock in the service serializes writes. `write_step` saves by writing `<workspace>.json.tmp-<random>` in the same folder and calling `os.replace`, which is atomic on the same drive. A step text over 8000 chars returns HTTP 400 with no write (fix pass 6); when 200 workspace files exist, `jspace_open` prunes the oldest updated workspace file only if it has been idle for `workspace_idle_seconds` (300 s by default); if the oldest workspace is still in use it returns HTTP 409 and deletes nothing (fix pass 7), and otherwise it reports `pruned_workspaces`; adding over 200 steps to one workspace returns an error. `requested_workspace_existed` reports whether the requested label existed before the call, and a requested label that was pruned in the same call is reported with `requested_workspace_pruned: true` and is never reused (fix pass 7).

### Logging

- `logs\phase6-jspace-service.log`: human-readable lines (`open workspace=... created=True steps=0`, `write_step ...`, `read ...`, start/stop).
- `logs\phase6-jspace-requests.jsonl`: one JSON line per request with time, method, path, action, workspace, status and elapsed milliseconds.

## Wiring into the generator and router

### Generator (`scripts\phase3_slot_config.py`)

The one config generator now reads `config\drafter.json`, `config\ornith.json`, `config\memory.json` and `config\jspace.json`. `load_jspace()` checks: host is `127.0.0.1`, port does not collide with 8080–8086, data and log paths are on the local drive, tools include the four required names. The script adds a `jspace` object to its JSON summary and writes the J-Space line into the generated `config\llama-swap.yaml` header. J-Space adds **no llama-swap models or groups** (`models_added: 0`).

Regenerated and validated: `config is valid: 7 model(s), 0 peer(s)` (`logs\phase6-config-gen.txt`).

### Router (`scripts\router.py`)

`load_jspace_service()` reads `config\jspace.json`. Every router decision now includes a `jspace_service` object beside `memory_service` (name, address, health, `available`, tools). For rule 3 requests:

- `flags.memory_tool` → top-level `address: "http://127.0.0.1:8084"`, `available: true` (memory service).
- `flags.jspace_tool` → top-level `address: "http://127.0.0.1:8087"`, `available: true` (J-Space service). If both `memory_tool` and `jspace_tool` are set, **memory wins** deterministically (address 8084) and the reason line says so.

`available` in the service objects means the config file was read and passed basic checks (loopback host, valid port/tools); it is not a live HTTP health probe. `available` is `false` if the config is missing or invalid.

Router test with the real slot model (Mode A loaded, `logs\phase6-router.txt`):

| Tag | Rule | Mode | Address | Available | `memory_service` | `jspace_service` |
| --- | --- | --- | --- | --- | --- | --- |
| `r03` (memory fixed prompt) | 3 | A | `http://127.0.0.1:8084` | true | `http://127.0.0.1:8084` | `http://127.0.0.1:8087` |
| `p6-jspace` (J-Space prompt, `--flags jspace_tool`) | 3 | A | `http://127.0.0.1:8087` | true | `http://127.0.0.1:8084` | `http://127.0.0.1:8087` |

All six router checks passed (`r03_rule_3`, `r03_address_8084`, `jspace_rule_3`, `jspace_address_8087`, `jspace_object`, `memory_object_on_jspace`).

## Tests and results

Test scripts: `scripts\phase6_common.py` (service handle, sampler, client-side tool loop), `scripts\phase6_smoke.py`, `scripts\phase6_matrix.py`, `scripts\phase6_recall.py`, `scripts\phase6_modes.py`, `scripts\phase6_clean_stop.py`.

### 1. Smoke test — PASS

`logs\phase6-smoke.txt` / `.json`, temporary config and data folder `<project folder>\jspace\_smoke` (removed after): health OK, four tools returned, open 0.002 s, two writes, read returned both steps, list returned 1, missing workspace 404, stats 1 workspace / 2 steps / 429 bytes, saved file existed, shutdown exit 0. GPU stayed at the idle level (472 MiB); RAM 6.56–6.58 GB.

### 2. Multi-step J-Space matrix (through Mode A, real `bubba-4b`) — 12/12 PASS

Setup: llama-swap front, Mode A loaded (`bubba-4b` 32k MTP + `bubba-slot`), J-Space service on 8087. Attach way: client-side tools over `/v1/chat/completions` through llama-swap. The task: pick the smallest room for 24 people from Oak Room (30 seats) and Pine Room (18 seats), calculate 3 sessions × 12 seats, state the final room and total seats, save each step with `jspace_write_step`, then read the workspace back. A second, fresh conversation called `jspace_read` on the saved workspace id and answered from it. Four variants (thinking off/on × prompt cache off/on) × 3 runs, all kept.

| Variant | Runs pass | Write tool calls | Read-back tool calls | Model rounds (write + read-back) | Write wall s (mean) | Read-back wall s (mean) | Write reasoning chars | Write `cache_n` max |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| thinking off, cache off | 3/3 | 5, 7, 5 | 1, 1, 1 | 8, 10, 8 | 6.02, 8.76, 5.90 (6.89) | 1.31, 1.34, 1.25 (1.30) | 0, 0, 0 | 0, 0, 0 |
| thinking off, cache on | 3/3 | 5, 5, 5 | 1, 1, 1 | 8, 8, 8 | 3.40, 3.42, 3.33 (3.38) | 0.77, 0.76, 0.77 (0.77) | 0, 0, 0 | 1859, 1848, 1859 |
| thinking on, cache off | 3/3 | 5, 5, 5 | 1, 1, 1 | 8, 8, 8 | 9.49, 14.69, 9.58 (11.25) | 2.39, 2.25, 2.40 (2.35) | 1622, 4203, 1658 | 0, 0, 0 |
| thinking on, cache on | 3/3 | 5, 5, 5 | 1, 1, 1 | 8, 8, 8 | 7.09, 7.22, 7.17 (7.16) | 1.86, 1.85, 1.75 (1.82) | 1679, 1651, 1666 | 1828, 1859, 1870 |

What each run proved (all checks true in all 12 runs):

- `jspace_open` called once; at least 2 steps written; the saved file on the local drive held "Oak" and "36"; `jspace_read` called in the write session; final answer had "Oak" and "36".
- The fresh read-back session called `jspace_read` with the same workspace id and answered with "Oak" and "36". Examples: "The Oak Room with 36 total seats." (thinking off, cache on); "The final room is the Oak Room with 30 seats, and the total seats needed are 36." (several thinking-on runs — the extra 30 is Oak Room's room capacity, not an error).
- Prompt cache off gave `cache_n = 0` on every round and no reuse; prompt cache on reused cache after round 1 (`cache_n` about 1848–1870 in write and 674–731 in read-back). All model rounds ended with `finish_reason` `stop` or `tool_calls`; none hit the 1024-token limit.
- **Fastest:** thinking off + cache on: 3.38 s write / 0.77 s read-back mean. **Slowest:** thinking on + cache off: 11.25 s write / 2.35 s read-back mean (one run 14.69 s). Thinking on writes 1600–4200 reasoning chars in the write session and 380–460 in read-back; prompt cache with thinking cuts the mean write time from 11.25 s to 7.16 s. Thinking off remains the clean, fast setting for tool calls.
- Workspace changes during the matrix: 12 files saved under `<project folder>\jspace\`; file names and step counts are in `logs\phase6-matrix.json` (`runs[].summary.workspace`, `saved_steps`).

### 3. Memory-recall regression with J-Space live (Mode A) — PASS

`scripts\phase6_recall.py` → `logs\phase6-recall.txt` / `.json`. To avoid touching the live database, the memory service ran on a temporary copy of `<project folder>\memory\memory.db` under `memory\_phase6_recall\` (removed after), with a temporary memory config on 8084. J-Space ran on 8087 with the real config; llama-swap ran Mode A.

- **Recall:** 6 planted facts × 3 runs = **18/18 top-1, 18/18 top-3**. Warm searches 0.41–0.52 s wall; in-service total 280–389 ms (embed 8–41 ms, db+graph 5.5–7 ms, rerank 66–102 ms); first search 3.63 s wall because it loaded the embed/rerank children (in-service total 3502 ms). Device GPU, pair resident. 3 J-Space cycles ran first: each 0.047–0.052 s, 0 MiB GPU delta, +0.01–0.02 GB RAM.
- **4B memory tool path:** one `memory_search` call, final reply "The launch code is cedar-42.", 2.63 s, pass true.
- **Live DB unchanged:** SHA-256 before and after `6356f90ec758a688c2517d890c98c5faeead7e5a677e60c8c5d04613f1451eac`, 434,176 bytes; temp copy and temp config removed.
- **Combined add-on peak (Mode A + J-Space + memory pair):** GPU **7748 MiB**, RAM **13.88 GB**; margins: 3502 MiB under the 11250 MiB mark, 5.32 GB under 19.2 GB. Baseline 5750 MiB / 11.61 GB.

### 4. VRAM and RAM budget in Modes A, B, C and D — all PASS

`scripts\phase6_modes.py` → `logs\phase6-modes.txt` / `.json`. For each mode: load the mode through llama-swap, measure the baseline without J-Space, start J-Space on 8087, run 3 direct J-Space cycles (open, 2 writes, read) and measure, then start the temporary memory service on CPU/GPU by its normal policy and run one one-shot memory search (a budget probe, not a 3-run timing point) while J-Space stays live, so the peak covers the full add-on load. Whole-GPU MiB from `nvidia-smi`; RAM from Windows `GlobalMemoryStatusEx` (limit 19.2 GB). Mode C's GPU mark is the card total 12288 MiB (the 11250 mark is for modes that share the card with the GPU pair; the memory pair ran on CPU in C).

| Mode (loaded models) | Baseline GPU / RAM | J-Space delta GPU / RAM | Peak GPU (with J-Space + memory search) | GPU margin (to mark / card free) | Peak RAM | RAM margin (to 19.2 GB) | Memory search with J-Space | Pass |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A: `bubba-4b` + `bubba-slot` | 5730 MiB / 11.62 GB | **0 MiB / +0.02 GB** | **7728 MiB** | 3522 MiB under 11250 / 4560 free | **13.62 GB** | 5.58 GB | device gpu, 3.563 s, top-1 | PASS |
| B: `bubba-9b` + `bubba-4b-coding` | 10674 MiB / 15.62 GB | **0 MiB / +0.02 GB** | **10859 MiB** | 391 MiB under 11250 / 1429 free | **17.61 GB** | 1.59 GB | device cpu, 7.317 s, rerank 4412 ms, top-1 | PASS |
| C: `bubba-9b-long` | 11321 MiB / 12.27 GB | **0 MiB / +0.01 GB** | **11510 MiB** | 778 MiB free of card | **14.26 GB** | 4.94 GB | device cpu, 7.956 s, ephemeral (pair unloaded after), top-1 | PASS |
| D: `bubba-4b-256k` + `bubba-slot-256k` | 10143 MiB / 11.34 GB | **0 MiB / +0.03 GB** | **10318 MiB** | 932 MiB under 11250 / 1970 free | **13.35 GB** | 5.85 GB | device cpu, 7.308 s, rerank 4412 ms, top-1 | PASS |

- J-Space itself costs **0 MiB VRAM and +0.01–0.03 GB RAM**; a 4-request J-Space cycle takes 0.047–0.071 s in every mode. Its service start takes about 0.51–0.52 s.
- The peak columns include the memory service search (companion add-on). Tightest spots: **Mode B RAM 17.61 GB** (1.59 GB left) and **Mode B GPU 10859 MiB** (391 MiB under the 11250 mark, 1429 MiB free on the card); **Mode C 11510 MiB** (778 MiB free on the card). All stay inside the limits.
- Mode C kept its Phase 5 rule: the memory pair was unloaded immediately after the single search (`after_request_unloaded` true, pair absent in the after snapshot); GPU returned to 11322 MiB and RAM 12.31 GB.

### 5. Slow points and one anomaly to watch

- **Thinking on is slower for tool chats.** In the matrix, thinking on + cache off averaged 11.25 s write / 2.35 s read-back vs 3.38 s / 0.77 s with thinking off + cache on. Thinking on also writes 1600–4200 reasoning chars in the write session. It still passes and stays under 1024 tokens per round. Use thinking off for tool calls unless reasoning is needed; use prompt cache on when possible.
- **RAM rose across sequential tool chats in one Mode A process.** In the 12-run matrix, peak RAM climbed run by run: off_off 11.96–12.72 GB → off_on 13.25–15.23 GB → on_off 15.15–15.98 GB → on_on 16.44–17.58 GB, ending at 17.57 GB after all (limit 19.2 GB, still 1.62 GB margin). The peak was 17.58 GB. The cause was not isolated; J-Space itself showed only 0.01–0.03 GB deltas in the mode tests, so the growth belongs to the long-lived Mode A model process (host RAM) or the test client, not to J-Space file writes. After cleanup (llama-swap stopped), RAM returned to 6.54 GB. Watch this in long sessions and in Phase 9; restarting the model process clears it.
- **CPU memory searches beside B/C/D take 7.3–8.0 s** (mostly CPU rerank about 4.4 s). This is the Phase 5 design, not J-Space. J-Space alone is millisecond-scale.

### 6. Clean stop — PASS

`scripts\phase6_clean_stop.py` → `logs\phase6-clean-stop.txt` (rerun 2026-12-18 10:31:21 after the audit cleanup):

- 0 `llama-swap.exe`, 0 `llama-server.exe` (tasklist 0 lines each); no listeners on ports 8080–8087; `nvidia-smi` lists only desktop apps; GPU 471 MiB of 12288; RAM 6.57 GB of 31.94 GB.
- `<project folder>\jspace\`: 28 workspace JSON files, 16,910 bytes, no stray non-JSON files.
- `<project folder>\memory\memory.db`: 434,176 bytes; counts raw 8, episodes 47, facts 8, chunks 8, entities 14, summaries 8, graph_nodes 54, graph_edges 95, searches 39 (unchanged from Phase 5 end; live SHA-256 matched before/after the recall test).
- Disk: project drive 261G used / 1.6T free; other drive unchanged (56G used / 183G free). Backups 1845 KB total.

## FAILs and deviations

- **Test FAILs:** none. Smoke, matrix 12/12, recall 18/18, 4B memory tool path, router checks and all four mode budgets passed.
- **Cleanup after the audit:** fixed the read-back `cache_n` label in the Phase 6 Log (674–677 belongs to thinking on + cache on only); removed unused `_slug`/`_path` helpers in `scripts\jspace_service.py`; enforced `request_timeout_s` as the HTTP handler socket timeout; generator now requires and checks `max_text_chars` and positive limits; router `available` in `memory_service`/`jspace_service` is now config-based (`false` on missing/invalid config) and both tool flags set is documented as memory wins. Smoke rerun PASS, config valid 7 models, router cleanup checks in `logs\phase6-router-cleanup.txt`. No test behaviour changed.
- **Build fixes during the pass:** no service bug needed a fix after the smoke test; the smoke test passed on its first run. The Phase 6 scripts were compiled cleanly and `scripts\__pycache__` was removed.
- **Deviations / choices:** port 8087 instead of reusing 8084 (plan allows 8087+); J-Space uses plain JSON files, not a database; the memory-recall regression and mode budget searches used a temporary copy of `memory.db` so the live database stayed unchanged; the mode budget table includes one memory search beside J-Space to show the full add-on load, while the J-Space-only delta is the "after J-Space start" measurement.
- **Not measured (updated after Phase 9 Part 2B):** long-running multi-session store with many hundreds of workspaces (limits are enforced by code; tests use small counts); a full 261k-token prompt with J-Space live. J-Space tool chats in Modes B, C and D were measured in Phase 9 Part 2B (9/9 PASS, below); Phase 7 tested the graph-live regression with direct cycles and one 4B task in Mode A only.

## Phase 7 (Graph): done, J-Space regression with graph live

Phase 7 built the graph service on 8088 with its own SQLite store `<project folder>\graph\graph.db` (no model weights); J-Space on 8087 was not changed. Regression with graph live (Mode A, real `bubba-4b`): 3 direct J-Space cycles 0.048–0.049 s (2 steps each); the 4B J-Space task with fresh read-back passed (`ws-20261218-104434-d468`, 5 write-session calls + 1 read-back, write 3.46 s, read-back 0.86 s, Oak Room / 36 seats); recall with graph + J-Space live stayed 18/18 top-1; J-Space cost 0 MiB VRAM and +0.01–0.02 GB RAM in the mode probes. Workspaces on the local drive now 44 JSON files, 23,904 bytes (28 from Phase 6 + 16 from Phase 7). Hand-off items from Phase 6 were met: config/generator/router pattern copied for graph, data on the local drive, client-side tools, light cost (graph: 0 MiB VRAM, +0.01–0.03 GB RAM). See [[Phase 7 - Log]], [[Phase 7 - Graph and Graph RAG]], [[Graph and Graph RAG]].

## Phase 8 (Website): done, J-Space in the website tool loop

Phase 8 built the local website on 8089 with a tool-loop chat (client-side tools through llama-swap 8080; priority memory > J-Space > graph; thinking off; max 8 rounds). In the final live plan run (12:35:49, exact final files), real `bubba-4b` in Mode A answered the J-Space task with **7 tool calls in 8 rounds** (`jspace_open`, 3 × `jspace_write_step`, `jspace_read`, 1 more `jspace_write_step`, `jspace_read`) in **5.501 s** (12:21 loaded-desktop run 6.248 s; earlier quiet passes 4.436–4.459 s) and saved workspace `ws-20261218-123618-c491` on the local drive; the answer was Oak Room (30 seats) and total 36. The audit browser live test also clicked the J-Space quick prompt: 6.901 s, 5 tool calls, 6 rounds, 9,655 tokens, workspace `ws-20261218-121934-6613`, Oak Room / 36. The website's J-Space panel showed 51 workspaces during the final plan and 52 at the final clean stop (44 after Phase 7 + 8 workspaces from Phase 8 plan/browser runs = 52 files, 30,763 bytes). J-Space still adds no model weights; the website adds no CUDA process and +0–0.04 GB RAM across runs. Not yet tested: website J-Space chat in Modes B/C/D. See [[Phase 8 - Log]], [[Trainer Website]].

## Phase 9 Part 2B (2026-12-20, final build): J-Space full test set (pre-fix; fix and retest in the next section)

Log times 16:32:51–16:45:19. Final build b13435, final config unchanged (7 models, 0 peers); test scripts `scripts\phase9_jspace.py` (`matrix`, `modes`) and `scripts\phase9_graph.py` (`pick`). Quiet desktop: no game process, ports 8080–8089 free, whole GPU 270 MiB, RAM 3.88–3.91 GB. Attach way: client-side tools over `/v1/chat/completions` through llama-swap 8080; J-Space local HTTP service on `127.0.0.1:8087`. Full tables: [[Benchmarks]] sections 12–13 and [[Phase 9 - Log]] sections 11.7–11.8, 11.10.

| Test | Result | Key readings |
| --- | --- | --- |
| Direct service checks (each mode) | **5/5 PASS** | health 200, four tools, stats 200, missing workspace 404, list 200; start 0.51–0.52 s; J-Space added **0 MiB VRAM** and +0.02–0.03 GB RAM |
| Mode A matrix, 4 variants × 3 runs (same task and checks as Phase 6) | **11/12 runs PASS**; 1 FAIL kept | Means write / read-back: off_off 5.773 / 1.223 s, off_on 3.883 / 0.740 s, on_off 9.503 / 2.173 s, on_on 8.370 / 1.757 s. **FAIL:** `off_off` run 2 (`saved_has_36`): workspace `ws-20261220-163308-ce8c` saved the task wording (`3 x 12`) without the computed `36`; answer and fresh read-back still gave 36. All 12 answers and 12 read-backs gave Oak Room and 36. Peak whole GPU **5540 MiB** (5710 under the 11250 mark) / RAM **15.41 GB** (3.79 under 19.2 GB; rose from the 8.95 GB baseline over 12 chats, like Phase 6) |
| J-Space tool chats in Modes B, C and D (3 runs each, thinking off, cache off, fresh read-back) | **9/9 PASS** | Mode B (`bubba-9b` + `bubba-4b-coding`): write 11.41 / 8.44 / 8.20 s, read-back 1.74 / 1.75 / 1.78 s, peak 10463 MiB / 13.90 GB. Mode C (`bubba-9b-long`): write 16.49 / 16.80 / 18.04 s, read-back 2.73 / 2.85 / 3.00 s, peak 11113 MiB (1175 free of card) / 10.73 GB. Mode D (`bubba-4b-256k` + `bubba-slot-256k`): write 11.39 / 7.86 / 8.20 s, read-back 1.72 / 1.60 / 1.71 s, peak 9933 MiB / 9.63 GB. Mode C note: Ornith chose named workspace `library-workshop` all 3 runs; runs 2–3 added steps (12 → 15 → 18 cumulative); answers and read-back still Oak Room / 36 |
| Model-driven J-Space pick with 12 tools attached (graph + J-Space + memory) | Tool pick **3/3 PASS**; saved-value check **0/3 FAIL** kept | Chose J-Space only: `jspace_open` → 3 × `jspace_write_step` → `jspace_read`, 6 rounds, 7.19 / 7.56 / 7.91 s; answers had Oak Room / 36 3/3. **FAIL:** workspace saved task wording verbatim (`Calculate total seats: 3 x 12.`), no `36` (`saved_has_36` false 3/3); reused named id `library_workshop_plan` 3 times despite the "new workspace" line (steps 3 → 6 → 9). Attempt 1 (kept) had run 1 write 3 steps with 36, then runs 2–3 reused `library_workshop` and skipped new writes (tool pick 3/3, strict pass 1/3) |

- Workspaces on the local drive grew from 58 to **85 JSON files / 59,123 bytes** across Part 2B (27 new workspace files; all kept as evidence). Live memory and graph DBs unchanged.
- Glitches kept: `modes` attempt 1 script bug `KeyError: 'idle'` (all 9 chats had passed; fixed, rerun valid) and `pick` attempt 1 workspace reuse (prompt changed to ask for a new workspace; rerun kept as pre-fix history; the service was then fixed and retested PASS in the next section).
- **Reading:** J-Space works in every mode with no VRAM cost, and the model picks the J-Space tools over the other services when the task needs a workspace. The saved-value check was the weak spot: in 2 of the 15 write sessions (matrix `off_off` run 2 and all 3 pick rerun runs) the model saved the task text instead of the computed total. That finding was fixed in the service contract and retested the same day; see the next section. Pre-fix logs stay as history.

## Phase 9 Part 2B fix and final retest (2026-12-20): saved value and fresh workspaces

**Root cause (two parts).**

1. **Workspace reuse was allowed by the service (a code/API defect).** `jspace_open` offered an optional `workspace` argument with no warning, and the server reopened an existing workspace file if the name matched (`created: false`). In the pre-fix 12-tool pick, the model passed `library_workshop_plan` all 3 times and the file grew 3 → 6 → 9 steps; in Mode C it passed `library-workshop` all 3 times and the file grew 12 → 15 → 18 steps.
2. **The saved-value miss was model behavior, made easy by an incomplete tool contract.** Every pre-fix answer and read-back gave the computed `36`, but in `off_off` run 2 and all 3 pre-fix pick runs the model copied the task wording (`Step 2: ... Calculate total seats: 3 x 12.`) into the workspace. The task prompt says "Save each step" and Step 2 says "Calculate total seats: 3 x 12"; the `jspace_write_step` schema only said "Append one numbered step or scratch note" and "The step or scratch note to save". It never said to save the computed result. `config\jspace.json` has no prompt wording (settings and tool names only); the model-facing description lives in `scripts\jspace_service.py`. The server cannot know whether arbitrary step text is computed or copied, so the fix makes the tool contract explicit and adds no test-specific server check.

**What changed (`scripts\jspace_service.py`; final `config\jspace.json` and `config\llama-swap.yaml` unchanged).**

- `jspace_open`: the model-facing schema has only `task` (no workspace name). Its description says every call creates a new fresh workspace and never reuses or reopens an earlier one. The server always creates a new workspace; a direct HTTP `workspace` label is only used for a new workspace, and if that label already exists the server creates a fresh unique id instead (never reopens). The response always has `created: true` and `fresh_workspace: true`; a reused label adds `requested_workspace_existed: true` and a note. The `hint` repeats the computed-result rule.
- `jspace_write_step`: the description and the `text` field require the **result** of each step: the computed value or answer, not the task wording or instruction text. The first fix pass used the example `'36 seats'`, not `'3 x 12'`; the audit found that this used the test's own numbers while `saved_has_36` checks only that `36` appears, so the final schema uses neutral wording with no test numbers or task words: "For a calculation, do the math and write the final numeric result, not the expression or instruction text." No change to the task prompt, the check (`saved_has_36`), the other tools, the website or the final config.
- Test and helper scripts: `scripts\phase9_jspace.py` and `scripts\phase9_graph.py` got `--prefix` and fresh-workspace checks (graph temp tags use the prefix suffix); `scripts\phase9_jspace_fix_check.py` got `--prefix` and a 12th check `schema_has_no_test_values`; new `scripts\phase9_jspace_fix_backup.py`, `scripts\phase9_jspace_fix_check.py` and `scripts\phase9_clean_stop_jspace_fix.py`; the clean-stop helper checks fix2 evidence and derives its summary from the JSON.

**First fix pass (kept history; 17:10:56–17:19:12).**

- Direct service check (`logs\phase9-jspace-fix-service-check.txt` / `.json`, 17:10:56–17:10:57): **11/11 PASS** (health 200; four tools; open schema only `task`; write description says computed result; three opens distinct/fresh, same label twice gave fresh `ws-20261220-171057-9bc5`; write/read/list 36; shutdown exit 0; temp removed).
- Pick: graph 3/3 (`graph_get`, 2.37 / 2.25 / 2.25 s); J-Space pick and saved-value 3/3 (6 rounds, 7.64 / 7.62 / 7.68 s; fresh `ws-20261220-171126-f0a4` / `...171133-72e2` / `...171141-7185`; steps include 36); memory 3/3 (5.65 / 2.85 / 2.94 s, `cedar-42`); peak 7526 MiB / 11.84 GB; files 85 → 88. Evidence: `logs\phase9-graph-pick-fix.*`; [[Benchmarks]] section 21.
- Matrix: **12/12 PASS**, 12 unique fresh workspaces, direct checks 7/7; means write / read-back off_off 4.833 / 1.230 s, off_on 2.327 / 0.750 s, on_off 8.270 / 2.087 s, on_on 6.343 / 1.600 s; peak 5529 MiB / 14.38 GB; files 88 → 100. Evidence: `logs\phase9-jspace-matrix-fix.*`; [[Benchmarks]] section 19.
- Modes B/C/D: **9/9 PASS**, 9 unique fresh workspaces, direct checks 7/7 each; write / read-back B 7.83 / 5.80 / 5.82 s and 1.67 / 1.60 / 1.65 s, C 13.83 / 13.75 / 13.86 s and 2.60 / 2.58 / 2.58 s, D 5.86 / 5.92 / 5.82 s and 2.57 / 1.62 / 1.66 s; peaks B 10463 MiB / 13.89 GB, C 11116 MiB / 10.57 GB, D 9933 MiB / 9.61 GB; files 100 → 109. Evidence: `logs\phase9-jspace-modes-fix.*`; [[Benchmarks]] section 20.
- Clean stop PASS at 17:19:12; logs kept. First clean-stop helper check failed only on my parser (`summary` key); kept as `logs\phase9-clean-stop-jspace-fix-attempt1-parserbug.out`.

**Audit fix and final retest (fix2; same final build b13435, final config unchanged, 17:42:50–17:48:19, GPU/CUDA only, one model load at a time).**

The one audit found the test-number schema example; the neutral wording replaced it and all tests reran with new prefixes. First-fix logs stay unchanged.

| Test (fix2) | Result | Key readings | Evidence |
| --- | --- | --- | --- |
| Direct service check | **12/12 PASS** at 17:42:50 | 11 checks above plus `schema_has_no_test_values` (no `36`, `3 x 12`, `3x12` or `seat` in model-facing schemas); neutral write description logged; temp folder/config removed | `logs\phase9-jspace-fix2-service-check.*` |
| Model-driven J-Space pick, all 12 tools, Mode A | **3/3 PASS** (saved value and fresh workspace) | Chosen tools J-Space only: `jspace_open` → 3 × `jspace_write_step` → `jspace_read`, 6 rounds, 7.62 / 7.58 / 7.60 s; fresh `ws-20261220-174331-0cde` / `...174338-d1aa` / `...174346-4d04`; steps include 36 (`Step 2: Total seats = 3 x 12 = 36`, `Step 3: Final room: Oak Room; Total seats: 36`); answers Oak Room / 36 3/3. Graph 3/3 (`graph_search`, 2.54 / 2.40 / 2.40 s); memory 3/3 (5.71 / 3.63 / 3.67 s, `cedar-42`). Peak whole GPU 7526 MiB / RAM 11.86 GB; live DBs unchanged; files 109 → 112 | `logs\phase9-graph-pick-fix2.*`; [[Benchmarks]] section 23 |
| Mode A matrix, 4 variants × 3 runs | **12/12 PASS**; direct checks **7/7** once at start; 12 unique fresh workspaces | Means write / read-back: off_off 5.233 / 1.250 s, off_on 2.923 / 0.740 s, on_off 8.683 / 2.083 s, on_on 6.220 / 1.560 s; every run saved 36; read-back gave Oak Room and 36 12/12; peak whole GPU 5530 MiB / RAM 14.82 GB (4.38 GB under 19.2 GB); files 112 → 124 | `logs\phase9-jspace-matrix-fix2.*`; [[Benchmarks]] section 23 |
| J-Space tool chats in Modes B, C and D | **9/9 PASS**; direct checks **7/7** each; 9 unique fresh workspaces | Write / read-back: B 5.93–6.08 / 1.61–1.66 s, C 13.58–13.95 / 2.47–2.77 s, D 6.03–7.87 / 1.59–1.63 s. Peaks B 10464 MiB / 13.89 GB, C 11116 MiB / 10.57 GB, D 9934 MiB / 9.63 GB; J-Space delta 0 MiB / +0.02 GB; files 124 → 133 / 89,008 bytes | `logs\phase9-jspace-modes-fix2.*`; [[Benchmarks]] section 23 |
| Clean stop | **PASS** at 2026-12-20 18:15:19 | 0 llama processes, 0 python jobs, ports 8080–8089 free, live memory DB unchanged, live graph DB unchanged, J-Space 133 JSON / 89,008 bytes, 4/4 fix2 evidence pass, 3/3 fix2 run logs pass wrapper exit marker + run-all exits 0, generated config equals final, backup slot5 2026-12-20, backups 11,405 KB; GPU reading 755 MiB from desktop Discord/Brave/Freebuff apps (samples 703 / 725 / 755 / 755; start baseline 270), no llama/python compute app (query ok); RAM 5.8 GB | `logs/phase9-clean-stop.txt` |

- **No failed fix2 retest run:** pick, matrix and Modes B/C/D passed on the first run with the neutral schema; direct check 12/12 passed first. Earlier failed logs stay unchanged: pre-fix matrix `off_off` run 2 (`phase9-jspace-matrix.*`), pre-fix pick saved-value 0/3 (`phase9-graph-pick.*`), pick attempt 1 workspace reuse, modes attempt 1 script error. First-fix logs are kept.
- **Clean-stop helper state failures kept:** 17:18:39 parser bug (`phase9-clean-stop-jspace-fix-attempt1-parserbug.out`); 17:49:39 run logs needed the wrapper exit marker and GPU read 513–667 MiB from desktop Discord/Brave apps (`phase9-clean-stop-jspace-fix-attempt2-gpudesktop-runlogcheck.out`); 18:14:17 helper looked for a literal `ALL_DONE` line instead of `ALL_DONE <time>` (`phase9-clean-stop-jspace-fix-attempt3-allmarkerbug.out`). The helper now fails closed on a failed GPU compute-app query, requires pick 3/3 runs for all three services, and requires wrapper exit 0 plus run-all exits 0; final clean stop PASS at 18:15:19 (section 11.23 in [[Phase 9 - Log]]).
- **Backup:** rotated oldest slot `backups\slot5\2026-12-20\` before edits (pre-fix vault 44 files / 1,010,159 bytes, scripts 74 files / 1,064,577 bytes including pre-fix `jspace_service.py`, config 24 files, website 4 files, `backups-README.md` sha256 `937e95dd…`; log `logs\phase9-jspace-fix-backup.txt`; backups 11,401 KB at backup).
- **Honest limit:** the service guarantees fresh workspaces, and the tool contract requires computed results, but the server still stores whatever text the model sends; a future model could still write poor step text. The `saved_has_36` check stays in the tests.

## Phase 9 status (complete 2026-12-20)

- **Done:** Part 1 (2026-12-19) closed the speed rows and pre-flight; Part 2A (2026-12-20) closed memory (recall 18/18 with J-Space + graph live, 261k prompt with the memory pair, 120-fact set, Mode C/D memory chats, sequential CPU); Part 2B (2026-12-20) closed the J-Space matrix, J-Space tool chats in Modes B/C/D, the 12-tool J-Space pick, the graph plan/router checks and tool precedence (memory > J-Space > graph, 20/20); the first fix pass (17:10–17:19) and the audit fix/final retest (fix2, 17:42:50–17:48:19) closed the J-Space saved-value and workspace-reuse bug (fix2: pick saved-value 3/3, matrix 12/12, Modes B/C/D 9/9, direct service check 12/12, 133 workspaces / 89,008 bytes).
- **Part 3 done (2026-12-20):** Modes A–D budgets in one pass (A, C, D PASS; B FAIL on the 11250 MiB GPU mark by 106 MiB, RAM PASS), website live tests 25/25 PASS, live browser checks PASS, near-capacity J-Space 6/6 PASS, full 261k prompt with J-Space live PASS; one audit and clean stop PASS; see [[Phase 9 - Log]] section 12 and [[Benchmarks]] sections 24–27.
- **Closed for J-Space (Part 3, 2026-12-20):** full 261k prompt with J-Space live PASS 6/6; near-capacity workspace counts PASS 6/6 (see [[Phase 9 - Log]] section 12.5, [[Benchmarks]] section 27).
- **Open decisions:** long-context 50 tok/s floor (plan §10) and 4B MTP trade-off ([[Open Decision - 32k MTP Trade-off and Plan Fixes]]).
- **Watch:** host RAM growth in long tool-chat runs — Mode A reached 15.41 GB after 12 sequential chats pre-fix (Phase 6: 17.58 GB), 14.38 GB in the first fix pass, and 14.82 GB in the final fix2 retest, still 4.38 GB under the 19.2 GB limit; restarting the model process clears it.

## Fix pass 1 (2026-12-21): paths and shared request guard

No model was loaded. `config/jspace.json` paths (`data_dir`, `log_file`, `request_log`) are relative to the root in `config/paths.json`; the service checks every path is inside the root. Requests go through `scripts/service_guard.py`: wrong Host 403 (GET and POST), Origin other than the website on 8089 403, POST without `Content-Type: application/json` 415, body cap 2,000,000 bytes. The four tools are unchanged. Test: J-Space on temp port 18087 with a temp config under `tmp/` — bad Host 403, bad Origin 403, own port Origin 403, `text/plain` 415, website Origin with JSON accepted (`logs/phase9-service-guard-test.json`, PASS 38/38 across the three tool services plus website GET/POST checks; live data untouched). See [[Decision - Paths and Setup]], [[Phase 9 - Log]].

## Fix pass 6 (2026-12-21): step text limit and prune at the cap

No model was loaded. `jspace_write_step` now refuses text over `max_text_chars` (8000) with HTTP 400 instead of cutting it silently. `jspace_open` no longer returns "workspace limit reached": when `max_workspaces` (200) workspace files exist, it deletes the oldest workspace file (least recently updated; ties use file time and name) and lists the removed ids in `pruned_workspaces`; `/stats` reports `pruned_total`. Guard test `logs\phase9-service-guard-test.json` (43/43, 2026-12-21) adds four checks: 8001 chars returns 400, 8000 chars is stored whole, two opens with a small cap prune one old workspace and keep the cap. See [[Phase 9 - Log]] section 25.

## Fix pass 7 (2026-12-21): in-use prune guard and honest requested-label flags

No model was loaded. When `max_workspaces` is full, `jspace_open` now checks the age of the oldest workspace (time since `updated`, fallback `created` or file time). If that workspace is younger than `workspace_idle_seconds` (config key, default 300 s), the service refuses with **HTTP 409** and a message that says the workspace is still in use, and deletes nothing; a caller holding that id keeps its steps. When a workspace is old enough, the prune runs as before and the log line records `idle_s` and `grace_s`. `requested_workspace_existed` is now computed before the prune, so a requested label that existed before the call is reported as `true`; if that label was the one pruned in this call, the reply adds `requested_workspace_pruned: true` and the new workspace gets a fresh id (the pruned label is never reused). The reply also carries `prune_idle_seconds`, and `/stats` reports `workspace_idle_seconds`. Guard test `logs\phase9-service-guard-test.json` (48/48 at fix pass 7; 49/49 at fix pass 8, 2026-12-21) adds four checks at fix pass 7: a fresh workspace is not pruned and the new caller gets 409; the refusal keeps the workspace; the requested-label flag is true after a prune; a pruned requested label is not reused. See [[Phase 9 - Log]] section 26.

## Fix pass 8 (2026-12-21): all-or-nothing prune

No model was loaded. Fix pass 8 makes the prune all or nothing: `jspace_open` first plans every workspace that must be removed (`need = files - keep + 1` oldest files), checks the age of each one, and raises HTTP 409 before deleting anything if any of them is still in use. This also covers a folder that already holds more workspaces than `max_workspaces` (for example after the cap is lowered in config): the old loop could delete idle workspaces and then raise 409 with the text "nothing was pruned". New guard check `jspace_overcap_refusal_deletes_nothing` (cap 1, one idle file and one fresh file: 409, both files still on disk) makes the guard suite 49/49. A broken copy with the old loop exits 1 and names that check; its `.fail` copy carries a traceback.

## Fix pass 9 (2026-12-21): atomic prune

No model was loaded. The J-Space prune is now atomic. `jspace_open` plans the workspaces to remove (oldest first, enough to get below `max_workspaces`) and age-checks them as before, then moves each victim into a `.trash` folder inside the data folder first: a move is the proof that the workspace can be removed. If a victim is still in use, or a move fails (for example another process holds the file open on Windows), every file already moved is put back and the reply is HTTP 409 with "nothing was pruned". A file that vanished before the move is treated as already gone: `_workspace_age_seconds` returns `None` for a missing file, so it cannot get age 0.0 and a spurious 409. The new workspace is saved inside a try block; if that save fails, all moved files are restored. Moved workspaces are deleted from `.trash` (and listed in `pruned_workspaces`, with `pruned_total` and the log line) only after the new workspace saved cleanly. The unused `_oldest_workspace` helper was removed, and the module docstring describes the all-or-nothing rule. New guard checks (in-process `JSpaceStore` unit checks, guard suite 62/62 at fix pass 9): `jspace_prune_locked_file_409` and `jspace_prune_locked_file_restores_all` (two idle files, cap 1, the second victim is open: 409, both files unchanged, `.trash` empty), `jspace_prune_vanished_file_no_409` (oldest file deleted after the listing, 300 s grace: no 409, the other victim is pruned) and `jspace_prune_failed_save_restores` (save raises `OSError`: both idle victims are back). The guard suite also covers the drain, `SystemExit` fail copies, unique `.fail` names, the failure summary label and plain-text `.txt` logs; see [[Phase 9 - Log]] section 28 and `GamePlan\23-fix-pass9.md`.

## Fix pass 10 (2026-12-21): truthful trash errors and unlink logging

No model was loaded. If a `.trash` restore itself fails (for example the original path cannot be written back), `jspace_open` no longer says "nothing was pruned": the 409 names the stranded workspace ids that stay in the trash folder, and a failed save whose restore fails raises an error that names them too. A missing or blocked `.trash` folder (for example a file with that name) is named in the 409 instead of "workspace None". An unlink failure after a clean save is logged (`trash unlink failed ...`) and listed in `trash_left` in the reply. New guard unit checks: `jspace_prune_restore_failure_named`, `jspace_prune_unlink_failure_logged` and `jspace_prune_trash_mkdir_message`. Rejected 403/413/415 replies send `Connection: close`, accepted `Transfer-Encoding: chunked` POST bodies are decoded under the 2 MB cap, and the manual check uses the shared `sg.pick_free_port` (the probe/start window rule is written once in `sg.test_port_base`). Guard suite 74/74 at fix pass 10. See [[Phase 9 - Log]] section 29.

## Fix pass 11 (2026-12-21): creation order from a `seq` counter (a stored counter that only goes up; it breaks timestamp ties)

No model was loaded. Two workspaces created in the same second had the same timestamp text, and their file times can also match, so `_sorted_workspaces` broke the tie by the random hex suffix of the id. The oldest workspace could then change from one call to the next, and `jspace_requested_*` failed 22 of 150 times in an old-order probe (`logs\round11-b-jspace-tie.json`). Each new record now stores a monotonic `seq` counter (monotonic means it only goes up; the counter is the tie-breaker when two records share a timestamp); on service start the counter is restored from the highest `seq` already on disk and from a saved `.seq_counter` file, so it stays monotonic after a restart and after the newest workspace is removed. `_sorted_workspaces` and `list_workspaces` sort by `(updated_at, seq)` with the old fields as later tie-breakers, and old records without `seq` sort as -1. The guard check `jspace_tie_order_uses_seq` keeps asserting real creation order. Proof in `logs\fix-pass11-jspace-300-pairs.json`: 300 back-to-back open pairs, 299 pairs share one created second and 30 share the exact file time, with 0 seq failures and 0 order failures. The workspace id text keeps its random suffix; only the order uses `seq`. See [[Phase 9 - Log]] section 30.

## Fix pass 12 (2026-12-22): persisted seq, trash decision and request deadline

No model was loaded. The `seq` counter is now saved in `.seq_counter` under the J-Space data folder with an atomic replace, so a restart cannot reuse a value after the newest workspace file is removed; the guard check `jspace_seq_persists_across_restart_and_delete` proves seq 4 follows 1, 2, 3 (with the newest removed) and keeps order. Decision on `.trash`: a file left there by a hard process kill is not swept at startup, because it is the only remaining copy of a workspace moved during a failed prune; it stays for manual recovery (a space leak only, no data loss). The shared request guard adds a whole-request deadline (headers plus body) checked on every read, rejects chunk sizes that are not plain hex digits (for example `+1F` and `0x1F`), and gives a bad or negative `Content-Length` HTTP 400 with `Connection: close` and the bounded linger (keep the connection briefly open and discard leftover bytes so the client can read the reply). A second Ctrl+C while a guarded failure is written no longer loses the `.fail` copy. See [[Phase 9 - Log]] section 31 and `GamePlan\29-fix-pass12.md`.

## Related notes

- [[Phase 6 - Log]]
- [[Phase 6 - J-Space and Tools]]
- [[Phase 7 - Log]]
- [[Phase 7 - Graph and Graph RAG]]
- [[Phase 8 - Log]]
- [[Phase 9 - Log]]
- [[Trainer Website]]
- [[Memory Overview]]
- [[Phase 5 - Log]]
- [[Graph and Graph RAG]]
- [[Server and Ports]]
- [[Benchmarks]]
- [[Fresh Project - Stack]]
- [[Words List]]
- [[J-Space Tools and Workspace Format]]
- [[J-Space Retention and Pruning]]
- [[Words - Memory, J-Space and Graph]]
## Fix pass 16 (2026-12-22, no GPU): definitions and licence scan

No code change in J-Space. The heading above now defines `seq` at its first use (`seq` is a stored counter that only goes up; it breaks timestamp ties). The vault strict control scan now covers all 12 files under `LICENSES\`, including the 7 model-licence files under `LICENSES\models\`, and the live public-file count is 261. Details: [[Phase 9 - Log]] section 35 and `GamePlan\37-fix-pass16.md`.

- [[Index]]
- [[J-Space Tools and Workspace Format]]
- [[J-Space Retention and Pruning]]
- [[J-Space Tests and Proofs]]

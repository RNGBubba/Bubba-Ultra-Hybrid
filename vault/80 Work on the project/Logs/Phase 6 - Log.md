# Phase 6 - Log

Status: done (2026-12-18 vault date; machine log times 10:09–10:20). Phase 6 of GamePlan draft 4: J-Space.
Folder: `80 Work on the project\Logs\`. Phase note: [[Phase 6 - J-Space and Tools]]. Concept note: [[J-Space]].

## 1. What the plan asked and what happened

The plan (`<project folder>\GamePlan\01-gameplan.md` §7 Phase 6) says: J-Space runs as a tool service; workspaces saved on the local drive; tools attached by the chosen way (§5). Test that proves it: a multi-step task uses J-Space with a few simple tools; the saved workspace is read back; 4B answers from it; record the attach way and the tool-call count; test with thinking on and prompt cache on/off.

Order followed:

1. **Backup** (2026-12-18 10:09:46 machine clock): `backups\slot1\2026-12-18\` reused as the oldest slot per `backups\README.md`; holds the pre-Phase-6 vault (36 files), the pre-Phase-6 `config\` folder (17 files, including all Phase 3–5 snapshots) and `backups-README.md`; 572 KB; vault and config copies matched live, README SHA-256 matched `e1d89efc…`; log `logs\phase6-backup.txt`. No restore was needed.
2. **Build** (10:10–10:13): `config\jspace.json`, `scripts\jspace_service.py`, generator validation in `scripts\phase3_slot_config.py`, router wiring in `scripts\router.py`, regenerated `config\llama-swap.yaml` (valid 7 models, 0 peers), helpers and tests `scripts\phase6_common.py`, `phase6_smoke.py`, `phase6_matrix.py`, `phase6_recall.py`, `phase6_modes.py`, `phase6_clean_stop.py`.
3. **Smoke** (10:13:27–10:13:29): temporary data dir; PASS on first run.
4. **Quick matrix** (10:14:01–10:14:47): one run; PASS.
5. **Full matrix** (10:15:02–10:17:05): 4 variants × 3 runs; 12/12 PASS.
6. **Memory-recall regression + Mode A budget** (10:17:24–10:17:59): 18/18 top-1, 4B tool path PASS, live DB unchanged.
7. **Mode A–D budget checks** (10:18:36–10:19:32): all four modes PASS.
8. **Clean stop and vault update** (10:19:50 onward; clean stop rerun 10:31:21 after the audit cleanup).

## 2. What was built

- **`config\jspace.json`** (new): service block (name `bubba-jspace`, host `127.0.0.1`, **port 8087**, data dir `<project folder>\jspace`, `ram_limit_gb` 19.2, `max_workspaces` 200, `max_steps_per_workspace` 200, `max_text_chars` 8000, `request_timeout_s` 30, service log `logs\phase6-jspace-service.log`, request log `logs\phase6-jspace-requests.jsonl`) and the four tools `jspace_open`, `jspace_write_step`, `jspace_read`, `jspace_list`. No model weights.
- **`scripts\jspace_service.py`** (new, 21,613 bytes): Python standard-library HTTP service on `127.0.0.1:8087`. One JSON workspace file per named workspace under `<project folder>\jspace\`; write to temp file in the same folder then `os.replace` (atomic); workspace id regex prevents path escape; lock around store changes; caps on workspaces, steps and text. Endpoints: `GET /health`, `GET /tools` (`/v1/tools`), `GET /stats` (`/jspace/stats`), `GET /` (`/docs`), `POST /tools/jspace_open|jspace_write_step|jspace_read|jspace_list` with aliases `/jspace/...` and `/open`, `/step`, `/read`, `/list`, `POST /admin/shutdown`. Request log in JSONL; service log file. It starts no child process and uses no GPU.
- **`scripts\phase3_slot_config.py`** (extended): `--jspace-config`, `load_jspace()` validation (loopback, no port collision with 8080–8086, data paths inside the project folder, required tools), J-Space summary object (`models_added: 0`), J-Space line in the generated `config\llama-swap.yaml` header. Regenerated config valid: `config is valid: 7 model(s), 0 peer(s)` (`logs\phase6-config-gen.txt`).
- **`scripts\router.py`** (extended): `load_jspace_service()`; every decision includes `jspace_service`; rule 3 sets top-level `address` and `available: true` to `http://127.0.0.1:8087` when `flags.jspace_tool` is true, and to `http://127.0.0.1:8084` for `flags.memory_tool`.
- **`scripts\phase6_common.py`**: service start/stop handle, GPU/RAM sampler, `get_tools`, client-side `run_tool_chat` loop (records rounds, tool calls, `cache_n`, reasoning chars, peaks), `llm_turn`, `stop_everything`.
- **`scripts\phase6_smoke.py`**, **`phase6_matrix.py`**, **`phase6_recall.py`**, **`phase6_modes.py`**, **`phase6_clean_stop.py`**: test and check scripts.
- **Data:** `<project folder>\jspace\` holds 28 small workspace JSON files from the tests (16,910 bytes total), kept as evidence. The live `<project folder>\memory\memory.db` was not changed.

## 3. Test results

### 3.1 Smoke — PASS

`logs\phase6-smoke.txt` / `.json`: temporary config and data dir `<project folder>\jspace\_smoke` (removed after). Health OK, tools list names correct, open 0.002 s (workspace `smoke-plan`), two writes HTTP 200, read returned both steps, list count 1, missing workspace 404, stats 1 workspace / 2 steps / 429 bytes, saved file existed, shutdown HTTP 200 exit 0. GPU 472 MiB (idle level), RAM 6.56–6.58 GB. Rerun after the audit cleanup: still PASS.

### 3.2 Router (real slot, Mode A) — PASS

| Tag | Rule | Mode | Address | Available | Targets | Slot label | Time |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `r03` | 3 | A | `http://127.0.0.1:8084` | true | `[bubba-4b, bubba-slot]` | chat | 2026-12-18 10:15:13 |
| `p6-jspace` | 3 | A | `http://127.0.0.1:8087` | true | `[bubba-4b, bubba-slot]` | chat | 2026-12-18 10:15:13 |

Both decisions carry `memory_service` and `jspace_service` objects with address and `available: true`. Decisions appended to `logs\router-decisions.jsonl`; full JSON in `logs\phase6-router.txt`. Router checks all six true.

### 3.3 Multi-step J-Space matrix (Mode A, real `bubba-4b`, client-side tools) — 12/12 PASS

`logs\phase6-matrix.txt` / `.json`; server log `logs\phase6-swap-mode-a.log`; service log `logs\phase6-jspace-service.log`; request log `logs\phase6-jspace-requests.jsonl`.

- Task: choose the smallest room for 24 from Oak Room (30) and Pine Room (18), compute 3 × 12 seats, save each step to J-Space, read the workspace back and answer; then a **fresh session** read the same workspace id and answered from it.
- **Attach way:** client-side tools over `/v1/chat/completions` through llama-swap (8080), service at `127.0.0.1:8087`. Thinking flag via `chat_template_kwargs.enable_thinking`; cache via `cache_prompt`.
- Matrix: 4 variants × 3 runs, all kept.

| Variant | Pass | Write calls (runs 1/2/3) | Read-back calls | Rounds write+read | Wall write s (mean) | Wall read-back s (mean) | Reasoning chars write | Write `cache_n` max | Cache reused |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| off / cache off | 3/3 | 5, 7, 5 | 1, 1, 1 | 8, 10, 8 | 6.02, 8.76, 5.90 (6.89) | 1.31, 1.34, 1.25 (1.30) | 0, 0, 0 | 0, 0, 0 | no |
| off / cache on | 3/3 | 5, 5, 5 | 1, 1, 1 | 8, 8, 8 | 3.40, 3.42, 3.33 (3.38) | 0.77, 0.76, 0.77 (0.77) | 0, 0, 0 | 1859, 1848, 1859 | yes |
| on / cache off | 3/3 | 5, 5, 5 | 1, 1, 1 | 8, 8, 8 | 9.49, 14.69, 9.58 (11.25) | 2.39, 2.25, 2.40 (2.35) | 1622, 4203, 1658 | 0, 0, 0 | no |
| on / cache on | 3/3 | 5, 5, 5 | 1, 1, 1 | 8, 8, 8 | 7.09, 7.22, 7.17 (7.16) | 1.86, 1.85, 1.75 (1.82) | 1679, 1651, 1666 | 1828, 1859, 1870 | yes |

- Every run: workspace saved on the local drive with 3 steps (off_off run 2 had 4; 7 write calls), saved text had "Oak" and "36", fresh read-back called `jspace_read` with the same id and answered "Oak" and "36". Example answers: "The Oak Room with 36 total seats."; "The final room is the Oak Room with 30 seats, and the total seats needed are 36." (30 is Oak's capacity, extra detail).
- Cache off: `cache_n = 0` every round (no reuse). Cache on: cache reused after round 1 in every run. Read-back `cache_n` 730–731 (off_on) and 674–677 (on_on only); 0 where cache is off (including on_off). `finish_reason` was only `tool_calls` or `stop`; no round hit `max_tokens=1024`.
- Fastest: thinking off + cache on (3.38 s write / 0.77 s read-back mean). Slowest: thinking on + cache off (11.25 s / 2.35 s; one 14.69 s write).

### 3.4 Memory-recall regression with J-Space live (Mode A) — PASS

`logs\phase6-recall.txt` / `.json`. Temporary copy of `memory.db` under `memory\_phase6_recall\` (removed); temporary memory config on 8084; J-Space on 8087 real config; Mode A through llama-swap.

- **Recall: 18/18 top-1, 18/18 top-3** (6 planted facts × 3 runs; device gpu, both memory children resident). Warm search 0.41–0.52 s wall; in-service total 280–389 ms (embed 8–41 ms, db+graph 5.5–7 ms, rerank 66–102 ms); first search 3.63 s wall (3502 ms in-service including child load).
- **J-Space cycles first:** 3 cycles × (open + 2 writes + read) = 0.047–0.052 s each, 2 steps, GPU 5750 MiB unchanged, RAM +0.01–0.02 GB. J-Space start 0.516 s.
- **4B memory tool regression:** one `memory_search` call, final "The launch code is cedar-42.", 2.63 s, pass true.
- **Combined add-on peak:** GPU 7748 MiB, RAM 13.88 GB (baseline 5750 MiB / 11.61 GB). Margins: 3502 MiB to 11250 mark, 5.32 GB to 19.2 GB.
- **Live DB unchanged:** SHA-256 before = after = `6356f90ec758a688c2517d890c98c5faeead7e5a677e60c8c5d04613f1451eac`, 434,176 bytes. Temp files removed. Cleanup: 0 llama processes, GPU 485 MiB.

### 3.5 Mode A–D budgets with J-Space and one memory search — all PASS

`logs\phase6-modes.txt` / `.json`; swap log `logs\phase6-swap-modes.log`. Each mode: baseline through llama-swap; start J-Space; 3 J-Space cycles; start temporary memory service, one **one-shot** memory search (budget probe, not a 3-run timing point) with J-Space live; stop memory service; record peaks.

| Mode | Load to ready (s) | Baseline GPU / RAM | J-Space delta GPU / RAM | Peak GPU | GPU margin mark / card | Peak RAM | RAM margin | Memory search (device, wall, notes) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 5.268 + 2.306 | 5730 MiB / 11.62 GB | 0 MiB / +0.02 GB | 7728 MiB | 3522 MiB / 4560 MiB free | 13.62 GB | 5.58 GB | gpu 3.563 s; embed 41, rerank 102 ms; top-1 |
| B | 6.638 + 4.277 | 10674 MiB / 15.62 GB | 0 MiB / +0.02 GB | 10859 MiB | 391 MiB / 1429 MiB free | 17.61 GB | 1.59 GB | cpu 7.317 s; embed 51, rerank 4412 ms; top-1 |
| C | 5.923 | 11321 MiB / 12.27 GB | 0 MiB / +0.01 GB | 11510 MiB | card total mark / 778 MiB free | 14.26 GB | 4.94 GB | cpu 7.956 s; embed 48, rerank 4352 ms; ephemeral, unloaded after; top-1 |
| D | 4.777 + 2.303 | 10143 MiB / 11.34 GB | 0 MiB / +0.03 GB | 10318 MiB | 932 MiB / 1970 MiB free | 13.35 GB | 5.85 GB | cpu 7.308 s; embed 49, rerank 4412 ms; top-1 |

- J-Space cycles: 4 HTTP 200 statuses each, 2 steps, 0.047–0.071 s per cycle in every mode. J-Space service start 0.513–0.524 s. Mode C memory pair unloaded after the request (after-search GPU 11322 MiB, RAM 12.31 GB).
- Cleanup after modes: 0 `llama-server`, 0 `llama-swap`, GPU 472 MiB, RAM 6.57 GB; live DB unchanged true; temp copy removed true.

### 3.6 Clean stop — PASS

`logs\phase6-clean-stop.txt` (rerun 2026-12-18 10:31:21 after the audit cleanup): 0 `llama-swap.exe`, 0 `llama-server.exe` (tasklist 0 lines each); no listeners on 8080–8087; `nvidia-smi` lists only desktop apps; GPU 471 MiB of 12288; RAM 6.57 GB of 31.94 GB; project drive 261G used / 1.6T free; other drive unchanged; backups 1845 KB (main 109, slot1 572, slot2 145, slot3 209, slot4 333, slot5 473 KB). `<project folder>\jspace\`: 28 JSON files, 16,910 bytes, no stray files. Memory DB 434,176 bytes, counts raw 8 / episodes 47 / facts 8 / chunks 8 / entities 14 / summaries 8 / graph_nodes 54 / graph_edges 95 / searches 39. Router r03 and p6-jspace decisions present with address and available true. Config gen valid 7 models, 0 peers.

## 4. FAILs, slow points, deviations

- **FAILs:** none. Smoke, router, matrix (12/12), recall (18/18 + tool), budgets (A–D) and clean stop all passed. No bug fix was needed after the first smoke run.
- **Slow points:** thinking on + cache off was the slowest matrix variant (11.25 s write / 2.35 s read-back mean; one 14.69 s write; 1600–4200 reasoning chars) vs 3.38 s / 0.77 s for thinking off + cache on. Prompt cache on cut thinking-on write time from 11.25 s to 7.16 s. CPU memory searches beside B/C/D took 7.3–8.0 s (mostly CPU rerank about 4.4 s; Phase 5 policy).
- **RAM anomaly:** in the 12-run matrix Mode A peak RAM climbed from 11.96 GB (first run) to 17.58 GB (last run), still under 19.2 GB by 1.62 GB. J-Space's own delta was 0.01–0.03 GB in the mode tests. The cause was not isolated (likely host-side growth of the long-lived model process or test client across 12 sequential tool chats); RAM returned to 6.54 GB after cleanup. Recorded for Phase 9 and long sessions.
- **Deviations:** port 8087 instead of 8084 (plan allows 8087+); file storage, no DB; recall regression and mode searches used a temp copy of the live DB; mode peak includes one one-shot memory search beside J-Space to show the combined add-on load (J-Space-only delta reported separately).
- **Cleanup after the audit:** corrected the read-back `cache_n` label above (on_off is cache off, `cache_n` 0); removed dead `_slug`/`_path` helpers from `scripts\jspace_service.py`; enforced `request_timeout_s` as the HTTP socket timeout; generator now requires/checks `max_text_chars` and positive limits; router service `available` is now config-based (`false` on missing/invalid config) and both tool flags (memory + J-Space) deterministically pick memory 8084 with a reason note. Rechecked: compile OK, generator valid 7 models, smoke PASS (`logs\phase6-smoke.txt` rerun), router cleanup checks in `logs\phase6-router-cleanup.txt` (`jspace_tool` → 8087 available true; both flags → 8084 memory wins; missing config → available false), clean stop rerun PASS.
- **Not measured:** model-driven J-Space tool chats in Modes B/C/D; full 261k prompt with J-Space; large workspace counts near the 200 limits; graph service (Phase 7).

## 5. What Phase 7 (Graph) needed (done — see [[Phase 7 - Log]])

- **Port/path:** memory owns 8084, J-Space owns 8087 → **8088 is free** for the graph service. Or reuse the memory DB graph tables (`graph_nodes`, `graph_edges`) and `graph_lookup` on 8084; decide first.
- **Pattern:** `config\graph.json` + generator validation in `scripts\phase3_slot_config.py` + `scripts\graph_service.py` + router service object beside `memory_service` / `jspace_service` (rule 3) + client-side tools + data on `<project folder>\graph\` + light RAM (no weights unless reusing the memory pair, which brings the Phase 5 policy limits: Mode B peak RAM 17.61 GB, Mode C 778 MiB GPU free).
- **Plan test:** add 3 linked notes, ask a two-hop question, answer shows the path, data on the local drive, record attach way and tool-call count.

## 6. What Phase 9 still needs (short list)

- Rerun all required benchmark rows and the bug pre-flight on the final build (4B 4k–256k plain/MTP; drafter slot 0.8B/2B; Ornith 4k–256k; memory pair 4k and CPU/RAM 256k) with date, build, quant, KV type, context, tok/s, VRAM, RAM; at least 3 runs per point, all kept.
- Rerun the J-Space matrix and the full router fixed suite with the final config.
- Memory gaps: full 261k prompt with the pair loaded; memory tool chats in Modes C/D; larger retrieval set.
- Missing speed rows: 4B short-chat/code-task/tool-call at 32k–256k; Ornith short-chat/code-task/tool-call; Ornith 256k MTP (does not fit); Mode D with MTP.
- Open floor decision for long context (plan §10) and the open 4B MTP trade-off; watch host RAM growth in long tool-chat runs.

## 7. Evidence files

- Backup: `logs\phase6-backup.txt`; `backups\slot1\2026-12-18\`.
- Config: `config\jspace.json`; `logs\phase6-config-gen.txt`; generated `config\llama-swap.yaml`.
- Smoke: `logs\phase6-smoke.txt` / `.json`; `logs\phase6-smoke-service.log` (temp data removed).
- Matrix: `logs\phase6-matrix.txt` / `.json`; quick run `logs\phase6-matrix-quick.txt` / `.json`; `logs\phase6-router.txt`; cleanup router check `logs\phase6-router-cleanup.txt` / `.json`; swap log `logs\phase6-swap-mode-a.log`; service stdout `logs\phase6-mode-a-service.stdout.log`.
- Recall: `logs\phase6-recall.txt` / `.json`; `logs\phase6-swap-recall.log`; service stdout `logs\phase6-recall-*-service.stdout.log`.
- Modes: `logs\phase6-modes.txt` / `.json`; `logs\phase6-swap-modes.log`; service stdout `logs\phase6-mode-*-jspace.stdout.log`, `logs\phase6-mode-*-memory.stdout.log`.
- J-Space logs: `logs\phase6-jspace-service.log`; `logs\phase6-jspace-requests.jsonl`.
- Clean stop: `logs\phase6-clean-stop.txt`.
- Saved workspaces: `<project folder>\jspace\*.json` (28 files).

## Links

- [[Phase 6 - J-Space and Tools]]
- [[J-Space]]
- [[Memory Overview]]
- [[Graph and Graph RAG]]
- [[Benchmarks]]
- [[Server and Ports]]
- [[Engine]]
- [[Phase 5 - Log]]
- [[Phase 5 - Memory Gate and Service]]
- [[Open Decision - 32k MTP Trade-off and Plan Fixes]]
- [[Fresh Project - Stack]]
- [[Words List]]
- [[Index]]

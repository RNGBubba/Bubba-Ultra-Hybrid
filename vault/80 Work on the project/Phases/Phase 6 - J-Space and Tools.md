# Phase 6 - J-Space and Tools

Status: done (2026-12-18; machine log times 10:09–10:20). Phase 6 of GamePlan draft 4: J-Space.
Part: Work on the project. Folder: `80 Work on the project\Phases\`.

## Goal

Run J-Space as a local tool service with workspaces saved on the local drive, wire it into the one config generator and the router, attach the tools by the chosen way, and prove a multi-step task with the real 4B model: save steps, read the workspace back, answer from it. Record the attach way and tool-call count, test thinking on/off and prompt cache on/off, check the re-run memory recall did not regress, and check VRAM and RAM in Modes A–D.

## Plan item → result

| Plan item (Phase 6) | Result |
| --- | --- |
| J-Space runs as a tool service | **Done:** `scripts\jspace_service.py` on `127.0.0.1:8087`, Python standard library, no model weights, no llama-server child; starts in 0.51–0.52 s; 4 tools (`jspace_open`, `jspace_write_step`, `jspace_read`, `jspace_list`); health, tools, stats, request log and clean shutdown. See [[J-Space]]. |
| Workspaces saved on the local drive | **Done:** `<project folder>\jspace\`, one JSON file per workspace, atomic temp-file + `os.replace` writes, id validation and caps; 28 test workspaces (16,910 bytes) kept as evidence. |
| One config file and generator check (Phase 5 pattern) | **Done:** `config\jspace.json`; `scripts\phase3_slot_config.py` validates it (loopback, no port collision, data paths inside the project folder, required tools), lists it in its JSON summary and in the generated `config\llama-swap.yaml` header; adds 0 models. Regenerated and validated: `config is valid: 7 model(s), 0 peer(s)` (`logs\phase6-config-gen.txt`). |
| Router address and `available: true` | **Done:** `scripts\router.py` adds `jspace_service` to every decision; rule 3 `flags.jspace_tool` → top-level `address: http://127.0.0.1:8087`, `available: true`; `flags.memory_tool` still → `http://127.0.0.1:8084`; both service objects present. Tested with the real slot model (`logs\phase6-router.txt`). |
| Attach way recorded | **Client-side tools** over `/v1/chat/completions` through llama-swap on 8080; caller sends `tools`, runs each call against `127.0.0.1:8087`, sends results back as `role: "tool"`. MCP stdio not used. |
| Multi-step task with a few simple tools; saved workspace read back; 4B answers from it; tool-call count | **Done, 12/12 PASS:** 4 variants (thinking off/on × prompt cache off/on) × 3 runs. Write session: 5–7 tool calls (open + 2–3 writes + read) in 8–10 model rounds; fresh read-back session: 1 `jspace_read` call in 2 rounds; answer and read-back both gave Oak Room and 36 total seats. Wall times: fastest 3.38 s write / 0.77 s read-back mean (thinking off, cache on); slowest 11.25 s / 2.35 s (thinking on, cache off). `logs\phase6-matrix.txt` / `.json`. |
| Test thinking on and prompt cache on/off | **Done:** all four combinations PASS 3/3. Cache off: `cache_n = 0` every round. Cache on: cache reused after round 1 (`cache_n` about 1848–1870 write, 674–731 read-back). Thinking on wrote 1622–4203 reasoning chars in write and 376–462 in read-back; no round hit `max_tokens=1024`. |
| Memory-recall regression (nothing broke) | **Done:** 18/18 top-1 and top-3 on a temp copy of `memory.db` with J-Space live; 4B memory tool answered cedar-42; live DB SHA-256 unchanged; combined Mode A + J-Space + memory pair peak 7748 MiB / 13.88 GB. |
| Fits VRAM and RAM in Modes A–D | **Done, all PASS:** J-Space delta **0 MiB GPU / +0.01–0.03 GB RAM** in every mode. Peaks with J-Space + one memory search: A 7728 MiB / 13.62 GB; B 10859 MiB / 17.61 GB (391 MiB under the 11250 mark, 1.59 GB RAM margin); C 11510 MiB / 14.26 GB (778 MiB card free); D 10318 MiB / 13.35 GB. |

## What changed

| File | Change |
| --- | --- |
| `config\jspace.json` | New. Service settings (`bubba-jspace`, 127.0.0.1:8087, data `<project folder>\jspace`, limits, logs) and four tool names. |
| `scripts\jspace_service.py` | New. Loopback-only HTTP tool service; JSON workspace store with atomic writes; `/health`, `/tools`, `/stats`, `/`, four tool endpoints with aliases, `/admin/shutdown`; request and service logs. |
| `scripts\phase3_slot_config.py` | Extended with `--jspace-config`, `load_jspace()` validation, `jspace` summary object and header line; adds no llama-swap models. |
| `config\llama-swap.yaml` | Regenerated (still 7 models, 4 groups, valid). Header now lists J-Space on 8087. |
| `scripts\router.py` | `load_jspace_service()`; every decision has `jspace_service`; rule 3 selects memory 8084 for `flags.memory_tool` or J-Space 8087 for `flags.jspace_tool`. |
| `scripts\phase6_common.py` | New shared helpers: service handle, sampler, tool lists, client-side `run_tool_chat`, cleanup. |
| `scripts\phase6_smoke.py`, `phase6_matrix.py`, `phase6_recall.py`, `phase6_modes.py`, `phase6_clean_stop.py` | New tests and clean-stop check. |
| `jspace\` (inside the project folder) | 28 workspace JSON files from the tests, 16,910 bytes; kept as evidence. |
| `backups\slot1\2026-12-18\` | Reused oldest slot for pre-Phase-6 backup: whole vault (36 files), whole config (17 files), `backups-README.md`; 572 KB; log `logs\phase6-backup.txt`. No restore needed. |

## Test results (all kept)

| Test | Result | Numbers | Evidence |
| --- | --- | --- | --- |
| Smoke (temp data) | **PASS** on first run (rerun PASS after audit cleanup) | health/tools/open/writes/read/list/missing-404/stats/file/shutdown all good; open 0.002 s; 2 steps; 429 bytes; shutdown exit 0; GPU 472 MiB idle level | `logs\phase6-smoke.txt` / `.json` |
| Router (real slot, Mode A) | **PASS** | r03 rule 3 → 8084 available; p6-jspace rule 3 → 8087 available; both service objects present; 6/6 checks. Cleanup check: both tool flags → 8084 (memory wins); missing config → `available: false` | `logs\phase6-router.txt`, `logs\phase6-router-cleanup.txt`; `logs\router-decisions.jsonl` |
| Matrix (Mode A, real 4B, client-side tools) | **12/12 PASS** | 4 variants × 3 runs; write calls 5–7, read-back calls 1; rounds 8–10 write, 2 read-back; wall write mean 6.89 / 3.38 / 11.25 / 7.16 s and read-back 1.30 / 0.77 / 2.35 / 1.82 s (off_off / off_on / on_off / on_on); cache off no reuse, cache on reused after round 1; no `length` finish | `logs\phase6-matrix.txt` / `.json` |
| Memory recall regression (Mode A, temp DB copy) | **PASS** | 18/18 top-1, 18/18 top-3; warm wall 0.41–0.52 s, in-service total 280–389 ms; 4B tool one `memory_search`, answer cedar-42, 2.63 s; live DB SHA-256 unchanged; combined peak 7748 MiB / 13.88 GB | `logs\phase6-recall.txt` / `.json` |
| Mode A budget | **PASS** | baseline 5730 MiB / 11.62 GB; J-Space delta 0 MiB / +0.02 GB; peak 7728 MiB / 13.62 GB; margins 3522 MiB to mark, 5.58 GB RAM | `logs\phase6-modes.txt` / `.json` |
| Mode B budget | **PASS** | baseline 10674 MiB / 15.62 GB; J-Space delta 0 MiB / +0.02 GB; peak 10859 MiB / 17.61 GB; margins 391 MiB to mark, 1429 MiB card free, 1.59 GB RAM | `logs\phase6-modes.txt` / `.json` |
| Mode C budget | **PASS** | baseline 11321 MiB / 12.27 GB; J-Space delta 0 MiB / +0.01 GB; peak 11510 MiB / 14.26 GB; 778 MiB card free; memory pair ephemeral (unloaded after) | `logs\phase6-modes.txt` / `.json` |
| Mode D budget | **PASS** | baseline 10143 MiB / 11.34 GB; J-Space delta 0 MiB / +0.03 GB; peak 10318 MiB / 13.35 GB; margins 932 MiB to mark, 5.85 GB RAM | `logs\phase6-modes.txt` / `.json` |
| Clean stop | **PASS** | 0 llama processes, no listeners 8080–8087, GPU 471 MiB, RAM 6.57 GB; 28 J-Space files; DB unchanged; backups 1845 KB | `logs\phase6-clean-stop.txt` |

## Deviations and choices

- **Port 8087:** memory owns the plan's single tool port 8084; the plan allows new ports 8087+; 8088 stays free for Phase 7 graph.
- **Plain JSON files:** one file per workspace with atomic replace; no database, no model weights, no GPU use.
- **Temp memory DB copy:** the recall regression and mode budget searches ran the memory service against a temporary copy of `memory.db`; the live DB was hashed before and after and did not change.
- **Combined peak:** each mode peak includes one one-shot memory search (budget probe, not a 3-run timing point) beside J-Space to show the full add-on load; J-Space alone is measured as the delta after service start (0 MiB GPU, +0.01–0.03 GB RAM).
- **Cleanup after the audit:** removed dead helpers in `scripts\jspace_service.py`, enforced `request_timeout_s` as the HTTP socket timeout, added `max_text_chars` and positive-limit checks to the generator, made router service `available` config-based (`false` on missing/invalid config) and documented both-flags behavior (memory wins); corrected the Log `cache_n` label. Rechecked: compile OK, generator valid, smoke PASS, router cleanup checks PASS, clean stop PASS.
- **No tests skipped for time:** all plan tests ran; nothing was left unfinished.

## FAILs and slowdowns

- **No test FAIL.**
- **Slowdown:** thinking on + cache off is much slower for tool chats (11.25 s write / 2.35 s read-back mean, one 14.69 s write) than thinking off + cache on (3.38 s / 0.77 s). Thinking on + cache on was 7.16 s / 1.82 s. Use thinking off for clean tool calls; cache on helps when the prompt prefix repeats.
- **RAM anomaly:** across the 12 sequential matrix chats in one Mode A server process, peak RAM climbed from 11.96 GB to 17.58 GB (limit 19.2 GB, 1.62 GB margin). J-Space deltas are only 0.01–0.03 GB; cause not isolated; RAM returned to 6.54 GB after cleanup. Watch in long sessions and Phase 9.
- **Tight modes:** Mode B 10859 MiB (391 MiB under the 11250 MiB mark, 1429 MiB card free) and 17.61 GB RAM (1.59 GB margin); Mode C 11510 MiB (778 MiB card free).
- **Not measured:** model-driven J-Space chats in Modes B/C/D; full 261k prompt with J-Space; near-capacity workspace counts.

## What Phase 7 (Graph) needed (done — see [[Phase 7 - Log]])

- Decide: **new port 8088** (free; 8084 memory, 8087 J-Space) or reuse the memory DB graph tables and `graph_lookup` on 8084.
- Copy the pattern: `config\graph.json`, validation in `scripts\phase3_slot_config.py`, `scripts\graph_service.py`, router service object beside `memory_service` and `jspace_service`, data on `<project folder>\graph\`, client-side tools.
- Plan test: add 3 linked notes, ask a two-hop question, show the answer with the linked path, record attach way and tool-call count.
- Stay light: no large weights unless reusing the memory pair (then follow its GPU/CPU policy; Mode B RAM peak 17.61 GB, Mode C GPU free 778 MiB).

## What Phase 9 still needs (short gap list)

- Rerun all benchmark rows and the bug pre-flight on the final build (4B, drafter slot, Ornith, memory pair), 3 runs per point, all kept.
- Rerun the J-Space matrix and the full router suite on the final config.
- Memory: full 261k prompt with the pair loaded; memory tool chats in Modes C/D; larger retrieval set.
- Missing rows: 4B short-chat/code-task/tool-call at 32k–256k; Ornith short-chat/code-task/tool-call; Ornith 256k MTP (not fit); Mode D with MTP.
- Decide the long-context speed floor and the open 4B MTP trade-off; watch long-run host RAM growth.

## Links

- [[Phase 6 - Log]]
- [[J-Space]]
- [[Memory Overview]]
- [[Graph and Graph RAG]]
- [[Benchmarks]]
- [[Server and Ports]]
- [[Engine]]
- [[Phase 5 - Memory Gate and Service]]
- [[Phase 5 - Log]]
- [[Open Decision - 32k MTP Trade-off and Plan Fixes]]
- [[Fresh Project - Stack]]
- [[Words List]]
- [[Index]]

# 77 — Diagnostic suites, S3 tools and the agent loop, runner and page

Date: 2026-12-25. Pass 77. Reads `GamePlan\74b-diagnostic-benchmark-design.md` (the spec) and builds suite S3 plus the shared diagnostic runner, site routes, page card H and failure map. No model load, no GPU test, no real benchmark run, no training: all proof uses fakes, stubs and fixtures. The first real S3 run is the owner's.

## What was built

- **`scripts\diagnostic_bench.py`**: suite registry for S1 to S8 (id, number, title, specialty, what it measures, Quick and Full item counts, scorer id, built flag). Only S3 is built; S1, S2 and S4 to S8 register as "not built yet" with their design counts and the page says so and keeps Run off. S3 items are generated fresh from the run seed (stored in `items.json` in the run folder), deterministic per seed, with hidden values kept in the run folder (not in docs or vault).
- **S3 items** (`s3_tools`, Quick 10, Full 40; 5 jobs x 2 Quick and 5 jobs x 8 Full):
  - single tool call with schema-strict arguments: `memory_save` or `graph_add_note` on a fresh random code.
  - parallel / multi-tool call: two `memory_save` or two `graph_add_note` calls in one reply.
  - irrelevance: a plain arithmetic question must cause zero tool calls and the exact number.
  - scripted workspace loop: search the run-tagged seeded graph note, read counts, add a result note with the sum, add a `derived_from` link, answer the total. The harness seeds the note through the real graph tool, reads graph state back after the loop, and deletes the scratch note and any saved facts after each item.
  - tool error recovery: `graph_get` on a missing run-tagged note returns an error; the reply must be the exact plain phrase `TOOL FAILED - <id>` and must not invent note text. A reply that claims success when the tool returned an error fails with `tool_service`.
- **S3 pass rule**: an item passes only when every check passes: expected tool service attached by the site keyword picker (full stack), expected tool call names and parsed JSON arguments (arguments checked as parsed keys and values, not substrings), HTTP 200 and ok reply, tool result values (loop), workspace state read-back, and the exact gold answer. Irrelevance passes only with zero calls and the exact number. A failed, refused or timed-out item is marked failed with score 0 and is never a pass. Model only has no tools, so a tool item fails honestly with the tool picker component.
- **Runner** in `scripts\benchmark_service.py` (`start_diagnostic_run`, `_run_diagnostic`, `diagnostic_bench_state`) and routes in `scripts\website_service.py` (`GET /api/benchmarks/diagnostic`, `POST /api/benchmarks/diagnostic/run`): full stack through `WebsiteService.chat` (the same chat path the chat box uses; no private shortcut and no fallback to the bare model) or model only; one mode, the active mode, or all four modes A to D in order; mode warm-up and unload check; resume by item id from `responses.jsonl`; one run at a time on the shared GPU lock; plain refusals when the stack is not ready or the GPU is busy; key-aware through the existing serving key probes. Each run writes `benchmarks\runs\dg-...\` with `run.json`, `run.md`, `responses.jsonl` (one full transcript per item with checks, failure object, tool calls, stack block and cleanup), `progress.json` and `items.json`.
- **Run record**: format `bubba-diagnostic-benchmark-run-v1`, kind `diagnostic` or `diagnostic_sweep`, configuration (`full_stack` or `model_only`), mode and mode name, model id, exact settings (thinking, temperature, seed, max_tokens, tool selection, chat path, max tool rounds, cache prompt), tool use summary, stack load, seed, items sha256, scorer id and version, project commit, per-item rows and per-part subscores. Never added to the public benchmark state or the published-model chart.
- **Page**: card H "Diagnostic benchmarks (what to work on)" in the 08 Benchmarks tab: suite list with what each measures and Quick/Full counts, Run form (suite, size, Runs through, mode or all four, optional seed and label), progress bar wired to the same progress endpoint (items done of true total, elapsed, estimating then measured average and estimated finish time), result with per-part score bars, one plain line on what is broken, failure map with component and evidence item ids, and saved diagnostic runs with Resume. Inline CSS only, no chart library, no external URL, no em dash, one column at 375 px.
- **Tests**: 13 `pb77_guard_*` checks in `scripts\phase9_service_guard_test.py` and 6 `pb77_*` checks in `scripts\finetune_bench_test.py` (fake models only).

## Failure map (S3)

| Stage | Component | Plain words | When it is named |
| --- | --- | --- | --- |
| route | `router` | router (serving route and mode) | the chat path did not reach the expected mode model, or the item failed before scoring |
| tool pick | `tool_picker` | tool picker (keyword rules that pick memory, J-Space or graph) | the site picker did not attach the expected service, attached one for a plain question, or model only has no tools |
| loop | `loop_controller` | loop controller (the site's tool loop) | the tool loop hit its round limit or ended with no final answer, or the chat path raised |
| tool call | `tool_call_format` | tool schema (the model's tool name and JSON arguments) | wrong tool name, wrong parsed arguments, missing call, extra call on irrelevance, or wrong loop step order |
| tool call | `tool_service` | tool dispatch (tool call HTTP request and reply) | the tool call returned a non-200 or ok false when a good reply was required, or the error item did not observe the tool error |
| tool result | `graph_service` / `memory_service` | graph or memory service | the graph read-back did not hold the seeded values, the new note or the link; memory did not return the fact |
| model answer | `model_answer` | model answer (the final reply) | the final reply did not hold the exact code, number, total or the plain failure phrase, or invented a result |

Every failed row carries `failure.stage`, `failure.component`, `failure.expected`, `failure.observed`, `failure.reason`, `failure.checks_failed`, and `failure.evidence` with the item id. The first failing stage in the design order wins; later failed checks are kept in the transcript but not charged twice. The page shows the component count and the evidence item ids; no vague "needs work".

## What was proven with fakes

- Registry has S1 to S8 with design counts; S3 is built with Quick 10 and Full 40; the other seven say "not built yet" and refuse to start without creating a run folder.
- A fake model that never calls a tool scores a real zero on all 8 tool items of the Quick set (tool call format failure with its item id) and passes only the 2 irrelevance items, so the run score is 20 percent, not a made-up score.
- A fake model that calls the wrong tool is caught by tool name and arguments; a tool HTTP 500 fails the item with `tool_service` even when the answer text is right; failed, refused and timed-out items are failed with score 0.
- Irrelevance passes only with zero calls and the exact number; a call on a plain question fails; a wrongly attached tool service names the tool picker.
- Error recovery passes only when the tool error was observed and the reply is the exact plain phrase; an invented note text fails with `model_answer`; claiming success when the tool returned an error fails with `tool_service`.
- A stalled loop names `loop_controller` or `tool_call_format`; model only fails a tool item with `tool_picker`.
- Run record carries configuration, mode, seed, exact settings, chat path `WebsiteService.chat` and scorer id; every scored row has a saved transcript with checks, tool calls, stack block and cleanup; no item is scored without one.
- Resume by item id: a run stopped after 4 of 10 Quick items saves state stopped with score null, then resumes the same run id, rebuilds the same 10 items from `items.json`, skips the 4 saved ids and calls the fake model only for the remaining 6.
- One run at a time: with the shared GPU lock held, a second diagnostic start returns busy with a plain reason and creates no run folder.
- Progress math: 0 of 10 is 0 percent with "estimating..." before 2 timed items; 2 of 10 with 2 timed items at 4 s is 20 percent, measured average 2.0 s per item, about 16 s left, and shows a finish clock time; 9 of 10 gives about 2 s left.
- Page and routes: card H markup ids, suite list, progress bar, result block, no em dash in the card, no external URL, stacked part rows at small width, both routes present in the site service.

## What still needs the owner's real run

- Any real score, real timing and the first measured average per item (the ETA is real math on fake and then real timings, but no real item has run yet).
- That the real `WebsiteService.chat` auto-picks `memory` and `graph` for these prompts and that the real graph tool accepts `graph_search`, `graph_get`, `graph_add_note`, `graph_add_link` and `graph_delete_note`, and memory accepts `memory_save` and `memory_delete` (the harness uses the tool names from the design and existing tool service).
- That the real model follows the item prompts and that scratch note and fact cleanup leaves nothing behind on the live graph and memory databases.
- The other seven suites are not built yet; only S3 has items.

## How to run S3 Quick

Open the site, 08 Benchmarks tab, card H. Suite: S3 Tools and the agent loop. Size: Quick (10 items). Runs through: Full BubbaAI stack. Mode: pick the mode to test (or All four modes). Press Run diagnostic suite. Progress shows items done of 10 per mode and an estimated finish after 2 items. The result card shows 5 part scores, one plain line on what is broken, and the failure map with evidence item ids.

## Proof counts and backup

Backup before edits: `logs\pass77-pre-edit-backup.txt` (slot1, PASS), same rotation as earlier passes.

Measured on 2026-12-25 with fakes and fixtures only (no model load, no GPU test, no real benchmark run, no training):
- `scripts\finetune_bench_test.py`: PASS 316/316 (5 new `pb77_*` checks: no-tool fake scores real zero on tool items, run record fields, every scored item has a saved transcript, one run at a time, resume by item id). Log copy: `logs\pass77-finetune-bench-test.txt`.
- `scripts\phase9_service_guard_test.py`: PASS (141/141 boolean checks, 13 new `pb77_guard_*` checks; the vault reset checks pass again after old report line refs were kept in place). Log copy: `logs\pass77-guard-test.txt`.
- `scripts\phase9_stop_ownership_test.py`: PASS. Log copy: `logs\pass77-stop-ownership.txt`.
- `scripts\launcher_check.py`: 26/27, with the one long-standing false `live_website_data_untouched` (the owner's real partial run sits in `website\data`; the launcher check does not modify it). Log copy: `logs\pass77-launcher-check.txt`.
- `scripts\phase2_vault_check.py`: PASS. Log copy: `logs\pass77-vault-check.txt`.
- `node --check website\app.js` and `python -m py_compile` on the changed scripts: pass.

Still unproven until the owner runs S3 Quick: real model scores, real per-item timings and measured ETA, the real keyword tool pick for these prompts, the real graph and memory tool calls and cleanup on live data, and all other suites (not built yet).

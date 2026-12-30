# Memory Overview

Status: **written in Phase 5 (2026-12-18)**; unchanged in Phase 6 and Phase 7; **rerun in Phase 9 Part 2A (2026-12-20)**. The memory service runs on `127.0.0.1:8084`, serves six linked tiers, a unified graph and Graph RAG, and passed the pair gate, the recall test, the 4B and Ornith memory tool paths, the 256k budget test and the on-demand Mode C test. Phase 7 (Graph) built a **separate** graph service on 8088 and left this service and `memory.db` untouched; recall with graph + J-Space live stayed 18/18 top-1. **Phase 9 Part 2A** reran the memory tests on the final build (final config unchanged): recall 18/18 top-1 with J-Space + graph live, full 261k prompt with the pair loaded in Mode D, 120-fact large set, memory tool chats in Mode C and Mode D, sequential CPU branch on 9 facts — all PASS; live DB unchanged. Details: [[Phase 5 - Log]], [[Phase 5 - Memory Gate and Service]], [[Phase 7 - Log]], [[Phase 9 - Log]], [[Benchmarks]].
Part: Memory. Folder: `30 Memory\`.

## What memory is

**Memory** is a local tool service. It stores facts as text, keeps a graph of links between them, and finds text again with two small models: an **embedding model** (turns text into number lists) and a **reranker** (puts found text in order of relevance). The model itself does not keep memory between sessions; it calls the memory service with **tools** (named functions the caller runs for the model). See [[Embedding and Reranker]] and [[Six Linked Tiers]].

The memory system is new in this build; the old project is not used. It adds no large model weights. It uses RAM, disk space inside the project folder and the two 0.6B memory models.

## What was built in Phase 5

| Part | Where | What it does |
| --- | --- | --- |
| Settings | `<project folder>\config\memory.json` | Service host, port 8084, data dir, RAM/VRAM limits, retrieval settings, model paths/flags for embed (port 8085) and rerank (port 8086). |
| Generator | `scripts/phase3_slot_config.py` (extended) | One generator for all config. It checks `config/memory.json` (files, ports, flags), keeps the memory models OUT of the llama-swap groups, lists them in the generated `config\llama-swap.yaml` header and validates: `config is valid: 7 model(s), 0 peer(s)`. |
| Service | `scripts/memory_service.py` | HTTP service on `127.0.0.1:8084`. SQLite database `<project folder>\memory\memory.db`. Starts and stops the two memory model servers itself on ports 8085 (embed) and 8086 (rerank). |
| Router | `scripts/router.py` (extended) | Reads `config/memory.json`. Rules 3 (memory/J-Space/graph tool request) and 6 (hard reasoning, default 4B) now return `address: "http://127.0.0.1:8084"` and `available: true`; every decision carries a `memory_service` object. |
| Tests | `scripts/phase5_memory_tests.py`, `scripts/phase5_smoke.py`, `scripts/phase5_clean_stop.py` | Recall, router rules 3/6, Mode A + GPU pair, Mode B Ornith tool path, Mode D 256k budget, Mode C on-demand pair, clean stop. Evidence in `logs\phase5-*.txt` / `.json`. |

## Service endpoints (port 8084)

| Path | Tool / action | Input (JSON) |
| --- | --- | --- |
| `GET /health` | health check | — |
| `GET /tools` | the cloud API vendor function schemas for 6 tools | — |
| `GET /stats` | six-tier counts, graph counts, loaded child servers, load history | — |
| `POST /tools/memory_save` | save text + facts + entities/triples, embed, link graph, summarise session | `{"text", "facts"?, "session"?, "source"?, "entities"?, "triples"?}` |
| `POST /tools/memory_search` | vector search → graph expansion → rerank | `{"query", "k"?, "session"?}` |
| `POST /tools/memory_get` | read one fact with links and entities | `{"fact_id"}` |
| `POST /tools/memory_update` | replace one fact's text (and tags when given) and re-embed it; added in fix pass 1 | `{"fact_id", "text", "tags"?}` |
| `POST /tools/memory_delete` | delete one fact and its links; added in fix pass 1 | `{"fact_id"}` |
| `POST /tools/graph_lookup` | follow graph links from an entity, up to N hops | `{"entity", "hops"?}` |
| `POST /admin/unload` | stop both child model servers | `{}` |
| `POST /admin/shutdown` | stop child servers and the service | `{}` |

Aliases `/memory/save`, `/memory/search`, `/memory/get`, `/graph/lookup`, `/save`, `/search` also work. `GET /` lists them.

## Load policy (how the pair picks GPU or CPU/RAM)

The plan gate showed the pair fits on the GPU beside Mode A but NOT beside Mode B or Mode C. So the service chooses for each request from live free VRAM and used RAM (`config/memory.json`):

1. **GPU** when the free VRAM is at least `gpu_min_free_mib` (2400 MiB) and no ephemeral mode is running. Both child servers load on CUDA (`--n-gpu-layers 99`). This is Mode A: pair loaded 7690 MiB whole GPU (baseline Mode A 5688 MiB; +2002 MiB) and RAM 13.69 GB.
2. **CPU/RAM, both resident** when VRAM is tight (free < 2400 MiB: Mode D 2131 free, Mode B 1655 free, Mode C 944 free) and used RAM + 2.4 GB reserve ≤ 19.2 GB − 0.3 GB safety. Child servers start with `--device none --n-gpu-layers 0`. This happened in Mode D (RAM 13.32 GB in searches, 13.40 GB after all), Mode B today (baseline 15.73 GB; peak 18.00 GB) and Mode C.
3. **CPU/RAM, one at a time** when even that would not fit (for example Mode B on a high-RAM day such as Phase 4's 17.60 GB baseline): embed runs, stops, then rerank runs, stops, after each request.
4. **Ephemeral beside Mode C:** `ephemeral_modes: ["bubba-9b-long"]`. When llama-swap runs Mode C, the service always unloads both child servers after every request, so the pair is never kept resident there (RAM 14.30 GB peak, pair gone after each request).
5. **Monitor thread** (poll 0.5 s): while a GPU-loaded child server exists, it unloads it if a tight mode starts (Mode B/C/D) or free VRAM drops. Idle unload after 120 s.

The policy values are live decisions, not fixed modes: in Mode B, the save call unloaded the pair (RAM was tight at that second) and the next search kept both (RAM had room). Both stayed under the 19.2 GB RAM limit.

## Test results at a glance (2026-12-18)

| Test | Result | Key numbers | Evidence |
| --- | --- | --- | --- |
| Pair gate, 4k (ctx 4096, q8_0 KV, `-fa on`, 3 runs each) | **PASS for Mode A** | GPU pair +1950 MiB (2623 vs 673), +2.06 GB RAM; CPU pair +2.03 GB RAM after load (peak 10.57) and 186 MiB GPU total runtime overhead | `logs\phase5-pair-bench.txt` / `.json` |
| Recall before tuning: 6 planted facts, 6 queries × 3 runs | **PASS 18/18 top-1**, 18/18 in top-3 | 6 tiers filled; graph 44 nodes / 81 edges; GPU search 1.2–2.6 s wall (first loads the pair) | `logs\phase5-recall.txt` / `.json` |
| Router rules 3 and 6 (real slot model) | **PASS** | r03 rule 3, x02 rule 6; address `http://127.0.0.1:8084`; `available: true`; labels chat / hard_reasoning | `logs\phase5-mode-a.txt`; `logs\router-decisions.jsonl` |
| Mode A + GPU pair + 4B tool path | **PASS** | pair 7690 MiB whole GPU, RAM 13.69 GB; 9/9 searches top-1; 4B saved `maple-77` and a new session searched and answered it (1.56 s + 1.75 s) | `logs\phase5-mode-a.txt` / `.json` |
| Mode B (Ornith) tool path, CPU/RAM policy | **PASS** | peak GPU 10910 MiB, peak RAM 18.00 GB; Ornith saved `birch-31` and a new session searched and answered it (3.12 s + 9.44 s); CPU rerank 4.0–4.3 s | `logs\phase5-mode-b.txt` / `.json` |
| Mode D (256k) + CPU/RAM pair budget | **PASS** | GPU peak 10337 MiB ≤ 11250 mark; RAM 13.32 GB in searches, 13.40 GB after all (≤ 19.2); 5/5 searches top-1; pair stayed loaded; short chat on 256k model 0.345 s | `logs\phase5-mode-d.txt` / `.json` |
| Sequential CPU branch (forced with low RAM limit) | **PASS** | device cpu, keep_both False; save and 3 searches loaded embed alone then rerank alone, unloaded after each; 3/3 top-1; rerank 0.42–0.43 s (1 candidate); wall 4.17–4.56 s | `logs\phase5-seq-cpu.txt` / `.json` |
| Mode C + on-demand pair (not resident) | **PASS** | pair unloaded after every search; peak GPU 11526 MiB, RAM 14.30 GB; 3/3 searches top-1; swap from Mode A + GPU pair unloaded the pair before Ornith finished loading | `logs\phase5-mode-c.txt` / `.json` |
| Clean stop | **PASS** | 0 `llama-swap`, 0 `llama-server`; ports 8080–8086 free; GPU 486 MiB; RAM 6.6 GB; DB 434,176 bytes on the local drive | `logs\phase5-clean-stop.txt` |

Full speed rows and VRAM/RAM deltas are in [[Benchmarks]] and [[Embedding and Reranker]].

## Phase 9 Part 2A rerun (2026-12-20, final build)

All six sections used a temporary copy of `memory.db` (removed after); the live DB stayed 434,176 bytes, sha256 `6356f90e…` (8 facts). Final config unchanged. Full tables: [[Benchmarks]] (Phase 9 Part 2A) and [[Phase 9 - Log]] section 11.

| Test | Result | Key numbers |
| --- | --- | --- |
| Recall 18/18 with J-Space (8087) + graph (8088) live, Mode A, GPU pair | **PASS** | 18/18 top-1 and top-3; graph 3/3 cycles, J-Space 3/3 cycles; graph live after recall; first search 9.881 s (cold GPU child load 4.295 / 4.610 s), warm 0.381–0.680 s (mean 0.458); embed 8–52 ms, rerank 65–163 ms, DB+graph 5.5–6.6 ms; peak 7512 MiB / 10.91 GB (baseline 5513 / 8.83) |
| 261k prompt with the memory pair loaded (Mode D) | **PASS** | 261,085 template tokens (261,087 usage), 128 output tokens, HTTP 200; wall 251.581 s; 20.72 tok/s output, 1065.41 tok/s prompt; pair on CPU (keep_both); pre-search 7.002 s top-1, post-search 7.038 s top-1 after reload; peak 10118 MiB / 10.77 GB (baseline 9927 / 8.51); the 120 s idle monitor unloaded the CPU pair at 15:48:45 during the prompt |
| Larger retrieval set, 120 facts (8 live + 112 distractors, 8 families × 14) | **PASS** | 112/112 saves OK (75.25 s total); 18/18 top-1, 18/18 top-3; warm 0.800–1.396 s (mean 0.962; first 3.257 s); DB+graph 91.13–97.63 ms (about 16× the 8-fact value); rerank 90–299 ms; candidates 12/22; peak 2269 MiB / 5.90 GB |
| Memory tool chat, Mode C (`bubba-9b-long`, CPU pair ephemeral) | **PASS** | Saved `coral-58` in session A (save tool 1.832 s, session 4.53 s) and recalled it in session B (search tool 8.498 s, rerank 3945 ms, session 11.86 s); pair unloaded after every memory call; peak 11299 MiB / 11.77 GB |
| Memory tool chat, Mode D (`bubba-4b-256k` + slot, CPU pair resident) | **PASS** | Saved `fjord-64` (save tool 1.653 s, session 3.23 s) and recalled it (search tool 6.338 s, rerank 4639 ms, session 8.19 s); policy cpu, keep_both true, ephemeral false — free VRAM 2361 MiB < 2400 MiB threshold, so the pair stays on CPU (not GPU); peak 10118 MiB / 10.89 GB |
| Sequential CPU branch on the full 9-fact set (forced temp config) | **PASS** | Save 2.285 s; 18/18 top-1 and top-3; extra 9th fact top-1 (7.854 s); one child at a time (embed then rerank, unloaded after each request); wall 7.207–8.754 s (mean 7.833); rerank 3767–4907 ms; child startup 0.96–1.07 s each; peak 362 MiB / 4.98 GB |

- **Script bug fixed during the run:** the first Mode D attempt required "unloaded after every request", which contradicts the final-config policy (CPU pair kept resident in Mode D). It was kept as attempt 1 (`logs\phase9-mem-mode-d-attempt1-policycheck-scriptbug.*`); the check was corrected (ephemeral check only for Mode C) and the rerun passed. No service or config change.

## What failed or is slow (recorded, not hidden)

- **No test FAIL in Phase 5.** Two things are slow: on CPU the reranker takes 2.5 s (bench, 6 docs) vs 79 ms on GPU (about 32×) and 3.6–4.4 s (service, 9 docs) vs 60–77 ms on GPU (about 47–73×); a full CPU memory search takes 4–8.5 s versus 0.4 s on GPU. In Mode B/C/D a memory tool call therefore adds several seconds to the model turn.
- **Pair does not fit on the GPU beside Mode B or Mode C:** Mode B final 10733 MiB + 1950 = 12683 > 12288; Mode C 11344 + 1950 > 12288. It runs on CPU/RAM there (or is unloaded after each request beside Mode C).
- **Tight VRAM margins in Mode C:** peak with the on-demand pair was 11526 of 12288 MiB (762 MiB free at peak), and the Mode A→Mode C swap peaked at 11317 MiB while the monitor unloaded the GPU pair. It passed; the room is small.
- **Mode B RAM is near the limit:** peak 18.00 GB of 19.2 GB (baseline 15.73 GB today; Phase 4 measured 17.60 GB at idle, which would make the policy choose one-at-a-time).
- **Fixed during the pass:** the first smoke test failed because flags were passed with spaces inside one argument (`error: invalid argument: --ctx-size 4096`); fixed with `shlex.split` and re-tested. The recall test's first requests included a 0.8 s swap-probe timeout when llama-swap was off; the timeout was shortened to 0.3 s after that run; the recall records keep the old timings.
- **Not done / limits:** entity extraction is a small capitalised-word + explicit-list heuristic; summaries are a deterministic roll-up (no LLM); vector search is brute-force cosine over embeddings stored as JSON text — measured in Phase 9 Part 2A: DB+graph 5.5–6.6 ms at 8 facts and 91–98 ms at 120 facts (about 16× for 15× the facts), still small beside CPU rerank (3.8–4.9 s), not yet tested at thousands; no auth; tool calls ran with thinking off (`enable_thinking: false`). **Changed since Phase 5:** the full 261k-token prompt with the pair loaded was sent (Phase 9 Part 2A, PASS); memory tool chats were tested inside Mode C and Mode D model chats (PASS). **New watch item:** the service's 120 s idle monitor unloaded the CPU pair in the middle of the 251.6 s prompt; the next search reloaded it in 1.035 s (embed) + 1.048 s (rerank) and still returned top-1. Long prompts over 120 s therefore run most of their time without the pair resident until the next search.

## Phase 7 regression (2026-12-18)

With the graph service live on 8088 and J-Space on 8087 (Mode A, temporary copy of `memory.db`): recall stayed **18/18 top-1 and 18/18 top-3** (warm 0.35–0.44 s, first search 3.49 s incl. child load); the 4B memory tool answered "The launch code is cedar-42." in 2.54 s; mode budget probes in A–D were all top-1 (A gpu 3.463 s; B/C/D cpu 7.155–7.882 s, pair ephemeral in C). The live DB SHA-256 stayed `6356f90e…` (434,176 bytes). The memory pair still does not fit beside Mode B/C; Mode B RAM peak reached 17.68 GB of 19.2 GB (1.52 GB left). See [[Phase 7 - Log]].

## Gap list: Phase 9 status (complete 2026-12-20)

- **Phase 9 complete (2026-12-20):** Part 1 (2026-12-19), Part 2A, Part 2B and Part 3 (2026-12-20) are all done. Part 3 results: Modes A–D budgets in one pass (A, C, D PASS; B FAIL on the 11250 MiB GPU mark by 106 MiB, RAM PASS), website live tests 25/25 PASS, live browser checks PASS, near-capacity J-Space 6/6 PASS, full 261k prompt with memory pair and J-Space live PASS; see [[Phase 9 - Log]] section 12 and [[Benchmarks]] sections 24–27.

- Rerun every required row and bug pre-flight on the final build: 4B 4k–256k `q8_0` plain and MTP; drafter slot 0.8B/2B × off / draft-simple / draft-mtp at 4k and 32k; Ornith 4k–256k plain/MTP; memory pair VRAM delta at 4k and pair on CPU/RAM at 256k (Phase 5 numbers are the current record).
- Benchmark rows: Phase 9 Part 1 (2026-12-19) measured the final-build rows including 4B and Ornith short-chat/code-task/tool-call, 4B 128k, Mode D with MTP and Ornith 256k MTP (fits tightly at 11787 MiB whole GPU but is slower than plain at 256k); **Phase 9 Part 2A (2026-12-20)** closed the memory list: full 261k prompt with the pair loaded, memory tool chats in Modes C and D, large-set retrieval (120 facts) and the sequential CPU branch on 9 facts — all PASS. See [[Benchmarks]] and [[Phase 9 - Log]] section 11. **Phase 9 Part 2B (2026-12-20)** ran the J-Space and graph rerun on the final config (memory live beside the 12-tool pick: memory pick 3/3, `memory_search` only, top-1 `cedar-42`, peak 7525 MiB / 12.12 GB; live memory DB unchanged, 8 facts). Still open: Part 3 (Modes A–D budgets on a quiet desktop, website live tests, audit, final doc pass); optional 4B embed upgrade pair (not downloaded).
- Memory: **Phase 9 Part 2A closed the Phase 5 gaps** (full 261k prompt in Mode D with the pair loaded; memory tool chats in Mode C and Mode D; 120-fact large-set retrieval; sequential CPU branch on 9 facts) — all PASS. Remaining optional items: LLM-based fact/entity/summary extraction if wanted; auth or a local-only check; optional 4B embed upgrade pair (not downloaded). Memory tools are connected in the website tool loop (Phase 8; `memory_search` via client-side tools answered cedar-42 — timing in [[Benchmarks]]; see [[Trainer Website]]).
- Unified graph: **done in Phase 7** as a separate graph service on 8088 with linked notes (`<project folder>\graph\graph.db`, tools `graph_add_note`, `graph_add_link`, `graph_search`, `graph_get`); the memory DB graph tables and `graph_lookup` stay internal. Phase 9 Part 2A ran the graph live (3/3 cycles) beside the recall test; done since then: graph tool chats in Modes B/C/D (Part 2B 9/9; website Part 3 6/6), four more graph tools (`graph_update_note`, `graph_update_link`, `graph_delete_note`, `graph_delete_link`; fix pass 1, 16/16, 2026-12-21, so the graph service now offers 8 tools; see [[Graph and Graph RAG]]); still optional: model-driven add/link calls, larger scale, optional semantic Graph RAG (graph and memory tools are connected in the website tool loop since Phase 8 — see [[Trainer Website]]).
- Router: Phase 9 Part 1 reran the full suite on the final config: 10/10 + 4/4 PASS, slowest slot reply 83.4 ms (0 over 100 ms), with the memory/J-Space/graph fields present.

## Fix pass 1 (2026-12-21): paths, guard and edit/delete tools

No model was loaded. Settings: paths in `config/memory.json` are now relative to the root in `config/paths.json` (`memory`, `models`, `logs`); the service refuses a host other than `127.0.0.1` and paths outside the root. Requests go through the shared guard `scripts/service_guard.py`: wrong Host 403, Origin other than the website on 8089 403, POST without `Content-Type: application/json` 415, body cap 2,000,000 bytes. New tools: `memory_update` (`{"fact_id", "text", "tags"?}`) re-embeds the new text and updates the fact, its chunks and graph node labels; `memory_delete` (`{"fact_id"}`) removes the fact, chunks and its graph nodes/edges. Both are in `GET /tools` and the router memory tool list; `memory_search` and recall code were not changed. Test on a temp copy of `memory.db` with the embed/rerank steps stubbed: the real HTTP `/memory/update` and `/memory/delete` routes update text and chunks, re-embed chunks, return 400 for a missing fact, delete rows and graph edges, return 400 for delete missing, and refuse non-loopback host; the HTTP guard is checked on a per-run loopback port; `memory_search` clamps `k` and `candidate_k` to 1–50 and rejects wrong types for `k`, `candidate_k`, `entities` and `triples` (HTTP 400 with no side effect); `memory_save` enforces size caps (text ≤ 8000 chars, facts ≤ 50 items each ≤ 2000 chars, entities ≤ 100 items each ≤ 200 chars, triples ≤ 100 items each item ≤ 1000 chars) and returns HTTP 400 over a cap with no side effect; fix pass 6 applies the same caps to `memory_update` (fact text ≤ 2000 chars, tags list ≤ 50 items each ≤ 200 chars) and extends the same test; text that would auto-split into more than 50 facts is rejected with HTTP 400, not cut to 50; `graph_lookup` clamps `hops` to 1–4, default 2, and rejects string/bool; the graph service clamps hops to its `max_hops` (default 2, max 3) and rejects hops under 1 or wrong types; live DB plus `-wal`/`-shm` unchanged (`logs\phase9-memory-tools-test.json`, PASS 68/68, 2026-12-21 (63/63 at fix pass 5, 60/60 at fix pass 4A, 52/52 at fix pass 2); guard test `logs\phase9-service-guard-test.json`, PASS 49/49, 2026-12-21 (48/48 at fix pass 7, 43/43 at fix pass 6, 39/39 at fix pass 5)). Fix pass 7: the memory service reads optional `service.log_file` and `service.request_log` keys from its config, so the guard and memory suites write their logs under `tmp/` and never append to the live `logs\phase5-memory-service.log` or `logs\phase5-memory-requests.jsonl`; rejected POST bodies are drained before the 403/415 reply; memory suite 68/68 is unchanged. Still open for a GPU pass: edit/delete and recall with the real embed model. See [[Decision - Paths and Setup]], [[Phase 9 - Log]].

## Fix pass 8 (2026-12-21): failed-run copies and pass-8 counts

No model was loaded. Every failed suite run keeps a `.fail` copy and a traceback (a real Python traceback for an exception, a failed-check summary for a check-only failure); the memory suite count is unchanged at 68/68 and fix pass 8 also made the J-Space prune all or nothing. See [[Phase 9 - Log]] section 27.

## Fix pass 9 (2026-12-21): 1 MB drain, clean close and clearer failure logs

No model was loaded. The memory service now drains up to 1 MB (1,048,576 bytes) of a rejected POST body (also a `Transfer-Encoding: chunked` body) before replying 403/413/415 and closes the connection cleanly; the 413 body-over-cap path drains first too. A check-only failure stores `failure_summary` instead of a fake `traceback`; `run_guarded` catches `SystemExit` and keeps a `.fail` copy with a real traceback and the exit code; `.fail` names get a counter; `.txt` logs get plain text. The memory suite stays 68/68 (2026-12-21); the guard suite adds the drain checks (70 KB, 1 MB, chunked, and a 2.1 MB 413) and is 62/62. See [[Phase 9 - Log]] section 28.

## Fix pass 10 (2026-12-21): chunked accepted bodies, longer drain, Ctrl+C copies

No model was loaded. The memory service now decodes a `Transfer-Encoding: chunked` POST body on an accepted request under the same 2,000,000 byte cap (a small chunked body is parsed; an over-cap chunked body gets 413). Rejected 403/413/415 replies send `Connection: close`, and `sg.close_after_reply` discards the rest of the body for up to 5 s and at most 16 MB, so a slow overflow client still reads the reply and no worker can hang. `run_guarded` catches `KeyboardInterrupt` with a real traceback, a `.fail` copy and exit code 130, and a failure result without details keeps the previous run's details. The memory suite stays 68/68 (2026-12-21); the guard suite is 74/74. See [[Phase 9 - Log]] section 29.

## Fix pass 11 (2026-12-21): shared guard hardening

No model was loaded. The memory service uses the shared request guard, so it picks up the fix pass 11 changes: an over-cap `Content-Length` or chunk size is refused before the body is read (a header-only over-cap POST gets 413 at once and the rest of the body is not drained), an incomplete or malformed chunked body gets 400 with `Connection: close`, and `run_guarded` always keeps the `.fail` copy and exits 130 on Ctrl+C even when error text or traceback formatting fails. Test ports now come from an OS-assigned seed held by an exclusive claim file (a small lock file under `tmp/_test_port_claims` with the owner process ID and a token), so two suite copies cannot collide; a stale claim is reclaimed only when its owner is gone. The memory tools suite stays 68/68 and the guard suite is 81/81. See [[Phase 9 - Log]] section 30.

## Links

- [[Phase 5 - Log]]
- [[Phase 5 - Memory Gate and Service]]
- [[Six Linked Tiers]]
- [[Embedding and Reranker]]
- [[Graph and Graph RAG]]
- [[Phase 7 - Log]]
- [[Benchmarks]]
- [[Server and Ports]]
- [[Fresh Project - Stack]]
- [[Words List]]
- [[Memory Service API and Tools]]
- [[Memory Load Policy and Scheduling]]
- [[Memory Store Schema]]
- [[Memory Recall and Search Pipeline]]
- [[Memory Update Delete and Re-embed]]
- [[Words - Memory, J-Space and Graph]]
- [[Index]]

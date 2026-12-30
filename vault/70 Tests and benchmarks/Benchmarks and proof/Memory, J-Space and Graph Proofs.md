# Memory, J-Space and Graph Proofs

Status: written 2026-12-30 for vault batch 3. Level: Builder and Maintainer. Path: P3 and P4.
Folder: `70 Tests and benchmarks\Benchmarks and proof\`.

This note collects the proof results for the three tool services: **memory** on port 8084, **J-Space** on 8087 and the **graph** on 8088. A **proof** is a test that shows a service does what its plan says with the real model and the real stack. Recall is a memory search that must find the right stored fact. The hub is [[Benchmarks]]. Plain meanings are in [[Words - Memory, J-Space and Graph]] and [[Words - Training, Benchmarks, Safety and Release]].

## Memory proofs

| Proof | Result | What it shows |
| --- | --- | --- |
| Phase 5 pair gate (Mode A) | PASS | The embedder and reranker pair fits beside the main model: +1950 MiB GPU and +2.06 GB RAM. |
| Phase 5 recall | 18 of 18 | The right fact comes back first for 18 test questions. |
| Phase 5 Mode D 256k | PASS | The memory tools work in the longest mode. |
| Phase 5 Mode C pair | PASS | The pair stays off the GPU and loads on demand. |
| Phase 9 Part 2A recall with J-Space and graph live | 18 of 18 | Tool neighbours do not break recall. |
| Phase 9 Part 2A 261k prompt with the pair | PASS | Wall 251.58 s, 20.72 tok/s output, peak 10118 MiB GPU and 10.77 GB RAM. |
| Phase 9 Part 2A 120-fact set | 18 of 18 | Larger store stays correct; warm searches 0.80 to 1.40 s. |
| Phase 9 Part 2A Mode C and D memory tool chats | PASS | Chats call the memory tools in the long modes. |
| Phase 9 Part 2A sequential CPU 9-fact set | 18 of 18 | CPU fallback keeps the right answer; wall 7.21 to 8.75 s. |

The live memory database stayed unchanged through the Phase 9 Part 2A checks. The scripts are `scripts\phase5_memory_tests.py`, `scripts\phase5_pair_bench.py` and `scripts\phase9_memory.py`.

## J-Space proofs

The J-Space matrix tests four combinations: thinking on/off times prompt cache on/off. Each combination runs 3 times, and every run is kept.

| Stage | Result | Note |
| --- | --- | --- |
| Phase 6 matrix (Mode A) | 12 of 12 | The four combinations all pass with the real 4B model. |
| Phase 9 Part 2B matrix, before the fix | 11 of 12, 1 FAIL kept | One `off_off` run saved the task wording and no computed answer. |
| Phase 9 Part 2B tool chats in Modes B, C and D | 9 of 9 | 3 runs in each long mode. |
| Phase 9 Part 2B 12-tool pick | Tool pick 3 of 3, saved value 0 of 3 FAIL kept | The model chose J-Space but the workspace held the task text, not the answer. |
| Fix retest | Direct 11 of 11, pick saved value 3 of 3, matrix 12 of 12, Modes B/C/D 9 of 9 | The tool contract and always-fresh workspaces fixed both faults. |
| Final audit fix and retest (fix2) | Direct 12 of 12, matrix 12 of 12, Modes B/C/D 9 of 9, pick and saved value 3 of 3 | Fresh workspaces; final clean stop PASS at 18:15:19. |

After the final check, J-Space held 133 JSON files (89,008 bytes). The pre-fix and first-fix logs are kept, so the failures are visible. The scripts are `scripts\phase6_matrix.py`, `scripts\phase6_modes.py`, `scripts\phase9_jspace.py` and `scripts\phase9_jspace_fix_check.py`. One final evidence file is `logs/phase9-jspace-matrix-fix2.json`.

## Graph proofs

| Proof | Result | Note |
| --- | --- | --- |
| Phase 7 plan test | 3 of 3 | 3 linked notes, 2 links, 2-hop question answered by the real 4B, 1 `graph_search` call per run. |
| Phase 9 Part 2B graph plan test | 3 of 3 | Fresh temporary database; 2.03, 1.99 and 1.99 s. |
| Phase 9 Part 2B router and precedence | 20 of 20 | Memory 8084 beats J-Space 8087 beats graph 8088, with and without the slot model. |
| Phase 9 Part 2B model-driven pick among 12 tools | Graph 3 of 3, memory 3 of 3 | The model chose the right service tool. |
| Final fix2 retest | Graph 3 of 3 | `graph_search` 2.54, 2.40 and 2.40 s; answer gave Cabinet 9 and linked facts 3 of 3. |

The live graph database was unchanged through the checks (3 notes, 2 links, 21 searches, 40,960 bytes). The graph tool test `scripts\phase9_graph_tools_test.py` covers all 8 graph tools: add, get, search, update and delete for notes and links. The final evidence file is `logs/phase9-graph-plan.json`. See [[Graph and Graph RAG]] and [[J-Space]].

## Worked example: read the results matrix

Pick the row "Phase 9 Part 2B matrix, before the fix: 11 of 12, 1 FAIL kept". It says the final-build run passed 11 of 12 attempts. The one failed attempt is still counted and saved. Pick the next row, "Fix retest: matrix 12 of 12". The fail is not deleted; the fix is proved by a new run. This is the project rule: keep failed experiments in the record.

## How the checks fit together

```
service start (8084 memory, 8087 J-Space, 8088 graph)
   |
   +--> health and tool list
   +--> direct service checks with a temporary data folder
   +--> real model chat through llama-swap with client-side tools
   +--> confirm the live database is unchanged
   +--> clean stop: ports free, no project process left
   |
   v
evidence JSON and text under the logs folder
```

## Limits

- Every Phase 9 proof ran on one PC with the RTX 3060 12 GB and the final build b13435. Run times on other hardware are not predicted.
- The 12-tool pick checks show model choice, not tool quality. The saved-value fail in the pre-fix run is kept as history.
- Live model runs need the GPU. A docs-only pass never reruns them. See [[Test Suites and How to Run Them]].

## Links

- Hub: [[Benchmarks]]
- Siblings: [[Speed Benchmarks - 4B and Slot]], [[Speed Benchmarks - Ornith 9B]], [[Website and Launcher Proofs]], [[Benchmark and Test Pass History]]
- Related: [[Memory Overview]], [[Memory Recall and Search Pipeline]], [[Memory Service API and Tools]], [[J-Space]], [[J-Space Tools and Workspace Format]], [[Graph and Graph RAG]], [[Phase 5 - Log]], [[Phase 6 - Log]], [[Phase 7 - Log]], [[Phase 9 - Log]], [[Test Suites and How to Run Them]], [[Words - Memory, J-Space and Graph]], [[Index]]

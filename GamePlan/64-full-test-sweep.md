# 64 — Full test sweep of the whole project

Date: 2026-12-25. Every suite that runs on its own was run on the current tree (after `db718b8`, `cb05016`, `a1a70f1`, `4b16fa5`, `c9ca78b` and `510cee8`), one at a time, to give the owner one health answer before the first real run. Before: `GamePlan\62-auto-merge-switch-row-safe-and-rotation.md`, `GamePlan\63-browser-review-fine-tuner-benchmarks.md`. Matching vault note: [[Benchmarks]].

Hard rules kept: no training run, no GPU test, no model load, no torch-heavy import, no install, no compile, no real server for a UI check. Only existing check scripts were run; some start their own temporary loopback service on a free port (that is how those checks work). Pre-edit backup: `logs\pass64-backup.txt` PASS (slot2/2026-12-29, oldest slot rotated; `backups\main` untouched). No `website\` file was edited.

## Health summary (read this first)

| Suite | Result | Count | Time | Reason if fail |
| --- | --- | --- | --- | --- |
| `scripts\phase2_vault_check.py` | PASS | 0 unresolved links, 0 missing log refs (1734 checked), 0 forbidden names | 9 s | — |
| `scripts\phase7_graph_logic_check.py` | PASS | 7/7 | 2 s | — |
| `scripts\phase8_logic_check.py` | PASS | 20/20 | 1 s | — |
| `scripts\phase8_smoke.py` | PASS | 35/35 | 32 s | — |
| `scripts\launcher_check.py` | PASS | 25/25 | 13 s | — |
| `scripts\finetune_bench_test.py` | PASS | 175/175 (second run) | 79 s | First run 174/175: `bm_full_real_resources_and_swap` saw no cold-load time for Mode A (timing flake under load); the same code passed 175/175 alone. |
| `scripts\phase9_config_validate_test.py` | PASS | 79/79 | 2 s | — |
| `scripts\phase9_graph_tools_test.py` | PASS | 20/20 | 3 s | — |
| `scripts\phase9_memory_tools_test.py` | PASS | 68/68 | 6 s | — |
| `scripts\phase9_paths_web_test.py` | PASS | 40/40 | 8 s | — |
| `scripts\phase9_service_guard_test.py` | PASS | 118/118 | 151 s | — |
| `scripts\phase9_stop_ownership_test.py` | PASS | 33/33 | 72 s | — |
| `scripts\phase9_jspace_fix_check.py` | PASS | 12/12 | 2 s | — |
| `scripts\test_download_scripts.py` | PASS | 55/55 assertions (12 cases) | 47 s | — |
| `scripts\phase6_smoke.py` | PASS | 10/10 | 4 s | — |
| `scripts\phase7_smoke.py` | PASS | 14/14 | 4 s | First run failed on an old 4-tool expected list for the graph service; fixed (see below) and rerun PASS. |
| `scripts\phase9_part3_selfaudit.py` | Not a pass/fail suite (exit 0) | 63 OK, 1 FAIL line | 1 s | Old Phase 9 doc line ("Phase9 note status line complete") disagrees with old evidence; see open items. |
| Docs side (README + vault) | PASS | README 79 lines after this row, 6 sections; 29 report files named in README all exist; vault links resolve | — | — |

17 suites ran. 16 PASS with real counts. 1 failed first (fixed, rerun PASS). 1 bench run flaked once and passed alone. 1 doc self-audit prints 1 FAIL line on old Phase 9 wording. No code breakage from the newest commits was found on this tree.

## What each suite covers

| Suite | What it checks |
| --- | --- |
| `phase2_vault_check.py` | Vault wikilinks resolve, no control characters, every `logs\...` reference exists, forbidden personal names, drive-letter rule, README shape and report backup paths. |
| `phase7_graph_logic_check.py` | Graph RAG seed order, cap, best path from the best-ranked seed, elapsed time (no HTTP, no GPU). |
| `phase8_logic_check.py` | Tool precedence, auto keyword pick, graph path pick, config generator rules. |
| `phase8_smoke.py` | Real website service on a temp loopback port with the stack offline: page, static files, API shapes, guards, clean shutdown (35 checks). |
| `launcher_check.py` | Launcher start/stop, busy and cancel rules, live website data untouched (25 checks). |
| `finetune_bench_test.py` | Fine-tuner and Benchmarks tabs end to end on a temp website service, fake stack, pass 57 to 62 auto-merge, switch, rotation and backup gate checks (175 checks). |
| `phase9_config_validate_test.py` | Config generator validation (`llama-swap -validate` on temp files, no model), path rules, XML detector. |
| `phase9_graph_tools_test.py` | Graph update/delete tools on a temp graph DB copy and temp graph service. |
| `phase9_memory_tools_test.py` | Memory update/delete routes, bounds, guards on a temp memory DB; embed/rerank stubbed in-process. |
| `phase9_paths_web_test.py` | Website folders API on a temp website service and temp paths file. |
| `phase9_service_guard_test.py` | Shared Host/Origin/Content-Type guard on memory, J-Space and graph temp services. |
| `phase9_stop_ownership_test.py` | Stop ownership checks with a foreign listener on a temp port. |
| `phase9_jspace_fix_check.py` | J-Space fresh workspace, write/read, list, shutdown on a temp J-Space service. |
| `test_download_scripts.py` | 12 synthetic cases for `download-bubba.sh` and `download-bubba.cmd` with a local HTTP server. |
| `phase6_smoke.py` | J-Space service smoke on a temp data folder and temp config. |
| `phase7_smoke.py` | Graph service smoke (notes, links, one-hop/two-hop, duplicate/missing/self link, stats, shutdown) on a temp graph DB. |
| `phase9_part3_selfaudit.py` | Doc-vs-old-evidence cross-check of Phase 9 Part 3 numbers and clean-stop notes (prints OK/FAIL lines, exit 0). |

Evidence logs: one per suite in the `logs` folder, named pass64-<suite>.txt (for example pass64-finetune_bench_test.txt, pass64-phase7_smoke.txt, pass64-phase9_service_guard_test.txt).

## Skipped (need a model, the GPU, a live server or are not checks)

| Script | Why skipped |
| --- | --- |
| `recall_check.py` | Needs the live memory service on port 8084 (or a fake memory server); not a no-server suite. Covered inside `finetune_bench_test.py` with a fake server. |
| `phase5_smoke.py` | Starts the real memory service on port 8084 with the real model config. |
| `phase2_mtp_smoke.py` | Starts llama-server with the real MTP model on the GPU. |
| `phase2_functional.py`, `phase2_retest_required.py`, `phase3_128k_check.py`, `phase3_acceptance.py`, `phase3_final_check.py`, `phase4_preflight.py`, `phase4_final_check.py`, `phase5_memory_tests.py`, `phase6_matrix.py`, `phase7_plan.py`, `phase7_recall.py`, `phase8_plan.py`, `phase9_preflight.py`, `phase9_bench.py`, `phase9_moded.py`, `phase9_part3_modes.py`, `phase9_part3_website.py` | Need llama-swap, a live stack or a real model on the GPU. |
| `phase2_check_gguf.py` | Not a suite: a read-only GGUF header reader that takes a model file path. |
| `phase4_audit_fixes.py` | One-off text fixer that edits vault notes, not a check. |

## Fixed (trivial, stale expected list)

- `scripts\phase7_common.py`: `GRAPH_TOOL_PATHS` still listed the first four graph tools (`graph_add_note`, `graph_add_link`, `graph_search`, `graph_get`). The graph service has exposed eight tools since the update/delete tools were added (`graph_update_note`, `graph_update_link`, `graph_delete_note`, `graph_delete_link`). `scripts\phase7_smoke.py` compares the live `/tools` names with this map, so the smoke failed with `unexpected tools: [...]`. The map now lists all eight. Rerun of `phase7_smoke.py`: PASS 14/14. `py_compile` on the changed file passes. `phase9_graph.py` and `phase7_plan.py` use the same map against the same service, so they now expect the same eight tools; those scripts need the live stack and were not run.

## Open items (reported, not changed)

- **O1 (resolved in `f5d0814`):** `phase9_part3_selfaudit.py` printed one FAIL line: `Phase9 note status line complete`. The Phase 9 note status line now sits under the title so the self-audit line check reads it; rerun shows 64 OK and 0 FAIL lines. See `GamePlan5-close-sweep-loose-ends.md`.
- **O2 (resolved in `f5d0814`):** `phase7_smoke.py` now exits 1 on any failed check and 0 on pass (same output lines); proven with a pass run (exit 0) and a temp forced-fail copy (exit 1). See `GamePlan5-close-sweep-loose-ends.md`.
- **O3 (resolved for the resources check in `f5d0814`):** `bm_full_real_resources_and_swap` now reports `system busy, not measured` as a skip when Mode A began with something already loaded; a missing cold-load time on a quiet PC still fails. The dry-run progress checks seen in pass 62 can still flake under load; run the suite on a quiet PC before trusting one failure. See `GamePlan5-close-sweep-loose-ends.md`.
- **O4 (resolved in `f5d0814`):** reports 47 to 59 now have loop-log rows in `GamePlan\README.md` with their commits; older detail moved to [[Start Here]] and [[Phase 9 - Log]]; the README stays 80 lines and 6 sections. See `GamePlan5-close-sweep-loose-ends.md`.
- **O5:** The skipped suites above (live stack, llama-swap, real models, GPU) wait for the owner.

## Docs side

- Every report number and file named in `GamePlan\README.md` exists in `GamePlan\`: 39 references, 29 unique files, 0 missing.
- `GamePlan\README.md`: 79 lines after adding this report's row; 6 `##` sections.
- `phase2_vault_check.py`: PASS; unresolved wikilinks 0, log refs checked 1734 missing 0, forbidden personal name hits 0, control character hits 0.
- Vault updated: [[Benchmarks]] gets this sweep; the report row is linked from `GamePlan\README.md`.

## Checks and commit

- Pre-edit backup: `logs\pass64-backup.txt` PASS.
- `python -B -m py_compile scripts\phase7_common.py`: pass.
- `python -B scripts/phase2_vault_check.py`: PASS after the report and vault update (`logs\pass64-vault-check.txt`).
- Commit as MrBubba (no push): `scripts\phase7_common.py`, `GamePlan\64-full-test-sweep.md`, `GamePlan\README.md`, `vault\70 Tests and benchmarks\Benchmarks.md`. No `website\` file was edited.

## Still waits for the owner

- The live suites that need llama-swap, the real models and the GPU (first real training run, first real auto-merge, live embedder switch, full-system benchmark, recall check, live plan/acceptance suites).
- A quiet-PC rerun of `finetune_bench_test.py` if a single timing check fails.
- The open items O1 (Phase 9 note wording), O2 (`phase7_smoke.py` exit code), O4 (README room for rows) whenever the owner wants them closed.

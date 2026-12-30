# Regression Map and Test Evidence

Status: written 2026-12-30 for vault batch 3. Level: Maintainer. Path: P4.
Folder: `70 Tests and benchmarks\Test suites and QA\`.

A **regression map** is one table that links a feature to the tests that guard it and to the saved evidence. A **regression** is a bug that comes back after it was fixed. An **evidence file** is the saved JSON or text result of a run. The hub for measured results is [[Benchmarks]]. Plain meanings are in [[Words - Training, Benchmarks, Safety and Release]]. How to run the suites safely is in [[Test Suites and How to Run Them]].

## Feature to test map

| Feature area | Main test scripts | Evidence or report |
| --- | --- | --- |
| Engine, model load and pre-flight | `phase2_functional.py`, `phase2_mtp_smoke.py`, `phase3_acceptance.py`, `phase4_preflight.py`, `phase9_preflight.py` | `logs/phase9-preflight.json`; [[Llama.cpp Pre-flight]] |
| Speed rows | `phase2_benchmarks.py`, `phase3_extra_bench.py`, `phase4_ornith_bench.py`, `phase9_bench.py` | [[Speed Benchmarks - 4B and Slot]], [[Speed Benchmarks - Ornith 9B]] |
| Memory service and tools | `phase5_memory_tests.py`, `phase9_memory.py`, `phase9_memory_tools_test.py` | [[Memory, J-Space and Graph Proofs]] |
| J-Space service | `phase6_matrix.py`, `phase6_modes.py`, `phase9_jspace.py`, `phase9_jspace_fix_check.py` | `logs/phase9-jspace-matrix-fix2.json`; [[J-Space Tests and Proofs]] |
| Graph service and tools | `phase7_graph_logic_check.py`, `phase7_plan.py`, `phase9_graph.py`, `phase9_graph_tools_test.py` | `logs/phase9-graph-plan.json`; [[Graph Tests and Explorer]] |
| Chat and history | `website_history_test.py`, `pass142e_test.py`, `pass142f_test.py`, `pass142g_test.py`, `pass142h_test.py`, `website_commands_test.py`, `website_limits_test.py`, `stop_tool_cancel_test.py` | [[Chat Loop and Streaming]], [[Edit Resend, Branches and Reply Versions]], [[Message Queue]] |
| Coding workspace and missions | `coding_workspace_test.py`, `coding_chat_test.py`, `coding_mission_test.py` | [[Coding Workspace]], [[Coding Missions]] |
| Models, sources and serving | `model_sources_test.py`, `front_door_swap_test.py`, `pass140_test.py`, `website_reasoning_test.py` | [[Models and Endpoints]], [[Serving Front Door and API Key]] |
| Agents, skills, MCP and themes | `website_agents_test.py`, `website_concurrency_test.py`, `website_skills_test.py`, `pass141g_test.py`, `website_mcp_test.py`, `website_theme_test.py`, `website_theme_v2_test.py` | [[Agent Hub]], [[Skills]], [[MCP Tool Servers]], [[Themes]] |
| Settings and token usage | `website_settings_test.py`, `website_settings_v2_test.py`, `website_usage_test.py`, `pass142q_test.py`, `pass142r_test.py` | [[Settings]], [[Token Usage Counter]] |
| Fine-tuner and benchmarks | `finetune_bench_test.py`, `public_suites_test.py`, `public_bench_controls_test.py` | [[Fine-tune Job Lifecycle]], [[Benchmark Data, Runs and Gates]] |
| Browser, FreeDive and computer use | `browser_service_test.py`, `freedive_test.py`, `freedive_runtime_test.py`, `computer_use_extras_test.py`, `do_not_touch_test.py` | [[Built-in Browser]], [[FreeDive Computer Use]], [[Do-Not-Touch List]] |
| Launcher and first start | `launcher_check.py`, `first_start_test.py`, `test_download_scripts.py`, `walkthrough_fixes_test.py` | `logs/launcher-check.json`; [[Website and Launcher Proofs]] |
| Release, names and data checks | `phase2_vault_check.py`, `doc_truth_checks.py`, `banned_names_scan_test.py`, `no_hardcoded_pc_test.py`, `notices_test.py`, `history_name_check.py`, `website_data_check.py`, `vault_local_only.py` | `logs/phase2-vault-check.json`; [[Vault Check and Doc Truth]] |
| Live browser walks | `qa_*` scripts; each pass has one or more | [[Browser QA and Headless Checks]] |

All wiki links above point to notes in this vault. Evidence JSON files named here exist under the logs folder on the development PC.

## Worked example: trace one feature end to end

Take pinned folders in the history lists, added in pass 142g.

1. The vault lesson is [[Chat History, Projects and Pins]]. It names the feature and the data file `website\data\coding\projects.json`.
2. The unit test is `scripts\pass142g_test.py`. It checks the queue and pin rules against a real website handler on a temporary port with fake tool servers.
3. The shared history test `scripts\website_history_test.py` guards list order and row actions that pins must not break.
4. The browser walk `scripts\qa_142g_browser.py` drives the real page in a headless browser and checks the pin click, the saved order after a stack restart and zero console errors.
5. The pass report `GamePlan\142g-qol-3.md` records what changed and the results. The pass row is in [[QoL and Release Log]].

If a later change edits the pin route or the history list, run these three scripts again and compare the results with the report.

## The fail-copy rule

A check-only failure exits 1 and writes a `.fail` JSON file that holds `failure_summary` and `exit_code: 1`. A crash-type failure carries a real Python traceback. Keep the failed copy. Do not delete it or edit it into a pass. The next run writes a fresh result beside it.

## How to add a row

1. Name the feature using its vault note name.
2. List the unit test scripts and the browser script if the page changed.
3. Name the evidence: a report in `GamePlan\` and a log file if it ships locally.
4. Add the row to the table above and check that every WikiLink resolves.
5. If the row adds a new script, add the script to [[Script Catalog - Tests, QA and Proofs]].

## Known gaps

- Real GPU runs, real training and real model benchmarks need the owner's go and are not repeated on every pass. Their latest results stay dated in [[Benchmarks]].
- Some older pass tests check a fixed page string. A wording change can fail them even when behaviour is correct, so fix the test string and record why.
- The logs folder is local only. A public clone has the scripts and reports but not the old JSON evidence files.
- A browser walk needs the live stack and a Chromium-based browser. A docs-only pass does not run it.

## Links

- Hub: [[Test Suites and How to Run Them]]
- Siblings: [[Browser QA and Headless Checks]], [[Vault Check and Doc Truth]]
- Related: [[Benchmarks]], [[Benchmark and Test Pass History]], [[Script Catalog - Tests, QA and Proofs]], [[Vault Rules - HARD]], [[QoL and Release Log]], [[Release Process and Gate]], [[Index]]

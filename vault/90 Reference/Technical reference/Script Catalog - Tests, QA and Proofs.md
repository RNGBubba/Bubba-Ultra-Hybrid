# Script Catalog - Tests, QA and Proofs

Status: written 2026-12-29 for vault batch 2. Level: Builder and Maintainer. Path: P4.
Folder: `90 Reference\Technical reference\`.

The `scripts\` folder holds the checks and proofs that guard the project, and the phase scripts
that recorded each build phase. This note lists them by job. The feature scripts are in
[[Script Catalog - Website and Features]].

## Guards run in the vault and release passes

| Script | Job |
| --- | --- |
| `scripts\phase2_vault_check.py` | Vault and public-set check: notes, links, log references, banned names, drive-letter rules, backup paths, report line refs, README shape and current statements. |
| `scripts\banned_names_scan_test.py` | Scans tracked text, tracked file names and folder names for banned product names, the machine name and the private owner first name. |
| `scripts\no_hardcoded_pc_test.py` | Checks that shipped files hold no hard-coded owner drive paths and that a fake-root install blocks nothing outside the private list. |
| `scripts\doc_truth_checks.py` | Checks test counts in docs against real counts, the Server and Ports table against the port map, report line references and fixtures. |
| `scripts\notices_test.py` | Checks that every licence notice has its licence text on disk. |
| `scripts\history_name_check.py` | Whole-history scan of every git object, path, ref and pickaxe result for owner names. Prints counts only. |
| `scripts\launcher_check.py` | Proof of the normal launcher start and stop. |
| `scripts\run_test_battery.py` | Release-gate test battery runner and real test-count writer. |

These are light checks. They start no server, load no model and touch no GPU. The tree items in
the public-set rules are checked by `scripts\phase2_vault_check.py` and
`scripts\website_data_check.py`.

## Fine-tuner, benchmarks and release tests

| Script | Job |
| --- | --- |
| `scripts\finetune_bench_test.py` | End-to-end proof for the Fine-tuner and Benchmarks pages, with fake model backends. |
| `scripts\public_bench_controls_test.py` | Tests for real public benchmark run controls and the All batch. |
| `scripts\public_suites_test.py` | Tests for the three public-style benchmark suites. |
| `scripts\first_start_test.py` | No-network test harness for the first-start setup. |
| `scripts\test_download_scripts.py` | No-network test harness for the two download scripts. |
| `scripts\website_data_check_test.py` | Light test for the website data check; read-only on real data. |

## Website feature tests

| Script | Job |
| --- | --- |
| `scripts\website_settings_test.py`, `scripts\website_settings_v2_test.py` | Settings tab, export and import, local presets, themes and roles. |
| `scripts\website_theme_test.py`, `scripts\website_theme_v2_test.py` | Theme v1 and v2, dark mode and theme engine. |
| `scripts\website_history_test.py` | History lists, row actions, search and per-chat picks. |
| `scripts\website_commands_test.py` | Composer row, slash commands and endpoints. |
| `scripts\website_usage_test.py` | Token counter and usage rows. |
| `scripts\website_limits_test.py` | Token limits and saved resume state. |
| `scripts\website_reasoning_test.py` | Reasoning levels. |
| `scripts\website_skills_test.py` | Skills store and prompt attach. |
| `scripts\website_mcp_test.py` | MCP store, client and approvals. |
| `scripts\website_agents_test.py` | Agent Hub. |
| `scripts\website_concurrency_test.py` | Concurrency, resource guard and FreeDive orchestrator. |
| `scripts\website_attachments_test.py` | File attachments in Chat and Coding. |
| `scripts\coding_workspace_test.py` | Coding workspace backend. |
| `scripts\coding_chat_test.py` | Coding chat, file tools and change log. |
| `scripts\coding_mission_test.py` | Long coding missions. |
| `scripts\browser_service_test.py` | Built-in browser with a fake debug-port browser. |
| `scripts\freedive_test.py`, `scripts\freedive_runtime_test.py` | FreeDive with a fake helper. |
| `scripts\do_not_touch_test.py` | Do-not-touch guard. |
| `scripts\computer_use_extras_test.py` | Computer-use extras with a fake helper. |
| `scripts\model_sources_test.py` | Model sources with fake responses. |
| `scripts\modes_test.py` | Bubba Modes A to D, mid-reply model switch, Chat Stop. |
| `scripts\stop_tool_cancel_test.py` | Stop through a tool call. |
| `scripts\front_door_swap_test.py` | Generated front-door config, cards and sidecars. |
| `scripts\pass138b_test.py`, `scripts\pass138c_test.py` | Model limits, model reasoning, the two marketplaces. |
| `scripts\pass139_test.py`, `scripts\pass139b_test.py` | QOL fixes and the MCP Marketplace tab. |
| `scripts\pass140_test.py`, `scripts\pass141_test.py`, `scripts\pass141g_test.py` | Exposed model ids, editable agent list, SkillsLLM source. |
| `scripts\pass142e_test.py`, `scripts\pass142f_test.py`, `scripts\pass142g_test.py`, `scripts\pass142h_test.py`, `scripts\pass142o_safety_polish_test.py`, `scripts\pass142q_test.py`, `scripts\pass142r_test.py` | Chat polish, edit and resend, queue, attachments, safety polish, model search, skills upload. |
| `scripts\pass142v_test.py`, `scripts\pass142w_test.py`, `scripts\pass142w_memory_jspace_test.py`, `scripts\pass142w_leftovers_test.py` | Startup audit fixes, code and website audit fixes, real memory save and recall, J-Space flow, leftovers. |

All of these are light. They use fakes, temporary data folders and closed or copy ports. They
load no real model and do no GPU work.

## Browser QA scripts

The `qa_*.py` scripts drive a real headless browser on a live stack and take screenshots. They
ran during the passes that built pages: `qa_132c_theme_browser.py`, `qa_137_look_browser.py`,
`qa_139_coding_browser.py`, `qa_139b_mcp_market.py`, `qa_140_browser.py`, `qa_141_browser.py`,
`qa_142e_browser.py`, `qa_142f_browser.py`, `qa_142g_browser.py`, `qa_142h_browser.py`,
`qa_142i_fixes_browser.py`, `qa_142k_fresh_clone_browser.py`, `qa_142r_browser.py`,
`qa_142w_browser.py`, `qa_pass141e_marketplace.py` and `qa_pass141g_skillsllm.py`. They are not
part of a light vault pass.

## Phase scripts

| Phase | Script family | What they proved |
| --- | --- | --- |
| 2 | `phase2_*.py` (benchmarks, functional, MTP smoke, retest, common, check_gguf, vault check) | Bubba 4B speed and functional checks at 4k to 256k, MTP smoke, vault check. |
| 3 | `phase3_*.py` (acceptance, extra bench, 128k, final check, config, summarize) | Drafter slot, router, llama-swap, 128k check and final config. |
| 4 | `phase4_*.py` (ornith bench, system, preflight, coding task, final check, clean stop, table fillers) | Ornith 9B speed and Mode B and C checks. |
| 5 | `phase5_*.py` (pair bench, memory tests, smoke, clean stop) | Memory pair load and speed, recall, router rules. |
| 6 | `phase6_*.py` (matrix, modes, recall, smoke, clean stop) | J-Space multi-step runs beside Modes A to D. |
| 7 | `phase7_*.py` (plan, graph logic, modes, recall, smoke, clean stop) | Graph two-hop test, Graph RAG selection and mode budgets. |
| 8 | `phase8_*.py` (plan, logic, modes, smoke, clean stop, preview stack) | Website plan test, tool precedence and mode budgets. |
| 9 | `phase9_*.py` (memory, jspace, graph, bench, prompts, router swap, moded, part3 modes and website, config and guard tests, clean stops, backups, tables, self-audit) | Final build checks, Part 2 and Part 3 runs, no-model route tests and the self-audit. |

The phase scripts with "no-model test" in the docstring are safe to read as examples of HTTP route
checks on temporary data: `phase9_config_validate_test.py`, `phase9_graph_tools_test.py`,
`phase9_memory_tools_test.py`, `phase9_paths_web_test.py`, `phase9_service_guard_test.py` and
`phase9_stop_ownership_test.py`. Some older phase smoke scripts point their temporary data at
the owner's data drive; read the docstring before running one, and prefer the test scripts.

## How a pass runs its checks

```
edit notes or code
      |
      v
python -B scripts\phase2_vault_check.py      (vault, links, public set)
python -B scripts\banned_names_scan_test.py  (names and machine name)
python -B scripts\no_hardcoded_pc_test.py    (no owner drive paths)
python -B scripts\doc_truth_checks.py        (counts and tables)
      |
      v
affected feature test only, when the change touches that feature
      |
      v
commit as MrBubba; never push without MrBubba
```

## Links

- [[Script Catalog - Website and Features]]
- [[API and Route Reference]]
- [[Release Process and Gate]]
- [[Clean Clone, Git LFS and History Hygiene]]
- [[Benchmarks Guide]]
- [[Test Suites and How to Run Them]]
- [[Regression Map and Test Evidence]]
- [[Browser QA and Headless Checks]]
- [[Vault Check and Doc Truth]]
- [[Index]]

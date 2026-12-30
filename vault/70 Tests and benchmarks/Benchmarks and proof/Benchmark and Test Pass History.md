# Benchmark and Test Pass History

Status: written 2026-12-30 for vault batch 3. Level: Historian and Maintainer. Path: P4.
Folder: `70 Tests and benchmarks\Benchmarks and proof\`.

A **pass** is one work session where the project changes, tests or writes something. Each pass has a report in the `GamePlan\` folder and a dated row in the logs. This note is the chronological index of passes 59 to 142 that touched benchmarks or tests. A **dry run** runs a feature without loading a model. **QA** means quality checks on the real page. The hub is [[Benchmarks]]. Full pass records are in [[QoL and Release Log]] and [[Phase 9 - Log]]. Plain meanings are in [[Words - Training, Benchmarks, Safety and Release]].

## Pass index (selected benchmark and test passes)

| Pass | Date | Change and outcome | Report |
| --- | --- | --- | --- |
| 59 | 2026-12-24 | Benchmarks page gains the full-system run for Modes A to D. Dry runs cover all four modes; no model load. | `GamePlan\59-full-system-benchmark.md` |
| 63 | 2026-12-25 | Browser review of Fine-tuner and Benchmarks at 1280 px and 375 px. Fixes to layout and wording. | `GamePlan\63-browser-review-fine-tuner-benchmarks.md` |
| 67 | 2026-12-25 | Front-door start and stop on 03 Models. 23 fake-stub checks; no model load request. | `GamePlan\67-front-door-start-stop-control.md` |
| 72 | 2026-12-25 | Public benchmark compare view. | `GamePlan\72-public-benchmark-compare.md` |
| 74 | 2026-12-25 | Full-stack public benchmark runs. | `GamePlan\74-full-stack-public-benchmarks.md` |
| 76 | 2026-12-25 | Outsider audit of fine-tuner honesty. | `GamePlan\76-finetuner-honesty-audit.md` |
| 88 | 2026-12-26 | Optional judge layer for diagnostic runs; code scores never change. | `GamePlan\88-optional-judge-layer.md` |
| 96 | 2026-12-26 | Public run stop, pause and resume controls. | `GamePlan\96-public-run-stop-pause-resume.md` |
| 97 | 2026-12-27 | Chat model choice, votes and panels; 25 new bench checks. | `GamePlan\97-chat-modes-votes-panels.md` |
| 98 | 2026-12-27 | Coding workspace tab; 105 checks. | `GamePlan\98-coding-workspace.md` |
| 99 | 2026-12-27 | Coding chat and change log; 62 checks with fake model and memory servers. | `GamePlan\99-coding-chat-and-change-log.md` |
| 99b | 2026-12-27 | No caps, paged reads and streaming writes; 118 workspace checks. | `GamePlan\99b-no-caps-paged-reads.md` |
| 100a, 100b | 2026-12-27 | Approval and thinking modes; long missions; 100 and 33 checks. | `GamePlan\100a-approval-and-thinking-modes.md`, `GamePlan\100b-long-missions.md` |
| 101, 102 | 2026-12-27 | Themes and dark mode; 28 theme checks and 40 screenshots; audit fixes. | `GamePlan\101-themes-and-dark-mode.md`, `GamePlan\102-audit-fixes.md` |
| 103a, 103b | 2026-12-27 | Slash commands and composer; history and search; 46 and 44 checks. | `GamePlan\103a-composer-and-commands.md`, `GamePlan\103b-history-and-search.md` |
| 104, 104b | 2026-12-27 | FreeDive computer use and vendored runtime; 14 and 8 checks. | `GamePlan\104-freedive-build.md`, `GamePlan\104b-freedive-runtime.md` |
| 105, 105b | 2026-12-27 | Agents, token usage, settings, reasoning, limits and concurrency; new agent, usage, settings, reasoning and limits suites. | `GamePlan\105-agent-hub-usage-settings.md`, `GamePlan\105b-reasoning-limits-concurrency.md` |
| 107 to 109 | 2026-12-27 | Skills, MCP tool servers and built-in browser; 22, 27 and 33 checks; fake MCP server and fake CDP harness. | `GamePlan\107-skills.md`, `GamePlan\108-mcp.md`, `GamePlan\109-browser.md` |
| 110 to 111 | 2026-12-27 | Computer use safety and POSIX rules; settings v2, themes and agent roles. | `GamePlan\110-computer-use-extras.md`, `GamePlan\111-settings-themes-agent-roles.md` |
| 116 | 2026-12-27 | Public-style suites: coding, tool calling and long context; 9 checks. | `GamePlan\116-public-benchmark-coverage.md` |
| 132c | 2026-12-28 | Theme audit fixes; retained theme browser QA; 17 checks live. | `GamePlan\132c-theme-fixes.md` |
| 134b, 135 | 2026-12-28 | Banned-name scan rewrite and clean-copy dry run with and without Git LFS. | `GamePlan\134b-recheck-fixes.md`, `GamePlan\135-release-dryrun-4.md` |
| 136 | 2026-12-28 | History rewrite for the owner name; launcher and fine-tuner checks in a clean clone. | `GamePlan\136-n7-n8-n11-fixes.md` |
| 137 | 2026-12-28 | Look pass: 198 screenshots at three widths in light and dark; 0 console errors. | `GamePlan\137-look-pass.md` |
| 138 to 141g | 2026-12-28 | Front-door swap, marketplaces, context limits, model ids, agents, compact chat, bench test repair and SkillsLLM. | `GamePlan\138-front-door-swap.md`, `GamePlan\141d-final-dryrun.md`, `GamePlan\141f-bench-test-fix.md` |
| 142a to 142i | 2026-12-29 | Live user walks, appearance, first start, QoL fixes and fixes for rows 12 to 27. | `GamePlan\142a-user-test.md`, `GamePlan\142k-fresh-clone.md` |
| 142k | 2026-12-29 | Fresh clone first start and live browser smoke; 25 first-start checks and 11 browser checks. | `GamePlan\142k-fresh-clone.md` |
| 142l to 142o | 2026-12-29 | Release gate fixes and safety polish; hard-coded path, licence and FreeDive shot fixes. | `GamePlan\142l-gate-3-fixes.md`, `GamePlan\142o-safety-polish.md` |
| 142p to 142s | 2026-12-29 | Release pack, model search in dropdowns, skill upload and trashcan delete, pack refresh. | `GamePlan\142s-release-pack-refresh.md` |
| 142v, 142w | 2026-12-29 | Startup fixes and test battery runner that writes the real test counts. | `GamePlan\142v-startup-fixes.md`, `GamePlan\142w-code-fixes.md` |

## How to read this table

A row names the pass, the date, the main change and the report file. The report holds the exact checks and results. The vault logs keep the failed runs too: for example the pre-fix J-Space matrix fail in [[Memory, J-Space and Graph Proofs]] and the kept test-check bug in [[Website and Launcher Proofs]].

## Worked example: trace pass 142k

Pass 142k is the fresh clone proof. Read `GamePlan\142k-fresh-clone.md`. It lists the clone command, the first-start answers, the six healthy ports, the clean stop and the second start. The test section names four suites and their real results, including the browser walk. The report is linked from [[Release Process and Gate]] and [[Clean Clone, Git LFS and History Hygiene]].

## Limits

- This index is selected, not a full copy of every pass. Older passes 1 to 58 and every fix pass 1 to 19 stay in [[Phase 9 - Log]] and the reports named there.
- Counts in a row are the counts at that pass. Later passes changed several suites, so do not read an old count as current.
- Reports live in `GamePlan\`, which ships with the repo; the logs folder does not.

## Links

- Hub: [[Benchmarks]]
- Siblings: [[Speed Benchmarks - 4B and Slot]], [[Speed Benchmarks - Ornith 9B]], [[Memory, J-Space and Graph Proofs]], [[Website and Launcher Proofs]]
- Related: [[Test Suites and How to Run Them]], [[Regression Map and Test Evidence]], [[Browser QA and Headless Checks]], [[Vault Check and Doc Truth]], [[QoL and Release Log]], [[Phase 9 - Log]], [[Release Process and Gate]], [[Words - Training, Benchmarks, Safety and Release]], [[Index]]

# Version and Pass Map

Status: written 2026-12-30 for vault batch 3. Level: Builder and Maintainer. Path: P4.
Folder: `80 Work on the project\Releases and publishing\`.

This note lists the exact versions the project ships and maps pass numbers to feature areas and notes. A **pass** is one work session where the project changes, tests or writes something. A **commit** is one saved version in Git with a short hash. A **pass map** is the index from a pass number to its report and its vault note. Plain meanings are in [[Words - Models and Engine]] and [[Words - Training, Benchmarks, Safety and Release]].

## Exact versions

| Part | Exact version | Facts | Where |
| --- | --- | --- | --- |
| Engine | llama.cpp b13435 | Version 1.2.0-dev, commit 0c93da0d7, Clang 22.1.8, Windows CUDA 13.5 build, 58 files, 846,131,318 bytes, MIT | `tools\llama.cpp\b13435\` |
| Model router | llama-swap v284 | Commit d243996, built 2026-12-17T06:14:48Z, 92 files, 47,892,884 bytes, MIT | `tools\llama-swap\v284\` |
| Computer use helper | FreeDive v0.6.2 | Optional, MIT plus Freefall portions, vendored Python runtime | `tools\freedive\` |
| App Python | Python 3.12 to 3.15 | Standard library only; runs the website, services and light tests | system Python |
| Training Python | Python 3.12.10 | Separate environment with the training packages | `requirements.txt` |
| Training packages | torch 2.11.0+cu128, transformers 5.27.1, peft 0.22.0, bitsandbytes 0.51.0, accelerate 1.16.0, safetensors 0.8.0, pillow 13.0.0, pyarrow 26.0.1, nltk 3.10.4, langdetect 1.0.9, gguf 0.19.0 | Pins for the fine-tuner and public benchmarks | `requirements.txt` |
| Shipped model files | 8 `.gguf` files | 12,707,151,680 bytes in total; sizes and licences in `MODEL-LICENCES.md` | `models\` on the local disk |
| Local test model | `qwen2.5-0.5b-instruct-q4_k_m.gguf` | 491,400,032 bytes; a 9th file for local tests only, never uploaded | `models\` on the local disk |
| Git LFS | 54 DLLs | 33 under llama.cpp b13435 and 21 under FreeDive vendor | `.gitattributes` |

The versions of the base models and their licences are in [[Main Brain - Bubba 4B]], [[Ornith - Bubba 9B]] and [[Licences in Plain Words]]. The engine build checks are in [[Llama.cpp Pre-flight]].

## How passes are named

- A work pass commit subject starts with `Pass` and the pass number, for example `Pass 142t-readme-top-bar` or `Pass 142w finish: align proof wording with the green full gate`.
- A vault batch commit subject starts with `Vault batch` and the batch number, for example `Vault batch 2: add 30 teaching notes and rewrite the hubs`.
- A report in `GamePlan\` is named `NN-short-name.md` for a number pass, or `NNletter-short-name.md` for a lettered pass, for example `142k-fresh-clone.md`.
- Vault batch 1 landed with pass 142u. Vault batch 2 landed at commit 53b59c5. Vault batch 3 is this 2026-12-30 batch.
- Branch is `main`. Pushes happen only when MrBubba asks on release day.

## Pass ranges to feature areas

| Pass range | Main area | Examples |
| --- | --- | --- |
| 0 to 19 | Plan, phases 0 to 9 and fix passes 1 to 19 | Phase logs, [[Phase 9 - Log]] |
| 46 to 58 | Fine-tuner, trainer sidecars, auto-merge | `46-website-finetuner-benchmarks.md`, `57-auto-merge-snapshots-rollback.md` |
| 59 to 96 | Benchmarks page, public benchmarks, diagnostic suites, judge | `59-full-system-benchmark.md`, `88-optional-judge-layer.md`, `96-public-run-stop-pause-resume.md` |
| 97 to 111 | Website feature passes: chat, coding, themes, tools, agents, settings | `97-chat-modes-votes-panels.md`, `98-coding-workspace.md`, `109-browser.md`, `111-settings-themes-agent-roles.md` |
| 112 to 135 | QA, themes, look, release dry runs | `116-public-benchmark-coverage.md`, `132c-theme-fixes.md`, `135-release-dryrun-4.md` |
| 136 to 142 | History check, look pass, model ids, user tests, release gates | `136-n7-n8-n11-fixes.md`, `137-look-pass.md`, `142a-user-test.md`, `142k-fresh-clone.md` |
| 142u, 142v, 142w | Docs rework, startup fixes, test battery runner | `142v-startup-fixes.md`, `142w-code-fixes.md` |

## Pass to note index

| Pass or batch | Report | Vault note |
| --- | --- | --- |
| 46, 57 | `GamePlan\46-website-finetuner-benchmarks.md`, `GamePlan\57-auto-merge-snapshots-rollback.md` | [[Fine-tuner and Benchmarks]] |
| 88 | `GamePlan\88-optional-judge-layer.md` | [[Diagnostic Benchmark Suites]] |
| 97 | `GamePlan\97-chat-modes-votes-panels.md` | [[Chat Model Choice Votes Panels]] |
| 98, 99, 99b | `GamePlan\98-coding-workspace.md`, `GamePlan\99-coding-chat-and-change-log.md`, `GamePlan\99b-no-caps-paged-reads.md` | [[Coding Workspace]] |
| 104, 104b | `GamePlan\104-freedive-build.md`, `GamePlan\104b-freedive-runtime.md` | [[FreeDive Computer Use]] |
| 107 to 109 | `GamePlan\107-skills.md`, `GamePlan\108-mcp.md`, `GamePlan\109-browser.md` | [[Skills]], [[MCP Tool Servers]], [[Built-in Browser]] |
| 116 | `GamePlan\116-public-benchmark-coverage.md` | [[Public-Style Suites]] |
| 132c | `GamePlan\132c-theme-fixes.md` | [[Themes]] |
| 135, 136 | `GamePlan\135-release-dryrun-4.md`, `GamePlan\136-n7-n8-n11-fixes.md` | [[Clean Clone, Git LFS and History Hygiene]] |
| 142d, 142k | `GamePlan\142d-first-start.md`, `GamePlan\142k-fresh-clone.md` | [[First Start Walkthrough]] |
| 142s | `GamePlan\142s-release-pack-refresh.md` | [[Release Notes, HF Upload and Public Set]] |
| Vault batch 2 | commit 53b59c5 | [[Index]] |

## Worked example: find the note for a pass

Suppose you read a report that says "pass 142k". Search the `GamePlan\` folder for a file starting with `142k`. You find `142k-fresh-clone.md`. Read its outcome section. Then open [[First Start Walkthrough]] for the plain-word lesson and [[QoL and Release Log]] for the dated log entry. If the report names a commit hash, compare it with `git log --oneline` on the `main` branch.

## Limits

- The pass ranges are a guide to where features were built. Later passes often touch an older area, so always read the latest note and the latest report for current facts.
- The hash for the current work is not fixed in this note. Use `git rev-parse HEAD` for the exact commit at any time.
- Passes before 46 are recorded in [[Phase 9 - Log]] and the Phase logs, not in this table.

## Links

- Hub: [[Release Process and Gate]]
- Related: [[Release Notes, HF Upload and Public Set]], [[Clean Clone, Git LFS and History Hygiene]], [[Main Brain - Bubba 4B]], [[Ornith - Bubba 9B]], [[Engine]], [[Benchmark and Test Pass History]], [[QoL and Release Log]], [[Fresh Project - Stack]], [[Licences in Plain Words]], [[Index]]

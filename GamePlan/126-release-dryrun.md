# Pass 126: clean-copy release dry run

Date: 2026-12-27. HEAD: `36b603dfa930b7a33ac2951e8dda6d54488d5d1e`. Copy folder: `E:\bubba-release-dryrun` (outside the repo, on `E:` only; deleted at the end). No byte was written to `C:`. No model was loaded, no training ran, no GPU work was done. The owner's live stack on 8080/8084/8087/8088/8089 was not touched. No push.

Evidence kept: `logs/126-release-dryrun/` (`copy-summary.json`, `start-bubba.out`, `stop-bubba.out`, `download-bubba-cmd-dryrun.out`, `download-bubba-sh-dryrun.out`, `no-hardcoded-pc-copy.out`, `website-fake-backend.out`).

**Result: a clean copy starts and works.** With the documented one-time generator step, the normal launcher start, placeholder model files and ports shifted into a free range, all six services came up, every page and page API loaded, a setting read and saved, chat replied through a fake backend, the benchmark card listed its suites, the Fine-tuner page opened and said what it needs, and the FreeDive page and health check answered. **11 gaps were found.** None of them stops the stack from starting, but four must be fixed before upload because a clone/upload would ship files that the docs say are excluded, a clean copy misses two public-style sample suites, banned product names are still in shipped text and the FreeDive service is not in the stop path.

## 1. What was copied and why

Shipped set rule, from `.gitignore`, `README.md` section 3 ("Not included"), `START.md` section 2, `download-bubba.cmd`/`.sh`, and the release reports (`GamePlan/114-release-blockers.md`, `115-licences-and-notices.md`, `117-cuda-and-openssl-licences.md`):

- Copy every tracked file (`git ls-files`, 3,338 files) **except** what the docs say is not in the public set: `BaseResearch/`, `logs/`, `backups/`, `private/`, `tmp/`, `models/`, `data/`, `training/`, `website/data/`, `benchmarks/data/`, `benchmarks/vendor/`, `benchmarks/runs/`, `.obsidian/`.
- Copied: **2,796 files, about 1.04 GB** (1,036,927,709 bytes after the run added logs and data). Top folders: `GamePlan/`, `LICENSES/`, `config/`, `research/`, `scripts/`, `tools/`, `vault/`, `website/` plus root files (`README.md`, `START.md`, `Start-Bubba.cmd`, `Stop-Bubba.cmd`, `download-bubba.cmd`, `download-bubba.sh`, `LICENSE`, `NOTICE`, `MODEL-LICENCES.md`, `THIRD-PARTY-NOTICES.md`, `VaultTeaching.md`, `requirements.txt`, `.gitignore`, `.gitattributes`).
- Skipped on purpose (542 tracked files): `logs/` 416 files (271 in `logs/124-walkthrough/`, 145 in `logs/125-walkthrough-fixes/`), `BaseResearch/` 120 files, `benchmarks/data/` 6 files.
- Not present in the copy because they are untracked/ignored: `.git`, `private/`, `models/`, `backups/`, `tmp/`, `website/data/`, `data/`, `training/`, `benchmarks/`. The clean copy had **no `models/`, `logs/`, `backups/`, `tmp/`, `website/data/`, `data/`, `memory/`, `jspace/`, `graph/`, `benchmarks/` or `training/`** at the start.

Copy-only test changes (never in the repo):

1. Ports shifted +10000 in the copy only (`scripts/service_guard.py` `PORTS` and the port numbers in `config/*.json`): llama-swap 18080, models 18081–18083, memory 18084/18085/18086, J-Space 18087, graph 18088, website 18089, FreeDive 18090. Reason: the owner's live stack held 8080, 8084, 8087, 8088, 8089 and the port map is not configurable (see G7).
2. Eight tiny placeholder files named like the 8 model files in `models/` (`GGUF-PLACEHOLDER-NOT-A-MODEL`). `scripts/start_bubba.py` `missing_files()` only checks that the files exist; no model was loaded. llama-swap reported all models `unloaded` and `/running` was `[]` the whole time.

Documented user path run in the copy: `python -B scripts/phase3_slot_config.py` (the one-time step in `START.md` section 5) → `python -B scripts/start_bubba.py --no-browser` → checks → `python -B scripts/stop_bubba.py`.

- Generator: exit 0, `config is valid: 7 model(s), 0 peer(s)`, wrote `config/llama-swap.yaml` with the copy's absolute paths.
- Launcher: exit 0. `[ok] memory 18084`, `[ok] jspace 18087`, `[ok] graph 18088`, `[ok] website 18089`, `[ok] freedive 18090`, `[ok] llama-swap 18080`.
- Stop: exit 0, HTTP 200 shutdown for website, graph, J-Space, memory; llama-swap stopped with its tree; all six copy ports closed after stop.

## 2. What came up

All of these were checked in the running copy (website base `http://127.0.0.1:18089`):

| Check | Result |
| --- | --- |
| Static pages/assets | `/` 200 (147,568 B), `/styles.css` 200, `/app.js` 200, `/theme-boot.js` 200, `/favicon.svg` 200, `/vendor/codemirror.bundle.js` 200 |
| Page sections in `/` | `id="chat"`, `id="page-finetune"`, `id="page-benchmarks"`, all 5 top tabs and Settings panels present |
| Service health | website, memory, J-Space, graph and FreeDive `/health` 200 with the right service name and port; llama-swap `/health` 200 `OK`, `/running` 200 `{"running":[]}` |
| Page APIs | `/api/status`, `/api/models`, `/api/services`, `/api/settings`, `/api/paths`, `/api/chat/list`, `/api/benchmarks/options`, `/api/benchmarks/public`, `/api/benchmarks/diagnostic`, `/api/finetune/options`, `/api/finetune/models`, `/api/freedive/state`, `/api/freedive/orchestrator`, `/api/computer/scope`, `/api/computer/state`, `/api/commands`, `/api/skills`, `/api/mcp`, `/api/themes`, `/api/agents` all 200 |
| Settings read and save | `/api/settings` 200 (13 sections, 567 settings). Saved `website.json::service.status_cache_s` 2.0 → 2.5 (200), read back 2.5, restored 2.0 (200); `config/website.json` value back to 2.0 |
| Chat page | `/api/chat/list` 200; with memory, J-Space, graph up and a fake OpenAI-compatible backend on the llama-swap port (no model), `POST /api/chat` returned 200 with `reply: "OK from fake backend"`, `chat_id`; `/api/chat/history?chat_id=…` 200 with both messages; `/api/chat/list` 200 with the chat (2 messages) |
| Chat with memory service down | `POST /api/chat` 503 with plain message: memory service is not running (expected dependency; chat needs the tool services up) |
| Benchmark card | `/api/benchmarks/options` 200: 8 system-check tests (`long_read_4k`, `long_read_32k`, `code_fix`, `tool_json`, `memory_recall`, `instruction_format`, `math_steps`, `plain_chat`); `/api/benchmarks/public` 200: 3 public-style suites (`livecodebench_style`, `bfcl_style`, `longctx_style`), 18 published benchmarks, 2 configurations, 4 serving modes; `/api/benchmarks/diagnostic` 200: 8 diagnostic suites S1–S8 |
| Fine-tuner page | `/api/finetune/options` 200: 2 engines (`dry_run` available, `local` available and "Needs the GPU"); 8 targets, each with `base_status: "folder missing"`, expected bytes (for example main 4B 9,319,828,096), download URL and a plain note; `/api/finetune/models` 200 |
| FreeDive page and health | `/api/freedive/state` 200: `installed: true`, `service_online: true`, `on: false`, `service_port: 18090`; FreeDive `/health` 200: `runtime_ready: true`; `/api/freedive/orchestrator` 200 with plain "off" message; `/api/computer/scope` 200, built-in defaults listed, owner entries empty |
| Downloader scripts | `bash download-bubba.sh --dry-run` exit 0; `download-bubba.cmd --dry-run` exit 0; both reported target folder, free space, 12,707,151,680 bytes needed, all 8 files PENDING (placeholders had the wrong size) and no network use |
| Drive choice rule | Copy `scripts/no_hardcoded_pc_test.py`: **4/4 PASS** (shipped config drive-neutral, deny list ships empty, no drive-block rule or private folder name in the public tree, fresh install blocks nothing and redirects nothing; the owner-private rule check is skipped with no private list). `bubba_paths.resolve_root` accepts any local drive as root (`C:/Bubba`, `D:/Apps/Bubba`, `E:/…`); default root resolves to the copy folder (`"."`); UNC is the only refusal. `download-bubba.*` accept any local target folder and default to `models\` next to the script. |
| Docs links | `README.md` 29 relative links, 0 broken; `START.md` 2 links, 0 broken |
| Python syntax floor | All 190 `scripts/*.py` parse with `ast.parse(feature_version=(3,11))`: 0 failures |

Not exercised: the default browser auto-open (the launcher ran with `--no-browser`; the browser-open helper is covered by the existing `scripts/launcher_check.py`); real model loading, real training/export and real GPU benchmarks (out of scope for this pass); the Windows `Start-Bubba.cmd` wrapper itself (the copy ran its target `scripts/start_bubba.py`; the `.cmd` only checks `python` and calls it).

## 3. Gaps found (11)

Every item names the file that must change.

**G1. `logs/` is tracked in git although docs say it is not in the public set (should not ship).** HIGH.
`git ls-files logs` = 416 files: `logs/124-walkthrough/` (271 PNG screenshots) and `logs/125-walkthrough-fixes/` (145 PNG/JSON), added with `git add -f`. Docs: `.gitignore` `/logs/`, `README.md` section 3, `START.md` section 2, `GamePlan/114-release-blockers.md` section 1. A person who clones or downloads the repo gets 416 extra files that the docs say are excluded. Fix: `git rm --cached -r logs` on a release branch (or move the evidence to `backups/` or a separate evidence repo); then confirm `git ls-files logs` is empty.

**G2. `BaseResearch/` is tracked in git although docs say it is not in the public set (should not ship).** HIGH.
`git ls-files BaseResearch` = 120 research notes (`BaseResearch/01-ai_Yi-1.5-9B-Chat.md`, `_index.md`, `_audit-final.md`, …). `.gitignore` lists `BaseResearch/`, `README.md` section 3 and `START.md` section 2 list it as left out. They also carry author-machine paths (`E:\Bubba\BaseResearch\`) and third-party product names. Fix: `git rm --cached -r BaseResearch`.

**G3. Public-style benchmark sample data is tracked but gitignored, and a clean copy built from the docs lacks it.** HIGH.
Tracked: `benchmarks/data/bfcl_style/manifest.json`, `sample.json`; `benchmarks/data/livecodebench_style/manifest.json`, `sample.json`; `benchmarks/data/longctx_style/manifest.json`, `spec.json`. `.gitignore` has `/benchmarks/data/` ("stay local (E: only)"), and `README.md`/`START.md` never say these 6 files ship. In the clean copy (no `benchmarks/` folder), `scripts/public_suites.py` `load_items` failed for `livecodebench_style` and `bfcl_style` with `FileNotFoundError: benchmarks\data\<suite>\sample.json` (lines 276, 380, 387); `scripts/benchmark_service.py` line 1247 uses `root/benchmarks/data` as `public_data_dir`. The benchmark card still listed the suites, but Quick sample runs of those two suites cannot work offline in a clean copy. Fix: ship the 6 files (remove `/benchmarks/data/` from `.gitignore` and say so in `README.md`/`START.md`) or download them in `scripts/fetch_public_benchmarks.py` and document that in `START.md`. The simplest fix is to ship them.

**G4. Banned product names are still in shipped text.** HIGH.
- `scripts/public_bench.py` lines 258, 268, 270, 365: "Claude 4.6 Opus as judge", "Claude Code harness", "Terminus-2 or Claude Code". These strings are served to the Benchmarks page by `/api/benchmarks/public` (`reference` notes), so they appear in the visible UI. Pass 124 only checked page text/JS and missed this Python data. Fix: reword those 4 lines (for example "an external frontier model as judge", "an agent harness").
- Across the copied tree the same kind of names (Claude, ChatGPT, Copilot, Windsurf, Gemini, Codex, …) appear 92 times, mostly in `GamePlan/` (for example `GamePlan/Audit-freedive-code.md` 16, `GamePlan/66-finetuning-datasets.md` 15, `GamePlan/Audit-freedive-tests.md` 11, `GamePlan/72-public-benchmark-compare.md` 6, `GamePlan/90-closing-audit-integrity.md` 4), in `vault/60 Website/Fine-tuning Datasets.md` (9), `vault/60 Website/Fine-tuner and Benchmarks.md` (6), `vault/Start Here.md` (2), `vault/70 Tests and benchmarks/Benchmarks.md` (2), four test scripts (`scripts/finetune_bench_test.py`, `scripts/website_settings_v2_test.py`, `scripts/website_mcp_test.py`) and `tools/freedive/README.md`. Fix: decide whether `GamePlan/` and `vault/` ship at all; if yes, sweep the note/plan files or state the exception. Either way fix `scripts/public_bench.py`.

**G5. Author-machine names and paths in shipped files.** MEDIUM.
- Forbidden personal name: 0 owner hits in code, config and docs. 2 hits are upstream third-party metadata that pass 115 restored on purpose: `tools/freedive/vendor/venv/Lib/site-packages/cryptography-51.0.1.dist-info/sboms/cryptography-rust.cyclonedx.json` line 610 (upstream author) and `.../pydantic-2.14.4.dist-info/METADATA` line 877 (upstream contributor). Do not edit these back; a literal public name scan must exclude `tools/` vendor metadata. No private do-not-touch entries, no GPU-unlock work name and no owner-private folder names are in the copy (`config/computer-scope.json` ships empty; `config/computer-scope-defaults.json` builds paths from environment variables, no drive hard-coded).
- Windows profile folder name in a text file: `GamePlan/113-user-walkthrough.md` contains a clone path with the owner's profile folder. Fix: replace with `<user>`.
- `E:\Bubba` appears in 118 files, almost all `GamePlan/` history reports (pass 114 kept these as history on purpose). If `GamePlan/` ships, decide that history is acceptable; if not, `git rm --cached -r GamePlan` or rewrite the paths.
- "MrBubba" is allowed and appears in `LICENSE`, `NOTICE`, `THIRD-PARTY-NOTICES.md`, `GamePlan/`, `vault/`.

**G6. FreeDive service is started but not in the stop path and not in the user docs.** MEDIUM.
`scripts/start_bubba.py` lines 93–94 starts `scripts/freedive_service.py` on `sg.SERVICE_PORTS["freedive"]` (8090). `scripts/stop_bubba.py` lines 33–39 (`PORTS`, `SERVICE_PORTS`, `ALL_PORTS`) and `stop_recorded_processes` list only website, graph, J-Space, memory, llama-swap and memory children; there is no freedive entry. `START.md` section 6 (start order), section 7 (check list "wait for [ok] for memory, J-Space, graph, website and llama-swap"; stop checks ports 8080, 8084, 8087, 8088, 8089) and `README.md` section 4 never mention FreeDive or 8090. In the two dry runs the freedive process was gone and port 18090 closed after stop, and Stop printed its fixed list without 8090; the stop script still neither stops FreeDive through `/admin/shutdown` nor verifies its port. Fix: add freedive to `scripts/stop_bubba.py` (shutdown POST + port check + message) and add it to `START.md`/`README.md`, or do not start it from `start_bubba.py` and start it on demand with FreeDive's switch.

**G7. README says ports come from `config/paths.json`; they do not, and there is no port setting.** MEDIUM.
`README.md` section 4: "The launcher, website and services read their folders and ports from `config/paths.json`." `config/paths.json` has folders only. Ports are a hard-coded map in `scripts/service_guard.py` lines 51–62 (8080–8090), and every service and `scripts/phase3_slot_config.py` checks its config port against that map. Because the owner's live stack held 8080/8084/8087/8088/8089, this dry run could only use the normal launcher after shifting `PORTS` and `config/*.json` in the copy (+10000). A user with any of those ports busy gets a loud start failure and cannot pick another port by editing config. Fix: correct the README sentence and say the port map lives in `scripts/service_guard.py`/`START.md` section 8; optionally add an `env`/config override later.

**G8. Fine-tuner real training and export need files the clean copy does not have, and no start-guide step gets them.** MEDIUM.
`config/finetune.json` (8 targets: `base_hf` under `training/base/...`; export notes say "the converter scripts in training/llama.cpp … are in place"; vision sample at `training/data/vision-sample`) and `scripts/export_finetune_model.py` line 153, `scripts/export_trainer_target.py` lines 116/291/408 rely on `training/`. `training/` is gitignored and absent in the copy; `/api/finetune/options` correctly reports `base_status: "folder missing"` with sizes and `base_url` for all targets and both engines, so the page says what it needs. What is missing is the user path: `scripts/fetch_trainer_bases.py` exists and downloads the safetensors bases, but `START.md` and `README.md` never mention it, and nothing in the copy gets the llama.cpp converter scripts for `training/llama.cpp`. Fix: add a short "Get trainer bases and converters" step to `START.md`/`README.md` (or a script that fetches the b13435 converter scripts), and adjust the `config/finetune.json` notes so they do not say the converters are already in place.

**G9. Python minimum does not match between start docs and package pins.** LOW–MEDIUM.
`START.md` section 1 and `README.md` section 2 say "Python 3.11 or newer" (tested with 3.15.2). `requirements.txt` header says "Python 3.12", and `vault/00 Start here/Python Requirements.md` says the pinned packages are for "a Python 3.12 environment" / "in a Python 3.12 environment". All `scripts/*.py` (190 files) parse with Python 3.11 syntax and the small services use only the standard library, so 3.11 is fine for the launcher and site; the trainer/export/benchmark packages are pinned/tested on 3.12 only. Fix: say "Python 3.11 or newer for the launcher and site; Python 3.12 for the trainer, export and public-benchmark packages" in `START.md` and `README.md`. No Node version is needed to run the app (Node is only used for a developer JS syntax check and is never mentioned in the start docs; nothing in the shipped runtime calls Node).

**G10. Git LFS delivery and counts.** MEDIUM.
`git lfs ls-files` shows **54** LFS files (not 33 as `START.md` section 3 says): the three big llama.cpp DLLs plus 51 DLLs/DLL-like binaries under `tools/freedive/vendor/` matched by `tools/**/*.dll`. All 54 are materialised in a normal clone, but a repo ZIP/archive export without LFS gives pointer text files instead of DLLs, and the tools folder is about 894 MB of the LFS budget. `START.md` says "Git LFS first" for a clone only. Fix: update the LFS count in `START.md`; before upload, check that the Hugging Face repo keeps the DLLs as real files and that the GitHub upload is within LFS quota/bandwidth, and add one line to `START.md` that a ZIP download without LFS gives pointer files (use `git clone` + `git lfs install`).

**G11. Small doc/reference mismatches.** LOW.
- `START.md` section 3 says versions and hashes come from `logs/phase1-download.log`, `logs/phase1-engine-version.txt`, `logs/phase1-llama-swap-version.txt`, and section 4 from `logs/phase1-models-sha256.txt`, `logs/phase1-models.txt`, `logs/phase2-extra-models-sha256.txt`; `README.md` section 6 cites `logs/phase2-benchmarks.txt`. None of those logs ship (the README says so for its own line; START does not). Fix: say "in the author's build logs (not shipped)" or copy the hash lines into `START.md`.
- `research/do-not-touch-sources.md` (tracked, copied) cites sources for `research/do-not-touch-linux-macos.json`, which is not tracked and not in the copy. Fix: ship the JSON or remove the dangling file.
- `START.md` section 5 places `python -B scripts/phase3_slot_config.py` "before `Start-Bubba.cmd`" right after a clone, but the generator stops with `slot model file does not exist` until the 8 model files are in `models/` (`scripts/phase3_slot_config.py` `load_drafter`/`load_ornith`/`load_memory`). `README.md` section 3 gets the order right ("after the model download"). Fix: move that step after section 4 in `START.md`.
- `README.md` section 3 lists `BaseResearch/`, `logs/`, `tmp/`, `private/` as not included, which is correct for the docs set but not for a git clone today (G1, G2).

Things checked that are **not** gaps: `config/serving-auth.json` and `config/llama-swap.runtime.yaml` are ignored and absent in the copy (site works with the serving key off); `tools/freedive/vendor/venv/python.exe` runs without `pyvenv.cfg`/`Scripts` (Python 3.12.10, FreeDive `runtime_ready: true`); empty runtime folders (`logs/`, `website/data/`, `memory/`, `jspace/`, `graph/`, `data/freedive/`, `backups/`) are created on demand by the services (verified); licence files listed in `LICENSES/README.md`, `NOTICE` and `THIRD-PARTY-NOTICES.md` exist in the copy; `config/llama-swap.yaml` in git uses relative paths (regenerated for the copy's own root by the generator).

## 4. Ranked list: fix before upload

1. **G1 + G2** — remove `logs/` (416 files) and `BaseResearch/` (120 files) from git. A clone must match the "not included" list. This is the largest leak and the easiest fix.
2. **G3** — ship the 6 files under `benchmarks/data/` (remove the ignore rule and say they ship) so `livecodebench_style` and `bfcl_style` Quick samples work in a clean copy. Without this two of three public-style suites fail offline.
3. **G4** — remove the 4 "Claude"/"Claude Code" strings in `scripts/public_bench.py` (visible in Benchmarks); decide and sweep the banned names in `GamePlan/` and `vault/` (92 hits) or exclude those folders.
4. **G5** — replace the profile path in `GamePlan/113-user-walkthrough.md`; keep the 2 upstream vendor metadata files as they are and exclude `tools/` vendor metadata from a literal name scan; confirm `GamePlan/` history paths are acceptable or exclude `GamePlan/`.
5. **G6 + G7** — add FreeDive (8090) to `scripts/stop_bubba.py` and to `START.md`/`README.md`, or start it only on demand; fix the README sentence about ports and document the fixed port map in `scripts/service_guard.py`.
6. **G8 + G9** — document how to get trainer bases (`scripts/fetch_trainer_bases.py`) and llama.cpp converter scripts for `training/`; correct the Python 3.11 vs 3.12 wording in `START.md`/`README.md`.
7. **G10** — verify the HF/GitHub download path gives real DLLs (not LFS pointers), check LFS quota/size, update the "33 DLLs" count to 54.
8. **G11** — small doc fixes: START source-log wording and step order, dangling `research/do-not-touch-linux-macos.json` reference.

## 5. Checks run (no model, no GPU, no stack in the repo)

| Check | Result |
| --- | --- |
| Copy generator `python -B scripts/phase3_slot_config.py` | exit 0, `config is valid: 7 model(s), 0 peer(s)` |
| Copy launcher `python -B scripts/start_bubba.py --no-browser` | exit 0, 6 services `[ok]` |
| Copy stop `python -B scripts/stop_bubba.py` | exit 0, 4 HTTP 200 shutdowns, llama-swap tree stopped, 6 copy ports closed |
| Pages, page APIs, settings read/save/restore, benchmarks options, fine-tuner options, FreeDive state/health, chat with fake backend | all PASS (table in section 2) |
| `scripts/no_hardcoded_pc_test.py` in the copy | 4/4 PASS |
| Drive choice checks (`bubba_paths.resolve_root`, downloader defaults/targets) | any local drive allowed including `C:`; default `"."` / `models\`; UNC refused |
| `README.md`/`START.md` relative links | 29/29 and 2/2 resolve |
| `download-bubba.sh --dry-run`, `download-bubba.cmd --dry-run` in the copy | exit 0, 8 files PENDING, no network |
| `ast.parse(feature_version=(3,11))` on 190 `scripts/*.py` | 0 failures |
| Live stack on 8080/8084/8087/8088/8089 | untouched; copy used 18080–18090 |
| Copy folder | deleted; small evidence in `logs/126-release-dryrun/` |

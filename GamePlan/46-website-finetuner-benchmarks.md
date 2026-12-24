# 46 — Website fine-tuner and Benchmarks tab

Date: 2026-12-24. No model was loaded, no GPU work was done, no real training run was started. Backups before edits: `scripts\backup.py --label "website fine-tuner and Benchmarks tab before edits"` → slot1 `backups\slot1\2026-12-24` (rotated history; the slot was reused for a later backup; 195 files / 4,376,421 bytes; log `logs\finetune-benchmarks-backup.txt`), and during the review pass → slot2 `backups\slot2\2026-12-24` (205 files / 4,741,652 bytes; log `logs\finetune-benchmarks-audit-backup.txt`). Vault note: `vault\60 Website\Fine-tuner and Benchmarks.md`; details also in [[Trainer Website]], [[Benchmarks]], [[Server and Ports]], [[Words List]], [[Index]], [[Start Here]] and [[Phase 9 - Log]] section 43.

## What was built

**07 Fine-tuner tab** (`website\index.html`, `website\styles.css`, `website\app.js`; `scripts\finetune_service.py`, `scripts\finetune_worker.py`, `config\finetune.json`):

- Pick a base model from scanned `.gguf` files in the `models` folder or type any local `.gguf` path on any drive (UNC rejected); universal on Windows and Linux, no drive forced.
- Pick or save a dataset (`.txt`, `.md`, `.jsonl`, `.json`; load a file into the text box or paste text; saved names never overwrite; bad pasted JSONL/JSON returns 400 and leaves no file).
- Model-appropriate suggested settings, context 4,096 to 262,144 tokens (4k to 256k presets; limits read from `config\finetune.json`), LoRA rank, learning rate, batch size, gradient accumulation, target steps and checkpoint interval.
- GPU and RAM readings. The RAM budget slider is shown only for the local trainer when the model does not fit the free GPU reading or there is no GPU reading; default 60%, top 60%.
- Checkpoint output folder can be any existing writable local folder on any drive; each run gets its own run-id subfolder so old checkpoints are never overwritten.
- Start run, live progress, pause, resume, stop, resume a stopped run the next night (sessions recorded), saved runs and checkpoints on disk. Dry run is the default and loads no model; it writes real run records, progress, events and text checkpoints. The local trainer adapter runs `local_trainer_command` from `config\finetune.json`, keeps quoted Windows paths whole, passes `{checkpoint_every}`, and requires a GPU and an installed trainer. On website shutdown, active workers and workers left running by an earlier website process are stopped.

**08 Benchmarks tab** (`scripts\benchmark_service.py`, `config\benchmark-tests.json`, same website files):

- One list of 8 project benchmark tests (`long_read_4k`, `long_read_32k`, `code_fix`, `tool_json`, `memory_recall`, `instruction_format`, `math_steps`, `plain_chat`), each with 2 readable checks and its source.
- Choose a model ID, mark the run base or fine-tuned, optionally link a fine-tune run, pick tests. Real runs wait for the GPU: the tab says plainly that these tests need the GPU, wait for the GPU and will not run now; a real run request returns HTTP 409 with `waiting_for_gpu: true` and creates no record while the GPU or llama-swap is not ready.
- The real runner creates the run folder and saves a starting `run.json` before the first request, updates `run.json` and `run.md` after each test, saves replies in `responses.jsonl`, and keeps a failed partial run readable if a request fails mid-run.
- Check pass rules are strict where the prompt asks for a shape: one JSON object for tool calls, exactly three non-empty lines with no digits for the rivers check, exact answers for "only" / code-only / city-only / letter prompts, and a strict note-letter pattern for the long-context check.
- Dry run gives clearly marked sample scores (`dry_run: true`), not measurements: each test score is the percent of sample checks passed (for 2 checks: 50 or 100), and a fine-tuned sample passes one more sample check than the base sample for the same model string, so the compare view shows a gain.
- Every run is saved in its own folder `benchmarks\runs\<run-id>\` with `run.json` (full record, indented, including a snapshot of every test prompt and pass rule) and `run.md` (human-readable table plus Test rules), plus `responses.jsonl` for a real run. Old runs are kept and never overwritten.
- Base-vs-fine-tuned compare view with per-test base score, fine-tuned score, difference and average difference, with a dry-run warning where it applies.

**API added**: `GET /api/finetune/options`; `POST /api/finetune/suggest`; `POST /api/finetune/datasets`; `GET`/`POST /api/finetune/runs`; `GET /api/finetune/runs/<id>`; `POST /api/finetune/runs/<id>/control` (pause, resume, stop); `POST /api/finetune/runs/<id>/resume`; `GET /api/benchmarks/options`; `POST /api/benchmarks/run`; `GET /api/benchmarks/runs`; `GET /api/benchmarks/compare`.

**Site**: now 8 tabs (01–08), 4 files / 157,493 bytes (index 29,594 + CSS 52,213 + JS 75,181 + favicon 505); no external URLs; phone tab bar uses a 4-column grid (2 rows for 8 tabs); routes listed in `/docs`.

## Commits

- `e580864` — Add the website fine-tuner tab and trainer service (stage 1: fine-tuner, worker, config, tab HTML/CSS/JS, website routes).
- `d39b9ea` — Add the Benchmarks tab with saved runs and base-vs-fine-tuned view (stage 2: benchmark service, catalog, tab UI, routes).
- `d23326c` — Add the fine-tuner proof, update vault and README, fix the learning-rate field.
- `93f98c9` — Add report 46 for the website fine-tuner and Benchmarks tab.
- Final commit — review fixes and the updated report/notes; see `git log` for the exact hash (`git status` clean at end).

## Proof (no real train, no model load)

- `python -B scripts\finetune_bench_test.py` → **PASS 68/68** on the final files. The test runs the real website service on a temp port with temp config and temp data and proves: tabs and no external URLs; options, presets, RAM bounds and context limits from config; dataset save and no overwrite; bad pasted JSONL returns 400 and leaves no file; suggest and 400 validation (bad context 2048/524288, RAM 61, local engine not set up, UNC, missing model/dataset); dry run start, progress, pause, resume, stop, resume to completion; sessions `[paused, stopped, completed]`; checkpoints never overwritten; events and record fields; worker exited; pause-after-complete rejected; output-drive choice; second run in a new folder with the old one kept; benchmark catalog and 8 GPU tests; GPU wait banner; real request 409 `waiting_for_gpu` and no run created; dry base/fine/third runs; strict answer rules; dry scores matching check counts; readable `run.json` and `run.md` with Test rules; dry-run marking; old run file hashes unchanged; compare 8 rows, difference arithmetic, gain shown (sample base average 62.5, fine-tuned 100, average difference 37.5), dry-run note; bad input 400/404; real runner path over a fake local llama-swap server with a ready stub (no model, no GPU): 2 tests / 4 replies saved; mid-run HTTP 500 failure saves a failed partial run with 1 test kept; orphan worker stopped by a new service's `shutdown()`; quoted Windows local command parsing with `{checkpoint_every}`; restart keeps both fine-tune runs (2) and benchmark runs (3); live `website\data\` empty. Logs: `logs\finetune-bench-test.json`, `logs\finetune-bench-test.txt`, copies in `logs\finetune-bench-test-evidence\`.
- `python -B scripts\phase8_logic_check.py` → PASS 20/20 (`logs\phase8-logic-check.json`).
- `python -B scripts\phase8_smoke.py` → PASS 36/36 on the final 157,493 bytes (`logs\phase8-smoke.json`).
- `node --check website\app.js` → pass.
- Vault check: `python -B scripts\phase2_vault_check.py` → 14/14 PASS, 0 issues after these notes.
- Browser preview on temp port 18089 with sample dry-run data: both tabs shown at 1280 px, zero console errors, Fine-tuner form and saved run visible, Benchmarks wait banner, 8 tests, saved runs and base-vs-fine-tuned table visible. The preview showed the learning-rate input invalid (`min`/`step` mismatch and a long float from the suggest JSON); fixed `step="any"` and rounded display value to `0.0002`, checked valid after reload.
- Review fixes applied after one read-only review: real runner folder/record order and partial saving, strict pass rules, dry score consistency, invalid dataset cleanup, orphan worker shutdown, quoted local command parsing and `{checkpoint_every}`, config context limits, per-run Resume steps, GPU notice preservation.
- End state: ports 8080–8089 closed, no Python or llama process left, live `website\data\` empty, git tree clean. Log: `logs\website-finetune-benchmarks-clean-stop.txt`.

## Not done / needs the owner's GPU

- **Real training**: no ML runtime is installed (checked earlier: torch, transformers, peft, datasets, numpy, psutil absent) and `local_trainer_command` is `null`. The local engine is built as an adapter and returns a clear error when not set up; it was not run against a real trainer and pause/stop ends the trainer process rather than calling a trainer-side checkpoint hook. The owner must set the command, install a trainer, and start the run himself with the GPU.
- **Real benchmark run**: the runner path and mid-run failure handling are proved over a fake local llama-swap server, but no real model run was made. Real runs need the GPU and llama-swap serving the chosen model; while the GPU/llama-swap is not ready, the site refuses with HTTP 409 and creates no record.
- **Benchmark catalog scope**: the tab's 8 tests are readable 2-check chat tests covering the project's test areas (reading, coding, tools, memory, instructions, reasoning, chat). The older raw benchmark scripts and speed rows in the vault (tok/s timing rows, the 18-fact and 120-fact sets, the J-Space matrix and graph plan) are not run from this tab.
- **Real model IDs**: the benchmark tab reads model IDs from llama-swap `/v1/models`; live values were not fetched in this pass because llama-swap was offline (dry-run sample data used model strings only).
- **Not touched**: real `website\data\`, live site on 8089, live config, model files, GPU state.

# 46 — Website fine-tuner and Benchmarks tab

Date: 2026-12-24. No model was loaded, no GPU work was done, no real training run was started. Backup before edits: `scripts\backup.py --label "website fine-tuner and Benchmarks tab before edits"` → slot1 `backups\slot1\2026-12-24` (195 files / 4,376,421 bytes); log `logs\finetune-benchmarks-backup.txt`. Vault note: `vault\60 Website\Fine-tuner and Benchmarks.md`; details also in [[Trainer Website]], [[Benchmarks]], [[Server and Ports]], [[Words List]], [[Index]], [[Start Here]] and [[Phase 9 - Log]] section 43.

## What was built

**07 Fine-tuner tab** (`website\index.html`, `website\styles.css`, `website\app.js`; `scripts\finetune_service.py`, `scripts\finetune_worker.py`, `config\finetune.json`):

- Pick a base model from scanned `.gguf` files in the `models` folder or type any local `.gguf` path on any drive (UNC rejected); universal on Windows and Linux, no drive forced.
- Pick or save a dataset (`.txt`, `.md`, `.jsonl`, `.json`; load a file into the text box or paste text; saved names never overwrite).
- Model-appropriate suggested settings, context 4,096 to 262,144 tokens (4k to 256k presets), LoRA rank, learning rate, batch size, gradient accumulation, target steps and checkpoint interval.
- GPU and RAM readings. The RAM budget slider is shown only for the local trainer when the model does not fit the free GPU reading or there is no GPU reading; default 60%, top 60%.
- Checkpoint output folder can be any existing writable local folder on any drive; each run gets its own run-id subfolder so old checkpoints are never overwritten.
- Start run, live progress, pause, resume, stop, resume a stopped run the next night (sessions recorded), saved runs and checkpoints on disk. Dry run is the default and loads no model; it writes real run records, progress, events and text checkpoints. The local trainer adapter runs `local_trainer_command` from `config\finetune.json` and requires a GPU and an installed trainer.

**08 Benchmarks tab** (`scripts\benchmark_service.py`, `config\benchmark-tests.json`, same website files):

- One list of 8 project benchmark tests (`long_read_4k`, `long_read_32k`, `code_fix`, `tool_json`, `memory_recall`, `instruction_format`, `math_steps`, `plain_chat`), each with 2 readable checks and its source.
- Choose a model ID, mark the run base or fine-tuned, optionally link a fine-tune run, pick tests. Real runs wait for the GPU: the tab says plainly that these tests need the GPU, wait for the GPU and will not run now; a real run request returns HTTP 409 with `waiting_for_gpu: true` and creates no record while the GPU or llama-swap is not ready.
- Dry run gives clearly marked sample scores (hash-based, base 45–80, fine-tuned +4–18 gain for the same model string), not measurements.
- Every run is saved in its own folder `benchmarks\runs\<run-id>\` with `run.json` (full record, indented) and `run.md` (human-readable table), plus `responses.jsonl` for a real run. Old runs are kept and never overwritten.
- Base-vs-fine-tuned compare view with per-test base score, fine-tuned score, difference and average difference, with a dry-run warning where it applies.

**API added**: `GET /api/finetune/options`; `POST /api/finetune/suggest`; `POST /api/finetune/datasets`; `GET`/`POST /api/finetune/runs`; `GET /api/finetune/runs/<id>`; `POST /api/finetune/runs/<id>/control` (pause, resume, stop); `POST /api/finetune/runs/<id>/resume`; `GET /api/benchmarks/options`; `POST /api/benchmarks/run`; `GET /api/benchmarks/runs`; `GET /api/benchmarks/compare`.

**Site**: now 8 tabs (01–08), 4 files / 157,455 bytes after the browser fix below (index 29,594 + CSS 52,213 + JS 75,143 + favicon 505); no external URLs; phone tab bar uses a 4-column grid (2 rows for 8 tabs); routes listed in `/docs`.

## Commits

- `e580864` — Add the website fine-tuner tab and trainer service (stage 1: fine-tuner, worker, config, tab HTML/CSS/JS, website routes, proof script base).
- `d39b9ea` — Add the Benchmarks tab with saved runs and base-vs-fine-tuned view (stage 2: benchmark service, catalog, tab UI, routes).
- Final commit — vault notes, README, this report, and the learning-rate field fix seen in the preview. See `git log` for the exact hash (`git status` clean at end).

## Proof (no real train, no model load)

- `python -B scripts\finetune_bench_test.py` → **PASS 58/58** on the final files. The test runs the real website service on a temp port with temp config and temp data and proves: tabs and no external URLs; options, presets, RAM bounds; dataset save and no overwrite; suggest and 400 validation (bad context 2048/524288, RAM 61, local engine not set up, UNC, missing model/dataset); dry run start, progress, pause, resume, stop, resume to completion; sessions `[paused, stopped, completed]`; checkpoints never overwritten; events and record fields; worker exited; pause-after-complete rejected; output-drive choice; second run in a new folder with the old one kept; benchmark catalog and 8 GPU tests; GPU wait banner; real request 409 `waiting_for_gpu` and no run created; dry base/fine/third runs; readable `run.json` and `run.md`; dry-run marking; old run file hashes unchanged; compare 8 rows, difference arithmetic, gain > 0 on all tests, average difference 6.5, dry-run note; bad input 400/404; restart keeps both fine-tune runs (2) and benchmark runs (3); live `website\data\` empty. Logs: `logs\finetune-bench-test.json`, `logs\finetune-bench-test.txt`, copies in `logs\finetune-bench-test-evidence\`.
- `python -B scripts\phase8_logic_check.py` → PASS 20/20 (`logs\phase8-logic-check.json`).
- `python -B scripts\phase8_smoke.py` → PASS 36/36 (`logs\phase8-smoke.json`; 157,420 bytes before the learning-rate input fix; rerun on the final 157,455 bytes).
- `node --check website\app.js` → pass.
- Vault check: `python -B scripts\phase2_vault_check.py` → 14/14 PASS, 0 issues after these notes (recorded in the final state check).
- Browser preview on temp port 18089 with sample dry-run data: both tabs shown at 1280 px, zero console errors, Fine-tuner form and saved run visible, Benchmarks wait banner, 8 tests, saved runs and base-vs-fine-tuned table visible. The preview showed the learning-rate input invalid (`min`/`step` mismatch and a long float from the suggest JSON); fixed `step="any"` and rounded display value to `0.0002`, checked valid after reload.
- End state: ports 8080–8089 closed, no Python or llama process left, live `website\data\` empty, git tree clean. Log: `logs\website-finetune-benchmarks-clean-stop.txt` (see final state check).

## Not done / needs the owner's GPU

- **Real training**: no ML runtime is installed (checked: torch, transformers, peft, datasets, numpy, psutil absent) and `local_trainer_command` is `null`. The local engine is built as an adapter and returns a clear error when not set up; it was not run against a real trainer. The owner must set the command, install a trainer, and start the run himself with the GPU.
- **Real benchmark run**: the GPU runner is built, but it needs the GPU and llama-swap serving the chosen model; no real model run was made. While the GPU/llama-swap is not ready, the site refuses with HTTP 409 and creates no record.
- **Real model IDs**: the benchmark tab reads model IDs from llama-swap `/v1/models`; live values were not fetched in this pass because llama-swap was offline (dry-run sample data used model strings only).
- **Not touched**: real `website\data\`, live site on 8089, live config, model files, GPU state.

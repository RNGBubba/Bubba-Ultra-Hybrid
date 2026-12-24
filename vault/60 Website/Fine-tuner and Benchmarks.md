# Fine-tuner and Benchmarks

Status: **built and proved with dry runs on 2026-12-24** (no model load, no GPU work). Two new website tabs: **07 Fine-tuner** and **08 Benchmarks**. Source: `logs\finetune-bench-test.json` (PASS 58/58) and the backup log `logs\finetune-benchmarks-backup.txt`.

Part: Website. Folder: `60 Website\`.

This note teaches the two tabs in plain words. Read [[Trainer Website]] first for the rest of the site, and [[Words List]] for any word you do not know.

## Words used here

- **Base model**: the model file you start from, before any training. It is a `.gguf` file, the single-file model format that llama.cpp reads. In the fine-tuner the base model is the file you pick from the `models` folder or type as any local `.gguf` path.
- **Fine-tuning**: more training on top of a base model so it learns your own text. The result is a **fine-tuned model**.
- **LoRA adapter**: a small set of extra weights that training adds to a base model. The **LoRA rank** is its size setting: a larger rank learns more detail and uses more memory. The default here is 16.
- **Checkpoint**: a saved copy of the training state at one step, so a run can stop and pick up later. Each dry-run checkpoint is a small text file named `checkpoint_sNN_SSSSS.json` (step number and 5-digit step count). Real training would save adapter checkpoints at the same points.
- **Step**: one training update. **Target steps** is how many updates the run plans to do. **Loss** is the training error number; it should fall as a run learns.
- **Dataset**: the text file you train on. The fine-tuner accepts `.txt`, `.md`, `.jsonl` and `.json`; pasted text is saved as a `.txt` dataset with a new name so an old file is never overwritten.
- **Context**: the amount of text the model can see at one time, in tokens (small pieces of text). The fine-tuner offers 4k to 256k (4,096 to 262,144 tokens).
- **RAM budget**: the share of system memory a local trainer may use. It is only shown when a local trainer really needs system memory (when the model does not fit free GPU memory or there is no GPU reading). The default is 60%, and 60% is the top value.
- **GPU**: the graphics card chip that speeds up model work. **DRY RUN**: a run that uses no model and no GPU. Here the dry run writes real records, progress, events and text checkpoints so the whole flow can be checked safely before real training.
- **Benchmark**: a fixed test that gives a model a score to compare. In the Benchmarks tab each benchmark test has 2 plain checks; the score is the percent of checks passed (0 to 100).
- **GPU wait state**: the rule that a real benchmark run waits until the GPU and llama-swap are free and ready. The tab says so plainly and does not run now.

## What the Fine-tuner tab does

Tab 07 is the website front for training runs. The flow is:

1. **Pick the base model**: choose one of the `.gguf` files found in the `models` folder, or type any local `.gguf` path on any drive (Windows or Linux; a network UNC path is rejected).
2. **Pick or load a dataset**: choose a saved dataset, type a local dataset path, use **Load a dataset text file** to read a file into the text box, or paste text and press **Save text as dataset**. Saved datasets go in the data folder under `finetune\datasets\`.
3. **Choose settings**: the site suggests safe starting settings for the chosen model (`POST /api/finetune/suggest`): context, LoRA rank, learning rate, batch size, gradient accumulation, target steps, checkpoint interval. Context accepts only 4,096 to 262,144 tokens in the seven presets from 4k to 256k. The **RAM budget** slider appears only for the local trainer when the model does not fit the GPU reading or no GPU reading exists; it defaults to 60% and cannot go above 60%.
4. **Choose where checkpoints go**: leave the folder blank to keep checkpoints inside the run folder, or pick any existing writable folder on any drive. Each run gets its own run-id subfolder, so old checkpoints are never overwritten.
5. **Start a run**: the website starts a separate worker process (`scripts\finetune_worker.py`) and returns a run record at once.
6. **Watch live progress, pause, stop and resume**: the run card shows percent, step, loss, checkpoint count and session history. **Pause** saves a checkpoint and stops at a safe point; **Resume** continues from the saved step; **Stop** ends the worker cleanly so a later night can resume the same run; **Resume** starts a new session on the same run folder. Pause, stop and resume work on saved runs after a website restart too.

### Engines

- **Dry run** (default): loads no model and does no GPU work. It walks the real state machine (`queued`, `running`, `paused`, `stopped`, `completed`, `failed`), writes real run records, `progress.json`, `events.jsonl` and text checkpoints, and records each pause/resume/stop session. Pause and stop requests are handled between steps; a resumed run starts at its saved step and adds a new session. A run cannot be paused after it completes.
- **Local trainer**: the real-training path. It runs the command in `local_trainer_command` from `config\finetune.json`, requires a GPU and an installed trainer, writes adapter checkpoints at the checkpoint interval, and resumes from the last saved checkpoint. **It is not set up in this pass**: the command is `null`, the option is disabled in the site, and a start request for it returns a clear 400 error. A real training run is never started by this build; the owner starts it himself.

### Files on disk

Each fine-tune run lives in its own folder under `<data_dir>\finetune\runs\<run-id>\` (`website\data\` in the live site, but the test proof uses a temp data folder). The folder holds `run.json` (the full record: model, dataset, settings, state, sessions, checkpoints), `progress.json` (latest step and loss), `events.jsonl` (one JSON line per event), and the checkpoints. Run IDs look like `ft-YYYYMMDD-HHMMSS-hex6`.

## What the Benchmarks tab does

Tab 08 is the place to benchmark a base model, fine-tune it, then benchmark the fine-tuned model and read the gain.

- **One test list**: all 8 project benchmark tests live in `config\benchmark-tests.json`, written in plain words with their source phase: `long_read_4k`, `long_read_32k`, `code_fix`, `tool_json`, `memory_recall`, `instruction_format`, `math_steps`, `plain_chat`. Each test has 2 checks and a prompt style, and the file says which project tests it is based on.
- **GPU tests wait**: every test needs the GPU because a real run loads the chosen model through llama-swap. The tab shows a plain banner: these tests need the GPU, they wait for the GPU and will not run now. A real run request first checks `gpu_wait_state()` (nvidia-smi and llama-swap `/health`); if the GPU is busy, free memory is under 256 MiB, or llama-swap is offline, the site returns HTTP 409 with `waiting_for_gpu: true`, a plain reason, and creates no run record.
- **Real runs**: a real run uses a model ID that must exist in llama-swap's `/v1/models`, runs the checks, saves the model's replies in `responses.jsonl`, and writes the scores. Real model work needs the owner's GPU and is not run by this build.
- **Dry run (sample scores)**: the dry run loads no model and is marked `dry_run: true` in every saved file. It makes sample scores from a hash of the model name, test and variant: base is 45 to 80, and a fine-tuned run for the same model string gets a +4 to +18 gain. The run file, the run note and the page all say plainly that these are sample scores, not measurements.
- **Saved runs, never overwritten**: each run gets its own folder `<data_dir>\benchmarks\runs\<run-id>\` with `run.json` (full record: model ID, base or fine-tuned, date, label, linked fine-tune run, per-test scores and checks, average, dry-run flag) and `run.md` (the same record in a readable table). Run IDs look like `bm-YYYYMMDD-HHMMSS-hex6`. Old runs stay on disk and are never replaced.
- **Base against fine-tuned**: **Compare** shows two chosen runs side by side with a row for each test: base score, fine-tuned score and the difference (fine-tuned minus base), plus the average difference. If either run is a dry run, the table says the numbers are sample scores only.

## Files and API

| File | Purpose |
| --- | --- |
| `scripts\finetune_service.py` | Fine-tune service: options, model scan, dataset list and save, settings suggest and validation, run start, control (pause/resume/stop), run list and detail, GPU and RAM readings, drive browse, worker shutdown. |
| `scripts\finetune_worker.py` | Separate worker process: dry-run state machine with pause, stop, resume, sessions and checkpoints; local trainer command adapter. |
| `config\finetune.json` | Settings: runs and datasets subfolders, models folder, context range and presets, RAM budget range and default 60, checkpoint and step defaults, dry-run step delay, `local_trainer_command: null`. |
| `scripts\benchmark_service.py` | Benchmark service: catalog load, GPU wait check, real and dry run, saved run files, compare. |
| `config\benchmark-tests.json` | The 8 human-readable benchmark tests with prompts, expected keywords and sources. |
| `scripts\website_service.py` | Serves the two new tabs and adds their GET and POST routes; calls `self.finetune.shutdown()` on site shutdown; lists the routes in `/docs`. |
| `website\index.html`, `website\styles.css`, `website\app.js` | Tab bars 07 Fine-tuner and 08 Benchmarks, panels, form and list logic, ledger-style cards and the 4-column phone tab grid. Current site: 8 tabs, 4 files / 157,455 bytes (index 29,594 + CSS 52,213 + JS 75,143 + favicon 505). No external URLs. |
| `scripts\finetune_bench_test.py` | End-to-end proof harness (58 checks) over a real website service on a temp port with temp config and temp data. |

| Route | Method and purpose |
| --- | --- |
| `/api/finetune/options` | GET: engines, context presets, RAM settings, models, datasets, GPU and RAM readings, run folders, whether the local trainer is set up. |
| `/api/finetune/suggest` | POST: starting settings for a model, context and engine. |
| `/api/finetune/datasets` | POST: save pasted text as a new dataset file (never overwrites). |
| `/api/finetune/runs` | GET: list runs; POST: validate and start a run. |
| `/api/finetune/runs/<run_id>` | GET: one run with checkpoints and sessions. |
| `/api/finetune/runs/<run_id>/control` | POST: `pause`, `resume` or `stop`. |
| `/api/finetune/runs/<run_id>/resume` | POST: resume a saved run. |
| `/api/benchmarks/options` | GET: tests in the catalog, base/fine-tuned kinds, dry-run limits, GPU wait state, model IDs from llama-swap, saved runs and fine-tune runs. |
| `/api/benchmarks/run` | POST: dry run or real run; real runs wait for the GPU and return 409 when the GPU is not ready. |
| `/api/benchmarks/runs` | GET: list saved benchmark runs. |
| `/api/benchmarks/compare?base=<id>&fine=<id>` | GET: per-test base, fine-tuned and difference rows, plus average difference. |

## How it was proved without a real train or a model load

- **End-to-end proof**: `python -B scripts\finetune_bench_test.py` → **PASS 58/58**, result in `logs\finetune-bench-test.json` and `logs\finetune-bench-test.txt` (evidence copies in `logs\finetune-bench-test-evidence\`). The test starts the real website service on a temp port with a temp config and temp data folder, then exercises: static tabs and no external URLs; options, context presets and RAM bounds; saving a pasted dataset and never overwriting; settings suggest and 400 errors for bad context, bad RAM, local engine not set up, UNC paths and missing model or dataset; a dry run start, progress, pause, resume, stop and resume to completion; sessions `[paused, stopped, completed]`; checkpoints never overwritten; finish records, events and no left worker; pause after completion rejected; output-drive choice; a second run in a new folder with the first kept; benchmark options and the 8 GPU tests with the plain wait banner; a real GPU request returning 409 `waiting_for_gpu` and creating no run; dry base, fine-tuned and third runs; readable `run.json` and `run.md`; dry-run marking; old run file hashes unchanged; compare with 8 test rows, correct difference arithmetic, a positive gain on every test, average difference 6.5 and the dry-run note; bad input 400/404; restart keeping both fine-tune runs (2) and benchmark runs (3); live `website\data\` still empty.
- **Logic check**: `scripts\phase8_logic_check.py` → PASS 20/20 (`logs\phase8-logic-check.json`).
- **Smoke check**: `scripts\phase8_smoke.py` → PASS 36/36 (`logs\phase8-smoke.json`, 2026-12-24) on the 4 files / 157,420 bytes before the learning-rate input fix; the final 157,455-byte files were checked again by logic, smoke and proof after the fix.
- **Browser preview**: a temporary site on port 18089 with sample dry-run data showed both tabs at 1280 px width with zero console errors. The Fine-tuner showed its setup form, GPU/RAM readings, saved run and checkpoint count; the Benchmarks tab showed the GPU wait banner, the 8 tests, saved runs and the base-vs-fine-tuned table with differences. The preview showed the learning-rate field invalid because its `step` did not line up with `min`; fixed to `step="any"` and a rounded display value (`0.0002`), then checked valid after reload.
- **Backup**: `scripts\backup.py` ran before edits (slot1, `backups\slot1\2026-12-24`, 195 files / 4,376,421 bytes); log `logs\finetune-benchmarks-backup.txt`.

## What is not done and needs the owner's GPU

- **Real training** with the local trainer: no ML runtime (torch, transformers, peft, datasets) is installed, `local_trainer_command` is `null`, and no real training run was started. The local adapter's command contract, checkpoint and resume path are built and unit-checked, but not run against a real trainer. The owner sets `local_trainer_command` and starts the run himself; that needs the GPU.
- **Real benchmark runs**: the GPU runner checks the GPU and llama-swap and refuses now with a plain message; no real model run was executed in this pass. It needs the GPU and llama-swap serving the chosen model.
- **GPU tests on the live site**: the preview was checked on a temporary port with dry-run data only. The live port 8089 and `website\data\` hold no test runs after this pass.

## Links

- [[Trainer Website]]
- [[Benchmarks]]
- [[Server and Ports]]
- [[Phase 9 - Log]]
- [[Words List]]
- [[Index]]

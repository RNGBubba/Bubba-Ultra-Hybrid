# Fine-tuner and Benchmarks

Status: **built and proved with dry runs on 2026-12-24** (no model load, no GPU work). Two new website tabs: **07 Fine-tuner** and **08 Benchmarks**. Launcher pass (same day): `Start-Bubba.cmd` opens the site in the default browser and `Stop-Bubba.cmd` stops workers and cancels benchmark runs (`logs\launcher-check.json`, PASS 25/25). Source: `logs\finetune-bench-test.json` (PASS 68/68), `logs\finetune-bench-test.txt`, `logs\launcher-check.json`, `logs\launcher-check.txt` and the backup logs `logs\finetune-benchmarks-backup.txt`, `logs\finetune-benchmarks-audit-backup.txt` and `logs\launcher-before-backup.txt`.

Part: Website. Folder: `60 Website\`.

This note teaches the two tabs in plain words. Read [[Trainer Website]] first for the rest of the site, and [[Words List]] for any word you do not know.

## Words used here

- **Base model**: the model file you start from, before any training. It is a `.gguf` file, the single-file model format that llama.cpp reads. In the fine-tuner the base model is the file you pick from the `models` folder or type as any local `.gguf` path.
- **Fine-tuning**: more training on top of a base model so it learns your own text. The result is a **fine-tuned model**.
- **LoRA adapter**: a small set of extra weights that training adds to a base model. The **LoRA rank** is its size setting: a larger rank learns more detail and uses more memory. The default here is 16.
- **Checkpoint**: a saved copy of the training state at one step, so a run can stop and pick up later. Each dry-run checkpoint is a small text file named `checkpoint_sNN_SSSSS.json` (step number and 5-digit step count). Real training would save adapter checkpoints at the same points.
- **Step**: one training update. **Target steps** is how many updates the run plans to do. **Loss** is the training error number; it should fall as a run learns.
- **Dataset**: the text file you train on. The fine-tuner accepts `.txt`, `.md`, `.jsonl` and `.json`; pasted text is saved as a `.txt` dataset with a new name so an old file is never overwritten. Bad pasted JSONL or JSON is rejected before any file is kept.
- **Context**: the amount of text the model can see at one time, in tokens (small pieces of text). The fine-tuner offers 4k to 256k (4,096 to 262,144 tokens), and the limits are read from `config\finetune.json` inside that range.
- **RAM budget**: the share of system memory a local trainer may use. It is only shown when a local trainer really needs system memory (when the model does not fit free GPU memory or there is no GPU reading). The default is 60%, and 60% is the top value.
- **GPU**: the graphics card chip that speeds up model work. **Dry run**: a run that uses no model and no GPU. Here the dry run writes real records, progress, events and text checkpoints so the whole flow can be checked safely before real training.
- **Benchmark**: a fixed test that gives a model a score to compare. In the Benchmarks tab each benchmark test has 2 plain checks; the score is the percent of checks passed (0 to 100).
- **GPU wait state**: the rule that a real benchmark run waits until the GPU and llama-swap are free and ready. The tab says so plainly and does not run now.

## What the Fine-tuner tab does

Tab 07 is the website front for training runs. The flow is:

1. **Pick the base model**: choose one of the `.gguf` files found in the `models` folder, or type any local `.gguf` path on any drive (Windows or Linux; a network UNC path is rejected).
2. **Pick or load a dataset**: choose a saved dataset, type a local dataset path, use **Load a dataset text file** to read a file into the text box, or paste text and press **Save text as dataset**. Saved datasets go in the data folder under `finetune\datasets\`. A pasted file is checked first; if the content is not valid for its type, the request returns a clear 400 error and no file is left on disk.
3. **Choose settings**: the site suggests safe starting settings for the chosen model (`POST /api/finetune/suggest`): context, LoRA rank, learning rate, batch size, gradient accumulation, target steps, checkpoint interval. Context accepts only 4,096 to 262,144 tokens in the seven presets from 4k to 256k. The **RAM budget** slider appears only for the local trainer when the model does not fit the GPU reading or no GPU reading exists; it defaults to 60% and cannot go above 60%.
4. **Choose where checkpoints go**: leave the folder blank to keep checkpoints inside the run folder, or pick any existing writable folder on any drive. Each run gets its own run-id subfolder, so old checkpoints are never overwritten.
5. **Start a run**: the website starts a separate worker process (`scripts\finetune_worker.py`) and returns a run record at once.
6. **Watch live progress, pause, stop and resume**: the run card shows percent, step, loss, checkpoint count and session history. **Pause** saves a checkpoint and stops at a safe point; **Resume** continues from the saved step; **Stop** ends the worker cleanly so a later night can resume the same run; **Resume** starts a new session on the same run folder. Pause, stop and resume work on saved runs after a website restart too. The optional "more steps" box on a run's detail card applies only to that run.

### Engines

- **Dry run** (default): loads no model and does no GPU work. It walks the real state machine (`queued`, `running`, `paused`, `stopped`, `completed`, `failed`), writes real run records, `progress.json`, `events.jsonl` and text checkpoints, and records each pause/resume/stop session. Pause and stop requests are handled between steps; a resumed run starts at its saved step and adds a new session. A run cannot be paused after it completes.
- **Local trainer**: the real-training path. It runs the command in `local_trainer_command` from `config\finetune.json`, requires a GPU and an installed trainer, writes adapter checkpoints at the checkpoint interval, and resumes from the last saved checkpoint. The command line keeps quoted paths whole (for example `"C:\Program Files\Python\python.exe"`) and passes `{checkpoint_every}`. Pause and stop end the trainer process and resume passes the last saved checkpoint; the trainer should save its adapter at each checkpoint interval so a stop loses at most the steps since the last one. **It is not set up in this pass**: the command is `null`, the option is disabled in the site, and a start request for it returns a clear 400 error. A real training run is never started by this build; the owner starts it himself.

### Files on disk

Each fine-tune run lives in its own folder under `<data_dir>\finetune\runs\<run-id>\` (`website\data\` in the live site, but the test proof uses a temp data folder). The folder holds `run.json` (the full record: model, dataset, settings, state, sessions, checkpoints), `progress.json` (latest step and loss), `events.jsonl` (one JSON line per event), and the checkpoints. Run IDs look like `ft-YYYYMMDD-HHMMSS-hex6`.

When the website stops, `FinetuneService.shutdown()` stops active workers from its own process table and also scans saved runs for a worker left running by an earlier website process, so no worker is orphaned. The website shutdown handler now cancels active benchmark runs and waits for their saved stopped records before it calls `FinetuneService.shutdown()`.

## What the Benchmarks tab does

Tab 08 is the place to benchmark a base model, fine-tune it, then benchmark the fine-tuned model and read the gain.

- **One test list**: all 8 project benchmark tests live in `config\benchmark-tests.json`, written in plain words with their source phase: `long_read_4k`, `long_read_32k`, `code_fix`, `tool_json`, `memory_recall`, `instruction_format`, `math_steps`, `plain_chat`. Each test has 2 checks and a prompt style, and the file says which project tests it is based on. The checks enforce the output shape the prompt asks for: one JSON object for tool calls, exactly three lines with no digits for the rivers check, exact answers where the prompt says "only" or "with the letter", and a strict note-letter pattern for the long-context check.
- **GPU tests wait**: every test needs the GPU because a real run loads the chosen model through llama-swap. The tab shows a plain banner: these tests need the GPU, they wait for the GPU and will not run now. A real run request first checks `gpu_wait_state()` (nvidia-smi and llama-swap `/health`); if the GPU is busy, free memory is under 256 MiB, or llama-swap is offline, the site returns HTTP 409 with `waiting_for_gpu: true`, a plain reason, and creates no run record.
- **Real runs**: a real run uses a model ID that must exist in llama-swap's `/v1/models`, runs the checks, saves the model's replies in `responses.jsonl`, and writes the scores. The run folder and a starting `run.json` are written before the first request; `run.json` and `run.md` are updated after each test, so a crash or mid-run failure leaves a readable partial run marked `failed` with the tests finished so far. Real model work needs the owner's GPU and is not run by this build; the runner path was proved against a fake local HTTP server that answers like llama-swap (no model, no GPU).
- **Dry run (sample scores)**: the dry run loads no model and is marked `dry_run: true` in every saved file. It makes sample check passes from a hash of the model name, test and variant and never stores a score that disagrees with its checks: each test score is the percent of sample checks passed (for 2 checks: 50 or 100), and a fine-tuned sample passes one more sample check than the base sample for the same model string, so the compare view shows a gain. The run file, the run note and the page all say plainly that these are sample scores, not measurements.
- **Saved runs, never overwritten**: each run gets its own folder `<data_dir>\benchmarks\runs\<run-id>\` with `run.json` (full record: model ID, base or fine-tuned, date, label, linked fine-tune run, per-test scores and checks, snapshot of every test prompt and pass rule, average, dry-run flag) and `run.md` (the same record in a readable table plus a Test rules section). Real runs also write `responses.jsonl`. Run IDs look like `bm-YYYYMMDD-HHMMSS-hex6`. Old runs stay on disk and are never replaced.
- **Base against fine-tuned**: **Compare** shows two chosen runs side by side with a row for each test: base score, fine-tuned score and the difference (fine-tuned minus base), plus the average difference. If either run is a dry run, the table says the numbers are sample scores only.

## Files and API

| File | Purpose |
| --- | --- |
| `scripts\finetune_service.py` | Fine-tune service: options, model scan, dataset list and save, settings suggest and validation, run start, control (pause/resume/stop), run list and detail, GPU and RAM readings, drive browse, orphan-aware worker shutdown. |
| `scripts\finetune_worker.py` | Separate worker process: dry-run state machine with pause, stop, resume, sessions and checkpoints; local trainer command adapter with quoted command parsing and `{checkpoint_every}`. |
| `config\finetune.json` | Settings: runs and datasets subfolders, models folder, context range and presets, RAM budget range and default 60, checkpoint and step defaults, dry-run step delay, `local_trainer_command: null`. |
| `scripts\benchmark_service.py` | Benchmark service: catalog load, GPU wait check, real and dry run, saved run files with rule snapshots, compare. |
| `config\benchmark-tests.json` | The 8 human-readable benchmark tests with prompts, pass rules and sources. |
| `scripts\website_service.py` | Serves the two new tabs and adds their GET and POST routes; on site shutdown cancels active benchmark runs, waits for them, calls `self.finetune.shutdown()`, then closes; lists the routes in `/docs`. |
| `scripts\launcher_check.py` | Launcher proof (25 checks): browser open helper, temp-port site with 8 tabs, slow dry-run worker stop through the stop helper, direct benchmark cancel save, in-process `WebsiteService.shutdown()` benchmark cancel, start-during-shutdown rejection, stale-running recovery; no model or GPU. |
| `website\index.html`, `website\styles.css`, `website\app.js` | Tab bars 07 Fine-tuner and 08 Benchmarks, panels, form and list logic, ledger-style cards and the 4-column phone tab grid. Current site: 8 tabs, 4 files / 157,493 bytes (index 29,594 + CSS 52,213 + JS 75,181 + favicon 505). No external URLs. |
| `scripts\finetune_bench_test.py` | End-to-end proof harness (68 checks) over a real website service on a temp port with temp config and temp data, plus a direct benchmark-runner proof over a fake local llama-swap server. |

| Route | Method and purpose |
| --- | --- |
| `/api/finetune/options` | GET: engines, context presets, RAM settings, models, datasets, GPU and RAM readings, run folders, whether the local trainer is set up. |
| `/api/finetune/suggest` | POST: starting settings for a model, context and engine. |
| `/api/finetune/datasets` | POST: save pasted text as a new dataset file (never overwrites; invalid JSONL/JSON leaves no file). |
| `/api/finetune/runs` | GET: list runs; POST: validate and start a run. |
| `/api/finetune/runs/<run_id>` | GET: one run with checkpoints and sessions. |
| `/api/finetune/runs/<run_id>/control` | POST: `pause`, `resume` or `stop`. |
| `/api/finetune/runs/<run_id>/resume` | POST: resume a saved run. |
| `/api/benchmarks/options` | GET: tests in the catalog, base/fine-tuned kinds, dry-run limits, GPU wait state, model IDs from llama-swap, saved runs and fine-tune runs. |
| `/api/benchmarks/run` | POST: dry run or real run; real runs wait for the GPU and return 409 when the GPU is not ready. |
| `/api/benchmarks/runs` | GET: list saved benchmark runs. |
| `/api/benchmarks/compare?base=<id>&fine=<id>` | GET: per-test base, fine-tuned and difference rows, plus average difference. |

## How it was proved without a real train or a model load

- **End-to-end proof**: `python -B scripts\finetune_bench_test.py` → **PASS 68/68**, result in `logs\finetune-bench-test.json` and `logs\finetune-bench-test.txt` (evidence copies in `logs\finetune-bench-test-evidence\`). The test starts the real website service on a temp port with a temp config and temp data folder, then exercises: static tabs and no external URLs; options, context presets and RAM bounds; context limits read from config; saving a pasted dataset and never overwriting; a bad pasted JSONL returns 400 and leaves no file; settings suggest and 400 errors for bad context, bad RAM, local engine not set up, UNC paths and missing model or dataset; a dry run start, progress, pause, resume, stop and resume to completion; sessions `[paused, stopped, completed]`; checkpoints never overwritten; finish records, events and no left worker; pause after completion rejected; output-drive choice; a second run in a new folder with the first kept; benchmark options and the 8 GPU tests with the plain wait banner; a real GPU request returning 409 `waiting_for_gpu` and creating no run; dry base, fine-tuned and third runs; strict answer rules; dry scores matching their check counts; readable `run.json` and `run.md` with the Test rules; dry-run marking; old run file hashes unchanged; compare with 8 test rows, correct difference arithmetic, a gain shown (sample average 62.5 base vs 100 fine-tuned, average difference 37.5) and the dry-run note; bad input 400/404; a real runner path over a fake local llama-swap server with a ready stub (no model, no GPU) completing 2 tests with 4 replies saved; a mid-run HTTP 500 failure saving a failed partial run with the first test kept; a worker left by an earlier service being stopped by a new service's `shutdown()`; quoted Windows local command parsing with `{checkpoint_every}`; restart keeping both fine-tune runs (2) and benchmark runs (3); live `website\data\` still empty.
- **Logic check**: `scripts\phase8_logic_check.py` → PASS 20/20 (`logs\phase8-logic-check.json`).
- **Smoke check**: `scripts\phase8_smoke.py` → PASS 36/36 on the final 4 files / 157,493 bytes (`logs\phase8-smoke.json`, 2026-12-24).
- **Browser preview**: a temporary site on port 18089 with sample dry-run data showed both tabs at 1280 px width with zero console errors. The Fine-tuner showed its setup form, GPU/RAM readings, saved run and checkpoint count; the Benchmarks tab showed the GPU wait banner, the 8 tests, saved runs and the base-vs-fine-tuned table with differences. The preview showed the learning-rate field invalid because its `step` did not line up with `min`; fixed to `step="any"` and a rounded display value (`0.0002`), then checked valid after reload.
- **Review fixes**: after the one read-only review, the real runner bug (run folder made after `responses.jsonl` opened), missing partial records, strict pass rules, dry-score/check mismatch, invalid dataset leftovers, orphan worker shutdown, quoted local command parsing, context config limits, per-run Resume steps and the GPU notice overwrite were fixed and re-proved in the 68 checks.
- **Backups**: `scripts\backup.py` before edits (slot1, `backups\slot1\2026-12-24`, 195 files / 4,376,421 bytes; log `logs\finetune-benchmarks-backup.txt`) and during the review pass (slot2, `backups\slot2\2026-12-24`, 205 files / 4,741,652 bytes; log `logs\finetune-benchmarks-audit-backup.txt`).

## Launcher and clean stop (2026-12-24)

- **Start:** double-click `Start-Bubba.cmd`. `scripts\start_bubba.py` already started memory (8084), J-Space (8087), graph (8088), website (8089) and llama-swap (8080); it now also opens `http://127.0.0.1:8089` in the default browser after the website health check passes. `Start-Bubba.cmd --no-browser` or `BUBBA_NO_BROWSER=1` skips the browser. `Start-Bubba.cmd` itself did not need a change: it already passes `%*` to `scripts\start_bubba.py`.
- **Stop:** `Stop-Bubba.cmd` calls `scripts\stop_bubba.py`. The website shutdown (`WebsiteService.shutdown()`) now cancels active benchmark runs (`BenchmarkService.cancel_active` then `wait_idle`), stops fine-tune workers (`FinetuneService.shutdown`, including workers left by an earlier website process), and only then closes. A new benchmark start that lands after cancellation begins is refused under the same lock before any run folder is made. A stopped benchmark run keeps the tests finished so far and is saved with `state: "stopped"`, a plain Stopped line in `run.md`, and the replies so far in `responses.jsonl`. `stop_bubba.py` now waits up to 15 s for the website and 12 s for children before a force stop.
- **Stale runs:** when the benchmark service starts, any saved run still marked `running` (left by a closed website) is marked `stopped` with a plain note, so old runs never look active forever.
- **Proof:** `python -B scripts\launcher_check.py` → **PASS 25/25** (`logs\launcher-check.json`, `logs\launcher-check.txt`). It checks launcher wiring, the `announce_website` open/skip/failed-health paths with a fake opener (no real browser window opened), the real website service on a temp port with temp data, all 8 tabs and both options APIs, stopping a slow dry-run fine-tune worker through the same stop helper `Stop-Bubba.cmd` uses, direct benchmark cancel saving a stopped partial run over a fake local llama-swap server, the real `WebsiteService.shutdown()` cancelling a running benchmark run and waiting for its stopped record, a start during shutdown being rejected with no run, stale-running recovery, and live `website\data\` untouched. No GPU, no model load, no real training run; backup before edits: slot3 `backups\slot3\2026-12-24` (205 files / 4,748,503 bytes; `logs\launcher-before-backup.txt`); report `GamePlan\50-launcher-browser-clean-stop.md` and log section 44.

## What is not done and needs the owner's GPU

- **Real training** with the local trainer: no ML runtime (torch, transformers, peft, datasets) is installed, `local_trainer_command` is `null`, and no real training run was started. The local adapter's command parsing and checkpoint argument are tested, but it was not run against a real trainer and pause/stop ends the trainer process rather than calling a trainer-side checkpoint hook. The owner sets `local_trainer_command` and starts the run himself; that needs the GPU.
- **Real benchmark runs**: the GPU runner path and mid-run failure handling are proved over a fake local llama-swap server, but no real model run was executed. Real runs wait for the GPU and need llama-swap serving the chosen model.
- **Benchmark catalog scope**: the tab's 8 tests are readable 2-check chat tests covering the project's test areas (reading, coding, tools, memory, instructions, reasoning, chat). The older raw benchmark scripts and speed rows in the vault (tok/s timing rows, the 18-fact and 120-fact sets, the J-Space matrix and graph plan) are not run from this tab.
- **GPU tests on the live site**: the preview was checked on a temporary port with dry-run data only. The live port 8089 and `website\data\` hold no test runs after this pass.
- **Not a measurement**: the proof's base vs fine-tuned compare (base average 62.5 with `memory_recall` 50.0; fine-tuned average 100.0 with `memory_recall` 100.0) is dry-run sample data only (`dry_run: true`, scores from a hash, no model loaded). Do not read it as a base-vs-Bubba recall result; see [[Benchmarks]] and `GamePlan\47-memory-recall-vs-base.md` (2026-12-24).
- **Actual browser window**: the browser helper was proved with a fake opener; the real default browser is called by Python's standard `webbrowser` module when the owner double-clicks `Start-Bubba.cmd`, which was not run in this pass (no real stack start, no GPU work).

## Links

- [[Trainer Website]]
- [[Benchmarks]]
- [[Server and Ports]]
- [[Phase 9 - Log]]
- [[Words List]]
- [[Index]]

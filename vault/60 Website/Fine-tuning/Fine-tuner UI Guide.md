# Fine-tuner UI Guide

Status: written 2026-12-29 for vault batch 2. Level: User. Path: P2.
Folder: `60 Website\Fine-tuning\`.

**Fine-tuning** means training a saved model a little more on your own examples so it does a job
better. The **Fine-tuner** is the Settings page in the local website (`05 Settings > Fine-tuner`)
that sets up and runs that work. **Dry run** means a practice run that loads no model and touches
no GPU: it writes real run files, progress and text checkpoints so the whole flow can be proved.

## What is on the page

| Part | What it shows or asks |
| --- | --- |
| Base model | A picker of `.gguf` files found in the models folder, or a local `.gguf` path you type. A network path is refused. |
| Dataset | Pick a saved dataset, browse to a `.txt`, `.md`, `.jsonl` or `.json` file, or paste text. Bad pasted JSONL or JSON returns HTTP 400 and leaves no file. |
| Run form | Context size (4k to 256k presets, default 4k), learning rate, LoRA rank, batch size, gradient accumulation, target steps, checkpoint every N steps, and the checkpoint folder. |
| Suggested settings | The page fills defaults from the chosen target in `config\finetune.json`. You can change them before Start. |
| Engine | Dry run is the default. The local engine is offered only when `local_trainer_command` is set, the training Python exists and looks runnable, each of torch, transformers, peft and bitsandbytes has a non-empty package marker, and at least one target base folder is present (the chosen target base is checked at Start run); otherwise it lists the blockers. |
| Progress | Step count, loss, checkpoints, session history, and pause, resume and stop buttons. |
| Saved runs | Every saved run with its state, target, dataset and checkpoint count. Old runs are never overwritten. |
| Export and Rollback | Export a completed run, and roll back to an earlier active model snapshot. |
| GPU readiness | A plain note when the GPU or the local trainer is not ready, with the reason. A trainer command that cannot start writes a failed progress record with the real error text. |

The page also shows the **leak guard** status: whether the official benchmark data for the leak
check has been fetched. When it has not, the page prints the fetch command. See
[[Fine-tune Data Guard and Leak Check]].

## What a dry run does

A dry run writes a run folder under `website\data\finetune\runs\<run_id>\` with:

- `run.json`: the saved job record (target, settings, dataset record, state, sessions);
- `progress.json`: step, loss, message and last checkpoint;
- `events.jsonl`: one JSON line per event;
- text checkpoint files at the chosen interval.

It loads no model, does no GPU work and uses clearly marked sample loss values. It proves the
forms, state changes, pause and resume, checkpoints and the run list.

## What a real run needs

A real run (engine `local`) starts the trainer configured for the target. It needs:

- the base weights under `training\base\<name>` (downloaded by `scripts\fetch_trainer_bases.py`);
- the pinned packages in `requirements.txt` (see [[Python Requirements]]);
- `trainingPython` in `config\finetune.json` when the trainer uses a different Python;
- the llama.cpp converter files under `training\llama.cpp` for export.

No run starts by itself. MrBubba starts every run from the website. The config note says this
plainly, because a training run uses the GPU for a long time.

## Worked example: set up and dry-run one job

1. Open `http://127.0.0.1:8089`, go to **05 Settings**, then **Fine-tuner**.
2. Pick the target **Main model (Bubba 4B)**.
3. Pick a base model from the scanned list.
4. Choose a dataset file, or paste a few lines of plain text.
5. Keep **Context** at 4096 and **Target steps** at 120. Leave the engine on dry run.
6. Press **Start**. The run gets a new id such as `ft-20261230-102000-1a2b3c`.
7. Watch the step count grow to 120. The state changes to `completed`.
8. Pause after a few steps on a second run, then Resume. Step progress continues from the saved
   checkpoint.
9. Open the run folder under `website\data\finetune\runs\` and read `run.json` and `progress.json`.

Example run folder layout:

```
website/data/finetune/runs/ft-20261230-102000-1a2b3c/
  run.json          job record, settings, state, sessions
  progress.json     step, target_steps, loss, last_checkpoint
  events.jsonl      one event per line
  checkpoints/      checkpoint files (dry run: text JSON)
  adapter_final/    created by a real trainer at completion
```

## Page to service flow

```
Settings > Fine-tuner (website page)
        |
        |  GET  /api/finetune/models, /datasets, /options, /runs
        |  POST /api/finetune/runs, /api/finetune/runs/<id>/pause | resume | stop
        |  POST /api/finetune/runs/<id>/export, /api/finetune/rollback
        v
scripts/finetune_service.py  (inside the website process, port 8089)
        |
        +--> run folder under website\data\finetune\runs\<run_id>\
        +--> worker process scripts/finetune_worker.py (dry_run or local)
        +--> scripts/finetune_worker.py writes progress.json, events.jsonl, checkpoints
        +--> scripts/export_trainer_target.py / auto_merge.py for export and rollback
```

## Links

- [[Fine-tuner and Benchmarks]]
- [[Fine-tune Job Lifecycle]]
- [[Fine-tune Data Guard and Leak Check]]
- [[Trainer Engines and Training Data Pipeline]]
- [[Fine-tune Export, Quantize and Publish]]
- [[Fine-tuning Datasets]]
- [[Settings]]
- [[Index]]

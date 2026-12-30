# Fine-tune Job Lifecycle

Status: written 2026-12-29 for vault batch 2. Level: Builder and Maintainer. Path: P3 and P4.
Folder: `60 Website\Fine-tuning\`.

A **job** (also called a run) is one saved fine-tune attempt. Its **lifecycle** is the set of
states it moves through: running, paused, stopped, completed or failed. The service
`scripts\finetune_service.py` owns the run record. The worker `scripts\finetune_worker.py` runs the
steps and writes progress.

## Run folder and files

Each run gets its own folder under `website\data\finetune\runs\<run_id>\`. The **run id** follows
the pattern `ft-YYYYMMDD-HHMMSS-xxxxxx` (date, time, six random hex characters). A new Start always
makes a new id, so an old run is never overwritten.

| File | Written by | Holds |
| --- | --- | --- |
| `run.json` | `finetune_service.py` only | Target, settings, dataset record, state, sessions, checkpoint folder, auto-merge record. The worker never edits this file. |
| `progress.json` | worker (updated each step) | `state`, `step`, `target_steps`, loss, message, last checkpoint, update time. |
| `events.jsonl` | worker | One JSON event per line (start, step milestones, pause, stop, finish). |
| `checkpoints/` | worker | Resumable checkpoints. Dry run writes text JSON files. |
| `adapter_final/` | local trainer | The finished LoRA adapter folder for export. |

## States

| State | Meaning | Who sets it |
| --- | --- | --- |
| `running` | The worker is active and reporting steps. | service at start; worker in progress |
| `paused` | Pause was requested; the worker saved a checkpoint and stopped stepping. Resume continues from it. | worker on control file |
| `stopped` | Stop was requested or the worker hit its timeout. A stopped run can be resumed later from its last checkpoint. | service on Stop; worker on control file |
| `completed` | All target steps finished. Export becomes possible. | worker at the end |
| `failed` | The worker or trainer reported an error. The partial record is kept. | worker or service |
| `export_failed` | Training finished, but export failed. The old active model stays untouched. | service export step |

Auto-merge adds an `auto_export` record with its own status: `running`, `done` or `failed`. The
page labels these states in plain words, for example "Trained, auto-merge running", "Merged and
active" and "Trained, export failed".

## Controls

- **Start** (`POST /api/finetune/runs`) checks the settings against the target config and the
  context range (4k to 256k). It saves the starting record before launching the worker. A local run
  returns a plain error if the local trainer is not configured or the GPU is not ready.
- **Pause** and **Stop**: the service writes the wanted action to the run control file. The worker
  polls `control.json` between micro-batches, saves its checkpoint and exits. The worker then waits
  up to 30 s (`PAUSE_GRACE_SECONDS`) for the trainer before it ends the process.
- **Resume** (`POST /api/finetune/runs/<id>/resume`): starts a new worker session from the last
  saved checkpoint. Sessions are recorded as a list in `run.json`. A completed run cannot be
  resumed.
- **Stop ownership:** the website stop path stops fine-tune workers through the service hook.
  `FinetuneService.shutdown()` also stops workers left behind by an earlier website process, and
  refuses a new start during shutdown before any run folder is made.
- **State recovery:** progress is read from `progress.json` and `events.jsonl`. If a worker
  vanished, the service marks a run that claimed to be running as stopped instead of leaving it
  "running" forever.

## Example run-state table

| Step | `run.json` state | `progress.json` state | Notes |
| --- | --- | --- | --- |
| Start | `running` | `running`, step 0 | Session 1 added. |
| Step 40 | `running` | step 40 | Checkpoints at 20 and 40. |
| Pause pressed | `running` | `paused` | Worker saves a checkpoint and exits. |
| Resume pressed | `running` | `running`, step 41 | Session 2 added, resume checkpoint set. |
| Stop pressed | `stopped` | `stopped` | Partial run kept. |
| Resume then finish | `completed` | `completed`, step 120 | Export allowed. |
| Export fails | `export_failed` | `completed` | Old active model untouched. |

## State diagram

```
              Start
                |
                v
           +---------+   Pause   +--------+   Resume   +---------+
           | running |<--------->| paused |----------->| running |
           +---------+           +--------+            +---------+
             |     |                                      |
       Stop  |     | all steps done                       | error
             v     v                                      v
        +---------+ +-----------+                   +--------+
        | stopped | | completed |--- export ok --->| done   |
        +---------+ +-----------+                   +--------+
             |            | export fails
          Resume          v
             |      +---------------+
             +----->| export_failed |
                    +---------------+
```

## Architecture flow

```
website page -> POST /api/finetune/runs
        |
        v
finetune_service.start_run()
   validate settings -> make run folder -> write run.json -> spawn worker
        |
        v
finetune_worker.py  (dry_run or local engine)
   loop steps: write progress.json, append events.jsonl, save checkpoints
   read control.json for pause/stop
        |
        v
finetune_service reads run folder -> updates run.json state, sessions, auto-export record
```

## Limits

- A dataset file is capped at 50 MiB (`max_dataset_bytes`). Pasted JSONL or JSON that does not
  parse is rejected and leaves no file.
- The real trainer path has not run a full training job on the GPU yet. Dry runs, the worker save
  hook, pause and stop, resume, export planning and rollback are proved with light tests and fake
  backends. See [[Fine-tuner and Benchmarks]] for the open GPU items.

## Links

- [[Fine-tuner UI Guide]]
- [[Fine-tune Export, Quantize and Publish]]
- [[Trainer Engines and Training Data Pipeline]]
- [[Fine-tune Data Guard and Leak Check]]
- [[Fine-tuner and Benchmarks]]
- [[Decision - Paths and Setup]]
- [[Index]]

# Fine-tune Auto-merge, Rollback and Snapshots

Status: written 2026-12-30 for vault batch 3. Level: Builder and Maintainer. Path: P3 and P4.
Folder: `60 Website\Fine-tuning\`.

**Auto-merge** is the rule that a completed real fine-tune run exports its adapter and makes the new model file active for that part. An **adapter** is the small trained weight file added to a frozen base model. LoRA means low-rank adaptation, the small trained weights merged into the base. GGUF is the model file format that llama.cpp loads. A **snapshot** is a saved copy of the old active model file and the config lines it replaces. **Rollback** puts those saved files and config lines back. The safety code lives in `scripts/auto_merge.py`.

## The switch and the rules

`config/finetune.json` holds the switch `auto_merge`. It ships as `true`. The Fine-tuner page checkbox writes this value. Auto-merge runs only for a real run that reaches `completed`:

- A dry run never exports and never merges.
- A failed, stopped or paused run never exports and never merges.
- A failed export leaves the old active model in place and marks the run `export_failed`.

`scripts/export_trainer_target.py` builds the export plan from the target block in `config/finetune.json`. `scripts/auto_merge.py` then applies the plan for one target only. The eight targets are `main_4b`, `embedder_06b`, `reranker_06b`, `drafter_08b`, `drafter_2b`, `sidecar_9b`, `mtp_4b` and `vision_4b`.

## The merge order

For a chat model or slot model, auto-merge follows this order:

1. Verify the produced file: file size, the `GGUF` magic bytes, and a header read with `gguf-dump.exe` when that tool is in `tools/llama.cpp/b13435/`.
2. Snapshot the current active file and the config lines it replaces into `backups/auto-merge/<target>/<snapshot-id>/`. It never touches `backups/main`. It keeps the 5 newest snapshots per target (`KEEP_SNAPSHOTS_PER_TARGET`) and stays under the 400 GB backup cap.
3. Copy the new file under a temporary name, then swap the name in one `os.replace` step. A reader never sees a half-written model file.
4. Update the config the site reads and regenerate `config/llama-swap.yaml` with `scripts/phase3_slot_config.py`. llama-swap is the local model switcher on port 8080.

## Rollback and the embedder switch

`POST /api/finetune/rollback` with the target and snapshot id calls `rollback()` in `scripts/auto_merge.py`. It restores the previous model file and the saved config lines, then regenerates `config/llama-swap.yaml`. The old active file stays usable because the swap replaced the name in one step.

The embedder target adds one gated step, `POST /api/finetune/embedder/switch`. It backs up `memory.db`, stops only the memory service with `scripts/auto_merge.py --memory-service-stop`, runs `scripts/reembed_memory.py`, starts the memory service with `--memory-service-start`, and runs `scripts/recall_check.py`. On any failure it restores the database backup. It never stops the website or llama-swap. See [[Memory Update Delete and Re-embed]].

## Worked trace: merge then rollback

```
run ft-20261230-101500-aa11bb completes for target main_4b
  -> export plan: merge LoRA, convert to GGUF, quantize Q4_K_M
  -> produced file models/Bubba-4B-FT-aa11bb-Q4_K_M.gguf
  -> verify_gguf: size ok, GGUF magic ok
  -> snapshot backups/auto-merge/main_4b/snap-20261230-101800/
       previous/Bubba-4B-Q4_K_M.gguf
       config lines + hashes
  -> copy temp file, os.replace active file
  -> update config, run phase3_slot_config.py, reload llama-swap
rollback request:
  POST /api/finetune/rollback  {"target": "main_4b", "snapshot": "snap-20261230-101800"}
  -> restore previous file + config lines -> regenerate llama-swap.yaml
```

```
completed real run
        |
        v
verify produced GGUF
        |
        v
snapshot old file + config ---> backups/auto-merge/<target>/<id>/  (5 kept)
        |
        v
temp copy + os.replace  ->  update config  ->  regenerate llama-swap.yaml
        |
        v
rollback: restore snapshot + old config lines
```

## Limits and what has not run for real

No full training run, real export or real auto-merge has run on the owner's GPU yet. The snapshot, swap, rollback and embedder-switch logic is proved with light tests and fake backends. The first real run still needs MrBubba to start it from the Fine-tuner page. See [[Fine-tune Export, Quantize and Publish]] for the export chain per target and [[Fine-tune Job Lifecycle]] for run states.

## Links

- Hub: [[Fine-tuner and Benchmarks]]
- Siblings: [[Fine-tuner UI Guide]], [[Fine-tune Job Lifecycle]], [[Fine-tune Data Guard and Leak Check]], [[Trainer Engines and Training Data Pipeline]], [[Fine-tune Export, Quantize and Publish]]
- Related: [[Own Trainer Design]], [[Trainer Sidecars Build]], [[Memory Update Delete and Re-embed]], [[Words - Models and Engine]], [[Words - Training, Benchmarks, Safety and Release]], [[Index]]

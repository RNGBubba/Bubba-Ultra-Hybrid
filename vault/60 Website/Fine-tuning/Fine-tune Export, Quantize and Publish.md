# Fine-tune Export, Quantize and Publish

Status: written 2026-12-29 for vault batch 2. Level: Builder and Maintainer. Path: P3 and P4.
Folder: `60 Website\Fine-tuning\`.

After a real fine-tune run completes, the adapter must become a file the local stack can load.
**Export** is that chain: merge the adapter into the base, convert the result to GGUF, then
**quantize** it (store the weights in fewer bits to make the file smaller). GGUF is the model file
format that llama.cpp loads. **Publish** means handing a finished model file to other users, and
it needs a licence check first.

## The export chain by target

`scripts\export_trainer_target.py` reads `run.json` and the target's `export` block in
`config\finetune.json`. It writes `export_plan.json` into the run folder with the files, steps,
commands, tool check results, install steps and switch-back steps. `--plan-only` builds the plan,
imports no torch and loads no model.

| Target | Export type | Result |
| --- | --- | --- |
| `main_4b`, `drafter_08b`, `drafter_2b` | `chat_gguf` | Merge, convert, quantize Q4_K_M. New file name such as `models\Bubba-4B-FT-<tag>-Q4_K_M.gguf`. The base file is never overwritten. |
| `embedder_06b` | `embedding_gguf` | Merge into the bf16 base on the CPU, convert, quantize Q8_0, copy to `models\`, set `models.embed.path`, back up and re-embed the memory database. Output stays 1024 numbers. |
| `reranker_06b` | `reranking_gguf` | Merge, convert, quantize Q8_0. The GGUF must keep the classifier head; check `cls.output.weight` and one known pair. Set `models.rerank.path`; no re-embed. |
| `sidecar_9b` | `lora_gguf` | Convert the adapter to a LoRA GGUF file that `llama-server --lora` loads (about 50 to 100 MB), or use the sharded merge fallback. Never a normal bf16 merge on this PC. |
| `mtp_4b` | `mtp_gguf` | Patch the 15 trained `mtp.*` tensors into a copy of the 4B base, convert with `--mtp`, quantize Q4_0, set `drafting.mtp_head`. |
| `vision_4b` | `mmproj_gguf` | Patch the 6 trained merger tensors, convert with `--mmproj`, quantize Q8_0, add `--mmproj` to a model entry. |

`scripts\export_finetune_model.py` handles the chat GGUF merge, convert and quantize step for
causal models. `scripts\merge_lora_sharded.py` is the fallback for the 9B base: it merges one
block group at a time so RAM stays under 32 GB. `--plan-only` prints the shard plan without torch.

## Tools the export needs

The export scripts expect these files on disk and never install, build or download them:

- llama.cpp converter scripts in `training\llama.cpp\`: `convert_hf_to_gguf.py`,
  `convert_lora_to_gguf.py` and the `conversion\` folder, copied from the llama.cpp b13435 source.
- `llama-quantize.exe` and `llama-server.exe` in `tools\llama.cpp\b13435\`.
- A training Python with the packages in `requirements.txt` (see [[Python Requirements]]).
- Optionally `gguf-dump.exe` for header verification.

## Auto-merge, snapshots and rollback

`scripts\auto_merge.py` holds the active-model safety rules. When `auto_merge` is true in
`config\finetune.json` (the default), a completed real run runs the export chain and swaps the
result into the one active file for that part. It follows this order:

1. Verify the produced GGUF: file size, the `GGUF` magic bytes, and a header read with gguf-dump
   when it is present.
2. Snapshot the current active file and the config lines it replaces into
   `backups\auto-merge\<target>\<snapshot-id>\`. It never touches `backups\main`. It keeps the 5
   most recent snapshots per target and stays under the 400 GB backup cap.
3. Copy the new file under a temporary name, then swap the name in one `os.replace`.
4. Update the config the site uses and regenerate `config\llama-swap.yaml`.

A failed or stopped run and a dry run never auto-export. A failed export leaves the old model
untouched and marks the run "trained, export failed". **Rollback** (`POST /api/finetune/rollback`)
restores a snapshot and the config lines it saved. The embedder switch is a separate, gated step:
it backs up `memory.db`, stops only the memory service, re-embeds every chunk, starts the memory
service again, runs the recall check, and rolls back on any failure. See
[[Memory Update Delete and Re-embed]].

## Export flow diagram

```
completed real run (adapter_final)
        |
        v
export_trainer_target.py -- plan from config\finetune.json
        |
        +--> chat:    merge LoRA -> convert to GGUF -> quantize Q4_K_M -> models\<new name>
        +--> embed:   merge -> convert -> Q8_0 -> set models.embed.path -> backup + re-embed
        +--> rerank:  merge -> convert -> Q8_0 -> verify cls head -> set models.rerank.path
        +--> 9B:      convert_lora_to_gguf -> adapter in models\ -> --ornith-lora
        |
        v
auto_merge (when on)
        |
        +--> verify file -> snapshot old file + config to backups\auto-merge
        +--> temp copy + os.replace -> update config -> regenerate llama-swap.yaml
        |
        v
rollback: restore snapshot + old config lines
```

## Example export commands

```
# plan only, no torch, no model
python -B scripts/export_trainer_target.py --run-dir website/data/finetune/runs/<run_id> --plan-only

# sharded merge plan for the 9B base fallback
python -B scripts/merge_lora_sharded.py --base training/base/Ornith-1.5-9B --adapter <adapter_final> --plan-only

# after a 9B adapter GGUF exists in models\
python -B scripts/phase3_slot_config.py --ornith-lora models/<adapter>.gguf
```

## Verify, place and publish

- Check the produced file size and that it starts with the `GGUF` header. For a reranker, check
  one relevant and one irrelevant pair; for an image projector, ask one image question; for the
  MTP head, run the draft-acceptance check before keeping it.
- Copy the file under `models\` with a new name, then update the right config entry and run
  `python -B scripts/phase3_slot_config.py`. Restart llama-swap so it reads the new config.
- Keep the licence note for a published model. The base-model licences and notices are in
  `MODEL-LICENCES.md` and `LICENSES\models\`. Do not upload a new file until its base licence
  allows it. The release pack explains the public set: see
  [[Release Notes, HF Upload and Public Set]].

## What has not run for real

No full training run, real export or real auto-merge has run on the owner's GPU yet. The export
plans, tool checks, snapshot and rollback logic, and the dry-run flows are proved with light
tests and fake backends. The first real run still needs MrBubba to start it from the Fine-tuner
page.

## Links

- [[Fine-tuner UI Guide]]
- [[Fine-tune Job Lifecycle]]
- [[Trainer Engines and Training Data Pipeline]]
- [[Trainer Sidecars Build]]
- [[Own Trainer Design]]
- [[Memory Update Delete and Re-embed]]
- [[Decision - Paths and Setup]]
- [[Release Notes, HF Upload and Public Set]]
- [[Fine-tune Auto-merge, Rollback and Snapshots]]
- [[Index]]

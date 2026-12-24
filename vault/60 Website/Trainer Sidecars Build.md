# Trainer Sidecars Build

Status: **built 2026-12-24, code and docs only** (no training run, no GPU test, no model load, no install, no download). Build record: `GamePlan\52-trainer-sidecars-build.md`. Design: [[Trainer Sidecars Design]] (`GamePlan\49-trainer-sidecars-design.md`). Pre-edit backup: `backups\slot2\2026-12-25` (log `logs\pass52-backup.txt`, 214 files / 5,031,089 bytes, 2026-12-24 16:01:28).

Part: Website. Folder: `60 Website\`. The owner starts every run himself from the website 07 Fine-tuner; nothing in this build starts training, exports or downloads by itself.

This note explains what was added to the 07 Fine-tuner so it can train every trainable part beside the main model. Read [[Trainer Sidecars Design]] first for the inventory, the method per part and the risks. Words used here are in [[Words List]]; the note rules are in [[Vault Rules - HARD]].

## The part picker

The top of the run form now has a **Part to train** picker with eight parts: Main model (Bubba 4B), Embedder (0.6B), Reranker (0.6B), Drafter slot (0.8B), Drafter slot (2B), Ornith 9B sidecar, MTP head (4B, advanced) and Vision projector (advanced).

Under the picker a card shows for the chosen part:

- the base folder under `training\base\...` and whether its weights are on disk;
- the download size in GB and the Hugging Face page;
- the method for this PC and a plain note on whether it runs here;
- the data format and a one-line hint;
- the context range;
- what export produces, how to install it, how to switch back, and whether export is built or a placeholder.

A part whose base weights are missing shows **"weights not downloaded yet"** and cannot start (button disabled, service refuses too). Right now only `training\base\Qwen3.5-4B` is on disk, so the main 4B, MTP head and vision projector show their weights as present (the MTP head and vision projector are disabled because their trainer is not built yet); the embedder, reranker, drafter slots and Ornith 9B show "weights not downloaded yet".

The Ornith 9B card says it is **QLoRA only at 512 to 1,024 tokens**, that bf16 LoRA does not fit, and that export must use a **LoRA GGUF adapter (`llama-server --lora`)** or a sharded merge, never a normal bf16 merge on this PC.

## Config, service and worker

`config\finetune.json` keeps `local_trainer_command` and all old keys unchanged for the main 4B. It adds `default_target`, a `targets` entry per part (base folder, expected bytes, method, context range, data format, trainer, default settings, export plan) and `target_trainer_commands` (the trainer command per part, with `{base}`, `{target}` and `{method}` placeholders).

- `scripts\finetune_service.py`: lists targets with base presence (file sizes only, no load); accepts `target` in start and suggest; refuses missing weights, wrong dataset shape, bad labels and out-of-range context with plain errors; stores the target and export plan in the run record; checks `triples` and `classification` datasets; writes `dataset_for_trainer.jsonl` for classification rows; offers an export route.
- `scripts\finetune_worker.py`: passes the target placeholders and the formatted dataset path; pause, stop, resume and checkpoint rules did not change.
- `scripts\website_service.py`: adds `POST /api/finetune/runs/<run_id>/export`.

## Trainers built this pass

| Part | Script | Notes |
| --- | --- | --- |
| Main 4B | `scripts\bubba_trainer.py` | Chat 3's trainer, not edited |
| Embedder 0.6B | `scripts\bubba_embed_trainer.py` | new: LoRA, InfoNCE with hard negatives, keeps 1024 output numbers, never touches the live memory database |
| Reranker 0.6B | `scripts\bubba_rerank_trainer.py` | new: LoRA, yes/no score, pointwise or listwise loss |
| Drafter 0.8B and 2B | `scripts\bubba_trainer.py` | shared through the config command; the service formats classifier rows into prompt + label text |
| Ornith 9B sidecar | `scripts\bubba_trainer.py` | command set (QLoRA, 1,024 tokens); base missing; export placeholder |
| MTP head, Vision projector | none | placeholder entries, cannot start |

`scripts\trainer_common.py` holds the shared helpers for the new trainers (cache folders, progress file, control file, checkpoints, triples loader). `scripts\trainer_data.py` builds datasets from local data (memory triples read-only from `memory\memory.db`, router labels from the decisions log and fixed prompts, classification formatting). Both are light and import no torch in their check paths.

## Export per part

`scripts\export_trainer_target.py` writes `export_plan.json` for the run and can run the export when the owner presses the button.

| Part | What export produces | Built now? |
| --- | --- | --- |
| Main 4B | new Q4_K_M chat GGUF in `models\` (existing export script); add the ID in `config\website.json` and the model entry, then regenerate `llama-swap.yaml`; the site loads it from the Chat model list | yes |
| Drafter 0.8B and 2B | new Q4_K_M slot GGUF; add it in `config\drafter.json`, regenerate; the site loads it as the router slot | yes |
| Ornith 9B | LoRA GGUF adapter for `llama-server --lora`, or a sharded merge; never a normal bf16 merge here | placeholder plan only |
| Embedder 0.6B | embedder Q8_0 GGUF, new `config\memory.json` embed path, then back up and re-embed the memory database | placeholder plan only |
| Reranker 0.6B | reranker Q8_0 GGUF with the classifier-head check, new `config\memory.json` rerank path | placeholder plan only |
| MTP head, Vision projector | new head or mmproj file | placeholder plan only |

## Checks run (light only)

- `python -B -m py_compile` on the new and changed scripts: pass.
- `python -B scripts/finetune_bench_test.py`: **PASS 88/88** (19 new checks for the picker, target validation, classification formatting, the no-torch trainer checks and the export plan route).
- `scripts\trainer_data.py` light runs on the live data (read-only): 5 memory triples, 28 router rows, 1 formatted classifier row.
- `python -B scripts/phase2_vault_check.py`: pass after the docs commit.
- No GPU was used and no training run or model load happened. The site change was not viewed in a browser this pass.

## What waits for the owner's go

- Download the base weights for the new parts into `training\base\...` (embedder 1.19 GB, reranker 1.19 GB, drafter 0.8B 1.75 GB, drafter 2B 4.55 GB, Ornith 9B 19.31 GB). The owner does the downloads.
- Start the first real GPU run per trainer from the website (2-step smoke for main 4B, embedder, reranker, drafter 0.8B). Only the owner starts runs.
- Converter scripts in `training\llama.cpp` for chat exports; the Qwen3 embed/rerank converter path; the `--lora` option in the config generator (or a sharded merge) for the 9B sidecar.
- Build the MTP-head and vision-projector trainers later (placeholders now).

## Links

- [[Trainer Sidecars Design]]
- [[Own Trainer Design]]
- [[Fine-tuner and Benchmarks]]
- [[Trainer Website]]
- [[Embedding and Reranker]]
- [[Drafter Slot]]
- [[Ornith - Bubba 9B]]
- [[Main Brain - Bubba 4B]]
- [[Words List]]
- [[Index]]
- [[Start Here]]

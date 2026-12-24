# Trainer Sidecars Build

Status: **built 2026-12-24**; pass 53 added the three small base downloads and the embed/rerank and 9B export routes (still no training run, no GPU test, no model load, no install, no server). Build record: `GamePlan\52-trainer-sidecars-build.md`; pass 53 record: `GamePlan\53-trainer-bases-and-export-routes.md`. Design: [[Trainer Sidecars Design]] (`GamePlan\49-trainer-sidecars-design.md`). Pre-edit backup: `backups\slot2\2026-12-25` (log `logs\pass52-backup.txt`, 214 files / 5,031,089 bytes, 2026-12-24 16:01:28).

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

A part whose base weights are missing shows **"weights not downloaded yet"** and cannot start (button disabled, service refuses too). After pass 53 the embedder 0.6B (`Qwen3-Embedding-0.6B`, 1.21 GB), reranker 0.6B (`Qwen3-Reranker-0.6B`, 1.21 GB) and drafter 0.8B (`Qwen3.5-0.8B`, 1.77 GB) bases are on disk beside `Qwen3.5-4B`, each with a manifest and SHA-256 log under `logs\`; the picker shows those three as weights present and ready. Drafter 2B and Ornith 9B still show "weights not downloaded yet"; the MTP head and vision projector share the 4B base but are disabled because their trainer is not built yet.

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
| Ornith 9B | primary: LoRA GGUF adapter (`convert_lora_to_gguf.py`) that `llama-server --lora` loads beside the Ornith base; fallback: sharded merge; never a normal bf16 merge here | both routes wired as plan and text; waiting on the adapter converter, the `--lora` option in the config generator and the sharded merge script |
| Embedder 0.6B | merge, convert, Q8_0 GGUF in `models\` under a new name, set `config\memory.json` `models.embed.path`, restart the memory service, then back up and re-embed the memory database (1024 numbers stay 1024) | path wired in code and plan; the converter scripts in `training\llama.cpp` are still waiting |
| Reranker 0.6B | merge, convert with the classifier-head check (`cls.output.weight`, yes/no labels), Q8_0 GGUF under a new name, set `models.rerank.path`, restart; no re-embed | path wired in code and plan; the converter scripts in `training\llama.cpp` are still waiting |
| MTP head, Vision projector | new head or mmproj file | placeholder plan only |

## Checks run (light only)

- `python -B -m py_compile` on the new and changed scripts: pass.
- `python -B scripts/finetune_bench_test.py`: pass 52 **PASS 88/88**; after pass 53 **PASS 94/94** (6 new checks: picker status matches disk, the three small targets are trainer-ready, the 9B export text names both routes, and the embed/rerank/9B plans build with `--plan-only` while a fake `torch` module on the path would abort any import).
- `python -B scripts/fetch_trainer_bases.py --check-only`: `ok: true`, all sizes and large-file hashes match the manifests.
- `scripts\trainer_data.py` light runs on the live data (read-only): 5 memory triples, 28 router rows, 1 formatted classifier row.
- `python -B scripts/phase2_vault_check.py`: pass after the docs commit.
- No GPU was used and no training run or model load happened. The site change was not viewed in a browser this pass.

## What waits for the owner's go

- Download the two remaining bases into `training\base\...`: drafter 2B (`Qwen3.5-2B`, 4.55 GB) and Ornith 9B (`Ornith-1.5-9B`, 19.31 GB). The three small bases are on disk after pass 53. The owner does the downloads (`python -B scripts\fetch_trainer_bases.py --targets drafter_2b sidecar_9b`).
- Start the first real GPU run per trainer from the website (2-step smoke for main 4B, embedder, reranker, drafter 0.8B). Only the owner starts runs.
- Converter scripts in `training\llama.cpp` for chat and embed/rerank exports; the `--lora` option in the config generator and `config\ornith.json`; the sharded merge script for the 9B sidecar; the embedder database backup and re-embed at switch time.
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

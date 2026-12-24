# Trainer Sidecars Build

Status: **built 2026-12-24**; pass 53 added the three small base downloads and the embed/rerank and 9B export routes; pass 54 added the MTP head trainer, the vision projector trainer, the 9B `--lora` config option and the sharded merge plan; pass 55 downloaded the last two bases (drafter 2B, Ornith 9B), installed Pillow 13.0.0 into the training Python and added the `--kind vision` image + caption data path with a 2-image sample set, so all eight parts now show weights present and can start (still no training run, no GPU test, no model load, no server). Build record: `GamePlan\52-trainer-sidecars-build.md`; pass 53 record: `GamePlan\53-trainer-bases-and-export-routes.md`; pass 54 record: `GamePlan\54-mtp-vision-lora-and-sharded-merge.md`; pass 55 record: `GamePlan\55-all-bases-pillow-vision-data.md`. Design: [[Trainer Sidecars Design]] (`GamePlan\49-trainer-sidecars-design.md`). Pre-edit backup: `backups\slot2\2026-12-25` (log `logs\pass52-backup.txt`, 214 files / 5,031,089 bytes, 2026-12-24 16:01:28).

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

A part whose base weights are missing shows **"weights not downloaded yet"** and cannot start (button disabled, service refuses too). After pass 55 all six base folders are on disk beside `Qwen3.5-4B`: embedder 0.6B (`Qwen3-Embedding-0.6B`, 1.21 GB), reranker 0.6B (`Qwen3-Reranker-0.6B`, 1.21 GB), drafter 0.8B (`Qwen3.5-0.8B`, 1.77 GB), drafter 2B (`Qwen3.5-2B`, 4.55 GB) and Ornith 9B (`Ornith-1.5-9B`, 19.31 GB), each with a manifest and SHA-256 log under `logs\`; the MTP head and vision projector live inside the 4B base. The picker shows all eight parts as weights present and ready to start. Pillow 13.0.0 is installed in the training Python.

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
| Ornith 9B sidecar | `scripts\bubba_trainer.py` | command set (QLoRA, 1,024 tokens); base missing; export: LoRA GGUF adapter (`--lora` now in `config\ornith.json` and the generator) or sharded merge plan |
| MTP head (4B) | `scripts\bubba_mtp_trainer.py` | new (pass 54): trains only the 15 `mtp.*` tensors of the frozen 4-bit base with the native MTP loss; base present, ready; export uses `convert_hf_to_gguf.py --mtp` |
| Vision projector | `scripts\bubba_vision_trainer.py` | new (pass 54): trains only the 6 `model.visual.merger.*` projector tensors of the frozen base on image + caption rows; base has the projector weights; Pillow 13.0.0 was installed in pass 55 and `scripts\trainer_data.py --kind vision` builds rows from a folder of images plus a captions file, with a 2-image sample set in `training\data\vision-sample`; target now **ready** |

`scripts\trainer_common.py` holds the shared helpers for the new trainers (cache folders, progress file, control file, checkpoints, triples loader). `scripts\trainer_data.py` builds datasets from local data (memory triples read-only from `memory\memory.db`, router labels from the decisions log and fixed prompts, classification formatting). Both are light and import no torch in their check paths.

## Export per part

`scripts\export_trainer_target.py` writes `export_plan.json` for the run and can run the export when the owner presses the button.

| Part | What export produces | Built now? |
| --- | --- | --- |
| Main 4B | new Q4_K_M chat GGUF in `models\` (existing export script); add the ID in `config\website.json` and the model entry, then regenerate `llama-swap.yaml`; the site loads it from the Chat model list | yes |
| Drafter 0.8B and 2B | new Q4_K_M slot GGUF; add it in `config\drafter.json`, regenerate; the site loads it as the router slot | yes |
| Ornith 9B | primary: LoRA GGUF adapter (`convert_lora_to_gguf.py`) that `llama-server --lora` loads beside the Ornith base; fallback: sharded merge (`scripts\merge_lora_sharded.py`, plan or run); never a normal bf16 merge here | both routes wired; `--lora` is in `config\ornith.json` (empty = off) and `scripts\phase3_slot_config.py` (`--ornith-lora`); adapter converter and a real merge still wait for the owner |
| Embedder 0.6B | merge, convert, Q8_0 GGUF in `models\` under a new name, set `config\memory.json` `models.embed.path`, restart the memory service, then back up and re-embed the memory database (1024 numbers stay 1024) | path wired in code and plan; the converter scripts in `training\llama.cpp` are still waiting |
| Reranker 0.6B | merge, convert with the classifier-head check (`cls.output.weight`, yes/no labels), Q8_0 GGUF under a new name, set `models.rerank.path`, restart; no re-embed | path wired in code and plan; the converter scripts in `training\llama.cpp` are still waiting |
| MTP head 4B | new `models\mtp-<tag>-Q4_0.gguf` head (436 MB current), set `config\drafter.json` `drafting.mtp_head`, llama-server loads it on bubba-4b with `--spec-type draft-mtp --spec-draft-model <head> ...` | plan and code wired; waits for `convert_hf_to_gguf.py --mtp` |
| Vision projector | new `models\mmproj-<tag>-Q8_0.gguf` (367 MB current), add `--mmproj <file>` to the model entry (no live entry passes it now), test an image question; switch back by removing the flag or old file | plan and code wired; waits for `convert_hf_to_gguf.py --mmproj` |

## Checks run (light only)

- `python -B -m py_compile` on the new and changed scripts: pass.
- `python -B scripts/finetune_bench_test.py`: pass 52 **PASS 88/88**; pass 53 **PASS 94/94**; pass 54 **PASS 102/102**; after pass 55 **PASS 105/105** (new checks: all eight targets report weights present, all eight can start with status ready and no blockers, `--kind vision` builds rows with Pillow checks and rejects a broken image, the 2-image sample set builds 2 rows).
- `python -B scripts/fetch_trainer_bases.py --check-only`: `ok: true`, all sizes and large-file hashes match the manifests.
- `scripts\trainer_data.py` light runs on the live data (read-only): 5 memory triples, 28 router rows, 1 formatted classifier row.
- `python -B scripts/phase2_vault_check.py`: pass after the docs commit.
- No GPU was used and no training run or model load happened. The site change was not viewed in a browser this pass.

## What waits for the owner's go

- All six bases are on disk (pass 55 finished drafter 2B and Ornith 9B); nothing is left to download for training.
- Start the first real GPU run per trainer from the website (2-step smoke for main 4B, embedder, reranker, drafter 0.8B, drafter 2B, Ornith 9B, MTP head, vision projector). Only the owner starts runs.
- Replace the 2-image sample (`training\data\vision-sample`) with real images and captions for a real vision run (`scripts\trainer_data.py --kind vision`); Pillow is installed in the training Python.
- Converter scripts in `training\llama.cpp` for chat, embed/rerank, `--mtp` and `--mmproj` exports; run the config generator with a real `--ornith-lora` adapter; the adapter conversion and any real sharded merge; the embedder database backup and re-embed at switch time.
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

# Trainer Sidecars Build

Status: **built 2026-12-24**; pass 53 added the three small base downloads and the embed/rerank and 9B export routes; pass 54 added the MTP head trainer, the vision projector trainer, the 9B `--lora` config option and the sharded merge plan; pass 55 downloaded the last two bases (drafter 2B, Ornith 9B), installed Pillow 13.0.0 into the training Python and added the `--kind vision` image + caption data path with a 2-image sample set, so all eight parts now show weights present and can start; pass 56 put the real llama.cpp b13435 conversion scripts into `training\llama.cpp` (142 files, manifest under `logs\`), installed `gguf` 0.19.0 into the training Python and rewired every target's export plan to real commands with real tool paths; pass 57 added auto-merge after a completed run (switch on by default in the tab and `config\finetune.json`), one active model file per part swapped in one step after a snapshot, snapshots and rollback under `backups\auto-merge`, and the gated `Switch memory embedder` button (still no training run, no GPU test, no model load, no build, no server). Build record: `GamePlan\52-trainer-sidecars-build.md`; pass 53 record: `GamePlan\53-trainer-bases-and-export-routes.md`; pass 54 record: `GamePlan\54-mtp-vision-lora-and-sharded-merge.md`; pass 55 record: `GamePlan\55-all-bases-pillow-vision-data.md`; pass 56 record: `GamePlan\56-real-export-commands.md`; pass 57 record: `GamePlan\57-auto-merge-snapshots-rollback.md`; pass 60 audit record: `GamePlan\60-trainer-stack-audit.md`; pass 61 audit record: `GamePlan\61-auto-merge-and-embedder-switch-audit.md`. Design: [[Trainer Sidecars Design]] (`GamePlan\49-trainer-sidecars-design.md`). Pre-edit backup: `backups\slot2\2026-12-25` (rotated away later; history only) (log `logs\pass52-backup.txt`, 214 files / 5,031,089 bytes, 2026-12-24 16:01:28).

Part: Website. Folder: `60 Website\Fine-tuning\`. The owner starts every run himself from the website 07 Fine-tuner; nothing in this build starts training, exports or downloads by itself.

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
| Ornith 9B | primary: LoRA GGUF adapter (`convert_lora_to_gguf.py`) that `llama-server --lora` loads beside the Ornith base; fallback: sharded merge (`scripts\merge_lora_sharded.py`, plan or run); never a normal bf16 merge here | both routes wired and the tools are in place since pass 56; `--lora` is in `config\ornith.json` (empty = off) and `scripts\phase3_slot_config.py` (`--ornith-lora`); the adapter conversion and any real merge have not been run yet (owner) |
| Embedder 0.6B | merge, convert, Q8_0 GGUF in `models\` under a new name, set `config\memory.json` `models.embed.path`, restart the memory service, then back up and re-embed the memory database (1024 numbers stay 1024) | route wired in code and plan; converter, quantizer and verify tools are in place since pass 56; the first real export has not been run yet |
| Reranker 0.6B | merge, convert with the classifier-head check (`cls.output.weight`, yes/no labels), Q8_0 GGUF under a new name, set `models.rerank.path`, restart; no re-embed | route wired in code and plan; converter, quantizer and verify tools are in place since pass 56; the first real export has not been run yet |
| MTP head 4B | new `models\mtp-<tag>-Q4_0.gguf` head (436 MB current), set `config\drafter.json` `drafting.mtp_head`, llama-server loads it on bubba-4b with `--spec-type draft-mtp --spec-draft-model <head> ...` | plan, code and `convert_hf_to_gguf.py --mtp` are in place since pass 56; the first real export has not been run yet |
| Vision projector | new `models\mmproj-<tag>-Q8_0.gguf` (367 MB current), add `--mmproj <file>` to the model entry (no live entry passes it now), test an image question; switch back by removing the flag or old file | plan, code and `convert_hf_to_gguf.py --mmproj` are in place since pass 56; the first real export has not been run yet |

## Checks run (light only)

- `python -B -m py_compile` on the new and changed scripts: pass.
- `python -B scripts/finetune_bench_test.py`: pass 52 **PASS 88/88**; pass 53 **PASS 94/94**; pass 54 **PASS 102/102**; pass 55 **PASS 105/105**; pass 56 **PASS 108/108**; after pass 57 **PASS 119/119** (new checks: every target export plan is a complete command with existing tool paths and the right flags; `--plan-only` on both export scripts imports no torch; the conversion-script manifest lists every file with SHA-256).
- `python -B scripts/fetch_trainer_bases.py --check-only`: `ok: true`, all sizes and large-file hashes match the manifests.
- `scripts\trainer_data.py` light runs on the live data (read-only): 5 memory triples, 28 router rows, 1 formatted classifier row.
- `python -B scripts/phase2_vault_check.py`: pass after the docs commit.
- No GPU was used and no training run or model load happened. The site change was not viewed in a browser this pass.

## What waits for the owner's go

- All six bases are on disk (pass 55 finished drafter 2B and Ornith 9B); nothing is left to download for training. The conversion scripts (llama.cpp b13435), `gguf` 0.19.0, `llama-quantize.exe` and `gguf-dump.exe` are in place since pass 56, so every export plan is a complete command; the first real export run per target still waits for the owner.
- Start the first real GPU run per trainer from the website (2-step smoke for main 4B, embedder, reranker, drafter 0.8B, drafter 2B, Ornith 9B, MTP head, vision projector). Only the owner starts runs.
- Replace the 2-image sample (`training\data\vision-sample`) with real images and captions for a real vision run (`scripts\trainer_data.py --kind vision`); Pillow is installed in the training Python.
- Run the config generator (`scripts\phase3_slot_config.py`) with a real `--ornith-lora` adapter; the adapter conversion and any real sharded merge; the embedder database backup and re-embed at switch time.
- The MTP-head and vision-projector trainers and their export commands are built (passes 54 and 56); a first 2-step GPU smoke run per trainer and a first real export still wait for the owner.

## Export commands now on disk (pass 56)

Real tools: `training\llama.cpp\convert_hf_to_gguf.py` and `convert_lora_to_gguf.py` (llama.cpp b13435, commit `0c93da0d7`, 142 files, manifest `logs\pass56-llamacpp-scripts.json`), `gguf` 0.19.0 (+ `gguf-dump.exe` in `<python env>\Scripts`), `tools\llama.cpp\b13435\llama-quantize.exe`, `llama-server.exe` and `llama-mtmd-cli.exe` (version `1.2.0-dev (build 13435, commit 0c93da0d7)`). `export_trainer_target.py --plan-only` prints the exact commands and imports no torch.

| Target | Export steps | New file in `models\` | Then (owner) |
| --- | --- | --- | --- |
| `main_4b` | merge -> convert `--outtype bf16 --no-mtp` -> `llama-quantize Q4_K_M` -> copy | `Bubba-4B-FT-<name>-Q4_K_M.gguf` | add entry in `phase3_slot_config.py` + `chat_models` in `config\website.json`; regenerate; restart |
| `drafter_08b` | same with `Qwen3.5-0.8B` base | `Qwen3.5-0.8B-FT-<name>-Q4_K_M.gguf` | add entry; regenerate; restart |
| `drafter_2b` | same with `Qwen3.5-2B` base | `Qwen3.5-2B-FT-<name>-Q4_K_M.gguf` | add entry; regenerate; restart |
| `embedder_06b` | merge -> convert f16 -> `llama-quantize Q8_0` -> `gguf-dump` verify -> copy | `embed-<name>-Q8_0.gguf` | set `models.embed.path`; restart memory service; back up `memory\memory.db`; re-embed; 1024-number and recall check |
| `reranker_06b` | merge (folder `Qwen3-Reranker-<name>`) -> convert f16 -> Q8_0 -> `gguf-dump` verify -> copy | `rerank-<name>-Q8_0.gguf` | set `models.rerank.path`; restart; test one relevant/irrelevant pair (no re-embed) |
| `sidecar_9b` | `convert_lora_to_gguf.py <adapter> --base ... --outtype f16` -> copy (fallback: `merge_lora_sharded.py` -> convert -> Q4_K_M) | `Ornith-1.5-9B-FT-<name>-lora.gguf` | `phase3_slot_config.py --ornith-lora models/<file>`; restart; check Mode B/C memory and Code benchmark |
| `mtp_4b` | patch `mtp.*` -> convert `--mtp --outtype bf16` -> `llama-quantize Q4_0` -> copy | `mtp-Qwen3.5-4B-FT-<name>-Q4_0.gguf` | set `drafting.mtp_head` in `config\drafter.json`; regenerate; restart; check draft acceptance |
| `vision_4b` | patch `merger.*` -> convert `--mmproj --outtype f16` -> Q8_0 (or keep f16) -> copy | `mmproj-Qwen3.5-4B-FT-<name>-Q8_0.gguf` | add `--mmproj models/<file>` to the entry; regenerate; restart; ask one image question |

Full details and logs: `GamePlan\56-real-export-commands.md`.

## Auto-merge, snapshots and rollback (pass 57)

When a real run completes and auto-merge is on, the Fine-tuner runs that target's export chain and swaps the new file into the one active model for the part; the old file and config lines go into `backups\auto-merge\<target>\<snapshot-id>` first. A failed or stopped run and a dry run never auto-export; a failed export leaves the old model active and marks the run **Trained, export failed** with the exact error. The tab shows each part's current merged file and snapshots with a **Rollback** button; the embedder has **Switch memory embedder** (backup `memory.db` first, re-embed, recall check, rollback on failure). Full table per target and rules: `GamePlan\57-auto-merge-snapshots-rollback.md`.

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

Pass 58 sets the real embedder switch commands in `config\finetune.json`: `embedder_reembed_command` (`scripts\reembed_memory.py`, one transaction over all chunks, backup gate, `--plan-only`, `--check`) and `embedder_recall_command` (`scripts\recall_check.py`, the existing 18-check recall set with the 120-fact option, non-zero below the 18/18 baseline). Record: `GamePlan\58-reembed-recall-commands.md`.

Pass 61 is an audit of passes 57 and 58 (`GamePlan\61-auto-merge-and-embedder-switch-audit.md`). It fixed: one auto-export start per completed run and one export, rollback or switch at a time; an interrupted auto-export no longer stays "running"; auto-export needs the trained weight file; snapshot ids no longer collide in the same second; stale temp files are cleaned before the next copy; the config key always points at the fixed active file; rollback removes a key that did not exist and reports a failed `llama-swap.yaml` regeneration; a failed re-embed no longer overwrites `memory.db` or its `-wal` file; re-embed uses a free port by default; the backup gate compares the chunk set; the tab text no longer says to stop the site. Open: a row saved while the switch runs can be lost on rollback, and the switch does not restart the memory service (restart it after the embedder export, do not save memories during the switch).

Pass 62 closes the two open FAIL gaps and two rotation WARNs from pass 61 (`GamePlan\62-auto-merge-switch-row-safe-and-rotation.md`). The embedder switch now stops only the memory service (new `memory_service_stop_command` and `memory_service_start_command` in `config\finetune.json`, both calling `scripts\auto_merge.py` helpers that act only on the verified memory service), re-embeds with the service stopped, starts the memory service again and waits for its `/health` on the switch port before the recall check; a timeout or failed start rolls back the embed path, `memory.db` and the service state. Rollback of `memory.db` is row-safe: per-row text hashes and vector sizes are saved in `memory-manifest.json` at backup time; when no chunk row changed it uses the byte-identical backup copy, and when a row was added, changed or deleted it restores old vectors in one `BEGIN IMMEDIATE` transaction and keeps the added or changed rows, handing them back with id and text in the error and `kept_rows`. Snapshot rotation now covers both families (model snapshots and embedder `db-` snapshots) with the same rule as `scripts\backup.py`: newest 5 per target and family, 400 GB total cap, `backups\main` never touched, each deletion printed, plus `scripts\auto_merge.py --rotate-dry-run`. The re-embed backup gate compares every chunk's text hash and vector size as well as the id set. Checks: `finetune_bench_test.py` PASS 175/175 (8 new checks, fake service process only, no model, no GPU).

Pass 60 is a read-only audit of the trainer and export stack (`GamePlan\60-trainer-stack-audit.md`) that fixed small defects found by reading the code against the installed transformers 5.27.1, PEFT 0.22.0 and llama.cpp b13435 sources: the MTP trainer (text model access, mrope position ids, fc dtype cast, multi-slice backward), the vision trainer (skip `model.visual` from 4-bit, bf16 autocast), the embedder trainer (right padding for last-token pooling), and the export runner (single Python in the chat command; plan commands run with their own executable, so `llama-quantize.exe` is not run through Python). No GPU run was done.

Pass 66 adds six fine-tuning datasets for the six specialties only under `training\data` (coding, tool usage, memory, reasoning, agentic workflow, sub-agents) with manifests, READMEs, samples and five new `scripts\trainer_data.py` kinds (`tool-chat`, `chat-messages`, `commit-edit`, `subagent-pair`, `reasoning-cot`); the old kinds are unchanged. Every set is text rows for the main 4B, MTP head and 9B sidecar; the embedder/reranker, drafter slot and vision projector still need their own shapes. Full pick list and rejected sets: [[Fine-tuning Datasets]] and `GamePlan\66-finetuning-datasets.md`. Every real training run still waits for the owner.

**Pass 76 (2026-12-25):** fine-tuner honesty audit. Trainers accept `--eval-data` and record held-out base-before and trained-after loss plus measured step time; converters skip public benchmark prompt overlap; auto-merge snapshots before the merge, records the merged HF folder for the next run and rolls back byte for byte; config uses `{base}` and `{eval_dataset}`. Detail: [[Fine-tuner and Benchmarks]] and `GamePlan\76-finetuner-honesty-audit.md`.

**Pass 80 (2026-12-25):** fix pass for the pass 78 outsider audit of fine-tuner honesty (`GamePlan\80-fix-pass-outside-audit.md`): all 15 faults verified real and fixed. Corrections to the pass 76 line above: rollback restores byte for byte only when an old active file existed, and otherwise now refuses and says which file and bytes are left; the swap snapshot survives cap-hit rotation; a failed pre-merge snapshot stops the export; a merge without a valid merged HF folder is refused; capacity notes for every part are labelled plan estimate / not measured and the MTP and vision file sizes are exact measured bytes; the 0-overlap claim was false (`s1k-reasoning` rebuilt to 958 rows, backup kept). Detail: [[Fine-tuner and Benchmarks]].

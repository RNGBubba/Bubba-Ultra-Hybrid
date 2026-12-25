# 60 — Trainer stack audit (fresh eyes, passes 49 to 56)

Date: 2026-12-24. Fresh-eyes read-only audit of the trainer and export stack, then small safe fixes, each with a check. Scope: the eight-part trainer picker, `scripts\finetune_service.py`, `scripts\finetune_worker.py`, `scripts\bubba_trainer.py`, `scripts\bubba_embed_trainer.py`, `scripts\bubba_rerank_trainer.py`, `scripts\bubba_mtp_trainer.py`, `scripts\bubba_vision_trainer.py`, `scripts\trainer_common.py`, `scripts\trainer_data.py`, `scripts\export_trainer_target.py`, `scripts\export_finetune_model.py`, `scripts\merge_lora_sharded.py`, `config\finetune.json`, the Fine-tuner tab in `scripts\website_service.py` and `website\app.js`, and the class of things that can start without the owner. Reports read: 49 to 56. Passes 57, 58 and 59 (auto-merge, re-embed/recall commands, full-system benchmark) were committed by another chat while this audit ran; they were read only for interactions with this scope and are outside the audit scope. Matching vault note: [[Trainer Sidecars Build]].

Hard rules kept: no training run, no GPU test, no model load, no torch-heavy import, no install, no server started by this audit, no build. Nothing was written outside the project folder. Newer software facts were read from the installed training Python sources (transformers 5.27.1, PEFT 0.22.0) and the llama.cpp b13435 scripts. Pre-edit backup: `logs\pass57-backup.txt` (PASS, 236 files; the slot is recorded in that log and was rotated later). Pre-commit backup: `logs\pass60-precommit-backup.txt`.

## Result

**9 FAIL defects, all fixed; 4 WARN; 5 NOTE.** Every fix is small and has a check in `scripts\finetune_bench_test.py` (two new real in-process export checks and three static source checks; the trainer fixes cannot be run without torch and the GPU, so their checks read the source and are labelled static). No trainer fix was run on the GPU.

## FAIL defects found and fixed

| # | Where | Defect | Fix | Check |
| --- | --- | --- | --- | --- |
| 1 | `scripts\bubba_mtp_trainer.py`, `main` | `text_model = backbone.language_model` raises `AttributeError` on the first real run: `Qwen3_5ForCausalLM.model` is the text model itself (`Qwen3_5TextModel`); only the conditional-generation class nests it under `.language_model`. | `text_model = backbone`. | `ft_mtp_trainer_source_fixes` (static) |
| 2 | `scripts\bubba_mtp_trainer.py`, `mtp_micro_backward` | `text_model.rotary_emb(head_h, pos[:, :, :-1])` passes a 4-axis tensor; `Qwen3_5TextRotaryEmbedding.forward` calls `position_ids.expand(3, -1, -1)` and fails with a shape error. `Qwen3_5TextModel.forward` first slices `position_ids[1:]`. | Pass `pos[1:, :, :-1]` (3 axes) and use `pos[0, :, :-1]` as text position ids. | `ft_mtp_trainer_source_fixes` (static) |
| 3 | `scripts\bubba_mtp_trainer.py`, `MtpHead.forward` | Trainable head weights are moved to fp32, but the frozen MTP layer is bf16. `rms_norm(bf16)` times a fp32 weight promotes to fp32, so the fp32 `fc` output (`y`) enters the bf16 frozen `Qwen3_5DecoderLayer` and the bf16 `lm_head`, which fails with a matmul dtype mismatch. | Cast `cat([e, h])` to the `fc` weight dtype, cast the `fc` output back to `embeds_next.dtype` before the layer. | `ft_mtp_trainer_source_fixes` (static) |
| 4 | `scripts\bubba_mtp_trainer.py`, `mtp_micro_backward` | The loss loop calls `.backward()` once per 256-token slice of the same `y` graph with no `retain_graph`, so at a sequence longer than 258 tokens the second slice fails with "Trying to backward through the graph a second time". The default context is 1024, so the first real run hits it. | `backward(retain_graph=(e < width - 2))`, so the shared graph stays alive until the last slice. | `ft_mtp_trainer_source_fixes` (static) |
| 5 | `scripts\bubba_vision_trainer.py`, `main` | `llm_int8_skip_modules=["visual"]` does not skip the vision tower. `should_convert_module` matches only a full name that starts with the key at a module boundary or ends with the key; `model.visual` alone ends with `visual` (the container), and its children (`model.visual.blocks.*`, `model.visual.merger.*`) still match nothing, so they are converted to 4-bit and the projector parameters become `Params4bit`. The later `p.data.to(torch.float32)` on the trainable projector then runs on quantized parameters and fails or silently loses the 4-bit layout. | `llm_int8_skip_modules=["model.visual"]`, which matches at the start boundary and skips the whole tower and projector; the projector then loads in bf16 as the design says. | `ft_vision_trainer_source_fixes` (static) |
| 6 | `scripts\bubba_vision_trainer.py`, `vision_micro_backward` | Same dtype class as #3: the projector is fp32 while the frozen vision tower and language model are bf16, with no autocast. The first image forward fails with a linear dtype mismatch. | Wrap the model forward and `loss.backward()` in `torch.autocast(device_type="cuda", dtype=torch.bfloat16)` so both the forward and the gradient-checkpoint recompute run in bf16, with fp32 master weights. | `ft_vision_trainer_source_fixes` (static) |
| 7 | `scripts\bubba_embed_trainer.py`, `main` | Left padding with last-token pooling `last_idx = mask.sum(dim=-1).clamp(min=1) - 1`: with left padding the valid tokens end at the last position, so `mask.sum() - 1` points at an early token (or a pad) for every row shorter than the batch. The pooled vector is then wrong, so the InfoNCE loss trains on the wrong vectors. | `tokenizer.padding_side = "right"`; with right padding the last real token is at `mask.sum() - 1`. | `ft_embed_trainer_right_padding` (static) |
| 8 | `scripts\export_trainer_target.py`, `main` chat branch | `cmd = [python, "-B"] + list(plan["command"])` where the plan command already starts with `[python, "-B", export_finetune_model.py, ...]`. The chat export runs `python -B python -B ...` and fails on every real chat export. | `cmd = list(plan["command"])`. | `ft_chat_export_command_single_python` (real call of `main` with `subprocess.run` replaced by a capture) |
| 9 | `scripts\export_trainer_target.py`, `run_patch_convert_export` | Every command step ran as `[python, "-B"] + s["command"][1:]`. The convert step has the training Python as its first token, so it survived; the quantize step starts with `llama-quantize.exe`, so the runner called `python -B <input gguf> <output gguf> Q4_0` and quantize failed for MTP and vision exports. | `run_step(s["title"], list(s["command"]), log_path)`; the same simplification in `run_lora_export` and the embed/rerank convert command so every plan command runs with its own executable. | `ft_patch_convert_commands_keep_executable` (real call of `run_patch_convert_export` with step helpers replaced by a capture; checks the quantize command still starts with `llama-quantize.exe`) |

## WARN

- **W1 (fixed):** the vault note [[Trainer Sidecars Build]] still said the embedder, reranker, MTP and vision exports "wait for converter scripts" / "wait for `convert_hf_to_gguf.py --mtp/--mmproj`" and listed "Build the MTP-head and vision-projector trainers later (placeholders now)" as an owner wait. Passes 54, 55 and 56 had already built the trainers, the scripts and the tools. Updated the export table cells, the owner-waits list and the status line (now points at this report).
- **W2 (open):** an early baseline run of `scripts\finetune_bench_test.py` in this audit (on the pass-56 tree) failed 5 benchmark-option checks (`bm_*`: `GET /api/benchmarks/options`) once and then passed on the rerun. The benchmark area is outside the trainer scope and pass 57 reported PASS 119/119. The cause was not found; watch for it. The final run for this report passed.
- **W3 (open):** the six base downloads were not re-hashed this audit. Hashing about 26 GB is too heavy for a light pass; the pass 55 and 56 size and SHA-256 logs stand as recorded.
- **W4 (open):** the trainer fixes (#1 to #7) are verified against the installed sources and by static source checks only. A first 2-step GPU smoke run per trainer is still needed before a real run is trusted.

## NOTE

- **N1 (fixed):** the vision trainer docstring still said Pillow is "not installed in `E:\venvs\bubba` at pass 54"; pass 55 installed Pillow 13.0.0. Docstring updated.
- **N2:** `finetune_service._validate_settings` allows `batch_size` up to 32 for the main 4B. A large batch can run out of VRAM, but the trainers catch `torch.OutOfMemoryError`, free the cache and write a plain failure message; nothing unsafe runs.
- **N3:** `sidecar_9b` has `runs_on_pc: false` yet `can_start: true`. This is the pass 55 design (QLoRA at 512 to 1024 tokens can start; bf16 and normal merges cannot). The export route offers only the LoRA adapter or the sharded merge, never a normal bf16 merge.
- **N4:** the reranker export quantizes to Q8_0 and has a `gguf-dump.exe` verify step, but whether `llama-quantize.exe` keeps the classifier output tensor intact for the yes/no head is not proven until the first real reranker export.
- **N5:** passes 57, 58 and 59 (auto-merge, re-embed/recall commands, full-system benchmark) landed while this audit ran. Auto-merge calls the export runner fixed in #8 and #9, so the fixes apply to it; the new commands were not audited line by line.

## What was checked and found sound

- **Guard rails:** every trainer checks the base folder and the tensor count before the torch import (MTP 15 `mtp.*`, vision 6 `model.visual.merger.*` plus vision blocks, embedder and reranker shapes, classifier row limits); context, steps and label ranges are validated; the base is never overwritten; the embedder never opens the live memory database.
- **VRAM guards:** main 4B (QLoRA/bf16 ranges), MTP (4,500 MiB), vision (6,500 MiB), embedder (3,000 MiB) and reranker (4,000 MiB) stop with a plain message when free VRAM is short.
- **Nothing starts by itself:** `FinetuneService` spawns a worker only from `start_run` or `resume`, both reached only from the website request the owner sends. `options()` and `benchmark_service.options()` run `nvidia-smi` and HTTP probes read-only; no model load, no training, no export. Export runs only on the owner's Export request or after a completed real run with auto-merge on (pass 57).
- **Dry runs and exports:** `--plan-only` on both export scripts imports no torch; `--dry-run` in the chat export exits before the torch import; the conversion manifest lists 142 files and every one is present with a SHA-256.
- **Main 4B trainer (`bubba_trainer.py`):** not edited (Chat 3's). Its fp32 LoRA adapters are safe with PEFT 0.22.0, which casts the input to the adapter dtype inside the LoRA layer (`_cast_input_dtype`); the MTP and vision trainers have no PEFT wrapper, which is why #3 and #6 needed explicit casts.
- **9B guard:** the 9B export never offers a normal bf16 merge; only the LoRA GGUF adapter and the sharded merge route are offered.
- **Missing weights, bad datasets and bad settings:** refused with plain messages before any GPU work.

## Checks run

- `python -B -m py_compile` on the changed scripts: pass.
- `python -B scripts/finetune_bench_test.py`: **PASS 157/157** (the current tree had 152 checks after passes 57 to 59; 5 new audit checks: `ft_chat_export_command_single_python`, `ft_patch_convert_commands_keep_executable`, `ft_mtp_trainer_source_fixes`, `ft_vision_trainer_source_fixes`, `ft_embed_trainer_right_padding`). Log: `logs\pass60-bench-test.txt`; the first run of the new chat-export check failed because the fake subprocess capture also caught the tool-version probes inside `build_plan`; the check now picks the export command out of the captures and passes. Log: `logs\pass60-bench-test.txt`.
- `python -B scripts/phase2_vault_check.py`: PASS. Log: `logs\pass60-vault-check.txt`.
- Pre-edit backup before any edit: `logs\pass57-backup.txt` PASS. Pre-commit backup: `logs\pass60-precommit-backup.txt` PASS.
- No GPU was used. No model was loaded. No training run, export, merge, quantize or server was started. No build.

## What still waits for the owner

- Every real training run, started from the website by the owner only (first a 2-step GPU smoke run per trainer: main 4B, embedder, reranker, drafter 0.8B, drafter 2B, Ornith 9B, MTP head, vision projector).
- Every real export: first chat export, embedder and reranker exports, Ornith 9B LoRA adapter (and any sharded merge), MTP head, vision projector.
- The embedder switch: back up and hash `memory\memory.db`, re-embed in one transaction, row-count and 1024-number check, recall retest.
- Follow-ups after export: draft-acceptance check for the MTP head, an image question for the projector, Code benchmark and Mode B/C memory for the 9B adapter, one relevant/irrelevant pair for the reranker.
- Replace the 2-image vision sample with real images and captions before a real vision run.

## Commit and sources

- Commit: this report and the fixes are committed together as MrBubba (no push). Changed files: `scripts\bubba_mtp_trainer.py`, `scripts\bubba_vision_trainer.py`, `scripts\bubba_embed_trainer.py`, `scripts\export_trainer_target.py`, `scripts\finetune_bench_test.py`, `vault\60 Website\Trainer Sidecars Build.md`, `GamePlan\README.md`, this report, and the pass 60 logs under `logs\`.
- Before: `GamePlan\49-trainer-sidecars-design.md`, `GamePlan\56-real-export-commands.md`, `GamePlan\57-auto-merge-snapshots-rollback.md`, `GamePlan\58-reembed-recall-commands.md`.
- Installed sources read: `transformers\models\qwen3_5\modeling_qwen3_5.py`, `transformers\integrations\bitsandbytes.py`, `transformers\quantizers\quantizers_utils.py`, `peft\tuners\lora\layer.py`, `training\llama.cpp\convert_hf_to_gguf.py`, `training\llama.cpp\conversion\qwen.py`, `training\llama.cpp\conversion\qwen3vl.py`.
- Logs: `logs\pass57-backup.txt`, `logs\pass60-precommit-backup.txt`, `logs\pass60-bench-test.txt`, `logs\pass60-vault-check.txt`, `logs\pass56-llamacpp-scripts.json`.

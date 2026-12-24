# 54 — MTP head trainer, vision projector trainer, 9B `--lora` config, sharded merge plan

Date: 2026-12-24. Owner request (after commit `4f9beae`): no part is a placeholder any more. Four jobs: (1) an MTP head trainer for `mtp_4b` that trains only the MTP head on the frozen 4B base, with its export path, or a plain refusal if the head is not separable; (2) a vision projector trainer for `vision_4b` that trains only the projector, with image + caption rows in `trainer_data.py` and an export plan, or a plain refusal; (3) the `--lora` option in `scripts/phase3_slot_config.py` and `config/ornith.json`; (4) a sharded merge script for the 9B fallback with `--plan-only` and no torch import. Plus picker cards, tests and docs. Before: `GamePlan/53-trainer-bases-and-export-routes.md`; build record `GamePlan/52-trainer-sidecars-build.md`; design `GamePlan/49-trainer-sidecars-design.md`. Matching vault note: [[Trainer Sidecars Build]].

Pass 54 rules kept: no training run, no GPU test, no model load, no torch import, no pip install, no build or compile, no server started. Only the owner starts training, from the website. Every check was light. Pre-commit backup: `backups\slot5\2026-12-26` (log `logs\pass54-backup.txt`, RESULT: PASS; 152 scripts / 3,990,868 bytes). This backup reused slot 5, so older reports that cited slot 5 copies dated 2026-12-24 got a one-line "rotated away" note.

## 1. MTP head trainer (`mtp_4b`)

**Is the head separable? Yes.** The 4B base safetensors holds 15 `mtp.*` tensors (`mtp.fc.weight` [2560, 5120], `mtp.pre_fc_norm_embedding.weight`, `mtp.pre_fc_norm_hidden.weight`, `mtp.layers.0.*` 11 tensors of one full-attention layer, `mtp.norm.weight`). Report 49 said the layer is in the base safetensors and that our loop had no MTP loss yet; it did not say the head cannot be separated. So this pass builds the trainer instead of a refusal.

`scripts\bubba_mtp_trainer.py` (new):
- Method: the base loads frozen in 4-bit NF4 (`Qwen3_5ForCausalLM`, about 3 GB VRAM); only the 15-tensor `mtp.*` head trains in fp32 with AdamW; embedding and shared `lm_head` stay frozen. The head module reuses transformers' `Qwen3_5DecoderLayer` (first full-attention layer index) and `Qwen3_5RMSNorm`, and loads the 15 tensors straight from the base shards with `safe_open` (only those tensors are read).
- Loss: the Qwen3.5 native teacher-forced MTP wiring, checked against vLLM `qwen3_5_mtp.py`, lmdeploy and the Intel reference: `e = pre_fc_norm_embedding(embed(x[t+1]))`, `h = pre_fc_norm_hidden(hidden_t)` (hidden after the main model's final norm), `fc(cat([e, h]))` with **embedding first**, one full-attention layer at position t, `mtp.norm`, shared `lm_head`, target `x[t+2]`; cross-entropy in 256-token slices over packed text chunks.
- Contract: same as `bubba_trainer.py` through `trainer_common.py` (`Progress`, `control.json` pause/stop between micro-batches, `.pt` checkpoints with head weights + optimizer + RNG + data position, `--resume`, `step=N loss=X` lines, exit 0 on complete/pause/stop, exit 1 on error with a plain message). Completion writes `adapter_final\mtp_head.safetensors` and `mtp_head.json`. Never writes `run.json`. `--check` validates the base (15 MTP tensors) and the text dataset with no torch.
- Provider: `config\finetune.json` `target_trainer_commands.mtp_4b` (training Python in `E:\venvs\bubba`, `--max-seq 2048`). `runs_on_pc: true`; needs about 4.5 GB free VRAM; a 2-step smoke test comes before any full run.
- Picker: method `mtp_head`, export built, status **ready** (base 4B present, no blockers).

Export (`scripts\export_trainer_target.py`, route `mtp_head_gguf`, `implemented: true`, plan and code that loads no torch in plan mode): patch the 15 trained tensors into a copy of the 4B safetensors folder, convert with `convert_hf_to_gguf.py --mtp --outtype bf16`, quantize the head to Q4_0, copy to `models\mtp-<tag>-Q4_0.gguf` under a new name, set `config\drafter.json` `drafting.mtp_head` to the new file (current head file `mtp-Qwen3.5-4B-Q4_0.gguf` is 436 MB), run `python -B scripts\phase3_slot_config.py`, restart. What the head becomes in the GGUF the site loads: the head GGUF that llama-server loads **on bubba-4b** with `--spec-type draft-mtp --spec-draft-model "<head>" --spec-draft-n-max 3 --spec-draft-type-k q8_0 --spec-draft-type-v q8_0` (the existing `draft_flag_lines` in the generator); the 4B model file itself does not change. Check the draft acceptance rate and tok/s before keeping it. Switch back: restore `drafting.mtp_head` (or `drafting.mode: off`) and regenerate. Waiting: `convert_hf_to_gguf.py` with `--mtp` in `training\llama.cpp`.

## 2. Vision projector trainer (`vision_4b`)

**Does the base have projector weights? Yes.** The 4B base is `Qwen3_5ForConditionalGeneration`: 297 `model.visual.*` tensors, including the 6 projector tensors `model.visual.merger.{linear_fc1,linear_fc2,norm}.{weight,bias}`. No extra download.

`scripts\bubba_vision_trainer.py` (new):
- Method: `Qwen3_5ForConditionalGeneration` with the language model frozen in 4-bit NF4 and the vision tower skipped from quantization (`llm_int8_skip_modules=["visual"]`, bf16, frozen); only the 6 `model.visual.merger.*` projector tensors train in fp32 with AdamW. Gradient checkpointing plus input grads on. About 6.5 GB free VRAM needed (4-bit base ~3 GB + bf16 vision tower + logits at 1024 tokens); a 2-step smoke test comes first.
- Data: image + caption rows. `scripts\trainer_data.py` gains `load_image_rows()` and CLI `--kind images --in rows.jsonl --out clean.jsonl`: each line is `{"image": path, "prompt": text, "answer": text}`, the image file must exist and end in `.png/.jpg/.jpeg/.webp/.bmp`, paths resolve to absolute; the service accepts the `image` dataset format for this target and stores `image_rows`.
- Refusal with a clear reason: **Pillow is not installed in the training Python** (`E:\venvs\bubba` has no PIL; no pip install in this pass). The picker shows the target **off** with status "Pillow is not installed in the training Python" and `blockers` explains it; the service refuses a start with the same words. The trainer also stops with that message before importing torch, and refuses a base without `model.visual.merger.*` or an image dataset with no rows. No image dataset exists in the repo yet.
- Contract: same flags and files as the other trainers; completion writes `adapter_final\projector.safetensors` (6 tensors) and `projector.json`; `--check` validates the base and the image rows with no torch and no Pillow.
- Provider: `target_trainer_commands.vision_4b` (`--max-seq 1024`). `config\finetune.json` adds `"requires": [{"module": "PIL", "label": "Pillow"}]`; the service checks the training Python's `site-packages` for it (file check only, no import).

Export (route `mmproj_gguf`, `implemented: true`): patch the 6 trained tensors into a copy of the 4B safetensors folder, convert with `convert_hf_to_gguf.py --mmproj --outtype f16`, quantize Q8_0 (falls back to the f16 projector if `llama-quantize` refuses mmproj files), copy to `models\mmproj-<tag>-Q8_0.gguf` under a new name, then add `--mmproj "models/<new file>"` to the model entry that should accept images (no live entry passes `--mmproj` now; existing projector `mmproj-Qwen3.5-4B-Q8_0.gguf` is 367 MB), regenerate `llama-swap.yaml`, restart. The site then loads that model with the new projector and accepts image questions; test one image question first. Switch back: remove `--mmproj` or point it at the old file and regenerate. Keep the old projector: a wrong conversion can break image input. Waiting: `convert_hf_to_gguf.py` with `--mmproj` in `training\llama.cpp`.

## 3. Ornith 9B `--lora` option (config and flags only)

- `config\ornith.json` gains optional `"lora": ""` (empty = off). Its `_comment` explains it.
- `scripts\phase3_slot_config.py`: `load_ornith` checks `lora` (string without newlines/quotes, must resolve inside the project root and exist; otherwise it stops with a plain message). When set, `render()` adds `--lora "<absolute adapter path>"` to **every** Ornith entry's command (before the MTP flags), and writes a header line `# Ornith LoRA adapter (llama-server --lora): <path>`. New CLI option `--ornith-lora <path|off>` overrides the config; summary gains `ornith_lora`. The generator was **not run** this pass and no adapter was built.
- This is the primary 9B route from report 53: `training\gguf\ornith-<tag>-lora.gguf` from `convert_lora_to_gguf.py` (about 50 to 100 MB) loaded beside the Ornith base with `llama-server --lora`; switch-back is clearing `lora` and regenerating.

## 4. Sharded merge script for the 9B fallback

`scripts\merge_lora_sharded.py` (new): `--base <HF safetensors folder> --adapter <PEFT adapter folder> --out <new folder> [--shards 10] [--ram-gb 32] [--ram-pct 60] [--plan-only]`.
- Default limit: 60% of the PC RAM = 19.2 GB of 32 GB. Full bf16 merge estimate is printed (base + copy + overhead; about 38.6 GB for the 9B).
- `--plan-only` reads the base safetensors headers and adapter headers with stdlib only (**no torch import**, verified with a fake `torch` on the path) and writes nothing. It matches PEFT LoRA keys to base weight tensors, groups the base into merge units (whole layers/blocks; standalone tensors like the embedding stay whole), balances the units over the shards, and reports per shard: units, base bytes/GB, adapter bytes, merge modules, estimated peak RAM (`base*2 + LoRA target*2 + adapter*2 + 1 GB`), and `fits_ram_limit`; it also gives `min_shards_for_limit`.
- Real run (not run here): imports torch lazily, then per shard loads only that shard's tensors, applies `W += (alpha / r) * (B @ A)` in fp32, saves the shard and frees it; copies config, tokenizer and processor files and writes `model.safetensors.index.json`. The output folder must be new or empty.
- Test plan on the real 4B headers (8.68 GiB, 20 shards) with a tiny synthetic adapter: fits 19.2 GB, base bytes sum matches, the layer-3 q_proj LoRA matched, output folder not created.

## 5. Picker, tests and checks (light only)

- Picker: `website\app.js` card gets a **Status** row with any blockers, and the start note names the blockers. MTP shows method, export and **ready**; vision shows method, export, **off** with "Pillow is not installed in the training Python".
- Picker state after pass 54: `main_4b`, `embedder_06b`, `reranker_06b`, `drafter_08b`, `mtp_4b` = ready; `drafter_2b`, `sidecar_9b` = weights not downloaded yet; `vision_4b` = off (Pillow missing in the training Python; needs an image dataset). All exports except `sidecar_9b` (both routes wired, waiting on the adapter converter) are marked built.
- Tests added in `scripts\finetune_bench_test.py` (10 new checks): MTP and vision real methods and export text; MTP ready and vision blocked (or ready if Pillow is present); `requires` blocker with reason; image rows validation + bad image + refusal of a blocked start; MTP and vision `--check` with no torch; MTP export plan (`--mtp`, Q4_0, patch/convert/copy/config, `--spec-draft-model`, `drafting.mtp_head`, converter waiting); vision export plan (`--mmproj`, Q8_0, patch, no re-embed, converter waiting); 9B `--lora` config (real config off, adapter path resolves, `--lora "` on Ornith commands, off when empty, bad paths rejected, `--ornith-lora` present); sharded merge plan-only with no torch.
- `python -B -m py_compile` on the new and changed scripts: pass.
- `python -B scripts\finetune_bench_test.py`: **PASS 102/102** (was 94/94).
- `python -B scripts\phase2_vault_check.py`: **PASS** (46 notes, 303 public files, 1700 log refs, 0 hits; log `logs\pass54-vault-check.txt`). Report 49's citation of its old slot-5 backup (rotated away by this pass's backup) got a one-line "rotated away" note.

No GPU was used. No model was loaded. No training run or export or merge was started. No server was started; the picker check called the real service class on a temp folder.

## What each target can do now

| Part | Trainer | Can start? | Why / what it needs |
| --- | --- | --- | --- |
| Main 4B | `bubba_trainer.py` | yes | base present |
| Embedder 0.6B | `bubba_embed_trainer.py` | yes | base present; export waits on converter |
| Reranker 0.6B | `bubba_rerank_trainer.py` | yes | base present; export waits on converter |
| Drafter 0.8B | `bubba_trainer.py` | yes | base present; export waits on converter |
| Drafter 2B | `bubba_trainer.py` | no | weights not downloaded yet (4.55 GB) |
| Ornith 9B sidecar | `bubba_trainer.py` | no | weights not downloaded yet (19.31 GB); `--lora` config and sharded merge plan are ready |
| MTP head 4B | `bubba_mtp_trainer.py` | yes | base present, 15 MTP tensors found, ~4.5 GB free VRAM; export waits on converter `--mtp` |
| Vision projector | `bubba_vision_trainer.py` | no (off) | Pillow is not installed in the training Python; no image dataset yet; then ~6.5 GB free VRAM; export waits on converter `--mmproj` |

## Waits for the owner

- Every real training run, started from the website by the owner only: first GPU smoke per trainer (main 4B, embedder, reranker, drafter 0.8B, MTP head, vision projector after Pillow and images).
- All builds/installs: the llama.cpp converter scripts in `training\llama.cpp` (chat, `--mtp`, `--mmproj`, embed/rerank, `convert_lora_to_gguf.py`), the `--lora` adapter conversion, the generator is now able to pass `--lora` but must be run by the owner with a real adapter, and **Pillow** into `E:\venvs\bubba` for the vision trainer; an image + caption dataset for the vision trainer.
- Downloads: drafter 2B (`Qwen3.5-2B`, 4.55 GB) and Ornith 9B (`Ornith-1.5-9B`, 19.31 GB).
- The embedder switch: backup and re-embed of `memory\memory.db`.
- MTP and vision smoke tests before full runs; draft-acceptance check for a new MTP head; image-question check for a new projector.

## Sources

- Before: `GamePlan\53-trainer-bases-and-export-routes.md`, `GamePlan\52-trainer-sidecars-build.md`, `GamePlan\49-trainer-sidecars-design.md`.
- Code: `scripts\bubba_mtp_trainer.py`, `scripts\bubba_vision_trainer.py`, `scripts\trainer_common.py`, `scripts\trainer_data.py`, `scripts\finetune_service.py`, `scripts\export_trainer_target.py`, `scripts\phase3_slot_config.py`, `config\ornith.json`, `config\finetune.json`, `scripts\merge_lora_sharded.py`, `website\app.js`, `scripts\finetune_bench_test.py`.
- Logs: `logs\pass54-backup.txt`, `logs\pass54-bench-test.txt`.

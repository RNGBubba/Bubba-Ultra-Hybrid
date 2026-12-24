# Own Trainer Design

Status: **design only, 2026-12-24** (research and planning; nothing installed, downloaded, loaded or trained). Design record: `GamePlan\48-own-trainer-design.md`. Pre-edit backup: `backups\slot4\2026-12-24` (log `logs\backup-20261224-145657.txt`).

Part: Website. Folder: `60 Website\`.

This note explains, in plain words, how the website's 07 Fine-tuner can get its own real trainer on this PC. Read [[Fine-tuner and Benchmarks]] first for the tab itself, and [[Words List]] for any word you do not know. The hard rules for notes are in [[Vault Rules - HARD]].

## Words used here

- **Safetensors**: the standard file format for Hugging Face model weights. It is a plain store of number tables with a small header; PyTorch and training programs read it directly. Training needs the model in this format.
- **GGUF**: the one-file model format that llama.cpp runs (see [[Words List]]). It is made for fast inference, not for training.
- **Base weights (HF base)**: the original safetensors files from Hugging Face for a model, for example `Qwen/Qwen3.5-4B` (two shards, 9.32 GB). A trainer starts from these, not from a GGUF file.
- **Shard**: one part of a model split across several files (for example `-00001-of-00002.safetensors`).
- **LoRA (Low-Rank Adaptation)**: a training method that freezes the base model and trains a small set of extra weights, called the **adapter**, beside it. The adapter for this 4B model is about 21.2 million numbers (0.45% of the model), saved as a file of about 85 MB.
- **LoRA rank**: the size setting of the adapter (the website default is 16). Alpha, dropout and **target modules** are the other adapter settings; target modules are the layer names the adapter is attached to.
- **QLoRA**: LoRA on a base model that is stored in 4 bits to save memory. The 4-bit base stays frozen; the adapter trains in 16-bit floating point (bf16).
- **NF4 (4-bit NormalFloat)**: the 4-bit number format used for QLoRA. **Double quantization** also compresses the small scaling numbers, which saves a little more memory.
- **VRAM**: memory on the graphics card (GPU). This PC's RTX 3060 has 12 GB.
- **Gradient checkpointing**: a memory-saving trick that does not keep every in-between training value, and works them out again during the backward pass. It trades speed for memory.
- **Optimizer**: the part that updates the trainable weights from the error (loss). AdamW keeps two extra numbers per trainable weight; with a small adapter that is only about 170 MB.
- **Gradient accumulation**: running several small batches before one optimizer step. Batch 1 with accumulation 8 has the same effect as a batch of 8, with the memory of a batch of 1.
- **Step (training step)**: one optimizer update. **Sequence length / context** is how many tokens of text the model sees at once.
- **Checkpoint (real training)**: one saved file with the adapter, the optimizer state, the scheduler state and the step, so a run can stop and pick up later. Here it is one `.pt` file of about 0.3 GB.
- **Merge (adapter merge)**: adding the trained adapter into the bf16 base weights to make one ordinary model folder. Merging into a 4-bit base is not done (it adds rounding error).
- **Convert (HF to GGUF)**: turning a merged safetensors folder into a GGUF file with llama.cpp's `convert_hf_to_gguf.py`.
- **Quantize**: making a GGUF file smaller by storing weights at lower precision, for example Q4_K_M (about 4.85 bits per weight). `llama-quantize.exe` does this and needs a 16-bit input.
- **Race / hard kill**: a race is two programs checking the same signal at the same moment; a hard kill on Windows (`TerminateProcess`) ends a program at once with no chance to save.

## What the website gives the trainer now

The 07 Fine-tuner tab ([[Fine-tuner and Benchmarks]]) runs a **dry run** by default and has a **local trainer** path that is not set up: `local_trainer_command` in `config\finetune.json` is `null`. When it is set, `scripts\finetune_worker.py` starts that command once for each session and fills in the placeholders:

`{model}` (the `.gguf` file the owner picked), `{dataset}`, `{context}`, `{rank}`, `{lr}`, `{batch}`, `{grad_accum}`, `{steps}`, `{step}`, `{checkpoint_every}`, `{checkpoint_dir}`, `{resume_checkpoint}`, `{run_dir}`, `{ram_pct}`.

The worker reads the last 500 lines of the trainer log after the process ends and looks for `step=N` and `loss=X`. It lists checkpoint files in the run's checkpoint folder and treats the last file in name order as `{resume_checkpoint}`. It does not read the log while the trainer runs, so live progress on the page needs the trainer to write `progress.json` itself. On pause or stop it writes `control.json` and, today, ends the trainer process at once.

## The five answers

### 1. Can we fine-tune a GGUF file in place?

No, not with our own trainer. GGUF is an inference format: the weights are packed at a quant type for llama.cpp to run. Standard training programs (PyTorch, Transformers, PEFT) train safetensors weights. Transformers can load a GGUF, but it expands it to 32-bit floats first (about 18.6 GB for this model), which does not fit 12 GB and is not "in place". Unsloth added a packed-GGUF LoRA path in 2026 (the GGUF stays frozen and a LoRA adapter trains on top through Triton kernels), and Unsloth Desktop is installed on E:, but that is Unsloth's stack, not a trainer we write.

What this PC has: only GGUF files in `models\` (`Qwen3.5-4B-Q4_K_M.gguf` 3,032,091,584 B, plus mmproj and MTP files and other models). No Qwen3.5-4B safetensors exist on E: or F:, and `E:\BubbaAIv2` does not exist on this PC. The base weights to download are `Qwen/Qwen3.5-4B` (two shards, 9,319,828,096 B = 9.32 GB, Apache-2.0). Load the text-only head `Qwen3_5ForCausalLM` so the vision tower is not loaded into VRAM.

### 2. LoRA or QLoRA on 12 GB?

**QLoRA is the recommended default.** A measured 12 GB run of Qwen3.5-4B (RTX 3080 Ti, 4-bit NF4 base, double quantization, bf16 compute, LoRA rank 16 with alpha 32, gradient checkpointing, batch 1 x accumulation 16, 512-token sequence) peaked at **6.70 GB VRAM** (7.35 GB reserved) and took **3.0 s per step** (93 steps in 279 s). On a 3060 expect about 8 to 10 GB at 4,096 tokens (estimate) and roughly 8 to 10 s per step at 512 tokens (estimate; the 3060 has about one third of the 3080 Ti compute). Start at 2,048 tokens and test 4,096.

bf16 LoRA (16-bit base) is the method Unsloth prefers for Qwen3.5 quality. It needs about 10 GB as a minimum; a 24 GB card peaked at 13.0 GB with about 1,700-token prompts. On 12 GB it does not fit at the website's 4k minimum; keep it as an optional short-context mode (512 to 1,024 tokens). Full fine-tuning needs about 56 GB (weights, gradients and optimizer), so it is out.

Unsloth warns that QLoRA loses more quality on Qwen3.5 than on other models. The measured 12 GB QLoRA run still produced a working adapter. Settings to use: LoRA rank 16, alpha 32, dropout 0.05, target modules `q_proj k_proj v_proj o_proj` (full-attention layers), `gate_proj up_proj down_proj` (MLP), `in_proj_qkv in_proj_z in_proj_a in_proj_b out_proj` (linear-attention layers), learning rate 0.0002, batch 1, gradient accumulation 8, AdamW fp32, gradient checkpointing on, attention `sdpa`. Do not install `causal-conv1d` or `fla`; the reference layers in Transformers work and the optional kernels failed to build in the measured run.

### 3. Windows and Python 3.15

System Python is 3.15.2. On paper the stack works: PyTorch 2.16.0 (2026-12-17) has `cp315` Windows CUDA 13.2 wheels, bitsandbytes 0.51.0 (2026-12-11) has a Windows wheel (44.3 MB), triton-windows 3.9 lists Python 3.15, and transformers needs PyYAML 6.0.4+ (which has a 3.15 wheel). But bitsandbytes lists **Windows 11** and Server 2022+ as supported, not Windows 10, and Unsloth needs Python 3.11 to 3.13.

**Fallback that already exists:** `E:\venvs\bubba` (Python 3.12.10) already has torch 2.11.0+cu128, transformers 5.27.1, safetensors 0.8.0, tokenizers, pyarrow and numpy. It needs only `peft` (0.22.0) and `bitsandbytes` (0.51.0). The website stays on Python 3.15; the trainer runs in the 3.12 venv, and `local_trainer_command` names that interpreter. Do not install `datasets`, `accelerate` or `trl`: the trainer reads the dataset with the site's own loader and runs a plain PyTorch loop.

Cache folders (Hugging Face, pip, torch, triton) stay on E: or F:, for example `E:\Bubba\training\cache\`. Set `HF_HOME`, `HF_HUB_CACHE`, `PIP_CACHE_DIR`, `TORCH_HOME` and `TRITON_CACHE_DIR` there, and the trainer sets the same variables inside its own process. Flash Attention is not needed (PyTorch SDPA is the fallback).

### 4. From the checkpoint to a model the site can chat with

1. **Merge** the adapter into the bf16 base on CPU (about 19 GB RAM of the 32 GB this PC has) with PEFT `merge_and_unload`.
2. **Convert** the merged folder to GGUF with llama.cpp `convert_hf_to_gguf.py --outtype bf16 --no-mtp` (plus `--mmproj` and `--mtp` for the vision and MTP files). The project's `tools\llama.cpp\b13435` has binaries only, so the converter scripts for that llama.cpp tag must be copied into `E:\Bubba\training\llama.cpp\`.
3. **Quantize** with `tools\llama.cpp\b13435\llama-quantize.exe merged-BF16.gguf out-Q4_K_M.gguf Q4_K_M` (about 3.03 GB, the same size as the current 4B file). Keep the same tensor flags as the current served file. The input must be 16-bit; re-quantizing a quant is not allowed. Quantize the MTP head (Q4_0) and mmproj (Q8_0) too.
4. **Test** with `llama-cli.exe` and `llama-bench.exe` on the 3060 before the site sees the file.
5. **Update the model list:** copy the new GGUF files into `models\` (new names; never overwrite the base), add a model entry (for example `bubba-4b-ft`) in `scripts\phase3_slot_config.py` and its ID to `chat_models` in `config\website.json`, then run `python -B scripts\phase3_slot_config.py` to regenerate and validate `config\llama-swap.yaml`. The Fine-tuner scans `models\` by itself; the Benchmarks tab reads model IDs from llama-swap. Tests pin the 7-model fleet, so the config, paths and smoke suites need the new expected numbers in the same pass.

Another way is to keep the base GGUF and convert just the adapter with `convert_lora_to_gguf.py` (adapter 42 to 85 MB) and run `llama-server --lora`. llama-swap's generator has no `--lora` option now, so the merged route is the one for the site.

### 5. Nightly runs, checkpoints and pause/stop

Each night is one run or one session of a run. The trainer saves `checkpoint_s<session>_<step>.pt` in `{checkpoint_dir}` every `{checkpoint_every}` steps and on pause/stop: adapter, optimizer, scheduler, step, RNG state and session, about 0.3 GB. It names the file so the website's regex finds the step and the worker picks the last one as `{resume_checkpoint}`. Old checkpoints beyond 2 or 3 are removed after the new one is safely written. In the evening the owner unloads llama-swap models so the 12 GB card is free, starts the run, and lets it run to the target steps or presses Stop. The next evening **Resume** starts a new session on the same run folder and the trainer continues from the saved step. If the trainer exits 0 on its own after a stop, the worker today marks the run completed at the target step, so the stop must go through `control.json`.

**Pause and stop need a save hook.** On Windows `proc.terminate()` is a hard kill. The trainer must check `{run_dir}\control.json` at the end of each step, save its checkpoint, write `progress.json` and exit. The worker's `run_local` must give it a short grace time (for example 30 s) to do that before it terminates, and must not force the step to the target on exit 0. Both are small edits planned in step 6 of the build plan. Without the worker edit a pause loses up to 20 steps (the default interval) and the page does not move until the run ends. The trainer also writes `progress.json` every step (the worker only reads the log at the end), prints `step=N loss=X`, checks free VRAM before loading (and fails with a plain message if a model holds the card), and never edits `run.json`.

## The exact `local_trainer_command`

In `config\finetune.json` (list form, forward slashes):

```json
"local_trainer_command": [
  "E:/venvs/bubba/Scripts/python.exe", "-B", "E:/Bubba/scripts/bubba_trainer.py",
  "--base", "E:/Bubba/training/base/Qwen3.5-4B",
  "--site-model", "{model}", "--dataset", "{dataset}", "--context", "{context}",
  "--rank", "{rank}", "--lr", "{lr}", "--batch", "{batch}", "--grad-accum", "{grad_accum}",
  "--steps", "{steps}", "--step", "{step}", "--checkpoint-every", "{checkpoint_every}",
  "--checkpoint-dir", "{checkpoint_dir}", "--resume", "{resume_checkpoint}",
  "--run-dir", "{run_dir}", "--ram-pct", "{ram_pct}"
]
```

`{resume_checkpoint}` is an empty string on a fresh run, so `--resume ""` means fresh. The site passes a `.gguf` as `{model}`; the trainer logs it and trains from `--base`.

## Build plan at a glance

| Step | Work | Size / time |
| --- | --- | --- |
| 1 | Folders and cache variables on E: | none |
| 2 | `pip install peft==0.22.0 bitsandbytes==0.51.0` in `E:\venvs\bubba`; import and CUDA check | 45 MB; this is the first Windows 10 gate |
| 3 | Download `Qwen/Qwen3.5-4B` safetensors into `E:\Bubba\training\base\Qwen3.5-4B` | 9.32 GB; 10 to 30 min |
| 4 | Smoke run on the 3060: 2 steps at 512, 2048 and 4096; measure VRAM and s/step | about 10 min |
| 5 | Write `scripts\bubba_trainer.py` (own loop, progress, control hook, `.pt` checkpoints, resume, export adapter) | 1 pass |
| 6 | Patch `run_local` in `scripts\finetune_worker.py`; set `local_trainer_command`; prove dry run 68/68 and a live pause/resume | 1 pass |
| 7 | Write `scripts\export_finetune_model.py` (merge, convert, quantize, copy to `models\`) | 10 to 30 min CPU; about 22 GB temp disk |
| 8 | Add the model ID to the generator and `config\website.json`; regenerate; update pinned suites; benchmark | 1 pass |
| 9 | Docs, backup, commit | 1 pass |

Rough download: **9.4 GB** with the existing 3.12 venv (9.32 GB base + 45 MB packages), about 12 GB with a fresh Python 3.15 stack.

## What could not be checked

Nothing was installed or run in this pass. The 3060 VRAM and speed numbers are estimates from the measured 3080 Ti run. `E:\BubbaAIv2` is not on this PC. Bitsandbytes on Windows 10 is not in the official support table, so step 2 and the step-4 smoke run are the first checks.

## Links

- [[Fine-tuner and Benchmarks]]
- [[Trainer Website]]
- [[Main Brain - Bubba 4B]]
- [[Benchmarks]]
- [[Start Here]]
- [[Index]]
- [[Words List]]

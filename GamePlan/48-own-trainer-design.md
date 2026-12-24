# 48 - Own trainer design for the website Fine-tuner

Date: 2026-12-24. Owner request: "we might need to make our own trainer for the website." This is research and design only. Nothing was installed, downloaded, loaded or trained; no GPU job was run; no project source file was changed. Pre-edit backup: `python -B scripts\backup.py --label "own trainer design note before edits"` -> `backups\slot4\2026-12-24` (206 files / 4,775,190 bytes, RESULT: PASS; that slot was later reused by the 5-slot backup rotation, so this copy was rotated away and kept as history). Vault note: `vault\60 Website\Own Trainer Design.md`.

## Answers in one page

| Question | Answer |
| --- | --- |
| Can a trainer fine-tune a GGUF file in place? | No, not with a standard trainer and not in place. GGUF is an inference format. Transformers can load a GGUF but expands it to 32-bit floats, so it is not trained as a GGUF and is far too big for this card. Unsloth added a packed-GGUF LoRA path in 2026 (keeps the GGUF frozen, trains a LoRA adapter through Triton kernels), and Unsloth Desktop is already installed on E:, but that is Unsloth's stack, not our own trainer. Our own trainer needs the Hugging Face safetensors base. |
| What base weights do we have here? | Only the GGUF files in `models\`. `Qwen3.5-4B-Q4_K_M.gguf` is 3,032,091,584 bytes. No Qwen3.5-4B safetensors exist on E: or F:, and `E:\BubbaAIv2` does not exist on this PC. |
| Recommended method for the RTX 3060 12 GB | QLoRA: 4-bit NF4 base with double quantization, bf16 compute, LoRA rank 16 on 12 target modules, gradient checkpointing, batch 1 x gradient accumulation 8, AdamW fp32, sequence 2048 first then 4096, bf16 LoRA only as an optional short-context mode. |
| Windows and Python 3.15 | Python 3.15 works on paper (torch 2.16 has cp315 Windows CUDA wheels, bitsandbytes 0.51.0 has a Windows wheel, triton-windows 3.9 lists 3.15), but the packages are new and bitsandbytes lists Windows 11, not Windows 10. The safer fallback already exists: `E:\venvs\bubba` (Python 3.12.10) already has torch 2.11.0+cu128, transformers 5.27.1, safetensors, pyarrow, tokenizers and numpy; it only needs `peft` and `bitsandbytes`. |
| Checkpoint to chat model | Merge the adapter into the bf16 base on CPU (PEFT `merge_and_unload`), convert with llama.cpp `convert_hf_to_gguf.py` (`--no-mtp`, `--mtp`, `--mmproj` as separate files), quantize with `llama-quantize.exe` to Q4_K_M, copy to `models\`, add a model entry in `scripts\phase3_slot_config.py` and `config\website.json`, regenerate `config\llama-swap.yaml`. |
| Pause and stop | The trainer must poll `{run_dir}\control.json` at each step, save a checkpoint, and exit. The current worker calls `proc.terminate()` at once (on Windows that is a hard kill), so `scripts\finetune_worker.py` needs a short grace wait in `run_local` before it terminates; without that change only the interval checkpoints protect the run. |
| Main blocker to check first | Install `peft` and `bitsandbytes` in `E:\venvs\bubba` and run one QLoRA step on the 3060 under 12 GB on this Windows 10 PC. Official bitsandbytes support starts at Windows 11. |
| Rough download | 9.4 GB with the existing Python 3.12 venv (Qwen3.5-4B base 9.32 GB + `bitsandbytes` 44 MB + `peft`); about 12 GB if a fresh Python 3.15 stack is installed (adds the CUDA torch wheel and its NVIDIA runtime packages). |

## What the fine-tuner already gives the trainer

Read from `scripts\finetune_service.py`, `scripts\finetune_worker.py` and `config\finetune.json`:

- `local_trainer_command` in `config\finetune.json` is `null` now. It accepts a list of arguments or one command line. Each part goes through Python `str.format`, so the placeholders are `{model}`, `{dataset}`, `{context}`, `{rank}`, `{lr}`, `{batch}`, `{grad_accum}`, `{steps}`, `{step}`, `{checkpoint_every}`, `{checkpoint_dir}`, `{resume_checkpoint}`, `{run_dir}`, `{ram_pct}`.
- `run_local` in `scripts\finetune_worker.py` starts the command with `cwd` set to the run folder and stdout+stderr to `trainer-session-<N>.log`. While it runs, the worker checks `control.json` every 0.1 s. On pause or stop it names the state, calls `proc.terminate()`, waits 10 s, then kills. After the process ends it reads the last 500 log lines for `step=N` and `loss=X`, lists checkpoint files, and writes `progress.json`.
- `model` is always a `.gguf` path (the service rejects any other base model). The trainer cannot train that file; it needs the matching safetensors folder, passed as its own flag.
- `resume_checkpoint` is the last file in the checkpoint folder, sorted by name, or an empty string on a fresh run.
- `list_checkpoints` (worker) and `_checkpoint_list` (service) list files only, with suffixes `.json`, `.txt`, `.bin`, `.gguf`, `.safetensors`, `.pt`. A step number is read with the regex `_(\d{5})(?:_\d+)?\.`. A checkpoint folder (directory) is ignored.
- Progress: the worker does not read the trainer log until the trainer exits, so live progress on the site only updates if the trainer writes `{run_dir}\progress.json` itself each step (atomic write, same keys as the dry run).
- Completion: when the trainer exits 0 the worker sets `step = max(step, target)`, so a trainer that exits 0 early is recorded as completed at the target step. A controlled stop must go through `control.json` (pause or stop), not a zero exit.
- The local engine checks only that a GPU reading exists. It does not check that the GPU is free. llama-swap can hold a model at the same time; the trainer must check free VRAM and stop with a clear error if it is short.

## 1. Can a trainer fine-tune a GGUF file in place?

Facts:

- GGUF is a single-file inference format for ggml and llama.cpp: tensors at a quant type plus metadata and tokenizer. It is a deployment format, not a training format ([llama.cpp models.md](https://github.com/ggml-org/llama.cpp/blob/master/docs/models.md), [Hugging Face GGUF docs](https://huggingface.co/docs/hub/main/en/gguf)).
- Standard trainers (PyTorch, Transformers, PEFT, TRL, bitsandbytes, Unsloth's normal path, Axolotl) train Hugging Face checkpoints in safetensors. Quantized weights cannot take gradients, so QLoRA freezes the 4-bit base and trains a small adapter on top ([Transformers: fine-tune a quantized model](https://huggingface.co/docs/transformers/en/quantization/finetune)).
- Transformers can now load a GGUF (`from_pretrained(..., gguf_file=...)`) for inference checks and even for fine-tuning, but the checkpoint is dequantized to fp32 first ([Transformers GGUF docs](https://huggingface.co/docs/transformers/gguf)). That is not in place, and fp32 (about 18.6 GB for 4.66B parameters) does not fit 12 GB.
- Unsloth now has a packed-GGUF LoRA path: the base stays packed and frozen, the LoRA adapter trains through dequantize-on-use Triton kernels, and the export is a GGUF LoRA adapter or a merged GGUF ([Unsloth: train GGUFs](https://unsloth.ai/docs/get-started/fine-tuning-llms-guide/gguf-training)). That is a real 2026 option, but it is Unsloth's runtime (Triton kernels, Python 3.11 to 3.13), not a trainer we write.
- llama.cpp itself has no fine-tune command for a GGUF model. `llama-quantize.exe`, `llama-imatrix.exe` and the other binaries in `tools\llama.cpp\b13435` only convert, quantize or run models.

What this PC has (checked 2026-12-24):

- `models\`: `Qwen3.5-4B-Q4_K_M.gguf` (3,032,091,584 B), `mmproj-Qwen3.5-4B-Q8_0.gguf` (366,894,560 B), `mtp-Qwen3.5-4B-Q4_0.gguf` (436,417,984 B), `Qwen3.5-2B-Q4_K_M.gguf`, `Qwen3.5-0.8B-Q4_K_M.gguf`, `Ornith-1.5-9B-Q4_K_M.gguf`, `Qwen3-Embedding-0.6B-Q8_0.gguf`, `qwen3-reranker-0.6b-q8_0.gguf`. All GGUF.
- `E:\BubbaAIv2` does not exist on this PC. A search for `*.safetensors` under `E:\Bubba` and `E:\BubbaAIv2` found none. A search of E: to depth 6 found only a 41-shard donor checkpoint under `E:\donors\cache\nex\` (not Qwen3.5-4B).
- System Python 3.15.2: no `torch`, `transformers`, `peft`, `datasets`, `numpy`, `accelerate`, `safetensors`, `gguf`, `sentencepiece`, `bitsandbytes`, `triton` or `huggingface_hub` (importlib check).
- `E:\venvs\bubba` (Python 3.12.10): `torch` 2.11.0+cu128, `transformers` 5.27.1, `safetensors` 0.8.0, `tokenizers` 0.23.3, `pyarrow` 26.0.1, `numpy` 2.5.5, `huggingface_hub` 2.7.0. No `peft`, `datasets`, `bitsandbytes`, `triton`, `accelerate`, `unsloth`, `trl`, `gguf`.
- `E:\Unsloth Desktop app\Unsloth\studio` exists (Unsloth Desktop, with `bin\unsloth.exe` and bundled venvs); the old `E:\bubba-1_785b-256k-non-moe_qlora_TinyStories_2026-12-07-02-12-26.yaml` is a QLoRA training config from earlier work. Nothing was run.
- GPU: NVIDIA GeForce RTX 3060, 12288 MiB, driver 621.40. System RAM 31.94 GB. Free space: E: 1.6 TB, F: 182 GB. Machine OS: Windows 10.

The base model on Hugging Face is `Qwen/Qwen3.5-4B` (instruction-tuned, the same family as the GGUF we serve; Apache-2.0, fine-tuned from `Qwen/Qwen3.5-4B-Base`). Its files: `model.safetensors-00001-of-00002.safetensors` 5,329,398,688 B and `model.safetensors-00002-of-00002.safetensors` 3,990,429,408 B, total **9,319,828,096 B (9.32 GB)**, BF16, 4,659,865,248 parameters; `Qwen/Qwen3.5-4B-Base` has the same two sizes ([Qwen3.5-4B API](https://huggingface.co/api/models/Qwen/Qwen3.5-4B?blobs=true), [Qwen3.5-4B-Base](https://huggingface.co/Qwen/Qwen3.5-4B-Base)). The model is a vision-language wrapper (`Qwen3_5ForConditionalGeneration`, 3 Gated DeltaNet layers per 1 full-attention layer); for text-only training load the text-only head `Qwen3_5ForCausalLM`, or the vision tower sits in VRAM for nothing (measured tutorial, and [Transformers Qwen3.5 docs](https://huggingface.co/docs/transformers/main/model_doc/qwen3_5)).

Answer: not in place, and not from the GGUF with our own trainer. Download the Qwen3.5-4B safetensors base (9.32 GB) once into `E:\Bubba\training\base\Qwen3.5-4B`. If the owner accepts Unsloth's stack, Unsloth Desktop's packed-GGUF LoRA path could train from the existing Q4_K_M file (its docs show Qwen3.5-4B Q4_K_M peak 9.29 GB unoptimized and 4.36 GB with packed weights on an A100); that is a separate route to test later, not part of this design.

## 2. Which method fits 12 GB for a 4B model

| Method | Base weight memory | Total training memory (12 GB card) | Fits at 4k context? |
| --- | --- | --- | --- |
| Full fine-tune | bf16 9.3 GB | weights 9.3 + gradients 9.3 + Adam fp32 states about 37 GB = about 56 GB | No |
| bf16 LoRA (16-bit base) | about 8 to 9.3 GB | Unsloth lists 10 GB minimum for Qwen3.5-4B bf16 LoRA; a measured RTX 3090 run peaked at 13.0 GB with about 1,700-token prompts | No at 4k; tight at 512 to 1024 |
| QLoRA (4-bit NF4 base) | about 2.5 GB | measured 6.70 GB peak (7.35 GB reserved) at sequence 512 on a 12 GB Ampere card (RTX 3080 Ti) | Yes; estimate 8 to 10 GB at 4k |

Sources: [Unsloth Qwen3.5 fine-tune](https://unsloth.ai/docs/models/qwen3.5/fine-tune) (bf16 LoRA VRAM: 0.8B 3 GB, 2B 5 GB, 4B 10 GB; and "It is not recommended to do QLoRA (4-bit) training on the Qwen3.5 models, no matter MoE or dense, due to higher than normal quantization differences"), [aiml.training Qwen3.5-4B on one 12 GB GPU](https://aiml.training/docs/tutorials/lora-fine-tuning-qwen3.5-4b) (measured QLoRA run, numbers above), [homebrewserver.club Qwen3.5-4B on a 3090](http://homebrewserver.club/fine-tune-qwen3-5-lora.html) (bf16 LoRA, 13.0 GB peak, 8.1 s/step at batch 1), [Hugging Face 4-bit and QLoRA](https://huggingface.co/blog/4bit-transformers-bitsandbytes), [bitsandbytes 0.51.0 platform table](https://pypi.org/project/bitsandbytes/0.51.0).

**Recommended method: QLoRA** (4-bit base, LoRA adapters in bf16):

- Base: `Qwen3_5ForCausalLM` (text-only head), `BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=torch.bfloat16, bnb_4bit_use_double_quant=True)`, `attn_implementation="sdpa"`. No flash-attn, no `causal-conv1d`, no `fla` (the measured run used PyTorch SDPA and the reference GatedDeltaNet code in Transformers; those kernels also failed to build in that run).
- LoRA: rank 16 (site default; matches the website), alpha 32, dropout 0.05, bias none, `TaskType.CAUSAL_LM`. Target modules (12): `q_proj k_proj v_proj o_proj` (full-attention layers only), `gate_proj up_proj down_proj` (all MLP), `in_proj_qkv in_proj_z in_proj_a in_proj_b out_proj` (Gated DeltaNet layers). This gives about 21.2M trainable parameters (0.45% of the model). Do not rely on PEFT's automatic target list: PEFT has no default mapping for `qwen3_5_text`, so the list must be explicit ([Soup issue 502](https://github.com/MakazhanAlpamys/Soup/issues/502), [TuFT LoRA targets](https://agentscope-ai.github.io/TuFT/en/latest/user-guide/lora-target-modules.html)).
- Gradient checkpointing: on, plus `model.enable_input_require_grads()`; `use_cache = False`.
- Optimizer: AdamW fp32 (`adamw_torch`). With 21.2M trainable parameters the two optimizer states are only about 170 MB, so an 8-bit optimizer buys little; `paged_adamw_8bit` is the option if spikes appear. Learning rate 2e-4 with warmup and linear or cosine decay; the site defaults (rank 24, lr 0.00015 at 4 GB file size) are safe but rank 16 / lr 2e-4 matches the measured run.
- Batch: per-device batch 1, gradient accumulation 8 (site default; 16 is also fine). Effective batch 8.
- Sequence length: start at 2048, then 4096. The website's minimum context is 4,096 tokens, so the trainer should use `--context` up to 4096 and keep a `--max-seq` safety cap. At 4k the logits tensor alone is 4096 x 248,320 x 2 B = 2.03 GB (the vocabulary is 248,320); at 512 it is 0.25 GB. 4k has not been measured on 12 GB; 2048 is the safe first test.
- Expected VRAM and time: measured 6.70 GB and 3.0 s/step (93 steps in 279 s, 1,367 tok/s) at 512 tokens on an RTX 3080 Ti 12 GB. The RTX 3060 has roughly one third of that card's bf16 compute, so estimate 8 to 10 s/step at 512, 20 to 30 s/step at 2048 and 35 to 50 s/step at 4096; estimate 8 to 10 GB at 4096. These 3060 numbers are estimates, not measurements; the first smoke run must measure them.

Why not bf16 LoRA as the default: Unsloth advises against QLoRA for Qwen3.5 because this family loses more quality at 4 bits. The measured 12 GB run still used QLoRA and got a working adapter, and bf16 LoRA does not fit at the website's 4k minimum on 12 GB (10 GB listing is a minimum; a 24 GB card peaked at 13 GB with 1,700-token prompts). Keep bf16 LoRA as an option (`--method lora`) for short sequences (512 to 1024) when quality matters more than context; add it only after the QLoRA path works.

## 3. Windows and Python 3.15

Facts found (December 2026):

| Package | Windows and Python 3.15 status | Source |
| --- | --- | --- |
| PyTorch | 2.16.0 (2026-12-17) supports Python 3.11 to 3.15; Windows CUDA wheel `torch-2.16.0+cu132-cp315-cp315-win_amd64.whl` exists; PyPI Windows wheel is CPU only, the CUDA wheel comes from `https://download.pytorch.org/whl/cu132`. PyPI wheel is 132 MB; CUDA wheel has NVIDIA runtime packages as dependencies. | [PyTorch 2.16 release](https://github.com/pytorch/pytorch/releases/tag/v2.16.0), [PyTorch compatibility matrix](https://github.com/pytorch/pytorch/blob/main/RELEASE.md), [cu132 index](https://download.pytorch.org/whl/cu132/torch) |
| transformers | Pure Python; works on 3.15 once PyYAML 6.0.4+ and tokenizers wheels exist (both have cp315 wheels per a tested table). Already installed at 5.27.1 in the 3.12 venv. | [Python 3.15 package test table](https://nilaykabariya.blog/tested/python-3-15-windows-packages-tested) |
| peft | Pure Python, 0.22.0 (2026-11-19) for transformers 5.x; Transformers 5.24+ requires peft >= 0.22.0 for its adapter integration. | [PEFT 0.22.0](https://github.com/huggingface/peft/releases/tag/v0.22.0), [Transformers PEFT integration](https://huggingface.co/docs/transformers/peft) |
| bitsandbytes | 0.51.0 (2026-12-11), wheel `bitsandbytes-0.51.0-py3-none-win_amd64.whl` (44.3 MB), Python 3.10+, PyTorch 2.6+. Platform table lists "Windows 11 / Windows Server 2022+" for QLoRA 4-bit and 8-bit optimizers; Windows 10 is not listed. | [bitsandbytes 0.51.0](https://pypi.org/project/bitsandbytes/0.51.0) |
| triton | Official Triton has no Windows wheel. `triton-windows` 3.9.0.post30 is on PyPI, `Python >=3.11,<3.16`, classifiers include 3.15, and "Triton 3.9 is only guaranteed to work with PyTorch 2.15". Not needed by this design. | [triton-windows PyPI](https://pypi.org/project/triton-windows), [release post30](https://github.com/triton-lang/triton-windows/releases/tag/v3.9.0-windows.post30) |
| flash-attn | Official wheel is Linux-first; source may build on Windows but is not well tested. PyTorch publishes libtorch-stable Flash Attention 3 wheels for Windows (Python >= 3.10, torch >= 2.9); one community repo ships a cp314 Windows wheel only. Not needed: PyTorch SDPA is the fallback and works for LoRA. | [flash-attn PyPI](https://pypi.org/project/flash-attn), [FA3 wheels](https://dev-discuss.pytorch.org/t/flash-attention-3-wheels/3322) |
| unsloth | Windows 10/11 supported without WSL, but requires Python 3.11 up to (not including) 3.14, plus triton and bitsandbytes. Cannot run on system Python 3.15. | [Unsloth requirements](https://unsloth.ai/docs/get-started/fine-tuning-for-beginners/unsloth-requirements) |
| causal-conv1d / fla | Optional fast kernels for the Gated DeltaNet layers; without them Transformers falls back to slower, more memory-hungry PyTorch ops. The measured 12 GB run deliberately skipped them. | [Transformers Qwen3.5 docs](https://huggingface.co/docs/transformers/main/model_doc/qwen3_5) |

Decision: **do not build on system Python 3.15.** The website keeps running on system Python 3.15 (standard library only). The trainer runs in a separate virtual environment on the same machine, and `local_trainer_command` names that interpreter. Use the existing `E:\venvs\bubba` (Python 3.12.10, already has torch 2.11.0+cu128 and transformers 5.27.1). Add only `peft` (0.22.0) and `bitsandbytes` (0.51.0). If a cleaner pinned stack is wanted, the measured tutorial stack is torch 2.13.0+cu130, transformers 5.19.0, peft 0.21.2, bitsandbytes 0.50.2; the installed newer versions are in the same line. Fallback order if bitsandbytes fails on Windows 10: (1) bf16 LoRA at sequence 512 to 1024 (no bitsandbytes), (2) a fresh Python 3.12 venv with pinned versions from the measured run, (3) Unsloth Desktop's packed-GGUF path on its own environment, (4) Linux or WSL is not an option here (WSL is broken on this PC).

Do not install `datasets`, `accelerate` or `trl`: the trainer can read the site's dataset with the site's own `load_dataset_text()` (import from `scripts\finetune_service.py`) and run a plain PyTorch loop. That removes three dependencies that would need cp315 wheels or add API churn.

Cache locations: all caches go on E: or F:, under `E:\Bubba\training\cache\` (or the chosen output drive). Set these before any `pip` or `hf` call:

```
set HF_HOME=E:\Bubba\training\cache\hf
set HF_HUB_CACHE=E:\Bubba\training\cache\hf\hub
set PIP_CACHE_DIR=E:\Bubba\training\cache\pip
set TORCH_HOME=E:\Bubba\training\cache\torch
set TRITON_CACHE_DIR=E:\Bubba\training\cache\triton
set XDG_CACHE_HOME=E:\Bubba\training\cache\xdg
```

The trainer sets the same variables inside the process before importing torch or transformers, so the website worker does not rely on shell settings.

## 4. From a fine-tuned checkpoint to a model the site can chat with

Tools: PEFT for merge, llama.cpp Python converters, `tools\llama.cpp\b13435\llama-quantize.exe` for quantization, then the project generator for the model list.

1. **Merge the adapter into the bf16 base (not the 4-bit one).** Load `E:\Bubba\training\base\Qwen3.5-4B` with `Qwen3_5ForCausalLM.from_pretrained(..., dtype=torch.bfloat16, device_map="cpu")`, attach the adapter with `PeftModel.from_pretrained`, then `merged = model.merge_and_unload(safe_merge=True)`, save with `save_pretrained` to `E:\Bubba\training\merged\<name>`, and save the tokenizer. Memory: about 9.3 GB for the base plus 9.3 GB for the merged copy on 32 GB RAM. Merging into a 4-bit or 8-bit base adds rounding error; do not do it ([merge and convert notes](https://hubdatai.com/posts/convert-a-fine-tuned-hugging-face-model-to-gguf-merge-lora-quantize-and-check-quality)). A faster, smaller alternative is `convert_lora_to_gguf.py --base <base> --outtype f16 --outfile adapter.gguf <adapter>` and `llama-server --lora adapter.gguf`, which keeps the base GGUF untouched (42 to 85 MB adapter); but the current llama-swap generator has no `--lora` option, so the merged route is the one for the website.

2. **Convert to GGUF in 16-bit.** The project's `tools\llama.cpp\b13435` holds release binaries only (no `convert_hf_to_gguf.py`). Copy the converter scripts for the matching llama.cpp tag (b13435) from the llama.cpp repository into `E:\Bubba\training\llama.cpp\`, with the `gguf-py` package on the path. The converter needs Python with torch, numpy, safetensors, transformers and gguf; the 3.12 venv has the first four. Commands for Qwen3.5 follow the official ggml-org conversion script ([ggml-org convert.sh](https://github.com/ggml-org/convert/blob/master/models/qwen3.5-4b/convert.sh)):

```
python convert_hf_to_gguf.py E:\Bubba\training\merged\<name> --outtype bf16 --outfile E:\Bubba\training\gguf\<name>-BF16.gguf --no-mtp
python convert_hf_to_gguf.py E:\Bubba\training\merged\<name> --outtype bf16 --outfile E:\Bubba\training\gguf\mmproj-<name>-BF16.gguf --mmproj
python convert_hf_to_gguf.py E:\Bubba\training\merged\<name> --outtype bf16 --outfile E:\Bubba\training\gguf\mtp-<name>-BF16.gguf --mtp
```

   Limits: the converter is version-bound to the llama.cpp build; a wrong converter version gives missing or unknown tensors. Converting 9.3 GB of bf16 weights runs on CPU in about 10 to 20 minutes and needs about 9.4 GB for the BF16 GGUF. `--outtype bf16` keeps the source precision; do not use f16 on a bf16 base.

3. **Quantize with `llama-quantize.exe`.** Input must be a mostly 16-bit GGUF; a quantized file cannot be re-quantized. `llama-quantize` writes Q4_K_M at about 4.85 bits per weight; the published Q4_K_M for this model is 3.03 GB, the same size as our current `Qwen3.5-4B-Q4_K_M.gguf` ([llama.cpp quantize README](https://github.com/ggml-org/llama.cpp/blob/master/tools/quantize/README.md)).

```
tools\llama.cpp\b13435\llama-quantize.exe E:\Bubba\training\gguf\<name>-BF16.gguf E:\Bubba\training\gguf\<name>-Q4_K_M.gguf Q4_K_M
```

   The ggml-org script keeps sensitive tensors at q8_0 with `--pure --tensor-type ^output.weight=q8_0 --tensor-type attn_=q8_0 --tensor-type ssm_=q8_0`; match the flags used for the current served file so the new model behaves like the old one. Optional: `llama-imatrix.exe` with calibration text first for a better quant; `--imatrix` then. Quantizing 9.4 GB to 3 GB takes about 5 to 15 minutes on CPU. Quantize the MTP head separately (Q4_0) and the mmproj to Q8_0, or keep the existing MTP and mmproj files only if the text fine-tune did not change them (reconvert all three to be safe).

4. **Test the file before the site sees it.** `llama-cli.exe -m <name>-Q4_K_M.gguf -p "..."`: check the model loads on the 3060, answers in the tuned style, and does not break the chat template. `llama-bench.exe` gives a speed row to compare with the base.

5. **Update the model list.**
   - Copy the quantized files into `E:\Bubba\models\` with a new name (for example `Bubba-4B-FT-<tag>-Q4_K_M.gguf`, `mtp-Bubba-4B-FT-<tag>-Q4_0.gguf`, `mmproj-Bubba-4B-FT-<tag>-Q8_0.gguf`); never overwrite the base model.
   - `scripts\phase3_slot_config.py` hard-codes the model IDs (`bubba-4b`, `bubba-4b-256k`, `bubba-4b-coding`, `bubba-slot`, `bubba-slot-256k`, plus the two Ornith entries) and the model table (`load_drafter`, `MODEL_4B = bp.MODELS / bp.MODEL_4B_FILENAME`). Add a `bubba-4b-ft` YAML model block in `render()` that points at the new GGUF and can reuse the `sg.PORTS["model_4b"]` port like the other 4B variants, or add a proper entry if it needs its own port. Add the new ID to `valid_models` in `main()`.
   - Add the new ID to `chat_models` in `config\website.json` (the generator rejects unknown IDs).
   - Run `python -B scripts\phase3_slot_config.py` -> expects `config is valid: 7 model(s), 0 peer(s)` (becomes 8 with the new entry); it writes `config\llama-swap.yaml` after validating. Start llama-swap and check `/v1/models`.
   - The Fine-tuner already scans `models\*.gguf`, so the new file shows up there as a base for the next run; the Benchmarks tab reads IDs from llama-swap `/v1/models`, so the new ID appears for base-vs-fine-tuned comparison.
   - Risk: the test suites pin the 7-model fleet and the website `chat_models` list (`config` suite 79/79, `paths` suite 40/40, `smoke` 36/36); adding a served model means updating those expected numbers in the same pass. A separate model ID served only for tests, or a config flag, would avoid touching the fleet until the owner wants it.

## 5. Resumable nightly runs, checkpoints and the pause/stop save hook

**What the trainer saves.** In `{checkpoint_dir}` (the website puts it under the chosen output folder or the run folder):

- `checkpoint_s<session:02d>_<step:05d>.pt` every `{checkpoint_every}` steps and on pause/stop. Content: LoRA adapter state dict (fp32, about 85 MB), optimizer state (about 170 MB), scheduler state, step and session, RNG state, dataset position, adapter config, base path and a hash of base index. One file, about 0.3 GB, named to match the service regex and the worker's "last file sorted by name" rule. Write to a temp name then `os.replace`; delete older ones beyond a keep count (2 or 3) after the new one is written.
- At completion: `adapter_final\` (PEFT format: `adapter_model.safetensors` + `adapter_config.json` + tokenizer), which the export step uses.
- The trainer reads the resume point only from `--resume "{resume_checkpoint}"`: if the path is not empty and exists, load that `.pt` and continue at its step; if it is missing or unreadable, fail with exit code 1 and a clear message (never silently start over). The worker passes `{step}` from `progress.json`; on a fresh run `{step}` is 0.

**Nightly flow.** Evening: unload llama-swap models (the fine-tuner tab's Unload or stop llama-swap) so 12 GB is free; start the run on the website with the local engine, target steps for the night (example 120 steps at 4k is roughly 1.2 to 1.7 hours on a 3060, estimate). The run completes at target steps or the owner presses Stop/Pause. Morning: the run folder shows state `stopped`/`paused`/`completed`, step, loss and checkpoints. Next evening: Resume on the same run -> the service creates session N+1, the worker passes the last `.pt` as `{resume_checkpoint}`, the trainer restores and continues. Nothing is overwritten; each run has its own folder and run id.

**Pause and stop need a save hook.** On Windows, `proc.terminate()` in `subprocess` calls `TerminateProcess`, which ends the process with no signal and no cleanup. The current `run_local` does this as soon as it sees `control.json`. So a trainer that only catches signals or only writes on a clean exit cannot save at pause. Two things are needed:

1. **In the trainer (our code):** at the end of every optimizer step, check for `{run_dir}\control.json` (the same file the website writes). If it holds `pause` or `stop`: save the `.pt` checkpoint, write `progress.json` with state `paused` or `stopped`, step and total elapsed, then exit 0 within a few seconds. Also write `progress.json` every step (atomic) with `state: running`, `step`, `target_steps`, `percent`, `loss`, `elapsed_s`, `session`, `updated`, `message`, `last_checkpoint`; print `step=N loss=X` to stdout each step (the worker scans the log for those lines).
2. **In `scripts\finetune_worker.py` `run_local` (one small edit before real runs):** when `control.json` is seen, do not call `proc.terminate()` at once. Wait up to a grace time (for example 30 s, a config value `pause_grace_s`) for the trainer to exit on its own after saving; terminate and then kill only if it is still alive. On normal exit 0, keep the trainer's final step from `progress.json` instead of forcing `step = target` (or treat a stopped/paused progress state as the result), so an early controlled stop is not recorded as completed. Without this edit the trainer still works, but a pause loses up to `checkpoint_every` steps (20 by default) and the progress page does not move until the run ends.

**GPU guard.** Before loading the model the trainer checks free VRAM (torch `cuda.mem_get_info()` or nvidia-smi) and exits 1 with a plain message if free memory is below the needed estimate (about 7 GB for 4k QLoRA); the website marks the run `failed` with that message. This stops a run from colliding with a loaded llama-swap model.

**Other worker facts the trainer must respect:** `cwd` is the run folder, so every path in the command must be absolute; the service accepts only `.gguf` as `{model}`, so the trainer logs the site model and uses `--base` for the real weights (a later option is a `trainer_bases` map in `config\finetune.json` from GGUF file name to safetensors folder); `{ram_pct}` is ignored for a 4B model that fits VRAM (it only matters if layers are offloaded to RAM); the dataset comes from the site's loader as plain text blocks, so the trainer formats them with the model tokenizer's `apply_chat_template` (prompt masked, completion trained) or as plain-text completion blocks of `--context` tokens.

## 6. Build plan, sizes, times and risks

Ordered; sizes are downloads, times are estimates except where marked measured.

| Step | What | Size / time | Risk to watch |
| --- | --- | --- | --- |
| 1 | Prepare folders and caches on E: (`E:\Bubba\training\{base,merged,gguf,cache,llama.cpp}`), set the cache variables. | 0 B | Caches must stay on E:/F:; check with a pip download dry run. |
| 2 | In `E:\venvs\bubba`: `pip install peft==0.22.0 bitsandbytes==0.51.0` (no other package). Check `import peft, bitsandbytes; torch.cuda.is_available()`. | 45 MB | bitsandbytes on Windows 10 is not in the official support table; this is the first go/no-go gate. |
| 3 | Download `Qwen/Qwen3.5-4B` (2 safetensors shards + tokenizer/config) to `E:\Bubba\training\base\Qwen3.5-4B` with `E:\venvs\bubba\Scripts\hf.exe download Qwen/Qwen3.5-4B --local-dir ...`. Verify SHA-256 against the Hub. | 9.32 GB; 10 to 30 min on a normal connection | Disk space (1.6 TB free) and download resume; do not put it in `models\` (that folder is scanned as GGUF bases). |
| 4 | Smoke run: load the text-only head 4-bit NF4, attach LoRA r=16 on the 12 target modules, train 2 steps at 512 then 2 steps at 2048 and 4096 with batch 1 x accum 8 on the 3060 (llama-swap stopped). Measure peak VRAM and s/step. | ~10 min | OOM at 4k; Windows desktop VRAM use; reference GatedDeltaNet is slower without `fla`. If 4k OOMs, cap `--max-seq` at 2048 and say so in the UI. |
| 5 | Write `scripts\bubba_trainer.py`: CLI as in the command below; reuses `load_dataset_text`; own PyTorch loop; writes `progress.json` each step; polls `control.json`; saves `.pt` checkpoints; resume; VRAM guard; final adapter folder. | ~400 lines; 1 pass | Correct loss masking, step/session accounting, atomic checkpoint writes, resume restores optimizer and step. |
| 6 | Patch `scripts\finetune_worker.py` `run_local` (grace wait on control, final step from progress) and set `local_trainer_command` in `config\finetune.json`. Prove: dry run still 68/68; local engine 3-step run; pause saves a checkpoint; stop saves; resume continues from the saved step; site progress moves live. | 1 pass + test run | `step=max(step,target)` on exit 0; `resume_checkpoint` must be the `.pt` file, not a directory. |
| 7 | Write `scripts\export_finetune_model.py` (merge on CPU, copy converters, convert, quantize, copy to `models\`, prompt for the generator edits) and run it on the smoke adapter; test the GGUF with `llama-cli.exe` and compare with the base. | 10 to 30 min CPU; disk about 22 GB temp (merged 9.3 + BF16 9.4 + quant 3.0) | Converter version must match llama.cpp b13435; merged model differs from the base only in the adapter-targeted tensors; low-bit quant can round a small adapter away, so keep the adapter too. |
| 8 | Add the fine-tuned model ID to `scripts\phase3_slot_config.py` and `config\website.json`, regenerate `config\llama-swap.yaml`, update the suites that pin the 7-model fleet, run the site and a benchmark dry/real comparison. | 1 pass | Tests pinning model count and IDs; llama-swap port map. |
| 9 | Docs: vault note, report, README if needed, backup, commit. | 1 pass | Vault check 14/14 must stay passing. |

Storage summary: base download 9.32 GB + packages about 0.05 GB (existing venv) = about 9.4 GB; plus temporary export space about 22 GB; each night's checkpoints about 0.3 GB per kept checkpoint (2 to 3 kept = about 1 GB).

## Exact `local_trainer_command`

In `config\finetune.json` (list form, forward slashes, no quoting problems on Windows):

```json
"local_trainer_command": [
  "E:/venvs/bubba/Scripts/python.exe", "-B", "E:/Bubba/scripts/bubba_trainer.py",
  "--base", "E:/Bubba/training/base/Qwen3.5-4B",
  "--site-model", "{model}",
  "--dataset", "{dataset}",
  "--context", "{context}",
  "--rank", "{rank}",
  "--lr", "{lr}",
  "--batch", "{batch}",
  "--grad-accum", "{grad_accum}",
  "--steps", "{steps}",
  "--step", "{step}",
  "--checkpoint-every", "{checkpoint_every}",
  "--checkpoint-dir", "{checkpoint_dir}",
  "--resume", "{resume_checkpoint}",
  "--run-dir", "{run_dir}",
  "--ram-pct", "{ram_pct}"
]
```

Notes: `{resume_checkpoint}` is an empty string on a fresh run, so `--resume ""` must mean "start fresh". `--base` is a literal path set when the trainer is installed, not a placeholder. If the owner prefers a single string, the same arguments work; the worker keeps quoted paths whole and strips the quotes.

Trainer contract summary: exit 0 on completed, paused or stopped; exit 1 on error (with the reason on stderr and in `progress.json`); never touch `run.json`; write `progress.json` each step; save a `.pt` checkpoint every `{checkpoint_every}` steps and on pause/stop; accept `--resume`; check free VRAM first.

## Not done and what to check first

- Nothing was installed, downloaded, loaded or trained; no GPU job ran. All VRAM and speed numbers for the RTX 3060 are estimates; the only measured 12 GB number quoted is the RTX 3080 Ti QLoRA run from aiml.training (6.70 GB peak, 3.0 s/step at 512 tokens).
- `E:\BubbaAIv2` does not exist on this PC, so its `Start-TrainWebsite.cmd` list of packages could not be re-read here; it appears only in the task background.
- Unsloth Desktop is installed on E: but was not run; its packed-GGUF training path is documented on the web, not tested on this PC.
- The Windows 10 support of bitsandbytes 0.51.0 is not documented (the platform table starts at Windows 11). That is the main blocker to check first: step 2 and step 4 above.
- The project tree already had uncommitted edits in `scripts\benchmark_service.py`, `scripts\start_bubba.py`, `scripts\stop_bubba.py`, `scripts\website_service.py` and an untracked `scripts\launcher_check.py` before this design pass; they were not touched and are not part of this commit.

## Sources

- llama.cpp models and quantize docs: https://github.com/ggml-org/llama.cpp/blob/master/docs/models.md , https://github.com/ggml-org/llama.cpp/blob/master/tools/quantize/README.md , https://github.com/ggml-org/llama.cpp/blob/master/convert_hf_to_gguf.py , https://github.com/ggml-org/llama.cpp/blob/master/convert_lora_to_gguf.py , https://github.com/ggml-org/convert/blob/master/models/qwen3.5-4b/convert.sh
- Hugging Face: https://huggingface.co/docs/hub/main/en/gguf , https://huggingface.co/docs/transformers/gguf , https://huggingface.co/docs/transformers/en/quantization/finetune , https://huggingface.co/blog/4bit-transformers-bitsandbytes , https://huggingface.co/docs/transformers/main/model_doc/qwen3_5 , https://huggingface.co/Qwen/Qwen3.5-4B-Base , https://huggingface.co/api/models/Qwen/Qwen3.5-4B?blobs=true
- Unsloth: https://unsloth.ai/docs/models/qwen3.5/fine-tune , https://unsloth.ai/docs/get-started/fine-tuning-llms-guide/gguf-training , https://unsloth.ai/docs/get-started/fine-tuning-for-beginners/unsloth-requirements , https://docs.unsloth.ai/basics/finetuning-from-last-checkpoint
- PEFT and TRL: https://huggingface.co/docs/peft/en/package_reference/lora , https://github.com/huggingface/peft/releases/tag/v0.22.0 , https://huggingface.co/docs/transformers/peft , https://huggingface.co/docs/trl/sft_trainer , https://github.com/MakazhanAlpamys/Soup/issues/502 , https://agentscope-ai.github.io/TuFT/en/latest/user-guide/lora-target-modules.html
- Measured 12 GB runs: https://aiml.training/docs/tutorials/lora-fine-tuning-qwen3.5-4b , http://homebrewserver.club/fine-tune-qwen3-5-lora.html
- Windows and Python versions: https://github.com/pytorch/pytorch/releases/tag/v2.16.0 , https://github.com/pytorch/pytorch/blob/main/RELEASE.md , https://download.pytorch.org/whl/cu132/torch , https://pypi.org/project/bitsandbytes/0.51.0 , https://pypi.org/project/triton-windows , https://github.com/triton-lang/triton-windows/releases/tag/v3.9.0-windows.post30 , https://pypi.org/project/flash-attn , https://dev-discuss.pytorch.org/t/flash-attention-3-wheels/3322 , https://nilaykabariya.blog/tested/python-3-15-windows-packages-tested
- Merge and convert notes: https://hubdatai.com/posts/convert-a-fine-tuned-hugging-face-model-to-gguf-merge-lora-quantize-and-check-quality , https://multigrid.ai/learn/lora-adapter-in-llamacpp

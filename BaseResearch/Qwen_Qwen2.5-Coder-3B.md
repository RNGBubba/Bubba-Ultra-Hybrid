# Qwen2.5-Coder-3B-Instruct

> Pass 117 research note. Read 2026-12-27. Research only: no model was downloaded, loaded or run on the owner's PC.

## 1. Identity and licence

| Item | Value |
| --- | --- |
| HF repo id | `Qwen/Qwen2.5-Coder-3B-Instruct` |
| Author | Qwen team, Alibaba Cloud |
| Release date | 2024-11-06 (HF API created) |
| Parameters | 3.09B stored, dense, tied embeddings |
| Context | 32,768 native; YaRN to 131,072 (vLLM only per card; GGUF conflict) |
| Mode | Code generation/repair, non-thinking instruct; not agentic-tool focused |

**Licence in plain words:**

- Qwen Research License Agreement: use, reproduce, distribute, modify and make derivatives for NON-COMMERCIAL research or evaluation only. Commercial use requires a separate licence from Alibaba Cloud.
- Redistribution of the model or derivatives for non-commercial purposes is allowed with duties: include this agreement, mark modifications, keep notices. It is NOT Apache-2.0 (HF cardData says `qwen-research`; the 7B/14B Coder files are Apache-2.0).

## 2. Parameters, architecture, context

- Qwen2 architecture: 36 layers, hidden 2048, 16 Q / 2 KV heads (GQA), head dim 128, vocab 151,936, tied embeddings, full attention.
- Context 32,768 native; YaRN extension to 131,072 is documented as vLLM-only, while unofficial GGUFs claim 128k; treat >32k as unverified in llama.cpp.
- Superseded by newer Qwen coding models and by Nanbeige4.3-3B, LFM3-1.7B and Granite 4.2 3B in this pass.

## 3. Benchmarks (as published; not run here)

No benchmark table was copied in this pass. The 2024 card benchmark table was not copied in this pass. Do not pick this model on old scores; the licence and missing 3060 speed are already limits.

## 4. Weight file sizes (4-bit and 8-bit)

| File / quant | Size | Note |
| --- | --- | --- |
| Q4_K_M GGUF | 1.93 GB | unsloth; 4-bit table uses this |
| Q8_0 GGUF | 3.29 GB | unsloth; 8-bit table uses this |
| BF16 | 6.17 GB | parameter estimate |

## 5. KV cache and memory at 8k, 32k, 128k and 256k

**KV formula (fp16, 2 bytes per value):** `KV = layers x tokens x 2 (K and V) x n_kv_heads x head_dim x 2 bytes`, plus any fixed window state.

36 full layers x 2 KV heads x 128 dim x 2 x 2 bytes = 36 KiB per token. No sliding window.

| Context | KV fp16 GB | KV q8 (about half) GB | Note |
| --- | --- | --- | --- |
| 8k | 0.30 | 0.15 |  |
| 32k | 1.21 | 0.60 |  |
| 128k | 4.83 | 2.42 | beyond native context (extrapolated) |
| 256k | 9.66 | 4.83 | beyond native context (extrapolated) |

Memory total = weights + fp16 KV + 0.8 GB runtime/compute buffer (assumption). Add the vision projector if used. Fits = total at or under 11.5 GB on a 12 GB card; tight = 11.5-12.3 GB.

| Context | 4-bit total GB | 4-bit on 12 GB? | 8-bit total GB | 8-bit on 12 GB? | Note |
| --- | --- | --- | --- | --- | --- |
| 8k | 3.03 | yes | 4.39 | yes |  |
| 32k | 3.94 | yes | 5.30 | yes |  |
| 128k | 7.56 | yes | 8.92 | yes | beyond native context (extrapolated) |
| 256k | 12.39 | no | 13.75 | no | beyond native context (extrapolated) |

Native 32k is 3.9 GB total at 4-bit (easy); 128k with fp16 KV is 7.4 GB (fits by memory, but YaRN quality in llama.cpp is unverified); 256k fp16 is 12.1 GB (tight/no and beyond any trained/supported context). With q8_0 KV, 128k is 4.6 GB (yes) and 256k is 7.4 GB (fits only as extrapolation).

## 6. Speed on RTX 3060 12 GB: measured or published, and what is not measured

| Context | Output tok/s | Prompt tok/s | Source and type |
| --- | --- | --- | --- |
| all contexts | not measured | not measured | No real RTX 3060 measurement found; calculators give about 128-130 tok/s Q4 at 4k (localmodel.run, willitrunai) and are estimates, not measurements |

No measured 3060 run was found. Calculator estimates (~128-130 tok/s) are not measurements and are not used here.

**Not measured / owner's decision:** All speed rows. If it is used for non-commercial research, measure Q4_K_M at 4k/8k/32k, and test whether YaRN above 32k works in the current llama.cpp build. No model runs on this PC without the owner's go.

## 7. What can be edited

| Edit | Answer | Notes |
| --- | --- | --- |
| Full fine-tune | No on 12 GB with optimizer: 3.09B BF16 is 6.17 GB weights. | 12 GB card limit; judge memory before any run. |
| LoRA / QLoRA | LoRA/QLoRA fits; Unsloth supports Qwen2.5-Coder 3B. | Check Unsloth / Transformers support for this architecture first. |
| Vocab resize | 151,936 tokens; resize possible, new tokens need training. | Needs matching embedding and output head; new tokens must be trained. |
| Layer surgery | Hard: dense full attention. | Prune/add needs retraining; hybrid/MoE layers make it harder. |
| Tool-calling format | No agentic tool training claimed on card; use plain code prompt, not a tool loop. | Test with the repo chat template; keep parser and template matched. |

## 8. What it is weak at

- Qwen Research Licence: non-commercial research/evaluation only; commercial use needs a paid licence.
- No real 3060 speed measurement.
- Only 32k native; YaRN/GGUF long-context support conflicts.
- Old 2024 model, weaker than 2026 3B coders and not tool/agent focused.

## 9. Verdict for BubbaAI

Not recommended for BubbaAI. The licence is research-only and there is no 3060 measurement; Qwen2.5-Coder-1.5B (Apache 2.0) or newer 3B bases are better choices for any commercial path.

## 10. Sources (all read 2026-12-27)

- https://huggingface.co/Qwen/Qwen2.5-Coder-3B-Instruct
- https://huggingface.co/Qwen/Qwen2.5-Coder-3B-Instruct/raw/main/config.json
- https://huggingface.co/Qwen/Qwen2.5-Coder-3B-Instruct/raw/main/LICENSE
- https://huggingface.co/unsloth/Qwen2.5-Coder-3B-Instruct-GGUF
- https://willitrunai.com/can-run/qwen-2.5-coder-3b-on-rtx-3060-12gb
- https://localmodel.run/can-i-run/qwen2.5-coder-3b/nvidia-rtx-3060-12gb

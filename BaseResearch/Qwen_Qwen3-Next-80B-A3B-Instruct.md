# Qwen/Qwen3-Next-80B-A3B-Instruct

Research date: 2026-12-17. Read-only research; no GPU use, no model load.

## 1. Identity and licence

| Item | Value |
| --- | --- |
| HF repo id | `Qwen/Qwen3-Next-80B-A3B-Instruct` |
| Author | Qwen team, Alibaba Cloud |
| Release date | 2025-09-10 (HF repo created 2025-09-09) |
| Licence | Apache-2.0 (exact; LICENSE file in repo) |
| Rename allowed | Yes, with copyright, licence, NOTICE and change statement. |
| Redistribute allowed | Yes, including commercial use. No trademark grant; no warranty. |

Sources: https://huggingface.co/Qwen/Qwen3-Next-80B-A3B-Instruct ; https://huggingface.co/Qwen/Qwen3-Next-80B-A3B-Instruct/blob/main/LICENSE ; https://huggingface.co/api/models/Qwen/Qwen3-Next-80B-A3B-Instruct

## 2. Parameters, architecture, context, tokenizer

- **Total parameters:** 81,324,862,720 (81.3B). **Active:** about 3B per token.
- **Architecture:** Hybrid attention + sparse MoE. 48 layers, hidden size 2048.
  - Layer layout: 36 Gated DeltaNet (GDN) linear-attention layers + 12 full-attention layers (3:1).
  - Full attention: 16 query heads, 2 KV heads, head dim 256 (GQA), output gate.
  - GDN: 32 value heads, 16 QK heads, head dim 128, conv kernel 4.
  - MoE: **512 routed experts**, top-10 routed + 1 shared expert, expert intermediate size 512, shared expert intermediate size 512.
  - No sliding window.
  - MTP: trained with multi-token prediction (MTP block).
  - RoPE: partial rotary 0.25, theta 10,000,000 (mRoPE-style config).
- **Context length:** **262,144 native**; extensible to **1,010,000** tokens (card).
- **Vocab / tokenizer:** 151,936 byte-level BPE (`Qwen2Tokenizer`); `tie_word_embeddings=false`; 119 languages.
- **Mode:** **Instruct, non-thinking only** (a separate `Qwen3-Next-80B-A3B-Thinking` exists). Pretraining: 15T tokens; Qwen claims about 10% of the pretraining cost of Qwen3-32B and 10x higher inference throughput at contexts above 32k.
- **No vision.**

Sources: https://huggingface.co/Qwen/Qwen3-Next-80B-A3B-Instruct ; config; Qwen3-Next blog https://qwen.ai/blog?id=qwen3-next

## 3. Benchmarks (official Qwen3-Next-80B-A3B-Instruct card)

| Area | Benchmark | Score |
| --- | --- | --- |
| General | MMLU-Pro | 80.6 |
| General | MMLU-Redux | 90.9 |
| General | SuperGPQA | 58.8 |
| General | LiveBench | 75.8 |
| Reasoning | GPQA Diamond | 72.9 |
| Reasoning | AIME25 | 69.5 |
| Reasoning | HMMT25 | 54.1 |
| Coding | LiveCodeBench v6 | 56.6 |
| Coding | MultiPL-E | 87.8 |
| Coding | Aider-Polyglot | 49.8 |
| Instruction | IFEval | 87.6 |
| Instruction | Arena-Hard v2 | 82.7 |
| Writing | Creative Writing | 85.3 |
| Writing | WritingBench | 87.3 |
| Tool calling | BFCL-v3 | 70.3 |
| Agentic | TAU1 Retail / Airline | 60.9 / 44.0 |
| Agentic | TAU2 Retail / Airline / Telecom | 57.3 / 45.5 / 13.2 |
| Instruction | MultiIF | 75.8 |
| Multilingual | MMLU-ProX | 76.7 |
| Multilingual | INCLUDE | 78.9 |
| Multilingual math | PolyMATH | 45.9 |

Source: https://huggingface.co/Qwen/Qwen3-Next-80B-A3B-Instruct

## 4. Download size

| Format | Size | Source |
| --- | --- | --- |
| BF16 safetensors | **162.67 GB** repo / about 159 GB weights | HF API / card |
| FP8 safetensors | 82.1 GB | HF API (`Qwen3-Next-80B-A3B-Instruct-FP8`) |
| Q4_K_M GGUF | **48.5 GB** | Unsloth GGUF |
| UD-Q4_K_XL GGUF | 46.1 GB | Unsloth GGUF |
| Q3_K_XL GGUF | 35.6 GB | Unsloth GGUF |
| UD-IQ3_XXS GGUF | 33.1 GB | Unsloth GGUF |
| UD-Q2_K_XL GGUF | 30.1 GB | Unsloth GGUF |
| Q8_0 GGUF | 84.8 GB | Unsloth GGUF |

Sources: https://huggingface.co/unsloth/Qwen3-Next-80B-A3B-Instruct-GGUF ; HF API

## 5. KV cache and VRAM

**Formula (fp16 KV, full-attention only):**

`KV bytes = 2 (K,V) x L_full x n_kv_heads x head_dim x 2 bytes x tokens`

Here: `2 x 12 x 2 x 256 x 2 = 24,576 bytes/token` = 24 KiB/token.
GDN state fixed: `36 x 32 x 128 x 128 x 4 bytes` = 75.5 MB plus conv state about 4.5 MB = **~80 MB**.

| Context | FP16 KV cache (GiB) | q8_0 KV (about half) |
| --- | --- | --- |
| 4k | 96 MiB (0.094 GiB) | ~0.05 GiB |
| 32k | 768 MiB (0.75 GiB) | ~0.38 GiB |
| 128k | 3.0 GiB | ~1.5 GiB |
| 256k | 6.0 GiB | ~3.0 GiB |

**Total VRAM with Q4_K_M (48.5 GB) plus +0.80 GB runtime (estimate):**

| Context | Weights | KV fp16 | GDN state | Runtime | Total (estimate) | Fits 12 GB? |
| --- | --- | --- | --- | --- | --- | --- |
| 4k | 48.5 GB | 0.10 GB | 0.08 GiB | 0.80 GB | **49.5 GB** | **No** (exceeds 44 GB VRAM+RAM) |
| 32k | 48.5 GB | 0.82 GB | 0.08 GiB | 0.80 GB | **50.2 GB** | No |
| 128k | 48.5 GB | 3.22 GB | 0.08 GiB | 0.80 GB | **52.6 GB** | No |
| 256k | 48.5 GB | 6.44 GB | 0.08 GiB | 0.80 GB | **55.8 GB** | No |

Q4_K_M (48.5 GB) is bigger than VRAM (12 GB) + RAM (32 GB) = 44 GB. Even UD-IQ3_XXS (33.1 GB) plus q8 KV at 256k (~3 GB) and runtime is about 37 GB, which nearly fills 12 GB VRAM + 32 GB RAM and leaves little room for Windows. Only Q2/3-bit quant work is possible with heavy SSD offload, and speed suffers.

## 6. Estimated speed on the owner's machine

This model is not practical on a 12 GB 3060 + 32 GB RAM machine. Q4_K_M does not fit in memory. The smallest useful quant (UD-Q2_K_XL, 30.1 GB) plus KV and overhead is about 32-35 GB, so most layers must run on CPU or stream from SSD. Qwen's 10x throughput claim assumes a much larger GPU setup.

- GPU bandwidth 360 GB/s; 234-288 GB/s at 65-80%.
- **Formula (decode):** `tok/s = (360 x efficiency) / bytes_read_per_token`.
- Active Q4 bytes/token ≈ 3B x 4.9 bits / 8 ≈ **1.8 GB** (estimate).
- **Full-VRAM ceiling (hypothetical, the model does not fit):** 234 / 1.8 to 288 / 1.8 = **130-160 tok/s**.
- On his i5-6600K + DDR4 (assume 20-30 GB/s practical RAM; exact not recorded), with most experts in RAM and some SSD paging, speed is far below VRAM-only.

**Rough estimate (very low confidence):** **2-6 tok/s decode at 4k**, **1-5 tok/s at 32k**; prompt read **15-50 tok/s** with Q3/Q2 quant and offload. SSD paging makes it worse.

**Reference, not comparable:** a community 5090 report says Qwen3-Next-80B-A3B Q5_K_M ran at about 52 tok/s on RTX 5090 32 GB + 32 GB RAM. Even with 32 GB VRAM, that required offload; a 12 GB 3060 has less than half the VRAM and much slower CPU/RAM.

Sources: Qwen3-Next model card (throughput claims); https://unsloth.ai/docs/models/tutorials/qwen3-next ; https://rigrunsai.com/gpu/rtx-3060-12gb

## 7. What can be edited and how easy

| Part | Editable? | Ease | Notes |
| --- | --- | --- | --- |
| Weights | Yes, full safetensors | Easy | Apache-2.0. |
| Experts | 512 routed + 1 shared, top-10 | Hard | Pruning 512 experts down to fit could work in principle, but needs retraining and code support. |
| Layers | Yes in code | Hard | 48 layers; depth pruning needs retraining. |
| Attention | Open code (GDN + full) | Hard | 36 GDN + 12 full fixed. |
| KV cache layout | Quantize/offload | Easy | 24 KiB/token is small; weights are the problem. |
| Tokenizer | 151,936 BPE | Moderate | Resize/add tokens. |
| Embeddings | Yes, untied | Moderate | Input/output separate. |
| Context extension | 256k native; up to 1.01M via card config | Easy to set, unverified quality | 1M not validated here. |
| Architecture changes | Source available | Hard | Retraining required. |
| Full retraining | No | No | 81.3B. |
| Partial retraining | Needs 47-71 GiB+ | No | Axolotl QLoRA 47 GiB (no target experts) / 71 GiB (target experts); NVFP4 LoRA 86-106 GiB. See section 10. |

## 8. What it already has

- Hybrid GDN + full attention (3:1), sparse MoE (512 experts, 10+1 active, ~3B active).
- MTP block.
- 262,144 native context, up to 1,010,000.
- Non-thinking Instruct mode only (Thinking variant is a separate repo).
- Strong instruction following, writing, coding and tool calling for its release window.
- ChatML template with tool-call blocks; 119 languages.
- No vision, no audio.

## 9. What cannot be added / limits

- **Does not fit memory:** Q4_K_M 48.5 GB exceeds 12 GB VRAM + 32 GB RAM. Even Q2/Q3 quants nearly fill combined memory and need offload.
- **Speed:** estimated 2-6 tok/s, far below 50+.
- **No local training:** QLoRA needs 47-71 GiB; bf16 LoRA needs B200-class hardware; 12 GB is hopeless.
- **No thinking mode** in this Instruct checkpoint; no vision.
- **Support:** Qwen3-Next had later llama.cpp support than mainline Qwen3 (tracked in llama.cpp issue #15940); use a recent build. MTP/GDN support may need current kernels.
- **1M context:** config extension; quality and memory at 1M are not validated for this card.
- **Licence:** Apache-2.0 notice/trademark/warranty limits.
- **Not verified:** exact speed on his machine (no 3060 measurement found); whether Q2 offload is stable at 32k.

## 10. Fine-tune support on his card

Sources: https://unsloth.ai/docs/models/tutorials/qwen3-next ; https://unsloth.ai/docs/basics/faster-moe ; https://qwen.ai/blog?id=qwen3-next

| Method | Minimum memory | Fits 12 GB? |
| --- | --- | --- |
| Axolotl QLoRA (no target experts) | **~47 GiB VRAM** | **No** |
| Axolotl QLoRA (target experts) | **~71 GiB VRAM** | No |
| NVFP4 QLoRA (experimental) | **86-106 GiB VRAM** | No |
| bf16 LoRA | Unsloth Fast-MoE says it fits on a single B200 (about 180 GB class GPU) with expert targeting | No |

- 12 GB is far below every documented path. No local fine-tune is possible.

## 11. Fit with Bubba

**Fit score: 3.0/10.**

| Skill / need | Fit | Evidence |
| --- | --- | --- |
| Memory | Good in design, not deployable | 256k native, tiny KV (6 GiB fp16), but weights do not fit. |
| Coding | Good | LiveCodeBench v6 56.6, Aider-Polyglot 49.8. |
| Agentic workflow | Good | TAU2 Retail 57.3, BFCL-v3 70.3. |
| Sub-agents | Poor on this PC | 2-6 tok/s estimated; unusable for multi-agent loops. |
| Reasoning | Moderate/good | GPQA 72.9, MMLU-Pro 80.6 (non-thinking). |
| Tool usage | Good | BFCL-v3 70.3. |
| Sidecar fit | Poor | 24 KiB/token KV is great, but Q4 weights 48.5 GB exceed total memory. |
| Editability | Poor locally | Apache-2.0, but no 12 GB training; 512-expert weight is hard to edit. |

**Verdict:** impressive architecture (the basis for Qwen3.5's hybrid GDN), but not a fit for this machine. It needs a 48 GB+ GPU or a multi-GPU/rented setup. On this card it is an offload experiment at best. Skip for the Bubba local base.

## 12. Sources

1. HF model card: https://huggingface.co/Qwen/Qwen3-Next-80B-A3B-Instruct
2. HF config: https://huggingface.co/Qwen/Qwen3-Next-80B-A3B-Instruct/blob/main/config.json
3. HF licence: https://huggingface.co/Qwen/Qwen3-Next-80B-A3B-Instruct/blob/main/LICENSE
4. Qwen3-Next blog: https://qwen.ai/blog?id=qwen3-next
5. Unsloth GGUF: https://huggingface.co/unsloth/Qwen3-Next-80B-A3B-Instruct-GGUF
6. Unsloth Qwen3-Next guide: https://unsloth.ai/docs/models/tutorials/qwen3-next
7. Unsloth Fast-MoE: https://unsloth.ai/docs/basics/faster-moe
8. llama.cpp Qwen3-Next issue: https://github.com/ggml-org/llama.cpp/issues/15940
9. RTX 3060 bandwidth: https://rigrunsai.com/gpu/rtx-3060-12gb

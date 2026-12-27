# Qwen/Qwen3.5-35B-A3B

Research date: 2026-12-17. Read-only research; no GPU use, no model load.

## 1. Identity and licence

| Item | Value |
| --- | --- |
| HF repo id | `Qwen/Qwen3.5-35B-A3B` |
| Author | Qwen team, Alibaba Cloud |
| Release date | 2026-02-24 |
| Licence | Apache-2.0 (exact; LICENSE file in repo) |
| Rename allowed | Yes, with copyright, licence, NOTICE and change statement. |
| Redistribute allowed | Yes, including commercial use. No trademark grant; no warranty. |

Sources: https://huggingface.co/Qwen/Qwen3.5-35B-A3B ; https://huggingface.co/Qwen/Qwen3.5-35B-A3B/blob/main/LICENSE ; https://huggingface.co/Qwen/Qwen3.5-35B-A3B/blob/main/config.json

## 2. Parameters, architecture, context, tokenizer

- **Total parameters:** 35,951,822,704 (35.95B) including vision encoder and MTP. **Active:** about 3B per token (official name A3B; exact active count is not printed on the card).
- **Type:** Sparse MoE with hybrid attention + vision encoder. 40 layers.
  - Layer layout: 30 Gated DeltaNet (GDN) layers + 10 full-attention layers (3:1), hidden size 2048.
  - Full attention: 16 query heads, 2 KV heads, head dim 256 (GQA), output gate.
  - GDN: 32 value heads, 16 QK heads, head dim 128, conv kernel 4.
  - MoE: **256 routed experts**, top-8 routed plus 1 shared expert; expert intermediate size 512; shared expert intermediate size 512. Router aux loss 0.001. All MoE layers after attention.
  - FFN: SwiGLU.
  - No sliding window.
  - MTP: 1 MTP layer trained.
  - RoPE: mRoPE, partial rotary 0.25, theta 10,000,000.
- **Context length:** 262,144 native; extensible to 1,010,000 via YaRN.
- **Vocab / tokenizer:** 248,320 (padded), byte-level BPE, `Qwen3_5Tokenizer`; tied embeddings: false; 201 languages.
- **Vision:** ViT, 27 layers, hidden 1152, patch 16; image and video.

Note: a newer `Qwen3.6-35B-A3B` exists per 2026 search results. This report covers the requested `Qwen/Qwen3.5-35B-A3B` only; Qwen3.6 is left for a later batch.

Sources: card and `config.json`; https://qwen.ai/blog?id=qwen3.5

## 3. Benchmarks (official card, thinking mode default)

| Area | Benchmark | Score |
| --- | --- | --- |
| General | MMLU-Pro | 85.3 |
| General | MMLU-Redux | 93.3 |
| General | C-Eval | 90.2 |
| General | SuperGPQA | 63.4 |
| Reasoning | GPQA Diamond | 84.2 |
| Reasoning | HMMT Feb / Nov 2025 | 89.0 / 89.2 |
| Reasoning | HLE (CoT) | 22.4 |
| Coding | LiveCodeBench v6 | 74.6 |
| Coding | CodeForces rating | 2028 |
| Coding | OJBench | 36.0 |
| Coding | FullStackBench en / zh | 58.1 / 55.0 |
| Coding agent | SWE-bench Verified | 69.2 |
| Coding agent | Terminal-Bench 2 | 40.5 |
| Instruction | IFEval | 91.9 |
| Instruction | IFBench | 70.2 |
| Instruction | MultiChallenge | 60.0 |
| Long context | AA-LCR | 58.5 |
| Long context | LongBench v2 | 59.0 |
| Tool calling | BFCL-V4 | 67.3 |
| Agentic | TAU2-Bench | 81.2 |
| Agentic | VITA | not read in this pass |
| Web agent | BrowseComp | 61.0 |
| Web search | WideSearch | 57.1 |
| Tool-use reasoning | HLE (with tools) | 47.4 |
| Multilingual | MMMLU | 85.2 |
| Multilingual | MMLU-ProX | 81.0 |
| Multilingual | INCLUDE | 79.7 |
| Multilingual | Global PIQA | 86.6 |
| Multilingual | WMT24++ (chrF++) | 76.3 |
| Multilingual | MAXIFE | 86.6 |
| Math/multilingual | PolyMATH | 64.4 |
| Vision | MMMU / MMMU-Pro | not copied in this pass |
| Vision | OCRBench / AI2D | 91.0 / 92.6 |

Source: https://huggingface.co/Qwen/Qwen3.5-35B-A3B (benchmark tables).

## 4. Download size

| Format | Size | Source |
| --- | --- | --- |
| BF16 repo | 71.93 GB / weights about 69.4 GB | HF API: 35,951,822,704 params, mostly BF16 |
| Q4_K_M GGUF | **22.0 GB** | Unsloth GGUF |
| UD-Q4_K_XL GGUF | 22.2 GB | Unsloth GGUF |
| UD-IQ4_XS GGUF | 17.5 GB | Unsloth GGUF |
| UD-Q3_K_XL GGUF | 16.6 GB | Unsloth GGUF |
| UD-Q2_K_XL GGUF | 12.2 GB | Unsloth GGUF |
| Q8_0 GGUF | 36.9 GB | Unsloth GGUF |

Sources: https://huggingface.co/unsloth/Qwen3.5-35B-A3B-GGUF ; HF API

## 5. KV cache and VRAM

**Formula (fp16 KV, full-attention only):**

`KV bytes = 2 (K,V) x L_full x n_kv_heads x head_dim x 2 bytes x tokens`

Here: `2 x 10 x 2 x 256 x 2 = 20,480 bytes/token` = 20 KiB/token.
GDN state fixed: `30 x 32 x 128 x 128 x 4 bytes` = 62.9 MB plus conv state about 3.9 MB = **~67 MB**.

| Context | FP16 KV cache (GiB) | q8_0 KV (about half) |
| --- | --- | --- |
| 4k | 80 MiB (0.078 GiB) | ~0.04 GiB |
| 32k | 640 MiB (0.625 GiB) | ~0.31 GiB |
| 128k | 2.5 GiB | ~1.25 GiB |
| 256k | 5.0 GiB | ~2.5 GiB |

**Total VRAM with Q4_K_M (22.0 GB) plus +0.80 GB runtime (estimate):**

| Context | Weights | KV fp16 | GDN state | Runtime | Total (estimate) | Fits 12 GB? |
| --- | --- | --- | --- | --- | --- | --- |
| 4k | 22.0 GB | 0.08 GiB | 0.07 GiB | 0.80 GB | **23.0 GB** | **No** (needs 12 GB VRAM + ~11 GB RAM) |
| 32k | 22.0 GB | 0.67 GB | 0.07 GiB | 0.80 GB | **23.6 GB** | **No** (needs 12 GB VRAM + ~12 GB RAM) |
| 128k | 22.0 GB | 2.68 GB | 0.07 GiB | 0.80 GB | **25.6 GB** | No (offload more to RAM) |
| 256k, fp16 KV | 22.0 GB | 5.37 GB | 0.07 GiB | 0.80 GB | **28.3 GB** | No (VRAM 12 GB + RAM ~17 GB minimum) |

This assumes partial GPU offload with the rest in 32 GB system RAM. Q4_K_M + 256k KV + overhead is about 28.3 GB, which fits inside VRAM+RAM = 44 GB only if Windows and other apps leave enough free RAM. Q4 weights alone (22 GB) do not fit in 12 GB VRAM. Quantized KV (q8/q4) and Q3/IQ4 quants reduce memory but were not measured here.

## 6. Estimated speed on the owner's machine

This model does **not** fit in 12 GB VRAM, so speed depends on partial GPU offload and his i5-6600K + DDR4 RAM. This makes the estimate much less certain than for dense models that fit.

- RTX 3060 bandwidth: 360 GB/s; 234-288 GB/s at 65-80% efficiency.
- **Formula (decode):** `tok/s = (360 x efficiency) / bytes_read_per_token`.
- Active weights per token at Q4: about 3B active x ~4.9 bits/weight / 8 ≈ **1.8 GB/token** (estimate, from A3B name and Q4 size ratio).
- **Full-VRAM ceiling (hypothetical, the model does not fit):** 234 / 1.8 to 288 / 1.8 = **130-160 tok/s**.
- His RAM bandwidth is not recorded. assume 20-30 GB/s practical for dual-channel DDR4 (estimate; exact DDR speed on his PC is unknown).
- If half the active work comes from RAM: effective bandwidth is far below the 234-288 GB/s VRAM number. CPU scheduling and MoE routing add overhead.

**Estimate (offloaded, below the ceiling):** **8-18 tok/s decode at 4k**, **7-16 tok/s at 32k**; prompt read **50-150 tok/s** (rough estimate). This is far below the 50+ tok/s goal.

**Reference data point, not directly comparable:** toolscore.net measured Qwen3.5-35B-A3B **UD-Q2_K_XL (12.2 GB)** on RTX 3060 12 GB + Ryzen 7 7800X3D + DDR5, 32k context, `--n-cpu-moe 4/8`: **67.9 tok/s generation, 667 tok/s prompt**. That is a smaller Q2 quant and a much faster CPU/RAM than the i5-6600K + DDR4. Do not expect those numbers on his PC. With Q4 (22 GB), far more experts live in RAM, so speed drops.

Sources: https://huggingface.co/unsloth/Qwen3.5-35B-A3B-GGUF ; https://toolscore.net/insights/3060-12gb-moe-recipes ; https://rigrunsai.com/gpu/rtx-3060-12gb

## 7. What can be edited and how easy

| Part | Editable? | Ease | Notes |
| --- | --- | --- | --- |
| Weights | Yes, full safetensors | Easy | Apache-2.0. |
| Experts | 256 routed + 1 shared; prune, merge, re-init, retrain | Moderate (edit) / hard (retrain) | Expert pruning can shrink the model; quality recovery needs training. Router can be frozen or retrained. |
| Layers | Yes in code | Hard | Depth pruning possible with retraining; 40 layers. |
| Attention | Open code (GDN + full) | Hard | 30 GDN + 10 full fixed; change needs retraining. |
| KV cache layout | Quantize/offload | Easy | Only 10 full-attention layers hold KV. |
| Tokenizer | 248,320 BPE | Easy to resize, moderate to retrain | Embeddings are untied (`tie_word_embeddings=false`), so input/output embeddings can be edited separately. |
| Embeddings | Yes, untied | Moderate | New tokens need training. |
| Context extension | YaRN to 1,010,000 | Easy to set, unverified quality | 262,144 native. |
| Architecture changes | Source available | Hard | Needs retraining and matching llama.cpp kernels. |
| Full retraining | Not on this card | No | 35.95B: far beyond 12 GB VRAM + 32 GB RAM. |
| Partial retraining | Not in bf16 LoRA; GGUF LoRA unverified | Hard | Unsloth bf16 LoRA minimum 74 GB. QLoRA not recommended. See section 10. |

## 8. What it already has

- Sparse MoE (256 routed + 1 shared, top-8) with hybrid GDN + full attention.
- MTP block.
- Thinking (default) and non-thinking (`enable_thinking`).
- Vision and video encoder.
- 262,144 native context; YaRN to 1,010,000.
- Strong tool calling and agentic scores: BFCL-V4 67.3, TAU2-Bench 81.2, SWE-bench Verified 69.2, BrowseComp 61.0.
- ChatML-style template with `<think>` and XML `<tool_call>` blocks.
- 201 languages.

## 9. What cannot be added / limits

- **VRAM and speed:** 35.95B total / 22 GB Q4 cannot live in 12 GB. Even with RAM offload, estimated speed is under 20 tok/s on his CPU, below his 50+ target. At 32k the KV cache fits, but total memory is still about 23.6 GB.
- **No 12 GB training path:** bf16 LoRA requires 74 GB; QLoRA is not recommended by Unsloth for Qwen3.5. GGUF-based LoRA/offloaded training is new and unverified for this exact model on 12 GB + 32 GB RAM.
- **Context quality:** 262k native; 1M YaRN is not validated.
- **Fixed architecture:** experts, layer pattern, heads and vocab are fixed; changing them needs retraining.
- **No audio:** vision only.
- **Llama.cpp gaps:** needs recent llama.cpp with Qwen3.5 MoE/GDN support; vision needs `mmproj`; MTP may need flags; partial offload flags (e.g. `--n-cpu-moe`) must be tuned.
- **Licence:** Apache-2.0 notice/trademark/warranty limits.
- **Not verified:** exact tok/s on his i5-6600K + DDR4; 256k offload stability; 12 GB GGUF LoRA.

## 10. Fine-tune support on his card

Sources: https://unsloth.ai/docs/models/qwen3.5/fine-tune ; https://unsloth.ai/docs/get-started/fine-tuning-for-beginners/unsloth-requirements ; https://unsloth.ai/docs/get-started/fine-tuning-llms-guide/gguf-training

| Method | Minimum VRAM (Unsloth) | Fits 12 GB? |
| --- | --- | --- |
| bf16 LoRA (16-bit) | **74 GB** | **No** |
| 4-bit QLoRA | Not recommended for Qwen3.5 | Do not rely on it |
| GGUF LoRA with RAM/SSD offload | New Unsloth option; docs show an example for Qwen4-35B-A3B UD-Q4_K_XL at ~8 GB VRAM with 32 GB RAM | **Unverified for Qwen3.5-35B-A3B**; no exact number found |

Unsloth's GGUF training guide says Qwen3.5 models are supported and gives an example of a 35B-A3B MoE running with 8 GB VRAM + 32 GB RAM via offload (the example shown was Qwen4-35B-A3B). That is promising, but the exact Qwen3.5-35B-A3B memory use, speed and Windows support were not measured here. Treat it as a hold/test item, not a solved path.

## 11. Fit with Bubba

**Fit score: 6.0/10.**

| Skill / need | Fit | Evidence |
| --- | --- | --- |
| Memory | Strong | 262k native, LongBench v2 59.0, AA-LCR 58.5. |
| Coding | Very strong | LiveCodeBench v6 74.6, SWE-bench Verified 69.2, CodeForces 2028. |
| Agentic workflow | Very strong | TAU2-Bench 81.2, BFCL-V4 67.3, BrowseComp 61.0. |
| Sub-agents | Good in quality, poor in speed | Expert routing and tool calling are strong, but 8-18 tok/s (estimate) is slow for multi-agent loops. |
| Reasoning | Very strong | GPQA 84.2, MMLU-Pro 85.3, HMMT 89.0. |
| Tool usage | Very strong | BFCL-V4 67.3, HLE with tools 47.4. |
| Sidecar fit | Moderate | 256k KV (5 GiB fp16) is small for the quality, but the 22 GB Q4 weights leave little RAM headroom on 32 GB and speed drops with offload. |
| Editability | Moderate | Expert pruning/merging is possible in principle; no supported 12 GB training path; Apache-2.0. |

**Verdict:** the best capability-per-active-parameter model in this batch, and by far the strongest agentic coder, but it misses two hard Bubba requirements on this PC: 50+ tok/s and 12 GB VRAM fit. It could be a quality reference or a future model if he rents a GPU or upgrades RAM/CPU. On this card, use Qwen3.5-9B or 4B as the daily driver.

## 12. Sources

1. HF model card: https://huggingface.co/Qwen/Qwen3.5-35B-A3B
2. HF config: https://huggingface.co/Qwen/Qwen3.5-35B-A3B/blob/main/config.json
3. HF licence: https://huggingface.co/Qwen/Qwen3.5-35B-A3B/blob/main/LICENSE
4. HF API metadata: https://huggingface.co/api/models/Qwen/Qwen3.5-35B-A3B
5. Qwen3.5 blog: https://qwen.ai/blog?id=qwen3.5
6. Unsloth GGUF: https://huggingface.co/unsloth/Qwen3.5-35B-A3B-GGUF
7. Unsloth Qwen3.5 guide: https://unsloth.ai/docs/models/qwen3.5/fine-tune
8. Unsloth requirements: https://unsloth.ai/docs/get-started/fine-tuning-for-beginners/unsloth-requirements
9. Unsloth GGUF training: https://unsloth.ai/docs/get-started/fine-tuning-llms-guide/gguf-training
10. llama.cpp Qwen3.5 PR: https://github.com/ggml-org/llama.cpp/pull/19468
11. llama.cpp MTP PR: https://github.com/ggml-org/llama.cpp/pull/20533
12. RTX 3060 bandwidth: https://rigrunsai.com/gpu/rtx-3060-12gb
13. 3060 MoE recipe measurements (Q2, faster CPU): https://toolscore.net/insights/3060-12gb-moe-recipes

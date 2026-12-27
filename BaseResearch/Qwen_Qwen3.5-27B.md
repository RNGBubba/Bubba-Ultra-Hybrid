# Qwen/Qwen3.5-27B

Research date: 2026-12-17. Read-only research; no GPU use, no model load.

## 1. Identity and licence

| Item | Value |
| --- | --- |
| HF repo id | `Qwen/Qwen3.5-27B` |
| Author | Qwen team, Alibaba Cloud |
| Release date | 2026-02-24 |
| Licence | Apache-2.0 (exact; LICENSE file in repo) |
| Rename allowed | Yes, with copyright, licence, NOTICE and change statement. |
| Redistribute allowed | Yes, including commercial use. No trademark grant; no warranty. |

Sources: https://huggingface.co/Qwen/Qwen3.5-27B ; https://huggingface.co/Qwen/Qwen3.5-27B/blob/main/LICENSE ; https://huggingface.co/Qwen/Qwen3.5-27B/blob/main/config.json

## 2. Parameters, architecture, context, tokenizer

- **Total parameters:** 27,781,427,952 (27.78B) including vision encoder and MTP block. **Dense** (no MoE).
- **Architecture:** Causal LM with vision encoder. 64 layers: 48 Gated DeltaNet (GDN) + 16 full attention (3:1). Hidden size 5120.
  - Full attention: 24 query heads, 4 KV heads, head dim 256 (GQA), output gate.
  - GDN: 48 value heads, 16 QK heads, head dim 128, conv kernel 4.
  - FFN: SwiGLU, intermediate size 17,408.
  - No sliding window. MTP: 1 layer trained.
  - RoPE: mRoPE, partial rotary 0.25, theta 10,000,000.
- **Context length:** 262,144 native; extensible to 1,010,000 via YaRN.
- **Vocab / tokenizer:** 248,320 (padded), byte-level BPE, `Qwen3_5Tokenizer`; tied embeddings: false; 201 languages.
- **Vision:** ViT, 27 layers, hidden 1152, patch 16.

Sources: card and `config.json`; https://qwen.ai/blog?id=qwen3.5

## 3. Benchmarks (official card, thinking mode default)

| Area | Benchmark | Score |
| --- | --- | --- |
| General | MMLU-Pro | 86.1 |
| General | MMLU-Redux | 93.2 |
| General | C-Eval | 90.5 |
| General | SuperGPQA | 65.6 |
| Reasoning | GPQA Diamond | 85.5 |
| Reasoning | HMMT Feb / Nov 2025 | 92.0 / 89.8 |
| Reasoning | HLE (CoT) | 24.3 |
| Coding | LiveCodeBench v6 | 80.7 |
| Coding | CodeForces rating | 1899 |
| Coding | OJBench | 40.1 |
| Coding | FullStackBench en / zh | 60.1 / 57.4 |
| Coding agent | SWE-bench Verified | 72.4 |
| Coding agent | Terminal-Bench 2 | 41.6 |
| Instruction | IFEval | 95.0 |
| Instruction | IFBench | 76.5 |
| Instruction | MultiChallenge | 60.8 |
| Long context | AA-LCR | 66.1 |
| Long context | LongBench v2 | 60.6 |
| Tool calling | BFCL-V4 | 68.5 |
| Agentic | TAU2-Bench | 79.0 |
| Agentic | VITA | 31.6 |
| Web agent | BrowseComp | 61.0 |
| Web search | WideSearch | 61.1 |
| Tool-use reasoning | HLE (with tools) | 48.5 |
| Multilingual | MMMLU | 85.9 |
| Multilingual | MMLU-ProX | 82.2 |
| Multilingual | INCLUDE | 81.6 |
| Multilingual | Global PIQA | 87.5 |
| Multilingual | WMT24++ (chrF++) | 77.6 |
| Multilingual | MAXIFE | 88.0 |
| Math/multilingual | PolyMATH | 71.2 |

Source: https://huggingface.co/Qwen/Qwen3.5-27B

## 4. Download size

| Format | Size | Source |
| --- | --- | --- |
| BF16 repo | 55.58 GB / weights about 53.8 GB | HF API metadata |
| Q4_K_M GGUF | **16.7 GB** | Unsloth GGUF / fitmyllm |
| UD-Q4_K_XL GGUF | 17.6 GB | Unsloth GGUF |
| Q8_0 GGUF | 28.6 GB | Unsloth GGUF |

Sources: https://huggingface.co/unsloth/Qwen3.5-27B-GGUF ; https://fitmyllm.com/reports/rtx-3060-12gb

## 5. KV cache and VRAM

**Formula (fp16 KV, full-attention only):**

`KV bytes = 2 (K,V) x L_full x n_kv_heads x head_dim x 2 bytes x tokens`

Here: `2 x 16 x 4 x 256 x 2 = 65,536 bytes/token` = 64 KiB/token.
GDN state fixed: `48 x 48 x 128 x 128 x 4 bytes` = 151 MB plus conv state about 6 MB = **~157 MB** (~0.15 GiB).

| Context | FP16 KV cache (GiB) | q8_0 KV (about half) |
| --- | --- | --- |
| 4k | 0.25 GiB (256 MiB) | ~0.125 GiB |
| 32k | 2.0 GiB | ~1.0 GiB |
| 128k | 8.0 GiB | ~4.0 GiB |
| 256k | 16.0 GiB | ~8.0 GiB |

**Total VRAM with Q4_K_M (16.7 GB) plus +0.80 GB runtime (estimate):**

| Context | Weights | KV fp16 | GDN state | Runtime | Total (estimate) | Fits 12 GB? |
| --- | --- | --- | --- | --- | --- | --- |
| 4k | 16.7 GB | 0.27 GiB | 0.15 GiB | 0.80 GB | **18.0 GB** | **No** (GPU+RAM, needs ~6 GB RAM) |
| 32k | 16.7 GB | 2.15 GB | 0.15 GiB | 0.80 GB | **19.8 GB** | **No** |
| 128k | 16.7 GB | 8.59 GB | 0.15 GiB | 0.80 GB | **26.2 GB** | No |
| 256k, fp16 KV | 16.7 GB | 17.18 GB | 0.15 GiB | 0.80 GB | **34.9 GB** | No (fits 44 GB combined only barely, with q8/q4 KV) |

Even Q4_K_M is 16.7 GB, larger than 12 GB VRAM. It must offload layers to RAM, and at 256k even 32 GB RAM is not enough with fp16 KV; q8 KV reduces KV to 8 GiB, total about 26.2 GB.

## 6. Estimated speed on the owner's machine

This is a dense 27.78B model. About 16.7 GB of Q4 weights must be read for every token (dense, not MoE). Q4_K_M does not fit in 12 GB VRAM, so much of each token's weights comes from RAM. RAM speed (not recorded for his PC; assume 20-30 GB/s practical DDR4, estimate) is much lower than VRAM's 360 GB/s. Prompt processing is compute-bound and also slowed by offload.

- Formula for full-VRAM (not possible here): `tok/s = 234..288 GB/s / 16.7 GB = 14-17 tok/s`.
- With most weights in RAM, real speed is far lower.

**Estimate:** **3-8 tok/s decode at 4k**, **3-7 tok/s at 32k**; prompt read **60-200 tok/s at 4k**, **30-100 tok/s at 32k**. Very rough; label as estimate. This misses the 50+ tok/s goal by a wide margin.

No RTX 3060 12 GB 27B dense measurement was found for Qwen3.5-27B.

Sources: https://huggingface.co/unsloth/Qwen3.5-27B-GGUF ; https://rigrunsai.com/gpu/rtx-3060-12gb

## 7. What can be edited and how easy

| Part | Editable? | Ease | Notes |
| --- | --- | --- | --- |
| Weights | Yes, full safetensors | Easy | Apache-2.0. |
| Experts | No experts (dense) | n/a | Cannot add MoE without retraining. |
| Layers | Yes in code | Hard | Depth pruning/adding needs retraining. |
| Attention | Open code (GDN + full) | Hard | 48 GDN + 16 full fixed. |
| KV cache layout | Quantize/offload | Easy | q8 KV halves 16 GiB at 256k to 8 GiB. |
| Tokenizer | 248,320 BPE | Moderate | Resize easy; new tokens need training. |
| Embeddings | Yes, untied | Moderate | Input/output embeddings separate. |
| Context extension | YaRN to 1,010,000 | Easy to set, unverified quality | 262,144 native. |
| Architecture changes | Source available | Hard | Retraining required. |
| Full retraining | Not on this card | No | 27.78B far too large. |
| Partial retraining | Not on 12 GB in bf16 LoRA | Hard | Unsloth bf16 LoRA 56 GB. QLoRA not recommended. |

## 8. What it already has

- Dense hybrid GDN + full attention.
- MTP block.
- Thinking (default) and non-thinking (`enable_thinking`).
- Vision and video encoder.
- 262,144 native context; YaRN to 1,010,000.
- Strong coding, reasoning, tool calling and agentic scores (LiveCodeBench v6 80.7, SWE-bench Verified 72.4, BFCL-V4 68.5, TAU2-Bench 79.0, GPQA 85.5).
- ChatML-style template with `<think>` and XML `<tool_call>` blocks.
- 201 languages.

## 9. What cannot be added / limits

- **No 12 GB fit, no 50 tok/s:** 16.7 GB Q4 weights exceed 12 GB VRAM. Estimated decode is 3-8 tok/s with RAM offload.
- **256k memory:** 16 GiB fp16 KV + 16.7 GB weights ≈ 34.9 GB; q8 KV helps (about 26.2 GB total) but still requires heavy offload and fast RAM.
- **No 12 GB training:** bf16 LoRA 56 GB; QLoRA not recommended.
- **Fixed architecture:** dense, no MoE, no audio.
- **Context:** 262k native; 1M YaRN not validated.
- **Llama.cpp gaps:** recent build needed for Qwen3.5 hybrid GDN/vision/MTP; partial offload tuning (`--n-cpu-moe` not applicable; use `-ngl` layer split).
- **Licence:** Apache-2.0 notice/trademark/warranty limits.
- **Not verified:** exact speed on his PC; 256k q8 KV stability with 32 GB RAM + Windows.

## 10. Fine-tune support on his card

Sources: https://unsloth.ai/docs/models/qwen3.5/fine-tune ; https://unsloth.ai/docs/get-started/fine-tuning-for-beginners/unsloth-requirements

| Method | Minimum VRAM (Unsloth) | Fits 12 GB? |
| --- | --- | --- |
| bf16 LoRA (16-bit) | **56 GB** | **No** |
| 4-bit QLoRA | Not recommended for Qwen3.5 | Do not rely on it |

No supported fine-tune path on 12 GB. Even 16-bit inference needs offload.

## 11. Fit with Bubba

**Fit score: 4.2/10.**

| Skill / need | Fit | Evidence |
| --- | --- | --- |
| Memory | Strong in quality | LongBench v2 60.6, AA-LCR 66.1; but 256k fp16 KV needs 16 GiB and offload. |
| Coding | Very strong | LiveCodeBench v6 80.7, SWE-bench Verified 72.4. |
| Agentic workflow | Very strong | TAU2-Bench 79.0, BFCL-V4 68.5, BrowseComp 61.0. |
| Sub-agents | Weak on speed | 3-8 tok/s estimate; too slow for multi-agent loops. |
| Reasoning | Very strong | GPQA 85.5, MMLU-Pro 86.1, HMMT 92.0. |
| Tool usage | Very strong | BFCL-V4 68.5, HLE with tools 48.5. |
| Sidecar fit | Weak | 256k needs about 26-35 GB total; heavy offload on 12 GB + 32 GB. |
| Editability | Weak | 56 GB bf16 LoRA; no 12 GB training path; Apache-2.0. |

**Verdict:** excellent model, wrong size for this card. It would be a strong pick for a 24-32 GB GPU (or rented GPU), but on the RTX 3060 12 GB it is slow and cannot be fine-tuned. Not a candidate for the daily Bubba base; keep as a future/quality reference.

## 12. Sources

1. HF model card: https://huggingface.co/Qwen/Qwen3.5-27B
2. HF config: https://huggingface.co/Qwen/Qwen3.5-27B/blob/main/config.json
3. HF licence: https://huggingface.co/Qwen/Qwen3.5-27B/blob/main/LICENSE
4. HF API metadata: https://huggingface.co/api/models/Qwen/Qwen3.5-27B
5. Qwen3.5 blog: https://qwen.ai/blog?id=qwen3.5
6. Unsloth GGUF: https://huggingface.co/unsloth/Qwen3.5-27B-GGUF
7. Unsloth Qwen3.5 guide: https://unsloth.ai/docs/models/qwen3.5/fine-tune
8. Unsloth requirements: https://unsloth.ai/docs/get-started/fine-tuning-for-beginners/unsloth-requirements
9. llama.cpp Qwen3.5 PR: https://github.com/ggml-org/llama.cpp/pull/19468
10. llama.cpp MTP PR: https://github.com/ggml-org/llama.cpp/pull/20533
11. RTX 3060 bandwidth: https://rigrunsai.com/gpu/rtx-3060-12gb
12. 3060 report: https://fitmyllm.com/reports/rtx-3060-12gb

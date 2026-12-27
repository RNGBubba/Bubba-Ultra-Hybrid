# Qwen/Qwen3.5-2B

Research date: 2026-12-17. Read-only research; no GPU use, no model load.

## 1. Identity and licence

| Item | Value |
| --- | --- |
| HF repo id | `Qwen/Qwen3.5-2B` |
| Author | Qwen team, Alibaba Cloud |
| Release date | 2026-03-02 (HF repo created 2026-02-27) |
| Licence | Apache-2.0 (exact; LICENSE file in repo) |
| Rename allowed | Yes, with copyright, licence, NOTICE and change statement. |
| Redistribute allowed | Yes, including commercial use. No trademark grant; no warranty. |

Sources: https://huggingface.co/Qwen/Qwen3.5-2B ; https://huggingface.co/Qwen/Qwen3.5-2B/blob/main/LICENSE ; https://huggingface.co/Qwen/Qwen3.5-2B/blob/main/config.json

## 2. Parameters, architecture, context, tokenizer

- **Total parameters:** 2,274,069,824 (2.27B) including vision encoder and MTP block. **Dense** (no MoE).
- **Architecture:** Causal LM with vision encoder. 24 layers: 18 Gated DeltaNet (GDN) + 6 full attention (3:1). Hidden size 2048.
  - Full attention: 8 query heads, 2 KV heads, head dim 256 (GQA), output gate.
  - GDN: 16 value heads, 16 QK heads, head dim 128, conv kernel 4.
  - FFN: SwiGLU, intermediate size 6144.
  - No sliding window. MTP: 1 layer trained.
  - RoPE: mRoPE, partial rotary 0.25, theta 10,000,000, sections [11, 11, 10].
- **Default mode:** **non-thinking by default**; thinking can be enabled with `enable_thinking=True`. Qwen notes the 2B/0.8B may be more prone to thinking loops.
- **Context length:** **262,144 native** per card. The card does **not** claim the 1,010,000 YaRN extension (unlike 4B/9B/27B/35B).
- **Vocab / tokenizer:** 248,320 (padded), byte-level BPE, `Qwen3_5Tokenizer`; tied embeddings: true; 201 languages.
- **Vision:** ViT, 24 layers, hidden 1024, patch 16.

Sources: card, `config.json`, https://qwen.ai/blog?id=qwen3.5

## 3. Benchmarks (official card)

The card gives a **non-thinking** table and a **thinking** table. Both are listed because default is non-thinking.

| Area | Benchmark | Non-thinking | Thinking |
| --- | --- | --- | --- |
| General | MMLU-Pro | 55.3 | 66.5 |
| General | MMLU-Redux | 69.2 | 79.6 |
| General | C-Eval | 65.2 | 73.2 |
| General | SuperGPQA | 30.4 | 37.5 |
| Reasoning | GPQA | not listed | 51.6 |
| Reasoning | HMMT Feb / Nov 2025 | not listed | 22.9 / 19.6 |
| Instruction | IFEval | 61.2 | 78.6 |
| Instruction | IFBench | not listed | 41.3 |
| Instruction | MultiChallenge | not listed | 33.7 |
| Long context | AA-LCR | not listed | 25.6 |
| Long context | LongBench v2 | not listed | 38.7 |
| Tool calling | BFCL-V4 | not listed | 43.6 |
| Agentic | TAU2-Bench | not listed | 48.8 |
| Multilingual | MMMLU | 56.9 | 55.4 |
| Multilingual | INCLUDE | not listed | 55.4 |
| Multilingual | Global PIQA | not listed | 69.3 |
| Multilingual | WMT24++ (chrF++) | not listed | 45.8 |
| Multilingual | MAXIFE | not listed | 60.6 |
| Math/multilingual | PolyMATH | not listed | 26.1 |

**Coding, agentic coding (SWE-bench) and vision scores are not published on the 2B card.** Do not invent them.

Source: https://huggingface.co/Qwen/Qwen3.5-2B

## 4. Download size

| Format | Size | Source |
| --- | --- | --- |
| BF16 repo | 4.56 GB / weights about 3.78 GB | HF API: 2,274,063,360 BF16 params |
| Q4_K_M GGUF | **1.28 GB** | Unsloth GGUF / fitmyllm |
| UD-Q4_K_XL GGUF | 1.34 GB | Unsloth GGUF |
| Q5_K_M GGUF | 1.53 GB | Unsloth GGUF |
| Q8_0 GGUF | 2.01 GB | Unsloth GGUF |

Sources: https://huggingface.co/unsloth/Qwen3.5-2B-GGUF ; https://fitmyllm.com/reports/rtx-3060-12gb

## 5. KV cache and VRAM

**Formula (fp16 KV, full-attention only):**

`KV bytes = 2 (K,V) x L_full x n_kv_heads x head_dim x 2 bytes x tokens`

Here: `2 x 6 x 2 x 256 x 2 = 12,288 bytes/token` = 12 KiB/token.
GDN state fixed: `18 x 16 x 128 x 128 x 4 bytes` = 18.9 MB plus conv state about 1.7 MB = **~20 MB**.

| Context | FP16 KV cache (GiB) | q8_0 KV (about half) |
| --- | --- | --- |
| 4k | 48 MiB (0.047 GiB) | ~0.02 GiB |
| 32k | 384 MiB (0.375 GiB) | ~0.19 GiB |
| 128k | 1.5 GiB | ~0.75 GiB |
| 256k | 3.0 GiB | ~1.5 GiB |

**Total VRAM with Q4_K_M (1.28 GB) plus +0.80 GB runtime (estimate):**

| Context | Weights | KV fp16 | GDN state | Runtime | Total (estimate) | Fits 12 GB? |
| --- | --- | --- | --- | --- | --- | --- |
| 4k | 1.28 GB | 0.05 GiB | 0.02 GiB | 0.80 GB | **2.2 GB** | Yes |
| 32k | 1.28 GB | 0.40 GiB | 0.02 GiB | 0.80 GB | **2.5 GB** | Yes |
| 128k | 1.28 GB | 1.61 GB | 0.02 GiB | 0.80 GB | **3.7 GB** | Yes |
| 256k, fp16 KV | 1.28 GB | 3.22 GB | 0.02 GiB | 0.80 GB | **5.3 GB** | Yes |

Even fp16 KV at 256k fits easily. Vision `mmproj` adds memory (estimate 0.5-1.2 GB; not measured).

## 6. Estimated speed on the owner's machine

Bandwidth 360 GB/s; 65-80% efficiency = **234-288 GB/s**.
**Formula:** `tok/s = (360 x efficiency) / bytes_read_per_token`.

At 4k: bytes = 1.28 + 0.05 + 0.02 = **1.35 GB**. Formula = 234/1.35 to 288/1.35 = **173-213 tok/s**.
This is a ceiling; for a 2B model, kernel launch, sampling and CPU prompt handling can lower the real result. Estimated range: **120-200 tok/s at 4k**.

At 32k: bytes = 1.28 + 0.40 + 0.02 = **1.70 GB**. Formula = **137-169 tok/s**. Estimated range: **100-170 tok/s at 32k**.

Prompt read speed (estimate, no direct 3060 Qwen3.5-2B measurement found): **1,500-2,600 tok/s at 4k**, **700-1,300 tok/s at 32k**. No third-party 3060 measurement was found for this model; all figures here are estimates from bandwidth math.

Sources: https://rigrunsai.com/gpu/rtx-3060-12gb

## 7. What can be edited and how easy

| Part | Editable? | Ease | Notes |
| --- | --- | --- | --- |
| Weights | Yes, full safetensors | Easy | Apache-2.0; rename allowed. |
| Experts | No experts | n/a | Dense. |
| Layers | Yes in code | Hard | Change needs retraining. |
| Attention | Open code (GDN + full) | Hard | 18 GDN + 6 full fixed; change needs retraining. |
| KV cache layout | Quantize/offload | Easy | 256k fp16 KV already fits. |
| Tokenizer | 248,320 BPE | Easy to resize, moderate to retrain | Tied embeddings. |
| Embeddings | Yes, tied | Moderate | New tokens need training. |
| Context extension | 262k native; YaRN not advertised | Moderate/hard | Do not assume 1M; test beyond 262k if needed. |
| Architecture changes | Source available | Hard | Needs retraining. |
| Full retraining | Not practical on 12 GB | No | 2.27B full training with optimizer state exceeds 12 GB VRAM. |
| Partial retraining (LoRA) | Yes | Easy | Unsloth bf16 LoRA minimum 5 GB; fits easily. |

## 8. What it already has

- Dense hybrid GDN + full attention.
- MTP block.
- Non-thinking default; thinking optional via `enable_thinking=True`.
- Tool calling and agentic template support (scores are weak).
- Vision encoder.
- 262,144 native context.
- ChatML-style template with `<think>` and XML `<tool_call>` blocks.
- 201 languages.

## 9. What cannot be added / limits

- **Knowledge and reasoning are limited:** MMLU-Pro 55.3 non-thinking / 66.5 thinking; GPQA 51.6 thinking; HMMT 22.9. Not a primary reasoning brain.
- **Not published / weak:** no official coding or agentic coding benchmark; BFCL-V4 43.6 and TAU2-Bench 48.8 are low for main-agent work.
- **Thinking loops:** Qwen warns the small model may loop in thinking mode. Prefer non-thinking for speed.
- **Fixed architecture:** no MoE, no audio; no 1M context claim.
- **Llama.cpp gaps:** needs recent llama.cpp for Qwen3.5; vision needs `mmproj`; MTP support may need extra flags.
- **Licence:** Apache-2.0 notice/trademark/warranty limits apply.
- **Not verified:** all speeds (no measurement found), LoRA time/quality on his card, 256k long-context quality.

## 10. Fine-tune support on his card

Sources: https://unsloth.ai/docs/models/qwen3.5/fine-tune ; https://unsloth.ai/docs/get-started/fine-tuning-for-beginners/unsloth-requirements

| Method | Minimum VRAM (Unsloth) | Fits 12 GB? |
| --- | --- | --- |
| bf16 LoRA (16-bit) | **5 GB** | **Yes, easy** |
| 4-bit QLoRA | Not recommended for Qwen3.5 | Use bf16 LoRA instead |

- Unsloth provides free Colab notebooks for Qwen3.5-2B (also 0.8B and 4B).
- With 5 GB minimum, he can use longer sequences and larger batches, or train a vision-aware adapter, though vision training needs extra memory (not measured).
- The model is small enough for full-parameter training? No. Adam states alone would be far more than 12 GB VRAM (2.27B x 16 bytes ≈ 36 GB for weights+grads+fp32 optimizer, before activations). Only LoRA/QLoRA-style partial tuning is realistic.

## 11. Fit with Bubba

**Fit score: 7.0/10.**

| Skill / need | Fit | Evidence |
| --- | --- | --- |
| Memory | Good | 256k fp16 KV fits at about 5.3 GB total; LongBench v2 38.7, AA-LCR 25.6 (thinking). |
| Coding | Weak/moderate | No official coding score; small model. |
| Agentic workflow | Weak | TAU2-Bench 48.8, BFCL-V4 43.6. |
| Sub-agents | Very strong | 120-200 tok/s estimated at 4k; an ideal fast sub-agent/router/draft model. |
| Reasoning | Moderate | GPQA 51.6, MMLU-Pro 66.5 thinking; low HMMT. |
| Tool usage | Weak/moderate | BFCL-V4 43.6. |
| Sidecar fit | Good as a helper | 256k fits easily and fast; not strong enough to be the main memory brain. |
| Editability | Very strong | bf16 LoRA 5 GB fits; Apache-2.0. |

**Verdict:** not the main Bubba brain, but a strong local utility model: router/classifier, tool-call formatter, sub-agent worker, quick summarizer, draft model for speculative decoding, or trainable experiment for editing/retraining before moving to 4B. With a 2B model at 256k fp16 KV, he can run long context and still have most of the 12 GB free.

**Recommendation:** download `unsloth/Qwen3.5-2B-GGUF` UD-Q4_K_XL (1.34 GB), run non-thinking by default, test JSON/tool reliability before using it in agent loops.

## 12. Sources

1. HF model card: https://huggingface.co/Qwen/Qwen3.5-2B
2. HF config: https://huggingface.co/Qwen/Qwen3.5-2B/blob/main/config.json
3. HF licence: https://huggingface.co/Qwen/Qwen3.5-2B/blob/main/LICENSE
4. HF API metadata: https://huggingface.co/api/models/Qwen/Qwen3.5-2B
5. Qwen3.5 blog: https://qwen.ai/blog?id=qwen3.5
6. Unsloth GGUF: https://huggingface.co/unsloth/Qwen3.5-2B-GGUF
7. Unsloth Qwen3.5 guide: https://unsloth.ai/docs/models/qwen3.5/fine-tune
8. Unsloth requirements: https://unsloth.ai/docs/get-started/fine-tuning-for-beginners/unsloth-requirements
9. llama.cpp Qwen3.5 PR: https://github.com/ggml-org/llama.cpp/pull/19468
10. llama.cpp MTP PR: https://github.com/ggml-org/llama.cpp/pull/20533
11. RTX 3060 bandwidth: https://rigrunsai.com/gpu/rtx-3060-12gb
12. 3060 report: https://fitmyllm.com/reports/rtx-3060-12gb

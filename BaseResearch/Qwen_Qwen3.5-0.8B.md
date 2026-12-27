# Qwen/Qwen3.5-0.8B

Research date: 2026-12-17. Read-only research; no GPU use, no model load.

## 1. Identity and licence

| Item | Value |
| --- | --- |
| HF repo id | `Qwen/Qwen3.5-0.8B` |
| Author | Qwen team, Alibaba Cloud |
| Release date | 2026-03-02 (HF repo created 2026-02-27) |
| Licence | Apache-2.0 (exact; LICENSE file in repo) |
| Rename allowed | Yes, with copyright, licence, NOTICE and change statement. |
| Redistribute allowed | Yes, including commercial use. No trademark grant; no warranty. |

**Verification:** the repo exists on Hugging Face with complete weights (0.87B params), confirmed by API metadata. It is the smallest Qwen3.5 release.

Sources: https://huggingface.co/Qwen/Qwen3.5-0.8B ; https://huggingface.co/Qwen/Qwen3.5-0.8B/blob/main/LICENSE ; https://huggingface.co/api/models/Qwen/Qwen3.5-0.8B

## 2. Parameters, architecture, context, tokenizer

- **Total parameters:** 873,438,784 (0.873B) including vision encoder and MTP block. **Dense** (no MoE).
- **Architecture:** Causal LM with vision encoder. 24 layers: 18 Gated DeltaNet (GDN) + 6 full attention (3:1). Hidden size 1024.
  - Full attention: 8 query heads, 2 KV heads, head dim 256 (GQA), output gate.
  - GDN: 16 value heads, 16 QK heads, head dim 128, conv kernel 4.
  - FFN: SwiGLU, intermediate size 3584.
  - No sliding window. MTP: 1 layer trained.
  - RoPE: mRoPE, partial rotary 0.25, theta 10,000,000, sections [11, 11, 10].
- **Default mode:** **non-thinking by default**; thinking is optional (`enable_thinking=True`). Qwen warns it can enter thinking loops.
- **Context length:** **262,144 native** per card. No 1,010,000 YaRN extension claimed.
- **Vocab / tokenizer:** 248,320 (padded), byte-level BPE, `Qwen3_5Tokenizer`; tied embeddings: true; 201 languages.
- **Vision:** ViT, 12 layers, hidden 768, patch 16.

Sources: card, `config.json`, https://qwen.ai/blog?id=qwen3.5

## 3. Benchmarks (official card)

Non-thinking is the default; both tables are shown.

| Area | Benchmark | Non-thinking | Thinking |
| --- | --- | --- | --- |
| General | MMLU-Pro | 29.7 | 42.3 |
| General | MMLU-Redux | 48.5 | 59.5 |
| General | C-Eval | 46.4 | 50.5 |
| General | SuperGPQA | 16.9 | 21.3 |
| Reasoning | GPQA | not listed | 11.9 |
| Reasoning | HMMT Feb / Nov 2025 | not listed | not listed |
| Instruction | IFEval | 52.1 | 44.0 |
| Instruction | IFBench | not listed | 21.0 |
| Instruction | MultiChallenge | not listed | 18.9 |
| Long context | AA-LCR | not listed | 4.7 |
| Long context | LongBench v2 | not listed | 26.1 |
| Tool calling | BFCL-V4 | not listed | 25.3 |
| Agentic | TAU2-Bench | not listed | 11.6 |
| Multilingual | MMMLU | 34.1 | not listed |
| Multilingual | INCLUDE | not listed | 40.6 |
| Multilingual | Global PIQA | not listed | 59.4 |
| Multilingual | WMT24++ (chrF++) | not listed | 27.2 |
| Multilingual | MAXIFE | not listed | 39.2 |
| Math/multilingual | PolyMATH | not listed | 8.2 |

**Coding, agentic coding and vision scores are not published on the 0.8B card.** HMMT scores are also not listed.

Source: https://huggingface.co/Qwen/Qwen3.5-0.8B

## 4. Download size

| Format | Size | Source |
| --- | --- | --- |
| BF16 repo | 1.76 GB / weights about 1.52 GB | HF API: 873,432,320 BF16 params |
| Q4_K_M GGUF | **0.533 GB** | Unsloth GGUF / fitmyllm |
| UD-Q4_K_XL GGUF | 0.559 GB | Unsloth GGUF |
| Q5_K_M GGUF | 0.622 GB | Unsloth GGUF |
| Q8_0 GGUF | 0.812 GB | Unsloth GGUF |

Sources: https://huggingface.co/unsloth/Qwen3.5-0.8B-GGUF ; https://fitmyllm.com/reports/rtx-3060-12gb

## 5. KV cache and VRAM

**Formula (fp16 KV, full-attention only):**

`KV bytes = 2 (K,V) x L_full x n_kv_heads x head_dim x 2 bytes x tokens`

Here: `2 x 6 x 2 x 256 x 2 = 12,288 bytes/token` = 12 KiB/token (same as 2B).
GDN state fixed: `18 x 16 x 128 x 128 x 4 bytes` = 18.9 MB plus conv state about 1.7 MB = **~20 MB**.

| Context | FP16 KV cache (GiB) | q8_0 KV (about half) |
| --- | --- | --- |
| 4k | 48 MiB (0.047 GiB) | ~0.02 GiB |
| 32k | 384 MiB (0.375 GiB) | ~0.19 GiB |
| 128k | 1.5 GiB | ~0.75 GiB |
| 256k | 3.0 GiB | ~1.5 GiB |

**Total VRAM with Q4_K_M (0.533 GB) plus +0.80 GB runtime (estimate):**

| Context | Weights | KV fp16 | GDN state | Runtime | Total (estimate) | Fits 12 GB? |
| --- | --- | --- | --- | --- | --- | --- |
| 4k | 0.53 GB | 0.05 GiB | 0.02 GiB | 0.80 GB | **1.4 GB** | Yes |
| 32k | 0.53 GB | 0.40 GiB | 0.02 GiB | 0.80 GB | **1.8 GB** | Yes |
| 128k | 0.53 GB | 1.61 GB | 0.02 GiB | 0.80 GB | **3.0 GB** | Yes |
| 256k, fp16 KV | 0.53 GB | 3.22 GB | 0.02 GiB | 0.80 GB | **4.6 GB** | Yes |

Vision `mmproj` adds memory (estimate 0.3-1.0 GB; not measured).

## 6. Estimated speed on the owner's machine

Bandwidth 360 GB/s; 65-80% efficiency = **234-288 GB/s**.
**Formula:** `tok/s = (360 x efficiency) / bytes_read_per_token`.

At 4k: bytes = 0.533 + 0.05 + 0.02 = **0.60 GB**. Formula = 234/0.60 to 288/0.60 = **387-477 tok/s**.
That is a bandwidth ceiling. For a 0.8B model, llama.cpp overhead (sampling, graph launch, CPU work) will dominate. Estimated range: **200-350 tok/s at 4k**.
At 32k: bytes = 0.533 + 0.40 + 0.02 = **0.96 GB**. Formula = **245-301 tok/s**. Estimated range: **150-260 tok/s at 32k**.

Prompt read speed (estimate, no 3060 measurement found): **2,000-3,500 tok/s at 4k**, **900-1,800 tok/s at 32k**.

No third-party RTX 3060 measurement was found for Qwen3.5-0.8B. All speed figures are estimates from bandwidth math.

Sources: https://rigrunsai.com/gpu/rtx-3060-12gb

## 7. What can be edited and how easy

| Part | Editable? | Ease | Notes |
| --- | --- | --- | --- |
| Weights | Yes, full safetensors | Easy | Apache-2.0; rename allowed. |
| Experts | No experts | n/a | Dense. |
| Layers | Yes in code | Hard | Change needs retraining. |
| Attention | Open code (GDN + full) | Hard | 18 GDN + 6 full fixed. |
| KV cache layout | Quantize/offload | Easy | 256k fp16 KV fits easily. |
| Tokenizer | 248,320 BPE | Easy to resize, moderate to retrain | Tied embeddings. |
| Embeddings | Yes, tied | Moderate | New tokens need training. |
| Context extension | 262k native; no YaRN claim | Moderate/hard | Do not assume 1M; test if needed. |
| Architecture changes | Source available | Hard | Needs retraining; feasible only at small scale. |
| Full retraining | Not on 12 GB in Adam | No | 0.87B Adam states need roughly 14 GB before activations (0.87B x 16 bytes); does not fit 12 GB. |
| Partial retraining (LoRA) | Yes | Easy | Unsloth bf16 LoRA minimum 3 GB; fits easily. |

## 8. What it already has

- Dense hybrid GDN + full attention.
- MTP block.
- Non-thinking default; thinking optional.
- Tool calling format and agentic template support (low scores).
- Vision encoder.
- 262,144 native context.
- ChatML-style template with `<think>` and XML `<tool_call>` blocks.
- 201 languages.

## 9. What cannot be added / limits

- **Too weak for main agent work:** MMLU-Pro 29.7 default, GPQA 11.9, BFCL-V4 25.3, TAU2-Bench 11.6, LongBench v2 26.1, AA-LCR 4.7. It will fail complex reasoning, tool selection and long-memory tasks.
- **No published coding/vision scores:** do not assume coding ability.
- **Thinking loops:** Qwen explicitly notes the smallest models can loop in thinking mode. Keep it in non-thinking mode for utility tasks.
- **Fixed architecture:** no MoE, no audio, no 1M context claim.
- **Llama.cpp gaps:** needs recent llama.cpp for Qwen3.5; vision needs `mmproj`; MTP support may need extra flags.
- **Licence:** Apache-2.0 notice/trademark/warranty limits apply.
- **Not verified:** all speeds; fine-tune quality; 256k output quality.

## 10. Fine-tune support on his card

Sources: https://unsloth.ai/docs/models/qwen3.5/fine-tune ; https://unsloth.ai/docs/get-started/fine-tuning-for-beginners/unsloth-requirements

| Method | Minimum VRAM (Unsloth) | Fits 12 GB? |
| --- | --- | --- |
| bf16 LoRA (16-bit) | **3 GB** | **Yes, very easy** |
| 4-bit QLoRA | Not recommended for Qwen3.5 | Use bf16 LoRA instead |

- Unsloth provides a free Colab notebook for Qwen3.5-0.8B.
- At 3 GB minimum, this is the safest model for learning the Qwen3.5 LoRA path on Windows + CUDA before moving to 2B or 4B.
- Full training is not realistic on 12 GB; LoRA is.

## 11. Fit with Bubba

**Fit score: 5.2/10.**

| Skill / need | Fit | Evidence |
| --- | --- | --- |
| Memory | Poor as main brain | LongBench v2 26.1, AA-LCR 4.7; 256k cache fits, but recall quality is weak. |
| Coding | Poor/unknown | No official coding score. |
| Agentic workflow | Poor | TAU2-Bench 11.6, BFCL-V4 25.3. |
| Sub-agents | Strong as a tiny helper | 200-350 tok/s estimated; good for classification, routing, drafting, parsing, rewriting. |
| Reasoning | Poor | MMLU-Pro 29.7 default; GPQA 11.9. |
| Tool usage | Poor | BFCL-V4 25.3. |
| Sidecar fit | Utility only | Long context fits but quality is too low for J-Space/graph RAG main reasoning. |
| Editability | Very strong | 3 GB LoRA; Apache-2.0; fast iteration. |

**Verdict:** a testbed and utility model, not a Bubba base. Its real value is that he can train it on the 3060 with almost no memory pressure, verify the full loop (LoRA, merge, GGUF, llama.cpp, rename, licence notice), and then repeat on 2B/4B. It can also serve as a router or draft model later.

## 12. Sources

1. HF model card: https://huggingface.co/Qwen/Qwen3.5-0.8B
2. HF config: https://huggingface.co/Qwen/Qwen3.5-0.8B/blob/main/config.json
3. HF licence: https://huggingface.co/Qwen/Qwen3.5-0.8B/blob/main/LICENSE
4. HF API metadata: https://huggingface.co/api/models/Qwen/Qwen3.5-0.8B
5. Qwen3.5 blog: https://qwen.ai/blog?id=qwen3.5
6. Unsloth GGUF: https://huggingface.co/unsloth/Qwen3.5-0.8B-GGUF
7. Unsloth Qwen3.5 guide: https://unsloth.ai/docs/models/qwen3.5/fine-tune
8. Unsloth requirements: https://unsloth.ai/docs/get-started/fine-tuning-for-beginners/unsloth-requirements
9. llama.cpp Qwen3.5 PR: https://github.com/ggml-org/llama.cpp/pull/19468
10. llama.cpp MTP PR: https://github.com/ggml-org/llama.cpp/pull/20533
11. RTX 3060 bandwidth: https://rigrunsai.com/gpu/rtx-3060-12gb
12. 3060 report: https://fitmyllm.com/reports/rtx-3060-12gb

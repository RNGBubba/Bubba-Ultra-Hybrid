# Qwen/Qwen3-8B

Research date: 2026-12-17. Read-only research; no GPU use, no model load.

## 1. Identity and licence

| Item | Value |
| --- | --- |
| HF repo id | `Qwen/Qwen3-8B` |
| Author | Qwen team, Alibaba Cloud |
| Release date | 2025-04-29 |
| Licence | Apache-2.0 (exact; LICENSE file in repo) |
| Rename allowed | Yes, with copyright, licence, NOTICE and change statement. |
| Redistribute allowed | Yes, including commercial use. No trademark grant; no warranty. |

Sources: https://huggingface.co/Qwen/Qwen3-8B ; https://huggingface.co/Qwen/Qwen3-8B/blob/main/LICENSE ; https://huggingface.co/api/models/Qwen/Qwen3-8B

## 2. Parameters, architecture, context, tokenizer

- **Total parameters:** 8,190,735,360 (8.19B). **Dense** (no MoE).
- **Architecture:** Standard decoder-only Transformer (Qwen3 dense). 36 layers, hidden size 4096, 32 query heads, 8 KV heads, head dim 128 (GQA), FFN intermediate 12,288 (SwiGLU), RMSNorm. `tie_word_embeddings=false`.
  - Full attention, no sliding window, no GDN/Mamba/MLA.
  - No MTP, no vision.
  - RoPE theta 1,000,000.
- **Context length:** 32,768 native (config max position 40,960); officially extensible to 131,072 with YaRN. Longer is not officially supported.
- **Vocab / tokenizer:** 151,936 byte-level BPE (`Qwen2Tokenizer`); 119 languages.
- **Modes:** thinking (default) and non-thinking (`enable_thinking`, `/think`, `/no_think`).

Sources: https://huggingface.co/Qwen/Qwen3-8B ; config; https://qwenlm.github.io/blog/qwen3/ ; https://arxiv.org/abs/2505.09388

## 3. Benchmarks

Official Qwen3-8B table (thinking mode):

| Area | Benchmark | Score |
| --- | --- | --- |
| General | MMLU-Redux | 87.5 |
| General | C-Eval | 83.4 |
| General | LiveBench | 67.1 |
| Reasoning | GPQA Diamond | 62.0 |
| Reasoning | MATH-500 | 97.4 |
| Reasoning | AIME 2024 / 2025 | 76.0 / 67.3 |
| Reasoning | ZebraLogic | 84.8 |
| Reasoning | AutoLogi | 89.1 |
| Coding | LiveCodeBench v5 | 57.5 |
| Coding | CodeForces rating | 1785 |
| Instruction | IFEval | 85.0 |
| Instruction | Arena-Hard | 85.8 |
| Instruction | Multi-IF | 71.2 |
| Tool calling | BFCL v3 | 68.1 |
| Multilingual | MMMLU | 74.4 |
| Multilingual | INCLUDE | 67.8 |
| Multilingual math | PolyMATH | 42.7 |

Third-party (labelled): benchmarkalmanac lists BFCL V4 42.6% for Qwen3-8B. Different evaluation version from the official BFCL v3 68.1; keep them separate.

Sources: https://huggingface.co/Qwen/Qwen3-8B ; https://benchmarkalmanac.com/benchmarks/bfcl-v4

## 4. Download size

| Format | Size | Source |
| --- | --- | --- |
| BF16 safetensors | **16.4 GB** | HF API / card |
| Q4_K_M GGUF | **5.03 GB** | specpicks 8B 3060 guide |
| Q8_0 GGUF | 8.71 GB | specpicks / Unsloth GGUF |
| UD-Q4_K_XL GGUF | standard Unsloth dynamic variant (about 5.2 GB; exact size not read) | Unsloth GGUF |

Sources: https://huggingface.co/unsloth/Qwen3-8B-GGUF ; https://specpicks.com/best-local-llm-for-rtx-3060-12gb

## 5. KV cache and VRAM

**Formula (fp16 full attention):**

`KV bytes = 2 (K,V) x L x n_kv_heads x head_dim x 2 bytes x tokens`

Here: `2 x 36 x 8 x 128 x 2 = 147,456 bytes/token` = 144 KiB/token.

| Context | FP16 KV cache (GiB) | q8_0 KV (about half) | q4_0 KV (about quarter) |
| --- | --- | --- | --- |
| 4k | 0.5625 GiB (576 MiB) | ~0.28 GiB | ~0.14 GiB |
| 32k | 4.50 GiB | ~2.25 GiB | ~1.13 GiB |
| 128k | 18.0 GiB | ~9.0 GiB | ~4.5 GiB |
| 256k | 36.0 GiB | ~18.0 GiB | ~9.0 GiB (still beyond trained context) |

**Total VRAM with Q4_K_M (5.03 GB) plus +0.80 GB runtime (estimate):**

| Context | Weights | KV fp16 | Runtime | Total (estimate) | Fits 12 GB? |
| --- | --- | --- | --- | --- | --- |
| 4k | 5.03 GB | 0.60 GB | 0.80 GB | **6.4 GB** | **Yes** |
| 32k | 5.03 GB | 4.83 GB | 0.80 GB | **10.7 GB** | **Yes**, tight |
| 32k, q8_0 KV | 5.03 GB | ~2.42 GB | 0.80 GB | **8.3 GB** | Yes, comfortable |
| 128k, q8_0 KV | 5.03 GB | ~9.66 GB | 0.80 GB | **15.5 GB** | No |
| 256k, q4_0 KV | 5.03 GB | ~9.66 GB | 0.80 GB | **15.5 GB** | No; also unsupported context |

## 6. Estimated speed on the owner's machine

GPU bandwidth 360 GB/s; 65-80% efficiency = **234-288 GB/s**.
**Formula (decode):** `tok/s = (360 x efficiency) / bytes_read_per_token`.

Third-party RTX 3060 12 GB measurements:
- tyolab: **55.2 tok/s at 4k**, 42.0 at 16k, **31.9 at 32k**; prompt **1,696.8 tok/s at 4k**, 1,119.2 at 16k, **764.7 at 32k**.
- fitmyllm 3060 report: 62.2 tok/s at 4k.
- specpicks: median 48.6 tok/s across 4 measured runs (range roughly 45-62).
- Another tyolab figure for Qwen3-8B Q4_K_M: 59.5 tok/s at 4k.

Bandwidth math check:
- 4k: bytes = 5.03 + 0.60 = 5.63 GB → 234/5.63 to 288/5.63 = **42-51 tok/s** by formula. Measured 48.6-62.2 sits at or above the 80% line (near 85-95% efficiency).
- 32k: bytes = 5.03 + 4.83 = 9.86 GB → 234/9.86 to 288/9.86 = **24-29 tok/s** by formula; measured 31.9 is slightly above.

**Reported/estimated ranges at 4k: 49-62 tok/s** (treat as third-party measurements from different CPU/RAM setups). **At 32k: 28-35 tok/s** (estimate from bandwidth + one measured 31.9).

Prompt read: measured **1,697 at 4k**, **1,119 at 16k**, **765 at 32k**. No direct 3060 measurement on his exact i5-6600K.

**All figures are estimates or third-party observations, not tests on his PC.**

Sources: https://www.tyolab.com/blog/2026/05/11-64gb-ram-12gb-vram-the-honest-local-llm-benchmark ; https://fitmyllm.com/reports/rtx-3060-12gb ; https://specpicks.com/best-local-llm-for-rtx-3060-12gb ; https://rigrunsai.com/gpu/rtx-3060-12gb

## 7. What can be edited and how easy

| Part | Editable? | Ease | Notes |
| --- | --- | --- | --- |
| Weights | Yes, full safetensors | Easy | Apache-2.0. |
| Experts | No experts (dense) | n/a | Adding MoE needs retraining. |
| Layers | Yes in code | Hard | Depth pruning needs retraining. |
| Attention | Standard full attention | Moderate | Code is simple; changing heads/layers needs retraining. |
| KV cache layout | Quantize/offload in llama.cpp | Easy | q8 KV makes 32k comfortable. |
| Tokenizer | 151,936 BPE | Moderate | Resize/add tokens; new tokens need training. |
| Embeddings | Yes, untied | Moderate | Input/output separate. |
| Context extension | YaRN to 128k | Easy config; validated to 128k | 32k native; beyond 128k unsupported. |
| Architecture changes | Source available | Hard | Retraining required. |
| Full retraining | No | No | 8.19B far above 12 GB VRAM + 32 GB RAM for full optimizer states. |
| Partial retraining | QLoRA fits | Easy/moderate | QLoRA minimum 6 GB; bf16 LoRA 22 GB does not fit. |

## 8. What it already has

- Dense Transformer with GQA, full attention.
- Thinking (default) and non-thinking modes.
- Tool calling via Qwen-Agent (BFCL v3 68.1).
- 32k native; YaRN to 128k.
- 119 languages.
- ChatML template with `<think>` and Hermes-style `<tool_call>` JSON blocks.
- No MoE, vision, audio or MTP.

## 9. What cannot be added / limits

- **No MoE/vision/audio/MTP** in this model; adding needs training.
- **Context limit:** 32k native, 128k YaRN. 256k unsupported; at 32k fp16 KV is 4.5 GiB, so use q8 KV to keep headroom.
- **Speed:** meets 50+ at 4k only near the top of third-party results (49-62); drops to about 32 tok/s at 32k, below the 50+ goal at long context.
- **Fine-tune:** QLoRA fits, but QLoRA is less accurate than bf16 LoRA; bf16 LoRA needs 22 GB and does not fit.
- **Support:** standard GGUF works in llama.cpp. Early Qwen3 GGUFs had a tokenizer/chat-template issue; use current Unsloth GGUF. Tool parser is needed for structured calls.
- **Licence:** Apache-2.0 notice/trademark/warranty limits.
- **Not verified:** Windows QLoRA memory; exact speed on his CPU; q4 KV quality.

## 10. Fine-tune support on his card

Sources: https://unsloth.ai/docs/get-started/fine-tuning-for-beginners/unsloth-requirements ; https://unsloth.ai/docs/models/tutorials/qwen3-how-to-run-and-fine-tune

| Method | Minimum VRAM (Unsloth) | Fits 12 GB? |
| --- | --- | --- |
| bf16 LoRA (16-bit) | **22 GB** | **No** |
| 4-bit QLoRA | **6 GB** | **Yes** |

- Unsloth lists Qwen3-8B at 6 GB for QLoRA and 22 GB for bf16 LoRA. Qwen3 models get Unsloth's 2x faster training and 70% less VRAM claims in general.
- QLoRA needs the 16.4 GB BF16 checkpoint downloaded first, then quantizes to 4-bit on load.
- Practical QLoRA config on 12 GB: short sequences (1024-2048), batch 1, gradient accumulation, target attention + MLP projections.

## 11. Fit with Bubba

**Fit score: 7.4/10.**

| Skill / need | Fit | Evidence |
| --- | --- | --- |
| Memory | Moderate | 32k native/128k YaRN; 32k fits with q8 KV (8.3 GB). No 256k. |
| Coding | Good | LiveCodeBench v5 57.5, CodeForces 1785. |
| Agentic workflow | Good | BFCL v3 68.1. |
| Sub-agents | Good at short context | 49-62 tok/s at 4k; drops to ~32 at 32k, below 50. |
| Reasoning | Good | GPQA 62.0, AIME25 67.3, MMLU-Redux 87.5. |
| Tool usage | Good | BFCL v3 68.1 thinking, general tool-call template. |
| Sidecar fit | Moderate | 32k only; 128k does not fit 12 GB; no hybrid attention/vision/MTP. |
| Editability | Good | QLoRA 6 GB fits; standard Transformer; Apache-2.0. |

**Verdict:** the best "classic" 8B option: stable, fast at 4k, QLoRA-trainable, simple architecture, and fits 32k with q8 KV. It is beaten by Qwen3.5-9B/4B on context, hybrid attention, vision, MTP and agentic scores, but it remains a good fallback if he wants a conventional Transformer and QLoRA training on the card.

## 12. Sources

1. HF model card: https://huggingface.co/Qwen/Qwen3-8B
2. HF config: https://huggingface.co/Qwen/Qwen3-8B/blob/main/config.json
3. HF licence: https://huggingface.co/Qwen/Qwen3-8B/blob/main/LICENSE
4. Qwen3 blog: https://qwenlm.github.io/blog/qwen3/
5. Qwen3 technical report: https://arxiv.org/abs/2505.09388
6. Unsloth GGUF: https://huggingface.co/unsloth/Qwen3-8B-GGUF
7. Unsloth Qwen3 guide: https://unsloth.ai/docs/models/tutorials/qwen3-how-to-run-and-fine-tune
8. Unsloth requirements: https://unsloth.ai/docs/get-started/fine-tuning-for-beginners/unsloth-requirements
9. Third-party BFCL V4: https://benchmarkalmanac.com/benchmarks/bfcl-v4
10. 3060 speeds (tyolab): https://www.tyolab.com/blog/2026/05/11-64gb-ram-12gb-vram-the-honest-local-llm-benchmark
11. 3060 report (fitmyllm): https://fitmyllm.com/reports/rtx-3060-12gb
12. 3060 guide (specpicks): https://specpicks.com/best-local-llm-for-rtx-3060-12gb
13. RTX 3060 bandwidth: https://rigrunsai.com/gpu/rtx-3060-12gb

# Qwen/Qwen3-30B-A3B-Instruct-2507

Research date: 2026-12-17. Read-only research; no GPU use, no model load.

## 1. Identity and licence

| Item | Value |
| --- | --- |
| HF repo id | `Qwen/Qwen3-30B-A3B-Instruct-2507` |
| Author | Qwen team, Alibaba Cloud |
| Release date | 2025-07-29 (HF repo created 2025-07-28) |
| Licence | Apache-2.0 (exact; LICENSE file in repo) |
| Rename allowed | Yes, with copyright, licence, NOTICE and change statement. |
| Redistribute allowed | Yes, including commercial use. No trademark grant; no warranty. |

Sources: https://huggingface.co/Qwen/Qwen3-30B-A3B-Instruct-2507 ; https://huggingface.co/Qwen/Qwen3-30B-A3B-Instruct-2507/blob/main/LICENSE ; https://huggingface.co/api/models/Qwen/Qwen3-30B-A3B-Instruct-2507

## 2. Parameters, architecture, context, tokenizer

- **Total parameters:** 30,532,122,624 (30.53B). **Active:** 3.3B per token.
- **Architecture:** Sparse MoE decoder-only Transformer (Qwen3 MoE). 48 layers, hidden size 2048.
  - Attention: 32 query heads, 4 KV heads, head dim 128 (GQA), full attention; 48 layers all have attention + MoE. No sliding window, no GDN/Mamba/MLA.
  - MoE: **128 experts**, top-8 routed, **no shared expert**, expert intermediate size 768; every layer is MoE.
  - FFN: SwiGLU. RMSNorm. `tie_word_embeddings=false`.
  - No MTP, no vision.
  - RoPE theta 10,000,000.
- **Context length:** **262,144 native**. Extensible to 1,010,000 via Dual Chunk Attention (DCA) / MInference, but Qwen's Unsloth guide says 1M requires about **240 GB GPU memory** for KV/overhead, so it is not practical here.
- **Vocab / tokenizer:** 151,936 byte-level BPE (`Qwen2Tokenizer`); 119 languages.
- **Mode:** **non-thinking only.** The 2507 update removed thinking mode (the separate Thinking variants are different repos). Tool calling and long context improved versus the original Qwen3-30B-A3B.

Sources: https://huggingface.co/Qwen/Qwen3-30B-A3B-Instruct-2507 ; config; Qwen3-2507 docs https://qwen.readthedocs.io/en/latest/ ; https://unsloth.ai/docs/models/tutorials/qwen3-how-to-run-and-fine-tune/qwen3-2507

## 3. Benchmarks (official Qwen3-30B-A3B-Instruct-2507 card)

| Area | Benchmark | Score |
| --- | --- | --- |
| General | MMLU-Pro | 78.4 |
| General | MMLU-Redux | 89.3 |
| General | SuperGPQA | 53.4 |
| General | LiveBench | 69.0 |
| Reasoning | GPQA Diamond | 70.4 |
| Reasoning | AIME25 | 61.3 |
| Reasoning | HMMT25 | 43.0 |
| Reasoning | ZebraLogic | 90.0 |
| Coding | LiveCodeBench v6 | 43.2 |
| Coding | MultiPL-E | 83.8 |
| Coding | Aider-Polyglot | 35.6 |
| Instruction | IFEval | 84.7 |
| Instruction | Arena-Hard v2 | 69.0 |
| Writing | Creative Writing | 86.0 |
| Writing | WritingBench | 85.5 |
| Tool calling | BFCL-v3 | 65.1 |
| Agentic | TAU1 Retail / Airline | 59.1 / 40.0 |
| Agentic | TAU2 Retail / Airline / Telecom | 57.0 / 38.0 / 12.3 |
| Instruction | MultiIF | 67.9 |
| Multilingual | MMLU-ProX | 72.0 |
| Multilingual | INCLUDE | 71.9 |
| Multilingual math | PolyMATH | 43.1 |
| Long context | RULER 1M average (DCA) | 86.8 |
| Long context | RULER at 4k / 256k / 1M | 98.0 / 82.5 / 72.8 |

Source: https://huggingface.co/Qwen/Qwen3-30B-A3B-Instruct-2507

## 4. Download size

| Format | Size | Source |
| --- | --- | --- |
| BF16 safetensors | **61.08 GB** | HF API / card |
| Q4_K_M GGUF | **18.6 GB** | Unsloth GGUF |
| UD-Q4_K_XL GGUF | 17.7 GB | Unsloth GGUF |
| UD-Q3_K_XL GGUF | 13.8 GB | Unsloth GGUF |
| UD-Q2_K_XL GGUF | 11.8 GB | Unsloth GGUF |
| Q8_0 GGUF | 32.5 GB | Unsloth GGUF |

Sources: https://huggingface.co/unsloth/Qwen3-30B-A3B-Instruct-2507-GGUF ; HF API

## 5. KV cache and VRAM

**Formula (fp16 full attention):**

`KV bytes = 2 (K,V) x L x n_kv_heads x head_dim x 2 bytes x tokens`

Here: `2 x 48 x 4 x 128 x 2 = 98,304 bytes/token` = 96 KiB/token.

| Context | FP16 KV cache (GiB) | q8_0 KV (about half) | q4_0 KV (about quarter) |
| --- | --- | --- | --- |
| 4k | 0.375 GiB (384 MiB) | ~0.19 GiB | ~0.09 GiB |
| 32k | 3.00 GiB | ~1.5 GiB | ~0.75 GiB |
| 128k | 12.0 GiB | ~6.0 GiB | ~3.0 GiB |
| 256k | 24.0 GiB | ~12.0 GiB | ~6.0 GiB |

**Total VRAM with Q4_K_M (18.6 GB) plus +0.80 GB runtime (estimate):**

| Context | Weights | KV fp16 | Runtime | Total (estimate) | Fits 12 GB? |
| --- | --- | --- | --- | --- | --- |
| 4k | 18.6 GB | 0.40 GB | 0.80 GB | **19.8 GB** | **No** (needs 12 GB VRAM + ~8 GB RAM) |
| 32k | 18.6 GB | 3.22 GB | 0.80 GB | **22.6 GB** | **No** (needs ~11 GB RAM beyond VRAM) |
| 128k | 18.6 GB | 12.88 GB | 0.80 GB | **32.3 GB** | No |
| 256k, fp16 KV | 18.6 GB | 25.77 GB | 0.80 GB | **45.2 GB** | No (exceeds 44 GB VRAM+RAM) |
| 256k, q8_0 KV | 18.6 GB | ~12.9 GB | 0.80 GB | **32.3 GB** | No; needs offload |

At Q4, 18.6 GB is larger than 12 GB VRAM, so it must run with partial offload. With UD-Q2_K_XL (11.8 GB) it nearly fits VRAM and the 256k KV still must be quantized or offloaded.

## 6. Estimated speed on the owner's machine

This MoE activates about 3.3B parameters per token, but the full 18.6 GB Q4 weights cannot fit in 12 GB VRAM, so active experts must be fetched from RAM for some layers. Speed is limited by his i5-6600K and DDR4 RAM, not just the 3060.

- GPU bandwidth 360 GB/s; 234-288 GB/s at 65-80%.
- **Formula (decode):** `tok/s = (360 x efficiency) / bytes_read_per_token`.
- Active Q4 bytes per token ≈ 3.3B x 4.9 bits / 8 ≈ **2.0 GB** (estimate from active parameter count and Q4 size ratio).
- **Full-VRAM ceiling (hypothetical, the model does not fit):** 234 / 2.0 to 288 / 2.0 = **117-144 tok/s**.
- RAM bandwidth on his PC is not recorded. Assume 20-30 GB/s practical (estimate). With many experts offloaded, effective bandwidth is well below VRAM speed.

**Estimate (offloaded, below the ceiling):** **10-22 tok/s decode at 4k**, **8-18 tok/s at 32k**; prompt read **60-200 tok/s at 4k**, **40-140 tok/s at 32k** (rough). That misses the 50+ tok/s goal.

**Reference measurements, not directly comparable (faster CPU/RAM or smaller quant):**
- toolscore.net: Qwen3-30B-A3B-2507 **UD-Q2_K_XL (11.8 GB)** on RTX 3060 12 GB + Ryzen 7 7800X3D + DDR5, 32k: **77.3 tok/s generation, 859 tok/s prompt**.
- canrunllm estimates 42 tok/s (range 29-55) for a 3060 12 GB with DDR5-5600 and 11.6 GB VRAM + 9 GB RAM; this assumes faster RAM than his DDR4 and is a model estimate, not a measurement.
- A community post claims Qwen3-30B-A3B Q4_K_M at 116 tok/s on a 3060 2k context (localmaxxing, unverified and likely with very different setup/quant); not used for the estimate.

Sources: https://toolscore.net/insights/3060-12gb-moe-recipes ; https://unsloth.ai/docs/models/tutorials/qwen3-how-to-run-and-fine-tune/qwen3-2507 ; https://rigrunsai.com/gpu/rtx-3060-12gb

## 7. What can be edited and how easy

| Part | Editable? | Ease | Notes |
| --- | --- | --- | --- |
| Weights | Yes, full safetensors | Easy | Apache-2.0. |
| Experts | 128 experts, top-8, no shared expert | Moderate (prune/merge) / hard (retrain) | Expert pruning could shrink 30.5B to fit 12 GB; quality recovery needs training. Router can be frozen or retrained. |
| Layers | Yes in code | Hard | 48 layers; depth pruning needs retraining. |
| Attention | Standard full attention, GQA | Moderate | Simple code; changing heads/layers needs retraining. |
| KV cache layout | Quantize/offload | Easy | q8/q4 KV cuts the 24 GiB 256k cache. |
| Tokenizer | 151,936 BPE | Moderate | Resize/add tokens; new tokens need training. |
| Embeddings | Yes, untied | Moderate | Input/output separate. |
| Context extension | 256k native; 1M with DCA/MInference | Hard | 1M needs ~240 GB GPU memory per Qwen/Unsloth; not practical here. |
| Architecture changes | Source available | Hard | Retraining required. |
| Full retraining | Not on this card | No | 30.53B: impossible with 12 GB VRAM + 32 GB RAM. |
| Partial retraining | QLoRA only, needs ~30 GB | No | Unsloth 2507 QLoRA guide: about 30 GB VRAM; original 30B-A3B about 17.5 GB. See section 10. |

## 8. What it already has

- Sparse MoE: 128 experts, top-8, 3.3B active.
- 262,144 native context; RULER 256k 82.5; 1M with DCA (about 240 GB GPU memory).
- Non-thinking only.
- Strong instruction following, writing, general knowledge, tool calling and agentic scores.
- ChatML template with tool-call blocks; Qwen-Agent/MCP integration.
- 119 languages.
- No vision, no audio, no MTP, no hybrid attention.

## 9. What cannot be added / limits

- **VRAM/speed:** Q4 18.6 GB exceeds 12 GB; partial offload is required. Estimated 10-22 tok/s at 4k, below 50+.
- **No thinking mode** in this 2507 Instruct model. If thinking is needed, use Qwen3.5-9B/4B or Qwen3-30B-A3B-Thinking-2507 (not this file).
- **No vision/MoE-MTP/audio.**
- **1M context not practical:** DCA/MInference needs about 240 GB GPU memory per Qwen docs; 256k fp16 KV is 24 GiB, so even 256k needs q8/q4 KV and offload.
- **Training limit:** Unsloth's 2507 guide reports about 30 GB VRAM for QLoRA; 12 GB is not enough.
- **Llama.cpp:** standard MoE GGUF works; partial offload flags must be tuned; tool calls need a parser.
- **Licence:** Apache-2.0 notice/trademark/warranty limits.
- **Not verified:** exact tok/s on i5-6600K + DDR4; 256k with q4 KV on 12 GB + 32 GB; expert-pruned quality.

## 10. Fine-tune support on his card

Sources: https://unsloth.ai/docs/models/tutorials/qwen3-how-to-run-and-fine-tune/qwen3-2507 ; https://unsloth.ai/docs/get-started/fine-tuning-for-beginners/unsloth-requirements

| Method | Minimum VRAM (Unsloth) | Fits 12 GB? |
| --- | --- | --- |
| 4-bit QLoRA (2507) | **30 GB VRAM** | **No** |
| 4-bit QLoRA (original 30B-A3B) | 17.5 GB VRAM | No |
| bf16 LoRA (general 30B-class table, 32B row: 76 GB) | ~76 GB | No |

- Unsloth says the 2507 MoE needs about 30 GB VRAM for QLoRA, and QLoRA requires downloading the full 61.08 GB BF16 checkpoint first.
- There is no 12 GB fine-tune path. The only way to fine-tune this model locally would be later quantization-aware or offloaded training experiments, not an official supported recipe.

## 11. Fit with Bubba

**Fit score: 6.5/10.**

| Skill / need | Fit | Evidence |
| --- | --- | --- |
| Memory | Strong in quality | 256k native, RULER 256k 82.5, INCLUDE 71.9; but 24 GiB fp16 KV at 256k is too large for the card. |
| Coding | Moderate/good | LiveCodeBench v6 43.2, Aider-Polyglot 35.6, MultiPL-E 83.8. Qwen3.5-9B has much higher LCB v6 (65.6). |
| Agentic workflow | Good | TAU1 Retail 59.1, TAU2 Retail 57.0, BFCL-v3 65.1. |
| Sub-agents | Weak on speed | 10-22 tok/s estimated; too slow for multi-agent loops on this PC. |
| Reasoning | Good | GPQA 70.4, AIME25 61.3, MMLU-Pro 78.4; but non-thinking only. |
| Tool usage | Good | BFCL-v3 65.1, TAU2. |
| Sidecar fit | Moderate | 256k requires q4 KV (6 GiB) plus offloaded 18.6 GB weights; heavy but possible in 44 GB combined; speed drops. |
| Editability | Moderate | MoE expert pruning is possible; no 12 GB training; Apache-2.0. |

**Verdict:** strong 2025 non-thinking MoE with good instruction following, tool calling and native 256k, but on this card it cannot reach 50+ tok/s and cannot be fine-tuned. Qwen3.5-9B/4B beat it on coding, reasoning, speed, vision and local fit. It is worth trying with Q4 if he wants a larger "quality check" model, or if he later upgrades RAM/CPU.

## 12. Sources

1. HF model card: https://huggingface.co/Qwen/Qwen3-30B-A3B-Instruct-2507
2. HF config: https://huggingface.co/Qwen/Qwen3-30B-A3B-Instruct-2507/blob/main/config.json
3. HF licence: https://huggingface.co/Qwen/Qwen3-30B-A3B-Instruct-2507/blob/main/LICENSE
4. Unsloth GGUF: https://huggingface.co/unsloth/Qwen3-30B-A3B-Instruct-2507-GGUF
5. Unsloth Qwen3-2507 guide: https://unsloth.ai/docs/models/tutorials/qwen3-how-to-run-and-fine-tune/qwen3-2507
6. Unsloth requirements: https://unsloth.ai/docs/get-started/fine-tuning-for-beginners/unsloth-requirements
7. Qwen3 docs (1M DCA GPU memory): https://qwen.readthedocs.io/en/latest/
8. 3060 MoE recipe measurements (Q2, faster CPU): https://toolscore.net/insights/3060-12gb-moe-recipes
9. RTX 3060 bandwidth: https://rigrunsai.com/gpu/rtx-3060-12gb

# Qwen/Qwen3-4B

Research date: 2026-12-17. Read-only research; no GPU use, no model load.

## 1. Identity and licence

| Item | Value |
| --- | --- |
| HF repo id | `Qwen/Qwen3-4B` |
| Author | Qwen team, Alibaba Cloud |
| Release date | 2025-04-29 |
| Licence | Apache-2.0 (exact; LICENSE file in repo) |
| Rename allowed | Yes, with copyright, licence, NOTICE and change statement. |
| Redistribute allowed | Yes, including commercial use. No trademark grant; no warranty. |

Sources: https://huggingface.co/Qwen/Qwen3-4B ; https://huggingface.co/Qwen/Qwen3-4B/blob/main/LICENSE ; https://huggingface.co/api/models/Qwen/Qwen3-4B

## 2. Parameters, architecture, context, tokenizer

- **Total parameters:** 4,022,468,096 (4.02B). **Dense** (no MoE).
- **Architecture:** Standard decoder-only Transformer (Qwen3 dense). 36 layers, hidden size 2560, 32 query heads, 8 KV heads, head dim 128 (GQA), FFN intermediate 9728 (SwiGLU), RMSNorm. `tie_word_embeddings=true`.
  - Full attention, no sliding window, no GDN/Mamba/MLA.
  - No MTP, no vision.
  - RoPE theta 1,000,000.
- **Context length:** 32,768 native (config max position 40,960); officially extensible to 131,072 with YaRN. Longer is not officially supported.
- **Vocab / tokenizer:** 151,936 byte-level BPE (`Qwen2Tokenizer`); 119 languages.
- **Modes:** thinking (default) and non-thinking (`enable_thinking`, `/think`, `/no_think`).

Sources: https://huggingface.co/Qwen/Qwen3-4B ; config; https://qwenlm.github.io/blog/qwen3/ ; https://arxiv.org/abs/2505.09388

## 3. Benchmarks

Official Qwen3-4B table (thinking mode):

| Area | Benchmark | Score |
| --- | --- | --- |
| General | MMLU-Redux | 83.7 |
| General | C-Eval | 77.5 |
| General | LiveBench | 63.6 |
| Reasoning | GPQA Diamond | 55.9 |
| Reasoning | MATH-500 | 97.0 |
| Reasoning | AIME 2024 / 2025 | 73.8 / 65.6 |
| Reasoning | ZebraLogic | 81.0 |
| Reasoning | AutoLogi | 87.9 |
| Coding | LiveCodeBench v5 | 54.2 |
| Coding | CodeForces rating | 1671 |
| Instruction | IFEval | 81.9 |
| Instruction | Arena-Hard | 76.6 |
| Instruction | Multi-IF | 66.3 |
| Tool calling | BFCL v3 | 65.9 |
| Multilingual | MMMLU | 69.8 |
| Multilingual | INCLUDE | 61.8 |
| Multilingual | MT-AIME | 60.7 |
| Multilingual math | PolyMATH | 40.0 |
| Logic | MLogiQA | 65.9 |

Source: https://huggingface.co/Qwen/Qwen3-4B

## 4. Download size

| Format | Size | Source |
| --- | --- | --- |
| BF16 safetensors | **8.06 GB** | HF API |
| Q4_K_M GGUF | **2.50 GB** | Unsloth Qwen3-4B-GGUF quant table |
| UD-Q4_K_XL GGUF | 2.55 GB | Unsloth Qwen3-4B-GGUF |
| Q5_K_M GGUF | 2.89 GB | Unsloth Qwen3-4B-GGUF |

Sources: https://huggingface.co/unsloth/Qwen3-4B-GGUF ; https://huggingface.co/Qwen/Qwen3-4B

## 5. KV cache and VRAM

**Formula (fp16 full attention):**

`KV bytes = 2 (K,V) x L x n_kv_heads x head_dim x 2 bytes x tokens`

Here: `2 x 36 x 8 x 128 x 2 = 147,456 bytes/token` = 144 KiB/token (same KV layout as Qwen3-8B).

| Context | FP16 KV cache (GiB) | q8_0 KV (about half) | q4_0 KV (about quarter) |
| --- | --- | --- | --- |
| 4k | 0.5625 GiB (576 MiB) | ~0.28 GiB | ~0.14 GiB |
| 32k | 4.50 GiB | ~2.25 GiB | ~1.13 GiB |
| 128k | 18.0 GiB | ~9.0 GiB | ~4.5 GiB |
| 256k | 36.0 GiB | ~18.0 GiB | ~9.0 GiB (unsupported context) |

**Total VRAM with Q4_K_M (2.50 GB) plus +0.80 GB runtime (estimate):**

| Context | Weights | KV fp16 | Runtime | Total (estimate) | Fits 12 GB? |
| --- | --- | --- | --- | --- | --- |
| 4k | 2.50 GB | 0.60 GB | 0.80 GB | **3.9 GB** | **Yes** |
| 32k | 2.50 GB | 4.83 GB | 0.80 GB | **8.1 GB** | **Yes** |
| 32k, q8_0 KV | 2.50 GB | ~2.42 GB | 0.80 GB | **5.7 GB** | Yes, comfortable |
| 128k, fp16 KV | 2.50 GB | 19.3 GB | 0.80 GB | **22.6 GB** | No |
| 128k, q8_0 KV | 2.50 GB | ~9.66 GB | 0.80 GB | **13.0 GB** | No (tight/over) |
| 256k, q4_0 KV | 2.50 GB | ~9.66 GB | 0.80 GB | **13.0 GB** | No; also unsupported context |

## 6. Estimated speed on the owner's machine

GPU bandwidth 360 GB/s; 65-80% efficiency = **234-288 GB/s**.
**Formula (decode):** `tok/s = (360 x efficiency) / bytes_read_per_token`.

Third-party RTX 3060 12 GB measurements: **91.0 tok/s** (llamaperf) and **98.1 tok/s** (fitmyllm) at short/4k context. Sources did not state exact quant in the read excerpt; assume Q4-class GGUF.

Bandwidth math check at 4k: bytes = 2.50 + 0.60 = **3.10 GB** → 234/3.10 to 288/3.10 = **76-93 tok/s**. Measured 91-98 sits at/above the 80% line. **Use 85-98 tok/s at 4k** as the third-party range.

At 32k: bytes = 2.50 + 4.83 = **7.33 GB** → 234/7.33 to 288/7.33 = **32-39 tok/s** by pure bandwidth math. The model fits in VRAM. **Estimate 32-39 tok/s at 32k**; attention over 32k tokens adds work, so treat this as an upper bound (real speed may be lower). With q8 KV, bytes = 2.50 + 2.42 = 4.92 GB → **48-59 tok/s** estimate; q8 KV should be faster than fp16 KV at 32k.

Prompt read speed (estimate; no direct 3060 Qwen3-4B prompt measurement found): **1,200-2,200 tok/s at 4k**, **600-1,100 tok/s at 32k**.

**All figures are estimates or third-party observations, not tests on his PC.**

Sources: https://llamaperf.com/model/qwen3 ; https://fitmyllm.com/reports/rtx-3060-12gb ; https://rigrunsai.com/gpu/rtx-3060-12gb

## 7. What can be edited and how easy

| Part | Editable? | Ease | Notes |
| --- | --- | --- | --- |
| Weights | Yes, full safetensors | Easy | Apache-2.0. |
| Experts | No experts (dense) | n/a | Adding MoE needs retraining. |
| Layers | Yes in code | Hard | Depth pruning needs retraining. |
| Attention | Standard full attention | Moderate | Simple code; changing heads/layers needs retraining. |
| KV cache layout | Quantize/offload in llama.cpp | Easy | q8 KV keeps 32k at about 5.7 GB total. |
| Tokenizer | 151,936 BPE | Moderate | Resize/add tokens; new tokens need training. |
| Embeddings | Yes, tied | Moderate | Tied input/output; resize then train. |
| Context extension | YaRN to 128k | Easy config; validated to 128k | 32k native; 128k fp16 KV doesn't fit, q8 KV close to limit. |
| Architecture changes | Source available | Hard | Retraining required; feasible to experiment at 4B scale. |
| Full retraining | Not practical on 12 GB | No | 4.02B Adam full training exceeds 12 GB VRAM. |
| Partial retraining | bf16 LoRA fits | Easy | Unsloth bf16 LoRA minimum 8 GB; fits 12 GB. |

## 8. What it already has

- Dense Transformer with GQA, full attention.
- Thinking (default) and non-thinking modes.
- Tool calling via Qwen-Agent (BFCL v3 65.9).
- 32k native; YaRN to 128k.
- 119 languages.
- ChatML template with `<think>` and Hermes-style `<tool_call>` JSON blocks.
- No MoE, vision, audio or MTP.

## 9. What cannot be added / limits

- **No MoE/vision/audio/MTP** in this model.
- **Context limit:** 32k native; 128k YaRN is validated but 128k fp16 KV is 18 GiB and even q8 KV totals about 13 GB, so 128k is impractical on 12 GB. Practical max is about 64k with q8 KV (total about 8 GB, estimate).
- **Speed:** fast at 4k (85-98 tok/s measured by third parties); may drop below 50 at 32k with fp16 KV (estimate 32-39), while q8 KV helps.
- **Knowledge/reasoning:** below Qwen3.5-4B and Qwen3-8B (MMLU-Redux 83.7 vs 88.8/87.5; GPQA 55.9).
- **Llama.cpp:** standard GGUF works; use current Unsloth GGUF and a tool parser.
- **Licence:** Apache-2.0 notice/trademark/warranty limits.
- **Not verified:** Windows bf16 LoRA memory/time; exact 32k speed; 128k q8 KV fit.

## 10. Fine-tune support on his card

Sources: https://unsloth.ai/docs/get-started/fine-tuning-for-beginners/unsloth-requirements ; https://unsloth.ai/docs/models/tutorials/qwen3-how-to-run-and-fine-tune

| Method | Minimum VRAM (Unsloth) | Fits 12 GB? |
| --- | --- | --- |
| bf16 LoRA (16-bit) | **8 GB** | **Yes** |
| 4-bit QLoRA | **3.5 GB** | **Yes, easy** |

- Unsloth lists Qwen3-4B at 8 GB for bf16 LoRA and 3.5 GB for QLoRA.
- This is the largest classic Qwen3 model whose **bf16 LoRA** fits 12 GB. That matters because bf16 LoRA is more accurate than 4-bit QLoRA.
- With 8 GB minimum, he has room for longer sequences than on Qwen3-8B or 14B, though 12 GB still limits batch size and sequence length.

## 11. Fit with Bubba

**Fit score: 7.1/10.**

| Skill / need | Fit | Evidence |
| --- | --- | --- |
| Memory | Moderate | 32k native/128k YaRN; 32k fits easily (8.1 GB fp16 KV, 5.7 GB q8 KV); no 256k. |
| Coding | Good | LiveCodeBench v5 54.2, CodeForces 1671. |
| Agentic workflow | Good | BFCL v3 65.9. |
| Sub-agents | Very strong at 4k | 85-98 tok/s measured by third parties; good for fast sub-agents. |
| Reasoning | Good | GPQA 55.9, AIME25 65.6, MMLU-Redux 83.7. |
| Tool usage | Good | BFCL v3 65.9 thinking. |
| Sidecar fit | Moderate | 32k-64k practical; 128k tight; no hybrid attention/vision/MTP. |
| Editability | Very strong | bf16 LoRA 8 GB fits; standard Transformer; Apache-2.0. |

**Verdict:** the best **bf16-LoRA-trainable** model in this batch on 12 GB, with fast 4k generation and good tool calling, but limited to 32k native context and no 256k sidecar. If 256k + vision + hybrid attention matter more, Qwen3.5-4B is better (though its bf16 LoRA is tighter at 10 GB). If he wants a simple standard Transformer to train heavily on the card, Qwen3-4B is the safest pick.

## 12. Sources

1. HF model card: https://huggingface.co/Qwen/Qwen3-4B
2. HF config: https://huggingface.co/Qwen/Qwen3-4B/blob/main/config.json
3. HF licence: https://huggingface.co/Qwen/Qwen3-4B/blob/main/LICENSE
4. Qwen3 blog: https://qwenlm.github.io/blog/qwen3/
5. Qwen3 technical report: https://arxiv.org/abs/2505.09388
6. Unsloth GGUF: https://huggingface.co/unsloth/Qwen3-4B-GGUF
7. Unsloth Qwen3 guide: https://unsloth.ai/docs/models/tutorials/qwen3-how-to-run-and-fine-tune
8. Unsloth requirements: https://unsloth.ai/docs/get-started/fine-tuning-for-beginners/unsloth-requirements
9. 3060 speed (llamaperf): https://llamaperf.com/model/qwen3
10. 3060 report (fitmyllm): https://fitmyllm.com/reports/rtx-3060-12gb
11. RTX 3060 bandwidth: https://rigrunsai.com/gpu/rtx-3060-12gb

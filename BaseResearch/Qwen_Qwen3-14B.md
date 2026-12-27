# Qwen/Qwen3-14B

Research date: 2026-12-17. Read-only research; no GPU use, no model load.

## 1. Identity and licence

| Item | Value |
| --- | --- |
| HF repo id | `Qwen/Qwen3-14B` |
| Author | Qwen team, Alibaba Cloud |
| Release date | 2025-04-29 |
| Licence | Apache-2.0 (exact; LICENSE file in repo) |
| Rename allowed | Yes, with copyright, licence, NOTICE and change statement. |
| Redistribute allowed | Yes, including commercial use. No trademark grant; no warranty. |

Sources: https://huggingface.co/Qwen/Qwen3-14B ; https://huggingface.co/Qwen/Qwen3-14B/blob/main/LICENSE ; https://huggingface.co/api/models/Qwen/Qwen3-14B

## 2. Parameters, architecture, context, tokenizer

- **Total parameters:** 14,768,307,200 (14.77B). **Dense** (no MoE).
- **Architecture:** Standard decoder-only Transformer (Qwen3 dense). 40 layers, hidden size 5120, 40 query heads, 8 KV heads, head dim 128 (GQA), FFN intermediate 17,408 (SwiGLU), RMSNorm. `tie_word_embeddings=false`.
  - Attention: full attention (no sliding window, not GDN/Mamba/MLA).
  - No MTP, no vision.
  - RoPE theta 1,000,000.
- **Context length:** 32,768 native (config max position 40,960). Officially extensible to 131,072 with YaRN (`rope_scaling`); validated by Qwen. Longer than 128k is not officially supported.
- **Vocab / tokenizer:** 151,936 byte-level BPE (`Qwen2Tokenizer`); 119 languages.
- **Modes:** thinking (default for Qwen3) and non-thinking, switched with `enable_thinking=True/False` or `/think` and `/no_think` soft switches in the chat template.

Sources: https://huggingface.co/Qwen/Qwen3-14B ; https://huggingface.co/Qwen/Qwen3-14B/blob/main/config.json ; Qwen3 blog https://qwenlm.github.io/blog/qwen3/ ; tech report https://arxiv.org/abs/2505.09388

## 3. Benchmarks

Official Qwen3-14B table (thinking mode unless noted):

| Area | Benchmark | Score |
| --- | --- | --- |
| General | MMLU-Redux | 88.6 |
| General | C-Eval | 86.2 |
| General | LiveBench | 71.3 |
| Reasoning | GPQA Diamond | 64.0 |
| Reasoning | MATH-500 | 96.8 |
| Reasoning | AIME 2024 / 2025 | 79.3 / 70.4 |
| Reasoning | ZebraLogic | 88.5 |
| Reasoning | AutoLogi | 89.2 |
| Coding | LiveCodeBench v5 | 63.5 |
| Coding | CodeForces rating | 1766 |
| Instruction | IFEval | 85.4 |
| Instruction | Arena-Hard | 91.7 |
| Instruction | Multi-IF | 74.8 |
| Tool calling | BFCL v3 | 70.4 |
| Long/general | MMMLU | 77.9 |
| Multilingual | INCLUDE | 71.7 |
| Multilingual math | PolyMATH | 45.8 |
| Non-thinking | MATH-500 / AIME24 / AIME25 | 90.0 / 31.7 / 23.3 |
| Non-thinking | LiveCodeBench v5 | 29.0 |
| Non-thinking | IFEval / Arena-Hard | 84.8 / 86.3 |
| Non-thinking | BFCL v3 | 61.5 |

Third-party values (labelled, not official): Artificial Analysis lists LiveCodeBench 52.3, GPQA Diamond 60.4, AIME25 55.7, IFBench 72.1 for reasoning mode; benchmarklist puts MMLU-Pro at 67.5. These third-party numbers use different settings than Qwen's table; use the official table for comparisons.

Sources: https://huggingface.co/Qwen/Qwen3-14B ; https://artificialanalysis.ai/models/qwen3-14b-reasoning ; https://benchmarklist.com/models/qwen3-14b/

## 4. Download size

| Format | Size | Source |
| --- | --- | --- |
| BF16 safetensors | **29.55 GB** | HF API / card |
| Q4_K_M GGUF | **9.0 GB** | Unsloth GGUF |
| UD-Q4_K_XL GGUF | 9.16 GB | Unsloth GGUF |
| Q8_0 GGUF | 15.7 GB | Unsloth GGUF |

Sources: https://huggingface.co/unsloth/Qwen3-14B-GGUF ; https://huggingface.co/Qwen/Qwen3-14B

## 5. KV cache and VRAM

**Formula (fp16 full attention):**

`KV bytes = 2 (K,V) x L x n_kv_heads x head_dim x 2 bytes x tokens`

Here: `2 x 40 x 8 x 128 x 2 = 163,840 bytes/token` = 160 KiB/token.

| Context | FP16 KV cache (GiB) | q8_0 KV (about half) | q4_0 KV (about quarter) |
| --- | --- | --- | --- |
| 4k | 0.625 GiB (640 MiB) | ~0.31 GiB | ~0.16 GiB |
| 32k | 5.00 GiB | ~2.5 GiB | ~1.25 GiB |
| 128k | 20.0 GiB | ~10.0 GiB | ~5.0 GiB |
| 256k | 40.0 GiB | ~20.0 GiB | ~10.0 GiB |

256k is not a trained/officially supported context (32k native, 128k YaRN validated).

**Total VRAM with Q4_K_M (9.0 GB) plus +0.80 GB runtime (estimate):**

| Context | Weights | KV fp16 | Runtime | Total (estimate) | Fits 12 GB? |
| --- | --- | --- | --- | --- | --- |
| 4k | 9.0 GB | 0.67 GB | 0.80 GB | **10.5 GB** | **Yes**, tight |
| 32k | 9.0 GB | 5.37 GB | 0.80 GB | **15.2 GB** | **No** with fp16 KV (needs ~3.5 GB RAM offload) |
| 32k, q8_0 KV | 9.0 GB | ~2.68 GB | 0.80 GB | **12.5 GB** | Tight / borderline |
| 32k, q4_0 KV | 9.0 GB | ~1.34 GB | 0.80 GB | **11.1 GB** | Yes, tight (quality loss from q4 KV) |
| 128k, q4 KV | 9.0 GB | ~5.37 GB | 0.80 GB | **15.2 GB** | No |
| 256k, q4 KV | 9.0 GB | ~10.74 GB | 0.80 GB | **20.5 GB** | No; also beyond validated context |

Source for 3060 offload behaviour: tyolab measured Qwen3-14B 22.7 tok/s at 16k with 3060 12 GB + 64 GB RAM.

## 6. Estimated speed on the owner's machine

GPU bandwidth: 360 GB/s. Effective at 65-80%: **234-288 GB/s**.
**Formula (decode):** `tok/s = (360 x efficiency) / bytes_read_per_token`.

Third-party measurement (tyolab, 3060 12 GB, Q4_K_M, llama.cpp):
- **4k:** 31.2 tok/s generation, 972.6 tok/s prompt.
- **16k:** 22.7 tok/s generation, 678.2 tok/s prompt.
(Their machine: 12 GB VRAM + 64 GB RAM; CPU model not confirmed in the read excerpt.)

Bandwidth math check at 4k: bytes = 9.0 + 0.67 = **9.67 GB** → 234/9.67 to 288/9.67 = **24-30 tok/s**. Measured 31.2 is slightly above the 80% line.

**Estimates for 32k:**
- fp16 KV (5 GiB): total read ≈ 9.0 + 5.37 = 14.37 GB → 16-20 tok/s by full-bandwidth math, but does not fit 12 GB, so partial offload lowers it to **10-18 tok/s**.
- q8_0 KV: fits borderline; **14-22 tok/s**.
- q4_0 KV: fits; **18-26 tok/s**.
Prompt read: measured 972.6 at 4k, 678.2 at 16k; estimate **350-500 tok/s at 32k** (fp16 KV/offload) or **450-600** with quantized KV.

**All figures are estimates or third-party measurements, not tests on his PC.** Qwen3-14B is below the 50+ tok/s target even at 4k.

Sources: https://www.tyolab.com/blog/2026/05/11-64gb-ram-12gb-vram-the-honest-local-llm-benchmark ; https://rigrunsai.com/gpu/rtx-3060-12gb

## 7. What can be edited and how easy

| Part | Editable? | Ease | Notes |
| --- | --- | --- | --- |
| Weights | Yes, full safetensors | Easy | Apache-2.0. |
| Experts | No experts (dense) | n/a | Cannot add MoE without retraining. |
| Layers | Yes in code | Hard | Depth pruning possible with retraining; 40 layers. |
| Attention | Open code (standard full attention) | Moderate | Easy to understand, but changing heads/pattern needs retraining. No GDN/Mamba. |
| KV cache layout | Quantize/offload in llama.cpp | Easy | q8/q4 KV is the only way to fit 32k on 12 GB. |
| Tokenizer | 151,936 BPE | Moderate | Resize/add tokens; new tokens need training. |
| Embeddings | Yes, untied | Moderate | Input/output separate. |
| Context extension | YaRN to 128k | Easy config; 128k quality validated | 32k native. Beyond 128k unsupported. |
| Architecture changes | Source available | Hard | Needs retraining. |
| Full retraining | Not practical on this card | No | 14.77B full training far above 12 GB VRAM. |
| Partial retraining (LoRA/QLoRA) | QLoRA only | Moderate | Unsloth QLoRA minimum 8.5 GB; fits 12 GB tight. bf16 LoRA 33 GB: no. |

## 8. What it already has

- Standard dense Transformer with GQA, full attention.
- Thinking (default) and non-thinking modes; `/think` and `/no_think` switches.
- Tool calling via Qwen-Agent/MCP (BFCL v3 70.4 thinking, 61.5 non-thinking).
- 32,768 native context; YaRN to 131,072.
- 119 languages.
- ChatML template with `<think>...</think>` and Hermes-style `<tool_call>` JSON blocks.
- No MoE, no vision, no audio, no MTP, no hybrid attention.

## 9. What cannot be added / limits

- **No MoE, vision, audio or MTP** in this checkpoint; adding any needs new architecture and training.
- **Context limit:** 32k native; 128k is YaRN. 256k is unsupported and its fp16 KV is 40 GiB.
- **VRAM limit at 32k:** fp16 KV pushes total to about 15.2 GB; must offload or quantize KV, which lowers speed and may lower quality.
- **Speed limit:** 31 tok/s at 4k on a 3060, below 50+.
- **Llama.cpp:** standard Qwen3 GGUF works well. Historical note: early llama.cpp/Unsloth Qwen3 GGUFs needed a fix for a tokenizer/chat-template issue; use current Unsloth GGUF. Tool calling needs Qwen-Agent or a server/parser that handles the tool format; llama.cpp raw output is XML/JSON blocks.
- **Licence:** Apache-2.0 notice/trademark/warranty limits.
- **Not verified:** Windows + CUDA 13.5 QLoRA stability; exact speed on his CPU; q4 KV quality impact.

## 10. Fine-tune support on his card

Sources: https://unsloth.ai/docs/get-started/fine-tuning-for-beginners/unsloth-requirements ; https://unsloth.ai/docs/models/tutorials/qwen3-how-to-run-and-fine-tune

| Method | Minimum VRAM (Unsloth) | Fits 12 GB? |
| --- | --- | --- |
| bf16 LoRA (16-bit) | **33 GB** | **No** |
| 4-bit QLoRA | **8.5 GB** | **Yes, tight** |

- Unsloth says Qwen3-14B QLoRA fits on a free 16 GB Colab T4. On 12 GB it fits at minimum requirements but leaves little room; use short sequence length (e.g. 1024-2048), batch 1, gradient accumulation.
- Unsloth notes Qwen3 supports 2x faster training and 70% less VRAM in general; the 8.5 GB figure is the 14B QLoRA minimum.
- QLoRA requires downloading the full BF16 checkpoint (29.55 GB) first, then quantizing to 4-bit on load. Disk space and RAM during load matter.
- QLoRA quality for deep training is lower than bf16 LoRA; test on his data.

## 11. Fit with Bubba

**Fit score: 6.3/10.**

| Skill / need | Fit | Evidence |
| --- | --- | --- |
| Memory | Moderate | Strong at 32k; 256k not supported; 32k q8/q4 KV needed on 12 GB. |
| Coding | Good | LiveCodeBench v5 63.5, CodeForces 1766. |
| Agentic workflow | Good | BFCL v3 70.4, Arena-Hard 91.7. |
| Sub-agents | Weak on speed | 31 tok/s at 4k; below 50. |
| Reasoning | Strong | GPQA 64.0, AIME25 70.4, MMLU-Redux 88.6. |
| Tool usage | Strong | BFCL v3 70.4 thinking. |
| Sidecar fit | Moderate | 32k fits with q4 KV only; 128k does not fit; no GDN/vision/MTP. |
| Editability | Moderate | QLoRA fits 8.5 GB minimum; standard Transformer; Apache-2.0. |

**Verdict:** a solid 2025 14B with good tool calling and reasoning, and one of the few 14B models that can QLoRA on a 12 GB card at the minimum. But it is superseded by Qwen3.5-9B/4B for this use: no 256k, no hybrid attention, no vision, slower than 50 tok/s, and 32k needs KV quantization. Pick it only if he wants a simple, standard Transformer for predictable editing/training and accepts the context/speed limits.

## 12. Sources

1. HF model card: https://huggingface.co/Qwen/Qwen3-14B
2. HF config: https://huggingface.co/Qwen/Qwen3-14B/blob/main/config.json
3. HF licence: https://huggingface.co/Qwen/Qwen3-14B/blob/main/LICENSE
4. Qwen3 blog: https://qwenlm.github.io/blog/qwen3/
5. Qwen3 technical report: https://arxiv.org/abs/2505.09388
6. Unsloth GGUF: https://huggingface.co/unsloth/Qwen3-14B-GGUF
7. Unsloth Qwen3 guide: https://unsloth.ai/docs/models/tutorials/qwen3-how-to-run-and-fine-tune
8. Unsloth requirements: https://unsloth.ai/docs/get-started/fine-tuning-for-beginners/unsloth-requirements
9. Artificial Analysis: https://artificialanalysis.ai/models/qwen3-14b-reasoning
10. BenchmarkList third-party MMLU-Pro: https://benchmarklist.com/models/qwen3-14b/
11. 3060 speeds (tyolab): https://www.tyolab.com/blog/2026/05/11-64gb-ram-12gb-vram-the-honest-local-llm-benchmark
12. RTX 3060 bandwidth: https://rigrunsai.com/gpu/rtx-3060-12gb

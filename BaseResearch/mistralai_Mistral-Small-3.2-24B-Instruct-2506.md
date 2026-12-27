# mistralai/Mistral-Small-3.2-24B-Instruct-2506 — Mistral Small 3.2 24B Instruct

Batch 2 report. Read-only research. Speed numbers are ESTIMATES unless marked "measured". KV cache numbers are calculated from `config.json` with the formula shown.

## 1. Identity and licence

| Field | Value |
| --- | --- |
| Exact HF repo id | `mistralai/Mistral-Small-3.2-24B-Instruct-2506` |
| Author | Mistral AI |
| Release date | June 2025 (model id 2506). Minor update of Mistral-Small-3.1-24B-Instruct-2503 |
| Licence (exact) | Apache 2.0 (`license: apache-2.0`). HF repo is gated: you accept Mistral's privacy terms to download. |
| Rename allowed | Yes. Keep notices, state changes (Apache 2.0 §4). No trademark rights to "Mistral" (Apache 2.0 §6). |
| Redistribute allowed | Yes, commercial and non-commercial. |
| Limits to know | Apache 2.0 notices. |

## 2. Size and architecture

| Field | Value | Source |
| --- | --- | --- |
| Params total | 24B (23.6B by GGUF/tensor count) | model card; thinkfacility.com |
| Params active | Dense (no MoE) | config.json |
| Layers | 40 | config.json |
| Attention | Full attention on all 40 layers (no sliding window). GQA: 32 query heads, 8 KV heads, head_dim 128. RoPE theta 1e9 | config.json |
| MoE / MTP / hybrid | No MoE. No MTP. No hybrid attention | config.json |
| Context length | 131,072 tokens (128K) | config.json |
| Vocab size / tokenizer | 131,072; Tekken tokenizer (mistral-common ≥ 1.6.2) | config.json |
| Modalities | Text and image (Pixtral vision encoder: 24 layers, hidden 1024, patch 14, image size 1540). No audio | config.json |
| Training | Quantization-aware trained (FP8 inference without loss, per Mistral Small 3.1 notes) | Mistral Small 3.1 / 3.2 card lineage |

## 3. Benchmarks (with links)

From the Mistral Small 3.2 model card.

| Area | Benchmark | Score | Link |
| --- | --- | --- | --- |
| Instruction following | Wildbench v2 | 65.33% | https://huggingface.co/mistralai/Mistral-Small-3.2-24B-Instruct-2506 |
| Instruction following | Arena Hard v2 | 43.1% | same |
| Instruction following | IF (internal accuracy) | 84.78% | same |
| Reliability | Infinite generations (lower better) | 1.29% | same |
| General | MMLU | 80.50% | same |
| General | MMLU Pro (5-shot CoT) | 69.06% | same |
| Math | MATH | 69.42% | same |
| Reasoning | GPQA Main / GPQA Diamond (5-shot CoT) | 44.22% / 46.13% | same |
| Coding | MBPP Plus pass@5 | 78.33% | same |
| Coding | HumanEval Plus pass@5 | 92.90% | same |
| Factuality | SimpleQA total acc | 12.10% | same |
| Vision | MMMU / Mathvista | 62.50% / 67.09% | same |
| Vision | ChartQA / DocVQA / AI2D | 87.4% / 94.86% / 92.91% | same |
| Tool / agentic | No tau-bench / SWE-bench numbers published | — | — |

## 4. Download size

| Format | Size | Source |
| --- | --- | --- |
| BF16 | 47.2 GB | official/quant tables (thinkfacility.com; bartowski listing) |
| Q4_K_M | 14.33 GB | bartowski/mistralai_Mistral-Small-3.2-24B-Instruct-2506-GGUF; unsloth GGUF page |
| UD-Q4_K_XL | 14.55 GB | zxo.com GGUF table |
| Q3_K_M | 11.47 GB | zxo.com GGUF table |
| UD-Q2_K_XL | 9.3 GB | thinkfacility.com quant table |
| Q5_K_M | 16.8 GB | thinkfacility.com |
| Q8_0 | 25.1 GB | thinkfacility.com |
| UD-IQ1_S | 5.6 GB | thinkfacility.com quant table |

## 5. KV cache and VRAM

Formula (bf16 KV, 2 bytes per value):
`KV bytes = layers × tokens × 2 (K and V) × n_kv_heads × head_dim × 2 bytes`
All 40 layers are full attention.

- Per layer: 2 × 8 KV heads × 128 dim × 2 bytes = 4 KiB per token.
- 40 layers → 160 KiB per token. thinkfacility.com lists 160 KB per token and 21.5 GB at 128K, matching.

| Context | KV cache bf16 | Calculation |
| --- | --- | --- |
| 4k | 0.67 GB | 160 KiB × 4096 = 640 MiB |
| 32k | 5.37 GB | 160 KiB × 32768 = 5120 MiB (5 GiB) |
| 128k | 21.47 GB | 160 KiB × 131072 = 20 GiB |
| 256k | 42.90 GB (extrapolated, beyond native 128K) | 160 KiB × 262144 = 40 GiB |

VRAM estimate = Q4 weights + KV cache + ~0.5 GB runtime/compute buffer (assumption).

| Context | Total VRAM (Q4_K_M 14.3 GB, bf16 KV) | Fits RTX 3060 12 GB? |
| --- | --- | --- |
| 4k | 14.3 + 0.67 + 0.5 = 15.5 GB | No. Needs about 4 GB in system RAM |
| 32k | 14.3 + 5.37 + 0.5 = 20.2 GB | No |
| 128k | 14.3 + 21.47 + 0.5 = 36.3 GB | No |

Smaller quants on the card: UD-Q2_K_XL 9.3 GB → 4k = 9.3 + 0.67 + 0.5 = 10.5 GB (tight fit); 32k = 15.2 GB (no). Q3_K_M 11.47 GB → 4k = 12.6 GB (no).

## 6. Speed estimate on RTX 3060 12 GB (ESTIMATES)

Formula: `output tok/s ≈ (360 GB/s × efficiency) / bytes read per token`, efficiency 65-80% → 234-288 GB/s.

Case A: hypothetical full GPU (not this card). 4k: 14.3 + 0.67 = 14.97 GB read → 16-19 tok/s. 32k: 19.67 GB → 12-15 tok/s. Prompt read: 550-850 tok/s at 4k.

Case B: on the RTX 3060 12 GB. About 4 GB of weights in system RAM, read over PCIe each token. Estimate: 4-9 tok/s at 4k. Prompt read: 150-350 tok/s.

## 7. What can be edited

| Edit | Difficulty | Notes |
| --- | --- | --- |
| Weights (fine-tune) | Hard on this card | Unsloth table 27B QLoRA 22 GB / LoRA 64 GB; 24B interpolates to roughly 18-20 GB QLoRA. Does not fit 12 GB |
| Experts | N/A | Dense model |
| Layers (add/drop) | Medium-Hard | Needs healing training |
| Attention (window, pattern, type) | Medium | All full attention; adding windows needs retraining |
| KV cache layout | Easy | Quantise KV in llama.cpp |
| Tokenizer | Medium-Hard | 131K Tekken vocab |
| Embeddings | Medium | Untied embeddings |
| Context extension | Hard | 128K trained; 256K needs long-context training |
| Architecture changes | Hard | Open code and weights; runtimes must follow |
| Full retraining | Not on this card | Far above 12 GB |

## 8. What it already has

- MoE: No (dense).
- Hybrid attention: No. Full attention on every layer.
- MTP: No.
- Reasoning mode: No built-in thinking mode. (Magistral Small is the reasoning version of this base.)
- Tool calling: Yes. The 3.2 update specifically made the function-calling template more robust.
- Vision / audio: Vision yes; audio no.
- Long context: 128K.
- Chat template: Yes (mistral-common; system prompt file `SYSTEM_PROMPT.txt`).

## 9. What cannot be added / limits

- 24B Q4_K_M (14.3 GB) does not fit 12 GB VRAM; partial CPU offload drops speed to a few tok/s.
- No built-in reasoning mode; use Magistral Small if you need thinking traces (but Magistral Small has its own limits).
- Full attention: KV cache 160 KiB/token (21.47 GB at 128k in bf16).
- Apache 2.0 notice/trademark rules only.
- Support: official/bartowski/unsloth GGUFs exist; llama.cpp runs it; transformers needs mistral-common ≥ 1.6.2; vLLM ≥ 0.9.1 recommended.

## 10. Fine-tune support on RTX 3060 12 GB

- Unsloth 4-bit bnb build exists: `unsloth/Mistral-Small-3.2-24B-Instruct-2506-unsloth-bnb-4bit` (with finetunes listed).
- Unsloth minimum table: 14B QLoRA 8.5 GB / LoRA 33 GB; 27B QLoRA 22 GB / LoRA 64 GB. A 24B model sits between: roughly 18-20 GB QLoRA (estimate). Does not fit 12 GB. Source: https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
- No Mistral-Small-3.2-specific Unsloth guide page was found in this session.

## 11. Fit with BubbaAI

- Memory: 128K native; 15.5 GB at 4k on Q4, so not on 12 GB at good quality. Not the 256K brain.
- Coding: HumanEval Plus 92.9, MBPP Plus 78.3; no agentic coding benchmark.
- Agentic workflow: tool calling and function-calling template are a focus of 3.2; no tau-bench / SWE-bench numbers.
- Sub-agents: too slow on this card at Q4 (4-9 tok/s estimate with offload).
- Reasoning: modest (GPQA Diamond 46.13); no thinking mode.
- Tool usage: yes, robust function-calling template.
- Sidecar fit: good vision/instruction worker on a bigger GPU; on 12 GB only with a quality-damaging quant (UD-Q2_K_XL) or slow offload.
- Speed vs 50+ tok/s goal: misses on this card.

## 12. Sources

- Model card: https://huggingface.co/mistralai/Mistral-Small-3.2-24B-Instruct-2506
- Config: https://huggingface.co/mistralai/Mistral-Small-3.2-24B-Instruct-2506/raw/main/config.json
- GGUF (bartowski): https://huggingface.co/bartowski/mistralai_Mistral-Small-3.2-24B-Instruct-2506-GGUF
- GGUF quant table (zxo): https://www.zxo.com/gguf/unsloth/mistral-small-3-2-24b-instruct-2506-gguf/
- KV/token and quant sizes: https://www.thinkfacility.com/run-locally/mistral
- Unsloth 4-bit build: https://huggingface.co/unsloth/Mistral-Small-3.2-24B-Instruct-2506-unsloth-bnb-4bit
- Unsloth VRAM table: https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
- RTX 3060 calibration: https://github.com/ggml-org/llama.cpp/discussions/15013 ; https://specpicks.com/reviews/llama-cpp-rtx-3060-llama-bench-2026

# mistralai/Devstral-Small-2507 — Devstral Small 1.1 (agentic coding)

Batch 2 report. Read-only research. Speed numbers are ESTIMATES unless marked "measured". KV cache numbers are calculated from `config.json` with the formula shown.

## 1. Identity and licence

| Field | Value |
| --- | --- |
| Exact HF repo id | `mistralai/Devstral-Small-2507` (GGUF: `mistralai/Devstral-Small-2507_gguf`) |
| Author | Mistral AI and All Hands AI |
| Release date | 10 July 2025 |
| Licence (exact) | Apache 2.0 (`license: apache-2.0`). HF repo is gated: you accept Mistral's privacy terms to download. |
| Rename allowed | Yes. Keep notices, state changes (Apache 2.0 §4). No trademark rights to "Mistral" (Apache 2.0 §6). |
| Redistribute allowed | Yes, commercial and non-commercial. |
| Limits to know | Apache 2.0 notices. Finetuned from `mistralai/Mistral-Small-3.1-24B-Base-2503`; the vision encoder was removed before fine-tuning, so the model is text-only. |

## 2. Size and architecture

| Field | Value | Source |
| --- | --- | --- |
| Params total | 24B (about 23.6B) | model card |
| Params active | Dense (no MoE) | config.json |
| Layers | 40 | config.json |
| Attention | Full attention on all 40 layers (no sliding window). GQA: 32 query heads, 8 KV heads, head_dim 128. RoPE theta 1e9 | config.json |
| Other | Hidden 5120, intermediate 32,768, SwiGLU | config.json |
| MoE / MTP / hybrid | No MoE. No MTP. No hybrid attention | config.json |
| Context length | 131,072 tokens (128K) | config.json |
| Vocab size / tokenizer | 131,072; Tekken tokenizer (`tekken.json`) | model card |
| Modalities | Text only. Vision encoder removed | model card |

## 3. Benchmarks (with links)

From the Devstral Small 1.1 model card.

| Area | Benchmark | Score | Link |
| --- | --- | --- | --- |
| Agentic coding | SWE-bench Verified (OpenHands scaffold) | 53.6% | https://huggingface.co/mistralai/Devstral-Small-2507 |
| Agentic coding | Devstral Small 1.0 | 46.8% | same |
| Comparison | GPT-4.1-mini (OpenAI scaffold) | 23.6 | same |
| Comparison | Claude 3.5 Haiku | 40.6 | same |
| Comparison | SWE-smith-LM 32B | 40.2 | same |
| Comparison | Skywork SWE | 38.0 | same |
| Comparison | DeepSWE | 42.2 | same |
| General / reasoning / tools | No MMLU, GPQA, tau-bench numbers in the card | — | — |

The card says Devstral Small 1.1 also generalises better to other prompts and coding environments, and supports both Mistral function-calling and XML formats.

## 4. Download size

| Format | Size | Source |
| --- | --- | --- |
| BF16 | 47.2 GB | mistralai/Devstral-Small-2507_gguf |
| Q4_K_M | 14.3 GB | same |
| Q5_K_M | 16.8 GB | same |
| Q8_0 | 25.1 GB | same |

## 5. KV cache and VRAM

Formula (bf16 KV, 2 bytes per value):
`KV bytes = layers × tokens × 2 (K and V) × n_kv_heads × head_dim × 2 bytes`
All 40 layers are full attention.

- Per layer: 2 × 8 KV heads × 128 dim × 2 bytes = 4 KiB per token.
- 40 layers → 160 KiB per token.

| Context | KV cache bf16 | Calculation |
| --- | --- | --- |
| 4k | 0.67 GB | 160 KiB × 4096 = 640 MiB |
| 32k | 5.37 GB | 160 KiB × 32768 = 5120 MiB (5 GiB) |
| 128k | 21.47 GB | 160 KiB × 131072 = 20 GiB |
| 256k | 42.90 GB (extrapolated, beyond native 128K) | 160 KiB × 262144 = 40 GiB |

VRAM estimate = Q4_K_M weights + KV cache + ~0.5 GB runtime/compute buffer (assumption).

| Context | Total VRAM (Q4_K_M 14.3 GB, bf16 KV) | Fits RTX 3060 12 GB? |
| --- | --- | --- |
| 4k | 14.3 + 0.67 + 0.5 = 15.5 GB | No. Needs about 4 GB in system RAM |
| 32k | 14.3 + 5.37 + 0.5 = 20.2 GB | No |
| 128k | 14.3 + 21.47 + 0.5 = 36.3 GB | No |

Smaller dynamic quants exist (Unsloth GGUF repo for this model); exact sizes were not verified in this session.

## 6. Speed estimate on RTX 3060 12 GB (ESTIMATES)

Formula: `output tok/s ≈ (360 GB/s × efficiency) / bytes read per token`, efficiency 65-80% → 234-288 GB/s.

Case A: hypothetical full GPU (not this card). 4k: 14.3 + 0.67 = 14.97 GB read → 16-19 tok/s. 32k: 14.3 + 5.37 = 19.67 GB → 12-15 tok/s. Prompt read: 550-850 tok/s at 4k.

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
- Reasoning mode: No built-in thinking mode.
- Tool calling: Yes. Mistral function-calling format plus XML format, tuned for OpenHands.
- Vision / audio: No. Text only (vision encoder removed).
- Long context: 128K.
- Chat template: Yes (mistral-common; `SYSTEM_PROMPT.txt`).

## 9. What cannot be added / limits

- 24B Q4_K_M (14.3 GB) does not fit 12 GB VRAM; partial CPU offload drops speed to a few tok/s.
- Text only: no vision, no audio.
- No built-in thinking mode.
- Full attention: KV cache 160 KiB/token (21.47 GB at 128k in bf16).
- Apache 2.0 notice/trademark rules only.
- Support: official GGUF from Mistral; llama.cpp command in the card (`llama-server -m Devstral-Small-2507-Q4_K_M.gguf -c 0`); vLLM ≥ 0.9.1 with `--tool-call-parser mistral`; transformers with mistral-common ≥ 1.7.0.

## 10. Fine-tune support on RTX 3060 12 GB

- Unsloth 4-bit bnb build exists: `unsloth/Devstral-Small-2507-unsloth-bnb-4bit` (with adapters listed).
- Unsloth minimum table: 14B QLoRA 8.5 GB / LoRA 33 GB; 27B QLoRA 22 GB / LoRA 64 GB. A 24B model sits between: roughly 18-20 GB QLoRA (estimate). Does not fit 12 GB. Source: https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
- No Devstral-specific Unsloth fine-tune guide page was verified in this session.

## 11. Fit with BubbaAI

- Memory: 128K native, 36.3 GB total at 128k. Not the 256K memory brain.
- Coding: excellent agentic coding for 24B (SWE-bench Verified 53.6%, best open model at release per card).
- Agentic workflow: built for it (file exploration, multi-file edits, OpenHands scaffold).
- Sub-agents: too slow on this card at Q4 (4-9 tok/s estimate with offload).
- Reasoning: no thinking mode, no published reasoning scores.
- Tool usage: yes (Mistral function calling + XML).
- Sidecar fit: reference "coding agent" model for a bigger GPU or cloud; on 12 GB it is not practical at Q4.
- Speed vs 50+ tok/s goal: misses on this card.

## 12. Sources

- Model card: https://huggingface.co/mistralai/Devstral-Small-2507
- Config: https://huggingface.co/mistralai/Devstral-Small-2507/raw/main/config.json
- GGUF sizes and template: https://huggingface.co/mistralai/Devstral-Small-2507_gguf
- Launch blog (10 July 2025): https://mistral.ai/news/devstral-2507
- KV/token: https://www.thinkfacility.com/run-locally/mistral
- Unsloth 4-bit build: https://huggingface.co/unsloth/Devstral-Small-2507-unsloth-bnb-4bit
- Unsloth VRAM table: https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
- RTX 3060 calibration: https://github.com/ggml-org/llama.cpp/discussions/15013 ; https://specpicks.com/reviews/llama-cpp-rtx-3060-llama-bench-2026

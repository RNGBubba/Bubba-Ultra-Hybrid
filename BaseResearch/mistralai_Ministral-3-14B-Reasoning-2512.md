# mistralai/Ministral-3-14B-Reasoning-2512 — Ministral 3 14B Reasoning

Batch 2 report. Added as a strong extra from the Mistral family. Read-only research. Speed numbers are ESTIMATES unless marked "measured". KV cache numbers are calculated from `config.json` with the formula shown.

## 1. Identity and licence

| Field | Value |
| --- | --- |
| Exact HF repo id | `mistralai/Ministral-3-14B-Reasoning-2512` (GGUF: `mistralai/Ministral-3-14B-Reasoning-2512-GGUF`) |
| Author | Mistral AI |
| Release date | 2 December 2025 (Mistral 3 launch) |
| Licence (exact) | Apache 2.0 (`license: apache-2.0`). HF repo is gated: you accept Mistral's privacy terms to download. |
| Rename allowed | Yes. Keep notices, state changes (Apache 2.0 §4). No trademark rights to "Mistral" (Apache 2.0 §6). |
| Redistribute allowed | Yes, commercial and non-commercial. |
| Limits to know | Apache 2.0 notices. |

## 2. Size and architecture

| Field | Value | Source |
| --- | --- | --- |
| Params total | 13.5B language model + 0.4B vision encoder = 13.9B (GGUF lists 14B) | model card |
| Params active | Dense (no MoE) | config.json |
| Layers | 40 | config.json |
| Attention | Full attention on all 40 layers (no sliding window). GQA: 32 query heads, 8 KV heads, head_dim 128. RoPE theta 1e9 with YaRN scaling (factor 16, original max 16384 → 262,144), llama_4_scaling beta 0.1 | config.json |
| MoE / MTP / hybrid | No MoE. No MTP. No hybrid attention | config.json |
| Context length | 262,144 tokens (256K) | config.json |
| Vocab size / tokenizer | 131,072; Tekken tokenizer (mistral-common) | config.json |
| Modalities | Text and image (Pixtral vision encoder). No audio | model card, config.json |
| Precision | BF16 source weights | model card |

## 3. Benchmarks (with links)

From the Ministral 3 model card comparison table.

| Area | Benchmark | Score | Link |
| --- | --- | --- | --- |
| Reasoning | AIME 2025 | 0.850 | https://huggingface.co/mistralai/Ministral-3-14B-Reasoning-2512 |
| Reasoning | AIME 2024 | 0.898 | same |
| Reasoning | GPQA Diamond | 0.712 | same |
| Reasoning | LiveCodeBench | 0.646 | same |
| Instruction (instruct twin) | Arena Hard | 0.551 | same |
| Instruction (instruct twin) | WildBench | 68.5 | same |
| Coding / math | MATH Maj@1 | 0.904 | same |
| Multimodal | MM MTBench | 8.49 | same |
| General (base) | MMLU 5-shot / MMLU Redux | 0.794 / 0.820 | same |
| General (base) | Multilingual MMLU | 0.742 | same |
| Math (base) | MATH CoT 2-shot | 0.676 | same |
| Trivia | TriviaQA 5-shot | 0.749 | same |
| Agentic tool use | No tau-bench / SWE-bench numbers published | — | — |

## 4. Download size

| Format | Size | Source |
| --- | --- | --- |
| BF16 | 27 GB | mistralai/Ministral-3-14B-Reasoning-2512-GGUF |
| Q4_K_M | 8.24 GB | same |
| Q5_K_M | 9.62 GB | same |
| Q8_0 | 14.4 GB | same |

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
| 256k | 42.90 GB | 160 KiB × 262144 = 40 GiB |

VRAM estimate = Q4_K_M weights + KV cache + ~0.5 GB runtime/compute buffer (assumption).

| Context | Total VRAM (Q4_K_M 8.24 GB, bf16 KV) | Fits RTX 3060 12 GB? |
| --- | --- | --- |
| 4k | 8.24 + 0.67 + 0.5 = 9.4 GB | Yes |
| 32k | 8.24 + 5.37 + 0.5 = 14.1 GB | No with bf16 KV. With Q8 KV (2.69 GB): 11.4 GB, fits tight. With Q4 KV (1.34 GB): 10.1 GB, fits |
| 128k | 8.24 + 5.37 (Q4 KV) + 0.5 = 14.1 GB | No |
| 256k | 8.24 + 10.73 (Q4 KV) + 0.5 = 19.5 GB | No |

On 12 GB: 4k comfortable, 32k with quantised KV, about 64k max with Q4 KV (8.24 + 2.68 + 0.5 = 11.4 GB). 128k and 256k not on this card.

## 6. Speed estimate on RTX 3060 12 GB (ESTIMATES)

Formula: `output tok/s ≈ (360 GB/s × efficiency) / bytes read per token`, efficiency 65-80% → 234-288 GB/s. Bytes read per token = weights + KV cache read at that context. Prompt read calibrated from measured RTX 3060 runs.

| Context | Bytes read/token | Output tok/s (estimate) | Prompt read tok/s (estimate) |
| --- | --- | --- | --- |
| 4k | 8.24 + 0.67 = 8.91 GB | 26-32 | 950-1,300 |
| 32k (Q8 KV cache) | 8.24 + 2.69 = 10.93 GB | 21-26 | 450-700 |
| 32k (bf16 KV, would not fit) | 8.24 + 5.37 = 13.61 GB | 17-21 | 450-700 |

Measured cross-check: on RTX 3060 12 GB, Qwen3 14B Q4_K measures 973 tok/s prompt and 31.2 tok/s at 4K, 678 / 22.7 at 16K (Hardware Corner); DeepSeek-R1 14B Q4 measures 29.4 tok/s (singhajit via specpicks). The estimate sits inside that band.

## 7. What can be edited

| Edit | Difficulty | Notes |
| --- | --- | --- |
| Weights (fine-tune) | Medium | Unsloth table 14B: QLoRA 8.5 GB / LoRA 33 GB. QLoRA fits 12 GB tight; 16-bit LoRA does not |
| Experts | N/A | Dense model |
| Layers (add/drop) | Medium-Hard | Needs healing training |
| Attention (window, pattern, type) | Medium | All layers full attention; adding windows needs retraining |
| KV cache layout | Easy | Quantise KV in llama.cpp (`q8_0`, `q4_0`) |
| Tokenizer | Medium-Hard | 131K Tekken vocab |
| Embeddings | Medium | Untied embeddings |
| Context extension | Hard | 256K already via YaRN; beyond needs new scaling and training |
| Architecture changes | Hard | Open code and weights; runtimes must follow |
| Full retraining | Not on this card | Full FFT far above 12 GB |

## 8. What it already has

- MoE: No (dense).
- Hybrid attention: No. Full attention on every layer.
- MTP: No.
- Reasoning mode: Yes. This is the reasoning variant; vLLM uses `--reasoning-parser mistral`.
- Tool calling: Yes, native function calling and JSON output.
- Vision / audio: Vision yes; audio no.
- Long context: 256K.
- Chat template: Yes (mistral-common; `--tokenizer_mode mistral`).

## 9. What cannot be added / limits

- Full attention: KV cache is 160 KiB/token. 128k and 256k do not fit a 12 GB card even with Q4 KV.
- 256K comes from YaRN scaling (original max 16,384, factor 16).
- Licence: Apache 2.0 notice/trademark rules only.
- Support: official GGUF exists; llama.cpp runs it (`llama serve -hf ...:Q4_K_M` shown in the GGUF card); transformers 5.x dev per config; vLLM needs mistral-common.
- Mistral's own card recommends 2xH200 for full 256K context; a single GPU only for shorter context.

## 10. Fine-tune support on RTX 3060 12 GB

- Unsloth minimum table: 14B QLoRA 8.5 GB / LoRA 33 GB. QLoRA fits 12 GB only with short sequences and batch 1; 16-bit LoRA does not. Source: https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
- No Ministral-3-14B-specific Unsloth fine-tune guide page was found in this session; verify the training script on your card before long runs.

## 11. Fit with BubbaAI

- Memory: 256K native-ish (YaRN), but only 4k-64k fits the card. Not the 256K brain.
- Coding: good. LiveCodeBench 0.646, MATH 0.904.
- Agentic workflow: native function calling; no tau-bench / SWE-bench numbers published.
- Sub-agents: 26-32 tok/s at 4k (estimate); below the 50 minimum.
- Reasoning: excellent for 14B: AIME25 0.850, AIME24 0.898, GPQA 0.712, LiveCodeBench 0.646.
- Tool usage: native function calling.
- Sidecar fit: strong reasoning sub-agent at 4k-32k context; not a 256K main brain on 12 GB.
- Speed vs 50+ tok/s goal: misses (26-32 at 4k estimate).

## 12. Sources

- Model card: https://huggingface.co/mistralai/Ministral-3-14B-Reasoning-2512
- Config: https://huggingface.co/mistralai/Ministral-3-14B-Reasoning-2512/raw/main/config.json
- GGUF sizes: https://huggingface.co/mistralai/Ministral-3-14B-Reasoning-2512-GGUF
- Launch blog (2 Dec 2025): https://mistral.ai/news/mistral-3
- Paper: https://arxiv.org/abs/2601.08584
- Unsloth VRAM table: https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
- RTX 3060 measured speeds: https://hardware-corner.net/gpu-llm-benchmarks/rtx-3060-12gb/ (via https://rigrunsai.com/gpu/rtx-3060-12gb and https://specpicks.com/reviews/rtx-3060-12gb-ollama-vs-llama-cpp-vs-vllm-2026)

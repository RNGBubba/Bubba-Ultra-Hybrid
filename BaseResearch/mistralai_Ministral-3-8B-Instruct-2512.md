# mistralai/Ministral-3-8B-Instruct-2512 — Ministral 3 8B Instruct

Batch 2 report. Read-only research. Speed numbers are ESTIMATES unless marked "measured". KV cache numbers are calculated from `config.json` with the formula shown.

## 1. Identity and licence

| Field | Value |
| --- | --- |
| Exact HF repo id | `mistralai/Ministral-3-8B-Instruct-2512` (GGUF: `mistralai/Ministral-3-8B-Instruct-2512-GGUF`) |
| Author | Mistral AI |
| Release date | 2 December 2025 (Mistral 3 launch) |
| Licence (exact) | Apache 2.0 (`license: apache-2.0`). HF repo is gated: you accept Mistral's privacy terms to download. |
| Rename allowed | Yes. Keep notices, state changes (Apache 2.0 §4). No trademark rights to "Mistral" (Apache 2.0 §6). |
| Redistribute allowed | Yes, commercial and non-commercial. |
| Limits to know | Apache 2.0 notices. HF gate is an account/privacy step, not a licence restriction. |

## 2. Size and architecture

| Field | Value | Source |
| --- | --- | --- |
| Params total | 8.9B total (HF repo listing): about 8.5B language model + 0.4B vision encoder = 8.9B; GGUF tensor table lists 8.5B | model card; deskgpu.com; localllm |
| Params active | Dense (no MoE) | config.json |
| Layers | 34 | config.json |
| Attention | Full attention on all 34 layers (no sliding window). GQA: 32 query heads, 8 KV heads, head_dim 128. RoPE theta 1M with YaRN scaling (factor 16, original max 16384 → 262,144), llama_4_scaling beta 0.1 | config.json |
| MoE / MTP / hybrid | No MoE. No MTP. No hybrid attention | config.json |
| Context length | 262,144 tokens (256K) | config.json |
| Vocab size / tokenizer | 131,072; Tekken tokenizer (mistral-common ≥ 1.8.6) | config.json, model card |
| Modalities | Text and image (Pixtral vision encoder: 24 layers, hidden 1024, patch 14, image size 1540). No audio | config.json |
| Precision | Source weights are FP8 (instruct); BF16 base and reasoning variants exist | model card |

## 3. Benchmarks (with links)

From the Ministral 3 model card comparison table. Careful: the "Reasoning" table row for Ministral 3 8B is the Reasoning variant; the "Instruct" and "Base" tables are the Instruct/Base variants.

| Area | Benchmark | Score | Link |
| --- | --- | --- | --- |
| Reasoning variant | AIME 2025 | 0.787 | https://huggingface.co/mistralai/Ministral-3-8B-Instruct-2512 |
| Reasoning variant | AIME 2024 | 0.860 | same |
| Reasoning variant | GPQA Diamond | 0.668 | same |
| Reasoning variant | LiveCodeBench | 0.616 | same |
| Coding / instruct | MATH Maj@1 | 0.876 | same |
| Instruction / chat | Arena Hard | 0.509 | same |
| Instruction / chat | WildBench | 66.8 | same |
| Multimodal | MM MTBench | 8.08 | same |
| General (base) | MMLU 5-shot / MMLU Redux | 0.761 / 0.793 | same |
| General (base) | Multilingual MMLU | 0.706 | same |
| Math / code (base) | MATH CoT 2-shot | 0.626 | same |
| Trivia | TriviaQA 5-shot | 0.681 | same |
| Agentic tool use | No tau-bench / SWE-bench numbers published | — | — |

## 4. Download size

| Format | Size | Source |
| --- | --- | --- |
| Original weights (FP8) | 10.4 GB | developersdigest.tech local models page |
| BF16 (GGUF BF16) | 17 GB (16.99 GB) | mistralai/Ministral-3-8B-Instruct-2512-GGUF |
| Q4_K_M | 5.2 GB | same |
| Q5_K_M | 6.06 GB | same |
| Q8_0 | 9.03 GB | same |

## 5. KV cache and VRAM

Formula (bf16 KV, 2 bytes per value):
`KV bytes = layers × tokens × 2 (K and V) × n_kv_heads × head_dim × 2 bytes`
All 34 layers are full attention, so nothing is capped by a window.

- Per layer: 2 × 8 KV heads × 128 dim × 2 bytes = 4 KiB per token.
- 34 layers → 136 KiB per token. This matches the published 136.0 KiB/token for this model (deskgpu.com).

| Context | KV cache bf16 | Calculation |
| --- | --- | --- |
| 4k | 0.57 GB | 136 KiB × 4096 = 544 MiB |
| 32k | 4.56 GB | 136 KiB × 32768 = 4352 MiB (4.25 GiB) |
| 128k | 18.25 GB | 136 KiB × 131072 = 17 GiB |
| 256k | 36.50 GB | 136 KiB × 262144 = 34 GiB |

VRAM estimate = Q4_K_M weights + KV cache + ~0.5 GB runtime/compute buffer (assumption).

| Context | Total VRAM (Q4_K_M 5.2 GB, bf16 KV) | Fits RTX 3060 12 GB? |
| --- | --- | --- |
| 4k | 5.2 + 0.57 + 0.5 = 6.3 GB | Yes |
| 32k | 5.2 + 4.56 + 0.5 = 10.3 GB | Yes |
| 128k | 5.2 + 18.25 + 0.5 = 24.0 GB | No with bf16 KV. With Q8 KV (9.1 GB): 14.8 GB, no. With Q4 KV (4.56 GB): 10.3 GB, fits |
| 256k | 5.2 + 9.13 (Q4 KV) + 0.5 = 14.8 GB | No |

So on 12 GB: 32k full quality, about 128k with Q4 KV cache, 256k not reachable.

## 6. Speed estimate on RTX 3060 12 GB (ESTIMATES)

Formula: `output tok/s ≈ (360 GB/s × efficiency) / bytes read per token`, efficiency 65-80% → 234-288 GB/s. Bytes read per token = weights + KV cache read at that context. Prompt read calibrated from measured RTX 3060 runs.

| Context | Bytes read/token | Output tok/s (estimate) | Prompt read tok/s (estimate) |
| --- | --- | --- | --- |
| 4k | 5.2 + 0.57 = 5.77 GB | 41-50 | 1,600-2,100 |
| 32k | 5.2 + 4.56 = 9.76 GB | 24-30 | 700-1,100 |
| 128k (Q4 KV cache) | 5.2 + 4.56 = 9.76 GB | 24-30 | 200-400 |

Measured cross-check: Qwen3 8B Q4_K on RTX 3060 12 GB: 1,697 tok/s prompt, 55.2 tok/s output at 4K; 1,119 / 42.0 at 16K; 765 / 31.9 at 32K (Hardware Corner via rigrunsai/specpicks). Ministral 3 8B's KV cache is close to, and slightly smaller than, Qwen3 8B's: 136 KiB/token here (34 layers × 4 KiB) vs 144 KiB/token for Qwen3 8B (36 layers × 4 KiB). So the Qwen3 8B measurements are a fair cross-check for long-context speed.

## 7. What can be edited

| Edit | Difficulty | Notes |
| --- | --- | --- |
| Weights (fine-tune) | Easy | Unsloth 4-bit bnb build exists (`unsloth/Ministral-3-8B-Instruct-2512-unsloth-bnb-4bit`); QLoRA about 6 GB by Unsloth's table (8B: 6 GB) |
| Experts | N/A | Dense model |
| Layers (add/drop) | Medium-Hard | Needs healing training |
| Attention (window, pattern, type) | Medium | All layers full attention; adding sliding windows is a config/code change plus retraining |
| KV cache layout | Easy | Quantise KV in llama.cpp (`q8_0`, `q4_0`) |
| Tokenizer | Medium-Hard | 131K Tekken vocab; mistral-common tooling |
| Embeddings | Medium | Untied embeddings (`tie_word_embeddings: false`) |
| Context extension | Hard | 256K already via YaRN; beyond needs new scaling and training |
| Architecture changes | Hard | Open code and weights; runtimes must follow |
| Full retraining | Not on this card | Full FFT far above 12 GB |

## 8. What it already has

- MoE: No (dense).
- Hybrid attention: No. Full attention on every layer (YaRN RoPE extends context to 256K).
- MTP: No.
- Reasoning mode: Not in the Instruct model. A separate `Ministral-3-8B-Reasoning-2512` model does reasoning.
- Tool calling: Yes, native function calling and JSON output (Mistral tool-call parser).
- Vision / audio: Vision yes (Pixtral encoder); audio no.
- Long context: 256K.
- Chat template: Yes (mistral-common v1.8.6+; `--tokenizer_mode mistral`).

## 9. What cannot be added / limits

- Full attention means the KV cache grows linearly with no window cap: 18.25 GB at 128k, 36.5 GB at 256k in bf16. Long context is memory-bound on a 12 GB card.
- Instruct model has no built-in thinking mode; use the Reasoning variant for that.
- 256K comes from YaRN scaling (original max 16,384, factor 16), not from a 256K pretraining run.
- Licence: Apache 2.0 notice/trademark rules only.
- Support: llama.cpp supports it (official GGUF, b7216+ per localllm); transformers 5.x dev per config; vLLM needs mistral-common ≥ 1.8.6 and `--tokenizer_mode mistral`; Unsloth publishes a 4-bit build.

## 10. Fine-tune support on RTX 3060 12 GB

- Unsloth 4-bit bnb build exists: https://huggingface.co/unsloth/Ministral-3-8B-Instruct-2512-unsloth-bnb-4bit (Unsloth collection includes GGUF, 4-bit and FP8 formats).
- Unsloth minimum table: 8B QLoRA 6 GB / LoRA 22 GB; 9B QLoRA 6.5 GB / LoRA 24 GB. QLoRA fits 12 GB; 16-bit LoRA does not. Source: https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
- No Ministral-3-specific Unsloth fine-tune guide page was found in this session; verify the training script on your card before long runs.

## 11. Fit with BubbaAI

- Memory: 256K native-ish (YaRN). On 12 GB: 32k comfortable (10.3 GB), ~128k only with Q4 KV cache. Good as a memory worker, limited as a 256K brain on this card.
- Coding: good. LiveCodeBench 0.616 (reasoning variant table), MATH 0.876, MM MTBench 8.08.
- Agentic workflow: tool calling and JSON output are native; no tau-bench/SWE-bench numbers published.
- Sub-agents: 41-50 tok/s at 4k (estimate) is near the 50 minimum; at 32k it drops to 24-30.
- Reasoning: strong in the Reasoning variant (AIME25 0.787, GPQA 0.668); the Instruct variant has no thinking mode.
- Tool usage: native function calling.
- Sidecar fit: good compact vision-capable worker; for 256K main brain, Gemma 4 12B fits the card better.
- Speed vs 50+ tok/s goal: borderline at 4k (41-50 estimate), misses at 32k.

## 12. Sources

- Model card: https://huggingface.co/mistralai/Ministral-3-8B-Instruct-2512
- Config: https://huggingface.co/mistralai/Ministral-3-8B-Instruct-2512/raw/main/config.json
- GGUF sizes and template: https://huggingface.co/mistralai/Ministral-3-8B-Instruct-2512-GGUF
- Launch blog (2 Dec 2025): https://mistral.ai/news/mistral-3
- Paper: https://arxiv.org/abs/2601.08584
- KV/token and llama.cpp support: https://deskgpu.com/en/models/ministral-3-8b-instruct-2512/ ; https://localllm.az-arte.com/en/models/ministral-3-8b-instruct-2512
- FP8 size: https://www.developersdigest.tech/local-models/ministral-3-8b
- Unsloth 4-bit build: https://huggingface.co/unsloth/Ministral-3-8B-Instruct-2512-unsloth-bnb-4bit
- Unsloth VRAM table: https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
- RTX 3060 measured speeds: https://hardware-corner.net/gpu-llm-benchmarks/rtx-3060-12gb/ (via https://rigrunsai.com/gpu/rtx-3060-12gb and https://specpicks.com/reviews/best-local-llm-12gb-vram-2026)

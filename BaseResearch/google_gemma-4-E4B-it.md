# google/gemma-4-E4B-it — Gemma 4 E4B (instruction-tuned)

Batch 2 report. Read-only research. Speed numbers are ESTIMATES unless marked "measured". KV cache numbers are calculated from `config.json` with the formula shown.

## 1. Identity and licence

| Field | Value |
| --- | --- |
| Exact HF repo id | `google/gemma-4-E4B-it` (base pre-trained twin: `google/gemma-4-E4B`) |
| Author | Google DeepMind |
| Release date | 2 April 2026 (Raschka fact sheet; Gemma 4 launch) |
| Licence (exact) | Apache 2.0 (`license: apache-2.0`, licence link `https://ai.google.dev/gemma/docs/gemma_4_license`) |
| Rename allowed | Yes. Apache 2.0 lets you modify and rebrand. Keep the copyright and licence notices, state that you changed the files (Apache 2.0 §4). Do not use the "Gemma" name or logo as your brand (Apache 2.0 §6 gives no trademark rights). |
| Redistribute allowed | Yes, commercial and non-commercial, under Apache 2.0 terms. |
| Limits to know | Apache 2.0 notice and change-statement duties. Google's Gemma Prohibited Use Policy is linked from the docs; it is not part of the Apache 2.0 licence text. |

## 2. Size and architecture

| Field | Value | Source |
| --- | --- | --- |
| Params total | 8B with per-layer embeddings (PLE); 4.5B "effective" (active compute path) | model card |
| Params active | Dense (no MoE). 4.5B effective | model card |
| Layers | 42 | config.json |
| Attention | Hybrid: 35 sliding-window layers + 7 full/global layers (5:1, last layer global). Sliding window 512 tokens. GQA: 8 query heads, 2 KV heads, head_dim 256. Global layers: head_dim 512, K and V separate. QK-Norm. p-RoPE (partial factor 0.25, theta 1M) on global layers; RoPE theta 10k on sliding layers | config.json, tech report |
| KV sharing | Yes. First 24 layers produce the KV cache for all 42 layers (`num_kv_shared_layers: 18`) | config.json, Raschka |
| MoE / MTP / hybrid | No MoE. Separate MTP drafter head (77M params, 4-layer transformer) for speculative decoding | tech report |
| Context length | 131,072 tokens (128K) | config.json |
| Vocab size / tokenizer | 262,144; Gemma SentencePiece-style tokenizer (262K) | config.json |
| Modalities | Text, image (~150M vision encoder), audio (~300M audio encoder), video as frames. Output text | model card |
| Training cutoff | January 2025 | model card |

## 3. Benchmarks (with links)

All from the official Gemma 4 model card / technical report (instruction-tuned model, thinking mode where noted).

| Area | Benchmark | Score | Link |
| --- | --- | --- | --- |
| General | MMLU Pro | 69.4% | https://ai.google.dev/gemma/docs/core/model_card_4 |
| General | MMMLU (multilingual) | 76.6% | same |
| Reasoning | GPQA Diamond | 58.6% | same |
| Reasoning | AIME 2026 (no tools) | 42.5% | same |
| Reasoning | BigBench Extra Hard | 33.1% | same |
| Coding | LiveCodeBench v6 | 52.0% | same |
| Coding | Codeforces ELO | 940 | same |
| Coding | SciCode | 24.0% | https://arxiv.org/html/2607.02770 |
| Agentic / tools | Tau2 (average over 3) | 42.2% (tau2 retail 57.5%) | model card; https://deepmind.google/models/gemma/gemma-4/ |
| Agentic | Terminal Bench Hard | 8.0% | tech report |
| Instruction | IFEval / IFBench | 96.7% / 44.0% | tech report |
| Long context | MRCR v2 8-needle 128k | 25.4% | model card |
| Vision | MMMU Pro / MATH-Vision | 52.6% / 59.5% | model card |
| Audio | CoVoST / FLEURS (lower better) | 35.54 / 0.08 | model card |

## 4. Download size

| Format | Size | Source |
| --- | --- | --- |
| BF16 | 15.1 GB | unsloth/gemma-4-E4B-it-GGUF (BF16 file) |
| Q4_K_M | 4.98 GB | unsloth/gemma-4-E4B-it-GGUF |
| UD-Q4_K_XL (dynamic 4-bit) | 5.13 GB | same |
| Q8_0 | 8.19 GB | same |
| Google QAT q4_0 | 5.15 GB (+ mmproj 0.99 GB) | google/gemma-4-E4B-it-qat-q4_0-gguf (via huiahub table) |
| mmproj (vision + audio projector) | BF16 0.99 GB / Q8_0 0.56 GB | rohitghumare.com guide, huiahub table |
| MTP drafter | Q8_0 98.7 MB / BF16 172 MB | unsloth GGUF page |

## 5. KV cache and VRAM

Formula (bf16 KV, 2 bytes per value):
`KV bytes = unique_layers × tokens × 2 (K and V) × n_kv_heads × head_dim × 2 bytes`
Sliding-window layers are capped at the window (512 tokens here). Only the first 24 layers hold KV (KV sharing).

- Unique sliding layers: 20 × 2 KV heads × 256 dim × 2 (K,V) × 2 bytes = 2 KiB per token per layer → 40 KiB/token, capped at 512 tokens → 20 MiB fixed.
- Unique global layers: 4 × 2 KV heads × 512 dim × 2 (K,V) × 2 bytes = 4 KiB per token per layer → 16 KiB/token.
- Long-context total: 40 + 16 = 56 KiB/token. This matches Raschka's published 56 KiB/token for E4B.

| Context | KV cache bf16 | Calculation |
| --- | --- | --- |
| 4k | 0.09 GB | 20 MiB fixed + 16 KiB × 4096 = 64 MiB → 84 MiB |
| 32k | 0.56 GB | 20 MiB + 16 KiB × 32768 = 512 MiB → 532 MiB |
| 128k | 2.17 GB | 20 MiB + 16 KiB × 131072 = 2048 MiB → 2068 MiB |
| 256k | 4.32 GB (extrapolated, beyond native 128K) | 20 MiB + 4096 MiB = 4116 MiB (4,316 MB) |

Cross-check: the tech report Table 3 lists E4B KV cache +0.14 GB at 32k with int8 KV caching. My bf16 figure is 0.56 GB; half of that (int8) is 0.28 GB. The report's accounting is lower; treat my number as the conservative upper estimate.

VRAM estimate = Q4_K_M weights + KV cache + ~0.5 GB runtime/compute buffer (assumption). Add ~0.6-1.0 GB if you load the vision/audio mmproj.

| Context | Total VRAM (Q4_K_M, bf16 KV) | Fits RTX 3060 12 GB? |
| --- | --- | --- |
| 4k | 4.98 + 0.09 + 0.5 = 5.6 GB | Yes, lots of headroom |
| 32k | 4.98 + 0.56 + 0.5 = 6.0 GB | Yes |
| 128k | 4.98 + 2.17 + 0.5 = 7.7 GB | Yes |

## 6. Speed estimate on RTX 3060 12 GB (ESTIMATES)

Formula: `output tok/s ≈ (360 GB/s × efficiency) / bytes read per token`, efficiency 65-80% → 234-288 GB/s. Bytes read per token = weights read + KV cache read at that context. Prompt read (prefill) is compute-bound; calibrated from measured RTX 3060 runs (see section 12).

Two weight-read bases are shown because E4B has 8B total params but only 4.5B effective: (a) full Q4 file size 4.98 GB (upper bound on bytes read), (b) active path ~2.8-3.2 GB (4.5B effective at ~4.9 bits/weight).

| Context | Bytes read/token | Output tok/s (estimate) | Prompt read tok/s (estimate) |
| --- | --- | --- | --- |
| 4k | 4.98 + 0.09 = 5.07 GB (a) / ~3.0 GB (b) | 46-57 (a) / 70-100 (b) → central 50-80 | 1,500-3,000 |
| 32k | 4.98 + 0.56 = 5.54 GB (a) | 42-52 (a) / 60-90 (b) | 700-1,400 |
| 128k | 4.98 + 2.17 = 7.15 GB (a) | 33-40 (a) / 45-65 (b) | 250-500 |

Measured cross-check: llm-bench.io reports 15 community runs of gemma-4-e4b on 9 GPUs: average 53.4 tok/s, peak 103.8 tok/s, average prompt processing 890.9 tok/s. The decode average (53.4 tok/s) sits inside the 4k estimate band (50-80 tok/s). The prompt average (890.9 tok/s, across 9 GPUs) is below the 4k prompt estimate of 1,500-3,000 tok/s, so treat the prompt bands as an upper end for this card.

## 7. What can be edited

| Edit | Difficulty | Notes |
| --- | --- | --- |
| Weights (fine-tune) | Easy | QLoRA fits the card (Unsloth: E4B QLoRA needs 10 GB VRAM) |
| Experts | N/A | Dense model |
| Layers (add/drop) | Medium-Hard | KV sharing assumes the first 24 layers feed the rest; dropping or reordering layers breaks the cache map and needs healing training |
| Attention (window, pattern, type) | Medium | Window size and pattern are config values; changing attention type needs retraining |
| KV cache layout | Easy | Quantise KV in llama.cpp (`--cache-type-k/v q8_0` or `q4_0`); the shared-cache layout itself is code-level |
| Tokenizer | Medium-Hard | 262K vocab, tied embeddings; resize works, but new tokens need embedding training |
| Embeddings | Medium | PLE tables are large (2.8B params of the 8B); editing them is possible but they are most of the file size |
| Context extension | Medium-Hard | p-RoPE on global layers; beyond 128K needs long-context continued training and quality testing |
| Architecture changes | Hard | Open code and weights allow it, but llama.cpp/transformers kernels must follow |
| Full retraining | Not on this card | Full fine-tune needs far more than 12 GB; partial (LoRA) retraining is feasible |

## 8. What it already has

- MoE: No (dense + per-layer embeddings).
- Hybrid attention: Yes (5:1 sliding-window/global, window 512, KV sharing 18/42).
- MTP: Yes. Separate 77M drafter head; Unsloth ships `mtp-` GGUF files; llama.cpp runs it with `--spec-type draft-mtp`.
- Reasoning mode: Yes. Add `<|think|>` at the start of the system prompt; output uses `<|channel>thought ... <channel|>`.
- Tool calling: Yes, native function calling.
- Vision / audio: Yes, both (image ~150M encoder, audio ~300M encoder, video as frames).
- Long context: 128K.
- Chat template: Yes. Standard `system` / `user` / `assistant` roles, `<|turn>` format; use `--jinja` in llama.cpp.

## 9. What cannot be added / limits

- Context is trained to 128K. 256K is not native; it needs context extension training.
- Audio max 30 seconds; video max 60 seconds at 1 frame per second.
- No audio on 26B-A4B / 31B (E4B does have audio).
- Thinking-disabled behaviour differs from the larger models: E4B does not emit an empty thought block.
- Unsloth notes: E4B/E2B share KV state across layers, so `use_cache=False` (common in QLoRA scripts) gives gibberish; keep `use_cache=True`. Audio attention overflows in fp16 on old T4 cards (not an issue on RTX 3060 bf16).
- Licence: Apache 2.0 notice/trademark rules only.
- Support: llama.cpp supports the architecture (text, image, audio, video per Gemma docs); Unsloth supports run and fine-tune; transformers needs a recent version (5.x dev per config).

## 10. Fine-tune support on RTX 3060 12 GB

- Unsloth Gemma 4 fine-tuning guide: "Gemma 4 E2B trains on 8GB VRAM. E4B requires 10GB VRAM." "E4B LoRA requires 17GB VRAM." RL works on 9 GB. So QLoRA fits 12 GB; 16-bit LoRA does not.
- Unsloth general table (minimums): 3B QLoRA 3.5 GB / LoRA 8 GB; 7B 5 / 19; 8B 6 / 22; 9B 6.5 / 24; 11B 7.5 / 29; 14B 8.5 / 33. Source: https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
- Unsloth supports text, vision, audio and RL fine-tuning for Gemma 4. Source: https://unsloth.ai/docs/models/gemma-4/train.md

## 11. Fit with BubbaAI

- Memory: 128K native context; 7.7 GB VRAM at 128K leaves room for sidecar processes in the 32 GB system RAM. External memory, graph RAG and J-Space (no design details were given to this batch) can run beside it; the model itself holds 128K, not 256K.
- Coding: modest. LiveCodeBench v6 52.0, Codeforces 940. Fine for small scripts, not for hard repo work.
- Agentic workflow: weak-to-moderate. Tau2 42.2, Terminal Bench Hard 8.0. It can call tools but long multi-step tasks will need a stronger planner.
- Sub-agents: good fit. 50-80 tok/s at 4k is fast enough to run several small sub-agents (router, summariser, vision/audio reader, memory extractor).
- Reasoning: decent for its size (GPQA 58.6, AIME 42.5) with thinking mode.
- Tool usage: native function calling, structured output works.
- Sidecar fit: good as a fast helper (vision/audio front-end, memory extractor, sub-agent worker). Not the main 256K brain.
- Speed vs 50+ tok/s goal: meets it at 4k-32k (estimate 50-80 at 4k). 200-300 aspirational is not reachable for this size on 360 GB/s without speculative decoding; MTP helps (Unsloth: 1.4-2.2× on GGUF).

## 12. Sources

- Model card: https://huggingface.co/google/gemma-4-E4B-it
- Config: https://huggingface.co/google/gemma-4-E4B-it/raw/main/config.json
- Gemma 4 model card docs: https://ai.google.dev/gemma/docs/core/model_card_4
- Gemma 4 technical report: https://arxiv.org/html/2607.02770
- DeepMind Gemma 4 page: https://deepmind.google/models/gemma/gemma-4/
- Raschka architecture fact sheet (56 KiB/token, release date): https://sebastianraschka.com/llm-architecture-gallery/models/gemma-4-e4b/
- Unsloth GGUF sizes: https://huggingface.co/unsloth/gemma-4-E4B-it-GGUF
- Unsloth run guide: https://unsloth.ai/docs/models/gemma-4
- Unsloth fine-tune guide (10 GB QLoRA, 17 GB LoRA): https://unsloth.ai/docs/models/gemma-4/train.md
- Unsloth MTP guide: https://unsloth.ai/docs/models/mtp.md
- Unsloth VRAM table: https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
- llama.cpp support: https://gemma.ai/deployment/llamacpp
- QAT GGUF sizes: https://huiahub.com/blog/run-gemma-4-locally ; https://rohitghumare.com/guides/gemma-4
- Measured community speeds: https://llm-bench.io/models/gemma-4-e4b
- RTX 3060 calibration: https://github.com/ggml-org/llama.cpp/discussions/15013 ; https://specpicks.com/reviews/llama-cpp-rtx-3060-llama-bench-2026 ; https://rinrin.pages.dev/blog/articles/20260701

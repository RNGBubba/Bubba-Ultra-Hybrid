# google/gemma-4-26B-A4B-it — Gemma 4 26B A4B (MoE, instruction-tuned)

Batch 2 report. Read-only research. Speed numbers are ESTIMATES unless marked "measured". KV cache numbers are calculated from `config.json` with the formula shown.

## 1. Identity and licence

| Field | Value |
| --- | --- |
| Exact HF repo id | `google/gemma-4-26B-A4B-it` (base twin: `google/gemma-4-26B-A4B`) |
| Author | Google DeepMind |
| Release date | 2 April 2026 (Raschka fact sheet; Gemma 4 launch) |
| Licence (exact) | Apache 2.0 (`license: apache-2.0`, licence link `https://ai.google.dev/gemma/docs/gemma_4_license`) |
| Rename allowed | Yes. Keep notices, state changes (Apache 2.0 §4). No trademark rights to "Gemma" (Apache 2.0 §6). |
| Redistribute allowed | Yes, commercial and non-commercial. |
| Limits to know | Apache 2.0 notice and change-statement duties. |

## 2. Size and architecture

| Field | Value | Source |
| --- | --- | --- |
| Params total | 25.2B | model card |
| Params active | 3.8B per token (MoE) | model card |
| Layers | 30 | config.json |
| MoE layout | 128 routed experts + 1 shared expert; 8 routed experts active per token (`top_k_experts: 8`); expert intermediate size 704; hidden size 2816 | config.json, model card |
| Attention | Hybrid: 25 sliding-window layers + 5 global layers (5:1). Sliding window 1024 tokens. GQA: 16 query heads, 8 KV heads, head_dim 256. Global layers: 2 KV heads, head_dim 512, K and V unified (K=V). QK-Norm. p-RoPE (partial factor 0.25, theta 1M) on global layers; RoPE theta 10k on sliding layers | config.json, tech report |
| KV sharing | No (`num_kv_shared_layers: 0`) | config.json |
| MTP / hybrid | Separate MTP drafter head (430M params, model dim 1024) | tech report |
| Context length | 262,144 tokens (256K) | config.json |
| Vocab size / tokenizer | 262,144; Gemma tokenizer | config.json |
| Modalities | Text and image (~550M vision encoder). No audio. Video as frames | model card |
| Training cutoff | January 2025 | model card |

## 3. Benchmarks (with links)

Instruction-tuned model, from the Gemma 4 model card and technical report.

| Area | Benchmark | Score | Link |
| --- | --- | --- | --- |
| General | MMLU Pro | 82.6% | https://ai.google.dev/gemma/docs/core/model_card_4 |
| General | MMMLU | 86.3% | same |
| Reasoning | GPQA Diamond | 82.3% | same |
| Reasoning | AIME 2026 (no tools) | 88.3% | same |
| Reasoning | HLE (no tools / with search) | 8.7% / 17.2% | same |
| Reasoning | BigBench Extra Hard | 64.8% | same |
| Coding | LiveCodeBench v6 | 77.1% | same |
| Coding | Codeforces ELO | 1718 | same |
| Coding | SciCode | 40.0% | https://arxiv.org/html/2607.02770 |
| Agentic / tools | Tau2 (average over 3) | 68.2% (tau2 retail 85.5%) | model card; https://deepmind.google/models/gemma/gemma-4/ |
| Agentic | Terminal Bench Hard | 14.0% | tech report |
| Instruction | IFEval / IFBench | 98.5% / 72.0% | tech report |
| Long context | MRCR v2 8-needle 128k | 44.1% | model card |
| Vision | MMMU Pro / MATH-Vision | 73.8% / 82.4% | model card |

## 4. Download size

| Format | Size | Source |
| --- | --- | --- |
| BF16 | 50.5 GB | unsloth/gemma-4-26B-A4B-it-GGUF |
| Q4_K_M (UD-Q4_K_M) | 16.9 GB | unsloth GGUF page |
| UD-Q4_K_XL (dynamic 4-bit) | 17 GB | same |
| UD-IQ4_XS | 13.6 GB | same |
| UD-IQ3_XXS | 11.4 GB | same |
| UD-IQ2_M | 10.0 GB | same |
| MXFP4_MOE | 16.6 GB | same |
| Q8_0 | 26.9 GB | same |
| Google QAT q4_0 | 14.44 GB (+ mmproj 1.19 GB) | google/gemma-4-26B-A4B-it-qat-q4_0-gguf (via huiahub table) |
| MTP drafter | Q8_0 462 MB | unsloth GGUF page |

## 5. KV cache and VRAM

Formula (bf16 KV, 2 bytes per value):
`KV bytes = unique_layers × tokens × 2 (K and V) × n_kv_heads × head_dim × 2 bytes`
Sliding-window layers are capped at the window (1024 tokens). Global layers use K=V.

- Sliding: 25 layers × 8 KV heads × 256 dim × 2 (K,V) × 2 bytes = 8 KiB per token per layer → 200 KiB/token, capped at 1024 tokens → 200 MiB fixed.
- Global: 5 layers × 2 KV heads × 512 dim × 1 (K=V unified) × 2 bytes = 2 KiB per token per layer → 10 KiB/token.
- Long-context total: 200 + 10 = 210 KiB/token. This matches Raschka's current KV-cache calculation page (210 KiB for Gemma 4 26B-A4B).

| Context | KV cache bf16 | Calculation |
| --- | --- | --- |
| 4k | 0.25 GB | 200 MiB fixed + 10 KiB × 4096 = 40 MiB → 240 MiB (252 MB) |
| 32k | 0.55 GB | 200 MiB + 10 KiB × 32768 = 320 MiB → 520 MiB (545 MB) |
| 128k | 1.55 GB | 200 MiB + 10 KiB × 131072 = 1280 MiB → 1480 MiB (1,552 MB) |
| 256k | 2.89 GB | 200 MiB + 10 KiB × 262144 = 2560 MiB → 2760 MiB (2,894 MB) |

Cross-check: tech report Table 3 lists 26B-A4B KV cache +0.28 GB at 32k with int8 KV caching. My bf16 figure is 0.55 GB; half (int8) is 0.27 GB, close to the report's 0.28 GB.

VRAM estimate = Q4 weights + KV cache + ~0.5 GB runtime/compute buffer (assumption).

| Context | Total VRAM (Q4_K_M 16.9 GB, bf16 KV) | Fits RTX 3060 12 GB? |
| --- | --- | --- |
| 4k | 16.9 + 0.25 + 0.5 = 17.7 GB (17.65) | No. Needs about 5-6 GB on CPU/RAM |
| 32k | 16.9 + 0.55 + 0.5 = 18.0 GB (18.0) | No |
| 256k | 16.9 + 2.89 + 0.5 = 20.3 GB | No |

Smaller quants on the card:

| Quant | 4k total | 32k total | 128k total | Fits 12 GB? |
| --- | --- | --- | --- | --- |
| UD-IQ2_M (10.0 GB) | 10.0 + 0.25 + 0.5 = 10.8 GB | 10.0 + 0.55 + 0.5 = 11.1 GB (11.05) | 10.0 + 1.55 + 0.5 = 12.1 GB (12.05) | 4k and 32k tight; 128k no |
| UD-IQ3_XXS (11.4 GB) | 11.4 + 0.25 + 0.5 = 12.2 GB (12.15) | — | — | No |

## 6. Speed estimate on RTX 3060 12 GB (ESTIMATES)

Formula: `output tok/s ≈ (360 GB/s × efficiency) / bytes read per token`, efficiency 65-80% → 234-288 GB/s. For MoE, bytes read per token = active expert weights (3.8B active at ~4.9 bits ≈ 2.3 GB) + attention/shared weights + KV read. MoE routing reads scattered experts, so efficiency is lower than dense (use 50-70%).

Case A: full Q4_K_M (16.9 GB) does not fit 12 GB. About 5-6 GB sits in system RAM; active experts on the CPU side are read over PCIe each token. Estimate: 10-25 tok/s at 4k (estimate; PCIe and CPU bound). Prompt read: 500-1,200 tok/s.

Case B: UD-IQ2_M (10.0 GB) fully on the GPU. Active bytes ≈ 3.8B × ~2.5 bits / 8 ≈ 1.2 GB + KV 0.25 GB = ~1.45 GB read/token. At 234-288 GB/s × 50-70% MoE efficiency: 80-130 tok/s theoretical; practical estimate 50-100 tok/s at 4k, 45-95 at 32k. Prompt read: 2,500-4,000 tok/s (active 3.8B is compute-light).

Unsloth's own statement: the 26B-A4B "runs almost as fast as a 4B-parameter model" because only 3.8B params are active. That holds only when all experts are in fast memory (VRAM).

## 7. What can be edited

| Edit | Difficulty | Notes |
| --- | --- | --- |
| Weights (fine-tune) | Medium | MoE: Unsloth says "MoE QLoRA not recommended" for 26B-A4B and LoRA needs >40 GB. Not fine-tunable on 12 GB |
| Experts | Hard | 128 experts; adding/removing/pruning experts needs retraining and router work |
| Layers (add/drop) | Medium-Hard | Needs healing training |
| Attention (window, pattern, type) | Medium | Config values; type change needs retraining |
| KV cache layout | Easy | Quantise KV in llama.cpp |
| Tokenizer | Medium-Hard | 262K vocab, tied embeddings |
| Embeddings | Medium | Tied input/output embeddings |
| Context extension | Hard | 256K native; beyond needs long-context training |
| Architecture changes | Hard | Open code and weights; runtimes must follow |
| Full retraining | Not on this card | Needs far more than 12 GB |

## 8. What it already has

- MoE: Yes (128 routed + 1 shared, 8 active, 3.8B active params).
- Hybrid attention: Yes (5:1 sliding-window/global, window 1024, K=V on global layers, p-RoPE).
- MTP: Yes. Separate 430M drafter head; Unsloth ships `mtp-` GGUF files; llama.cpp runs it with `--spec-type draft-mtp`.
- Reasoning mode: Yes. `<|think|>` at the start of the system prompt.
- Tool calling: Yes, native function calling.
- Vision / audio: Vision yes (~550M encoder); audio no.
- Long context: 256K.
- Chat template: Yes. Standard roles; use `--jinja` in llama.cpp.

## 9. What cannot be added / limits

- Context is trained to 256K.
- No audio input on this size.
- Q4_K_M (16.9 GB) does not fit 12 GB VRAM; only IQ2/IQ3 quants fit, with quality loss.
- MoE fine-tuning is hard: Unsloth says MoE QLoRA is not recommended and LoRA needs >40 GB.
- Unsloth notes an IndexError bug on 26B-A4B and 31B inference in some transformers versions (cache_utils update).
- Licence: Apache 2.0 notice/trademark rules only.
- Support: llama.cpp supports the architecture; Unsloth supports run and fine-tune (on bigger GPUs); transformers 5.x dev per config.

## 10. Fine-tune support on RTX 3060 12 GB

- Unsloth Gemma 4 fine-tuning guide: "31B QLoRA works with 22GB and 26B-A4B LoRA needs >40GB". "MoE QLoRA not recommended" for 26B-A4B; prefer 16-bit LoRA if memory allows. Not feasible on 12 GB. Source: https://unsloth.ai/docs/models/gemma-4/train.md
- Unsloth general table: 27B QLoRA 22 GB / LoRA 64 GB; 32B QLoRA 26 GB / LoRA 76 GB. Source: https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements

## 11. Fit with BubbaAI

- Memory: 256K native context, but Q4 does not fit the card; IQ2_M fits at 4k-32k only. Not a 256K memory brain on 12 GB at good quality.
- Coding: strong (LiveCodeBench v6 77.1, Codeforces 1718, SciCode 40.0).
- Agentic workflow: strong (Tau2 68.2, tau2 retail 85.5, Terminal Bench Hard 14.0).
- Sub-agents: if fully in VRAM (IQ2_M), 50-100 tok/s makes it a good multi-agent worker; with Q4 partly on CPU, 10-25 tok/s is too slow for many sub-agents.
- Reasoning: very strong for its size (GPQA 82.3, AIME 88.3, BBEH 64.8).
- Tool usage: native function calling.
- Sidecar fit: quality is near 31B, but memory fit on 12 GB is the blocker. Good target if the GPU is upgraded to 16-24 GB, or with IQ2_M as a compromise.
- Speed vs 50+ tok/s goal: meets it only when fully GPU-resident (IQ2_M). Q4 with CPU offload misses it.

## 12. Sources

- Model card: https://huggingface.co/google/gemma-4-26B-A4B-it
- Config: https://huggingface.co/google/gemma-4-26B-A4B-it/raw/main/config.json
- Gemma 4 model card docs: https://ai.google.dev/gemma/docs/core/model_card_4
- Gemma 4 technical report: https://arxiv.org/html/2607.02770
- DeepMind Gemma 4 page: https://deepmind.google/models/gemma/gemma-4/
- Raschka KV-cache calculation (210 KiB/token): https://sebastianraschka.com/llm-architecture-gallery/models/gemma-4-26b-a4b/
- Unsloth GGUF sizes: https://huggingface.co/unsloth/gemma-4-26B-A4B-it-GGUF
- Unsloth run guide: https://unsloth.ai/docs/models/gemma-4
- Unsloth fine-tune guide: https://unsloth.ai/docs/models/gemma-4/train.md
- Unsloth MTP guide: https://unsloth.ai/docs/models/mtp.md
- Unsloth VRAM table: https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
- QAT GGUF sizes: https://huiahub.com/blog/run-gemma-4-locally
- RTX 3060 calibration: https://github.com/ggml-org/llama.cpp/discussions/15013 ; https://specpicks.com/reviews/llama-cpp-rtx-3060-llama-bench-2026

## 13. Pass 117 addendum (2026-12-27): measured RTX 3060 offload rows

Source: https://github.com/Ajay9o9/runs-on-a-3060/blob/main/RESULTS.md (read 2026-12-27). Machine: RTX 3060 12 GB, 64 GB RAM, llama.cpp with `--n-cpu-moe` (ncmoe), Q6 quant, KV q8_0.

| Setup | Offload | Prefill pp4096 tok/s | Output tg256 tok/s | Peak VRAM reported |
| --- | --- | --- | --- | --- |
| Q6 | ngl 99, ncmoe 32 | ~540 | ~34 | ~3.8 GB |
| Q6 | ngl 99, ncmoe 20 | ~690 | ~39 | ~10.1 GB |

These are third-party offload rows (weights partly in RAM), not a full-VRAM fit and not on the owner's PC. They are close to the earlier 10-25 tok/s Q4 offload estimate: usable for occasional work, below the 50 tok/s floor.

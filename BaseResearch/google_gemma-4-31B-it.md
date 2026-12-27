# google/gemma-4-31B-it — Gemma 4 31B (dense, instruction-tuned)

Batch 2 report. Added as a strong extra from the Gemma family. Read-only research. Speed numbers are ESTIMATES unless marked "measured". KV cache numbers are calculated from `config.json` with the formula shown.

## 1. Identity and licence

| Field | Value |
| --- | --- |
| Exact HF repo id | `google/gemma-4-31B-it` (base twin: `google/gemma-4-31B`) |
| Author | Google DeepMind |
| Release date | 2 April 2026 (Gemma 4 launch) |
| Licence (exact) | Apache 2.0 (`license: apache-2.0`, licence link `https://ai.google.dev/gemma/docs/gemma_4_license`) |
| Rename allowed | Yes. Keep notices, state changes (Apache 2.0 §4). No trademark rights to "Gemma" (Apache 2.0 §6). |
| Redistribute allowed | Yes, commercial and non-commercial. |
| Limits to know | Apache 2.0 notice and change-statement duties. |

## 2. Size and architecture

| Field | Value | Source |
| --- | --- | --- |
| Params total | 30.7B | model card |
| Params active | Dense (no MoE) | model card |
| Layers | 60 | config.json |
| Attention | Hybrid: 50 sliding-window layers + 10 global layers (5:1). Sliding window 1024 tokens. GQA: 32 query heads, 16 KV heads, head_dim 256. Global layers: 4 KV heads, head_dim 512, K and V unified (K=V). QK-Norm. p-RoPE (partial factor 0.25, theta 1M) on global layers; RoPE theta 10k on sliding layers | config.json, tech report |
| KV sharing | No (`num_kv_shared_layers: 0`) | config.json |
| MTP / hybrid | Separate MTP drafter head (500M params, model dim 1024) | tech report |
| Context length | 262,144 tokens (256K) | config.json |
| Vocab size / tokenizer | 262,144; Gemma tokenizer | config.json |
| Modalities | Text and image (~550M vision encoder). No audio. Video as frames | model card |
| Training cutoff | January 2025 | model card |

## 3. Benchmarks (with links)

Instruction-tuned model, from the Gemma 4 model card and technical report.

| Area | Benchmark | Score | Link |
| --- | --- | --- | --- |
| General | MMLU Pro | 85.2% | https://ai.google.dev/gemma/docs/core/model_card_4 |
| General | MMMLU | 88.4% | same |
| Reasoning | GPQA Diamond | 84.3% | same |
| Reasoning | AIME 2026 (no tools) | 89.2% | same |
| Reasoning | HLE (no tools / with search) | 19.5% / 26.5% | same |
| Reasoning | BigBench Extra Hard | 74.4% | same |
| Coding | LiveCodeBench v6 | 80.0% | same |
| Coding | Codeforces ELO | 2150 | same |
| Coding | SciCode | 43.0% | https://arxiv.org/html/2607.02770 |
| Agentic / tools | Tau2 (average over 3) | 76.9% (tau2 retail 86.4%) | model card; https://deepmind.google/models/gemma/gemma-4/ |
| Agentic | Terminal Bench Hard | 36.0% | tech report |
| Instruction | IFEval / IFBench | 98.9% / 76.0% | tech report |
| Long context | MRCR v2 8-needle 128k | 66.4% | model card |
| Vision | MMMU Pro / MATH-Vision | 76.9% / 85.6% | model card |
| Arena | Arena AI (text), as of 2 Apr 2026 | 1452 | https://deepmind.google/models/gemma/gemma-4/ |
| Arena | LMArena Elo (tech report table) | 1451 | https://arxiv.org/html/2607.02770 |

## 4. Download size

| Format | Size | Source |
| --- | --- | --- |
| BF16 | 62.5 GB (localrigcheck) / 64.0 GB (tech report Table 3) | localrigcheck.com/gemma-4 ; tech report |
| Q4_K_M | 18.7 GB | lmstudio-community GGUF listing via gemma4all.com |
| UD-Q4_K_XL (dynamic 4-bit) | about 19 GB | unsloth GGUF page (4-bit range 17-20 GB per Unsloth) |
| Google QAT q4_0 | 17.65 GB (+ mmproj 1.20 GB) | google/gemma-4-31B-it-qat-q4_0-gguf (via huiahub table) |
| Q8_0 | 34 GB | huiahub table (Ollama tags) |
| MTP drafter | Q8_0 462 MB / BF16 855 MB | unsloth GGUF page |

## 5. KV cache and VRAM

Formula (bf16 KV, 2 bytes per value):
`KV bytes = unique_layers × tokens × 2 (K and V) × n_kv_heads × head_dim × 2 bytes`
Sliding-window layers are capped at the window (1024 tokens). Global layers use K=V.

- Sliding: 50 layers × 16 KV heads × 256 dim × 2 (K,V) × 2 bytes = 16 KiB per token per layer → 800 KiB/token, capped at 1024 tokens → 800 MiB fixed.
- Global: 10 layers × 4 KV heads × 512 dim × 1 (K=V) × 2 bytes = 4 KiB per token per layer → 40 KiB/token.
- Long-context total: 840 KiB/token.

| Context | KV cache bf16 | Calculation |
| --- | --- | --- |
| 4k | 1.01 GB | 800 MiB fixed + 40 KiB × 4096 = 160 MiB → 960 MiB |
| 32k | 2.18 GB | 800 MiB + 40 KiB × 32768 = 1280 MiB → 2080 MiB |
| 128k | 6.21 GB | 800 MiB + 40 KiB × 131072 = 5120 MiB → 5920 MiB |
| 256k | 11.58 GB | 800 MiB + 40 KiB × 262144 = 10240 MiB → 11040 MiB |

Cross-check: tech report Table 3 lists 31B KV cache +1.10 GB at 32k with int8 KV caching. My bf16 figure is 2.18 GB; half (int8) is 1.09 GB. Match.

VRAM estimate = Q4 weights + KV cache + ~0.5 GB runtime/compute buffer (assumption).

| Context | Total VRAM (Q4_K_M 18.7 GB, bf16 KV) | Fits RTX 3060 12 GB? |
| --- | --- | --- |
| 4k | 18.7 + 1.01 + 0.5 = 20.2 GB | No. Needs about 8 GB on CPU/RAM |
| 32k | 18.7 + 2.18 + 0.5 = 21.4 GB | No |
| 256k | 18.7 + 11.58 + 0.5 = 30.8 GB | No |

With Google QAT q4_0 (17.65 GB): 4k = 17.65 + 1.01 + 0.5 = 19.2 GB. Still does not fit 12 GB.

## 6. Speed estimate on RTX 3060 12 GB (ESTIMATES)

Formula: `output tok/s ≈ (360 GB/s × efficiency) / bytes read per token`, efficiency 65-80% → 234-288 GB/s.

Case A: hypothetical full GPU (not this card). 4k: 18.7 + 1.01 = 19.7 GB read → 12-15 tok/s. 32k: 18.7 + 2.18 = 20.9 GB → 11-14 tok/s. Prompt read: 500-800 tok/s at 4k.

Case B: on the RTX 3060 12 GB. About 8 GB of weights must sit in system RAM and are read over PCIe each token. Estimate: 3-6 tok/s at 4k (estimate). Prompt read: 150-350 tok/s.

## 7. What can be edited

| Edit | Difficulty | Notes |
| --- | --- | --- |
| Weights (fine-tune) | Hard on this card | Unsloth: 31B QLoRA needs 22 GB VRAM; does not fit 12 GB |
| Experts | N/A | Dense model |
| Layers (add/drop) | Medium-Hard | Needs healing training |
| Attention (window, pattern, type) | Medium | Config values; type change needs retraining |
| KV cache layout | Easy | Quantise KV in llama.cpp |
| Tokenizer | Medium-Hard | 262K vocab, tied embeddings |
| Embeddings | Medium | Tied input/output embeddings |
| Context extension | Hard | 256K native; beyond needs long-context training |
| Architecture changes | Hard | Open code and weights; runtimes must follow |
| Full retraining | Not on this card | Needs far more than 12 GB |

## 8. What it already has

- MoE: No (dense).
- Hybrid attention: Yes (5:1 sliding-window/global, window 1024, K=V on global layers, p-RoPE).
- MTP: Yes. Separate 500M drafter head; Unsloth ships `mtp-` GGUF files; llama.cpp runs it with `--spec-type draft-mtp`.
- Reasoning mode: Yes. `<|think|>` at the start of the system prompt.
- Tool calling: Yes, native function calling.
- Vision / audio: Vision yes (~550M encoder); audio no.
- Long context: 256K.
- Chat template: Yes. Standard roles; use `--jinja` in llama.cpp.

## 9. What cannot be added / limits

- Context is trained to 256K.
- No audio input on this size.
- Q4_K_M (18.7 GB) and even QAT q4_0 (17.65 GB) do not fit 12 GB VRAM; partial CPU offload is required and speed drops to a few tok/s.
- Unsloth notes an IndexError bug on 26B-A4B and 31B inference in some transformers versions.
- Licence: Apache 2.0 notice/trademark rules only.
- Support: llama.cpp supports the architecture; Unsloth supports run and fine-tune (on bigger GPUs); transformers 5.x dev per config.

## 10. Fine-tune support on RTX 3060 12 GB

- Unsloth Gemma 4 fine-tuning guide: "31B QLoRA works with 22GB". Does not fit 12 GB. Source: https://unsloth.ai/docs/models/gemma-4/train.md
- Unsloth general table: 32B QLoRA 26 GB / LoRA 76 GB; 27B QLoRA 22 GB / LoRA 64 GB. Source: https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements

## 11. Fit with BubbaAI

- Memory: 256K native, but 30.8 GB total at 256k and 20.2 GB at 4k. Not runnable on the card at useful speed.
- Coding: best in the Gemma 4 family (LiveCodeBench v6 80.0, Codeforces 2150, SciCode 43.0).
- Agentic workflow: best in family (Tau2 76.9, Terminal Bench Hard 36.0, IFBench 76.0).
- Sub-agents: too slow on this card (3-6 tok/s estimate with offload).
- Reasoning: best in family (GPQA 84.3, AIME 89.2, HLE 19.5, BBEH 74.4).
- Tool usage: native function calling.
- Sidecar fit: not for this card. Reference target for a future 24 GB+ GPU or a cloud/offline batch worker.
- Speed vs 50+ tok/s goal: misses by a wide margin on 12 GB.

## 12. Sources

- Model card: https://huggingface.co/google/gemma-4-31B-it
- Config: https://huggingface.co/google/gemma-4-31B-it/raw/main/config.json
- Gemma 4 model card docs: https://ai.google.dev/gemma/docs/core/model_card_4
- Gemma 4 technical report: https://arxiv.org/html/2607.02770
- DeepMind Gemma 4 page: https://deepmind.google/models/gemma/gemma-4/
- Raschka fact sheet: https://sebastianraschka.com/llm-architecture-gallery/models/gemma-4-31b/ (gallery index)
- Unsloth GGUF page: https://huggingface.co/unsloth/gemma-4-31B-it-GGUF
- Unsloth run guide: https://unsloth.ai/docs/models/gemma-4
- Unsloth fine-tune guide: https://unsloth.ai/docs/models/gemma-4/train.md
- Unsloth MTP guide: https://unsloth.ai/docs/models/mtp.md
- Unsloth VRAM table: https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
- GGUF sizes: https://gemma4all.com/blog/gemma-4-download ; https://huiahub.com/blog/run-gemma-4-locally ; https://localrigcheck.com/gemma-4
- RTX 3060 calibration: https://github.com/ggml-org/llama.cpp/discussions/15013 ; https://specpicks.com/reviews/llama-cpp-rtx-3060-llama-bench-2026

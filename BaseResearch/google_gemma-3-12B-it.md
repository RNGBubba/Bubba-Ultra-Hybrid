# google/gemma-3-12b-it — Gemma 3 12B (instruction-tuned)

Batch 2 report. Read-only research. Speed numbers are ESTIMATES unless marked "measured". KV cache numbers are calculated from `config.json` with the formula shown.

## 1. Identity and licence

| Field | Value |
| --- | --- |
| Exact HF repo id | `google/gemma-3-12b-it` (base twin: `google/gemma-3-12b-pt`). HF repo is gated; card and config were read from the Unsloth mirror (`unsloth/gemma-3-12b-it`) and the official Gemma 3 model card |
| Author | Google DeepMind |
| Release date | 12 March 2025 |
| Licence (exact) | Gemma Terms of Use (https://ai.google.dev/gemma/terms). Not Apache 2.0 |
| Rename allowed | Yes in practice, but the Gemma Terms travel with the model. If you redistribute or rename a derivative you must include a copy of the terms, give recipients the terms, and comply with the Gemma Prohibited Use Policy. "Gemma" is a Google trademark. |
| Redistribute allowed | Yes, commercial and non-commercial, under the Gemma Terms. Google may restrict remote use. |
| Limits to know | Gemma Terms are a use-restricted licence, not a permissive OSI licence. Apache 2.0 rules from Gemma 4 do NOT apply here. |

## 2. Size and architecture

| Field | Value | Source |
| --- | --- | --- |
| Params total | 12B (about 12.2B with vision tower) | model card |
| Params active | Dense (no MoE) | model card |
| Layers | 48 | config.json |
| Attention | Hybrid: 40 sliding-window layers + 8 global layers (pattern 6: every 6th layer global). Sliding window 1024 tokens. GQA: 16 query heads, 8 KV heads, head_dim 256. RoPE theta 1M on global layers with linear scaling factor 8; local theta 10k. No K=V, no p-RoPE, no KV sharing | config.json |
| MoE / MTP / hybrid | No MoE. No MTP drafter | config.json |
| Context length | 131,072 tokens (128K) | config.json |
| Vocab size / tokenizer | 262,208; Gemma SentencePiece tokenizer (262K) | config.json |
| Modalities | Text and image (SigLIP vision encoder, 27 layers, hidden 1152, 896×896 → 256 tokens). No audio | model card |
| Training | 12 trillion tokens; cutoff August 2024 | model card |

## 3. Benchmarks (with links)

Instruction-tuned model, from the Gemma 3 model card (https://ai.google.dev/gemma/docs/core/model_card_3).

| Area | Benchmark | Score | Link |
| --- | --- | --- | --- |
| General | MMLU Pro | 60.6% | model card |
| General | BBH | 85.7% | same |
| Reasoning | GPQA Diamond | 40.9% | same |
| Reasoning | BigBench Extra Hard | 16.3% | same |
| Reasoning | SimpleQA | 6.3% | same |
| Coding | LiveCodeBench | 24.6% | same |
| Coding | HumanEval / MBPP | 85.4% / 73.0% | same |
| Coding | Bird-SQL (dev) | 47.9% | same |
| Math | Math / GSM8K | 83.8% / 94.4% | same |
| Instruction | IFEval | 88.9% | same |
| Factuality | FACTS Grounding | 75.8% | same |
| Multilingual | Global-MMLU-Lite | 69.5% | same |
| Vision | MMMU / DocVQA | 59.6% / 87.1% | same |
| Agentic (3rd party) | Arena Hard / WildBench | 0.436 / 63.2 | Ministral 3 8B model card comparison table |
| Tool / agentic | No tau-bench or SWE-bench numbers published | — | — |

## 4. Download size

| Format | Size | Source |
| --- | --- | --- |
| BF16 | 23.5 GB | unsloth/gemma-3-12b-it-GGUF |
| Q4_K_M | 7.3 GB | same |
| UD-Q4_K_XL (dynamic 4-bit) | 7.43 GB | same |
| Q5_K_M | 8.45 GB | same |
| Q6_K | 9.66 GB | same |
| Q8_0 | 12.5 GB | same |
| QAT q4_0 | about 7 GB | Google Gemma 3 QAT release (Google blog, 12 Mar 2025) |

## 5. KV cache and VRAM

Formula (bf16 KV, 2 bytes per value):
`KV bytes = layers × tokens × 2 (K and V) × n_kv_heads × head_dim × 2 bytes`
Sliding-window layers are capped at the window (1024 tokens). No K=V, no KV sharing here.

- Per layer: 2 × 8 KV heads × 256 dim × 2 bytes = 8 KiB per token.
- Sliding: 40 layers, capped at 1024 tokens → 40 × 1024 × 8 KiB = 320 MiB fixed.
- Global: 8 layers × 8 KiB = 64 KiB per token.

| Context | KV cache bf16 | Calculation |
| --- | --- | --- |
| 4k | 0.60 GB | 320 MiB fixed + 64 KiB × 4096 = 256 MiB → 576 MiB |
| 32k | 2.48 GB | 320 MiB + 64 KiB × 32768 = 2048 MiB → 2368 MiB |
| 128k | 8.90 GB | 320 MiB + 64 KiB × 131072 = 8192 MiB → 8512 MiB |
| 256k | 17.5 GB (extrapolated, beyond native 128K) | 320 MiB + 16384 MiB = 16704 MiB (17,516 MB) |

VRAM estimate = Q4_K_M weights + KV cache + ~0.5 GB runtime/compute buffer (assumption).

| Context | Total VRAM (Q4_K_M 7.3 GB, bf16 KV) | Fits RTX 3060 12 GB? |
| --- | --- | --- |
| 4k | 7.3 + 0.60 + 0.5 = 8.4 GB | Yes |
| 32k | 7.3 + 2.48 + 0.5 = 10.3 GB | Yes |
| 128k | 7.3 + 8.90 + 0.5 = 16.7 GB | No with bf16 KV. With Q8 KV (4.45 GB): 12.3 GB, still no. With Q4 KV (2.23 GB): 10.0 GB, fits |
| 256k | 7.3 + 4.38 (Q4 KV) + 0.5 = 12.2 GB | Edge, not recommended |

## 6. Speed estimate on RTX 3060 12 GB (ESTIMATES)

Formula: `output tok/s ≈ (360 GB/s × efficiency) / bytes read per token`, efficiency 65-80% → 234-288 GB/s. Bytes read per token = weights + KV cache read at that context. Prompt read calibrated from measured RTX 3060 runs.

| Context | Bytes read/token | Output tok/s (estimate) | Prompt read tok/s (estimate) |
| --- | --- | --- | --- |
| 4k | 7.3 + 0.60 = 7.90 GB | 30-36 | 900-1,300 |
| 32k | 7.3 + 2.48 = 9.78 GB | 24-29 | 400-650 |
| 128k (Q4 KV cache) | 7.3 + 2.23 = 9.53 GB | 25-30 | 120-220 |

Note: at 128k with bf16 KV the model does not fit the card; the Q4 KV cache line shows what quantised KV does (it also cuts KV bytes read per token, so speed stays near the 32k value).

Measured cross-check for the same size class on RTX 3060 12 GB: Gemma 4 12B (7.4 GB file) 1,293 tok/s prompt read, 38.7 tok/s output (rinrin.pages.dev); Mistral Nemo 12B Q5_K_M 8.3 GB about 700 tok/s prompt, 40 tok/s output (specpicks).

## 7. What can be edited

| Edit | Difficulty | Notes |
| --- | --- | --- |
| Weights (fine-tune) | Easy-Medium | QLoRA is tight on 12 GB (see section 10); 16-bit LoRA does not fit |
| Experts | N/A | Dense model |
| Layers (add/drop) | Medium-Hard | No KV sharing, so simpler than Gemma 4 E4B; needs healing training |
| Attention (window, pattern, type) | Medium | Config values; type change needs retraining |
| KV cache layout | Easy | Quantise KV in llama.cpp |
| Tokenizer | Medium-Hard | 262K vocab; resize + embedding training |
| Embeddings | Medium | Tied input/output embeddings |
| Context extension | Hard | 128K trained; 256K needs RoPE scaling (linear/YaRN) plus long-context training |
| Architecture changes | Hard | Open code and weights; runtimes must follow |
| Full retraining | Not on this card | Needs far more than 12 GB |

## 8. What it already has

- MoE: No (dense).
- Hybrid attention: Yes (5:1 sliding-window/global, window 1024).
- MTP: No.
- Reasoning mode: No built-in thinking mode (Gemma 3 predates it; Gemma 4 added `<|think|>`).
- Tool calling: Yes, function calling via the chat template (`<start_of_turn>` format).
- Vision / audio: Vision yes; audio no.
- Long context: 128K.
- Chat template: Yes (`<start_of_turn>user ... <end_of_turn>`).

## 9. What cannot be added / limits

- Context is trained to 128K. 256K needs extension work.
- No native thinking mode, no MTP, no audio.
- Licence is the Gemma Terms of Use, not Apache 2.0: use restrictions apply; derivatives must carry the terms.
- Unsloth notes: Gemma 3 needs Unsloth fixes to train in float16 (relevant for old T4 cards; RTX 3060 has bf16); use `model.to(torch.float16)` for FFT on fp16 devices.
- Support: llama.cpp supports Gemma 3 (text + vision via mmproj); Unsloth supports run and fine-tune; transformers 4.51+ per config.

## 10. Fine-tune support on RTX 3060 12 GB

- Unsloth has Gemma 3 notebooks (4B text and vision; 270M etc.) and supports Gemma 3 training. Source: https://unsloth.ai/docs/models/tutorials/gemma-3-how-to-run-and-fine-tune
- Unsloth minimum table: 11B QLoRA 7.5 GB / LoRA 29 GB; 14B QLoRA 8.5 GB / LoRA 33 GB. A 12B model sits between: about 8 GB minimum QLoRA; 16-bit LoRA far above 12 GB. Source: https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
- Third-party estimates for Gemma 3 12B: QLoRA about 11.8-14 GB at 2,048-token sequences, batch 1, rank 16 (llmanatomy.com; kojen.ai). On a 12 GB card: QLoRA only with short sequences, batch 1, gradient checkpointing.

## 11. Fit with BubbaAI

- Memory: 128K native; 10.3 GB at 32k with bf16 KV. 128k needs Q4 KV to fit. Weaker 256K story than Gemma 4 12B.
- Coding: weak. LiveCodeBench 24.6; HumanEval 85.4 and MBPP 73.0 look fine but the agentic coding number is low.
- Agentic workflow: no tau-bench / SWE-bench data; Arena Hard 0.436. Below Gemma 4 12B (tau2 69.0).
- Sub-agents: 30-36 tok/s at 4k; usable as a worker, not fast.
- Reasoning: modest (GPQA 40.9, BBH 85.7); no thinking mode.
- Tool usage: function calling via chat template.
- Sidecar fit: weaker than Gemma 4 12B in every axis except licence familiarity. Gemma Terms of Use also complicate a clean "BubbaAI" rebrand.
- Speed vs 50+ tok/s goal: misses at 4k (30-36 estimate).

## 12. Sources

- Model card (gated on HF): https://huggingface.co/google/gemma-3-12b-it
- Config (Unsloth mirror): https://huggingface.co/unsloth/gemma-3-12b-it/raw/main/config.json
- Gemma 3 model card docs: https://ai.google.dev/gemma/docs/core/model_card_3
- Gemma 3 launch blog (12 Mar 2025): https://blog.google/technology/developers/gemma-3/
- Gemma Terms of Use: https://ai.google.dev/gemma/terms
- Gemma 3 technical report: https://arxiv.org/abs/2503.19786
- Unsloth GGUF sizes: https://huggingface.co/unsloth/gemma-3-12b-it-GGUF
- Unsloth run/fine-tune guide: https://unsloth.ai/docs/models/tutorials/gemma-3-how-to-run-and-fine-tune
- Unsloth VRAM table: https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
- Third-party fine-tune memory: https://llmanatomy.com/model/gemma-3-12b ; https://kojen.ai/vram/gemma-3-12b
- Comparison benchmarks (Arena Hard, WildBench): https://huggingface.co/mistralai/Ministral-3-8B-Instruct-2512
- RTX 3060 calibration: https://rinrin.pages.dev/blog/articles/20260701 ; https://specpicks.com/reviews/llama-cpp-rtx-3060-llama-bench-2026

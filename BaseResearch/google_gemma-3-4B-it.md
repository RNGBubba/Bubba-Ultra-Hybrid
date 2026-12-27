# google/gemma-3-4b-it — Gemma 3 4B (instruction-tuned)

Batch 2 report. Read-only research. Speed numbers are ESTIMATES unless marked "measured". KV cache numbers are calculated from `config.json` with the formula shown.

## 1. Identity and licence

| Field | Value |
| --- | --- |
| Exact HF repo id | `google/gemma-3-4b-it` (base twin: `google/gemma-3-4b-pt`). HF repo is gated; card and config were read from the Unsloth mirror (`unsloth/gemma-3-4b-it`) and the official Gemma 3 model card |
| Author | Google DeepMind |
| Release date | 12 March 2025 |
| Licence (exact) | Gemma Terms of Use (https://ai.google.dev/gemma/terms). Not Apache 2.0 |
| Rename allowed | Yes in practice, but the Gemma Terms travel with the model. Redistributors must include the terms, pass them to recipients and comply with the Gemma Prohibited Use Policy. "Gemma" is a Google trademark. |
| Redistribute allowed | Yes, commercial and non-commercial, under the Gemma Terms. Google may restrict remote use. |
| Limits to know | Use-restricted licence, not a permissive OSI licence. |

## 2. Size and architecture

| Field | Value | Source |
| --- | --- | --- |
| Params total | 4B (about 4.3B with vision tower) | model card |
| Params active | Dense (no MoE) | model card |
| Layers | 34 | config.json |
| Attention | Hybrid: 29 sliding-window layers + 5 global layers (pattern 6: layers 5, 11, 17, 23, 29 are global). Sliding window 1024 tokens. GQA: 8 query heads, 4 KV heads, head_dim 256. RoPE theta 1M on global layers with linear scaling factor 8; local theta 10k. No K=V, no p-RoPE, no KV sharing | config.json |
| MoE / MTP / hybrid | No MoE. No MTP drafter | config.json |
| Context length | 131,072 tokens (128K) | config.json |
| Vocab size / tokenizer | 262,208; Gemma SentencePiece tokenizer (262K) | config.json |
| Modalities | Text and image (SigLIP vision encoder, 27 layers, hidden 1152, 896×896 → 256 tokens). No audio | model card |
| Training | 4 trillion tokens; cutoff August 2024 | model card |

## 3. Benchmarks (with links)

Instruction-tuned model, from the Gemma 3 model card (https://ai.google.dev/gemma/docs/core/model_card_3).

| Area | Benchmark | Score | Link |
| --- | --- | --- | --- |
| General | MMLU Pro | 43.6% | model card |
| General | BBH | 72.2% | same |
| Reasoning | GPQA Diamond | 30.8% | same |
| Reasoning | BigBench Extra Hard | 11.0% | same |
| Reasoning | SimpleQA | 4.0% | same |
| Coding | LiveCodeBench | 12.6% | same |
| Coding | HumanEval / MBPP | 71.3% / 63.2% | same |
| Coding | Bird-SQL (dev) | 36.3% | same |
| Math | Math / GSM8K | 75.6% / 89.2% | same |
| Instruction | IFEval | 90.2% | same |
| Factuality | FACTS Grounding | 70.1% | same |
| Multilingual | Global-MMLU-Lite | 54.5% | same |
| Vision | MMMU / DocVQA | 48.8% / 75.8% | same |
| Agentic (3rd party) | Arena Hard / WildBench | 0.318 / 49.1 | Ministral 3 8B model card comparison table |
| Tool / agentic | No tau-bench or SWE-bench numbers published | — | — |

## 4. Download size

| Format | Size | Source |
| --- | --- | --- |
| BF16 | 7.77 GB | unsloth/gemma-3-4b-it-GGUF |
| Q4_K_M | 2.49 GB | same |
| UD-Q4_K_XL (dynamic 4-bit) | 2.54 GB | same |
| Q5_K_M | 2.83 GB | same |
| Q6_K | 3.19 GB | same |
| Q8_0 | 4.13 GB | same |
| QAT q4_0 | about 2.4 GB | Google Gemma 3 QAT release (Google blog, 12 Mar 2025) |

## 5. KV cache and VRAM

Formula (bf16 KV, 2 bytes per value):
`KV bytes = layers × tokens × 2 (K and V) × n_kv_heads × head_dim × 2 bytes`
Sliding-window layers are capped at the window (1024 tokens). No K=V, no KV sharing here.

- Per layer: 2 × 4 KV heads × 256 dim × 2 bytes = 4 KiB per token.
- Sliding: 29 layers, capped at 1024 tokens → 29 × 1024 × 4 KiB = 116 MiB fixed.
- Global: 5 layers × 4 KiB = 20 KiB per token.

| Context | KV cache bf16 | Calculation |
| --- | --- | --- |
| 4k | 0.21 GB | 116 MiB fixed + 20 KiB × 4096 = 80 MiB → 196 MiB |
| 32k | 0.79 GB | 116 MiB + 20 KiB × 32768 = 640 MiB → 756 MiB |
| 128k | 2.80 GB | 116 MiB + 20 KiB × 131072 = 2560 MiB → 2676 MiB |
| 256k | 5.5 GB (extrapolated, beyond native 128K) | 116 MiB + 5120 MiB = 5236 MiB (5,490 MB) |

VRAM estimate = Q4_K_M weights + KV cache + ~0.5 GB runtime/compute buffer (assumption).

| Context | Total VRAM (Q4_K_M 2.49 GB, bf16 KV) | Fits RTX 3060 12 GB? |
| --- | --- | --- |
| 4k | 2.49 + 0.21 + 0.5 = 3.2 GB | Yes |
| 32k | 2.49 + 0.79 + 0.5 = 3.8 GB | Yes |
| 128k | 2.49 + 2.80 + 0.5 = 5.8 GB | Yes |
| 256k | 2.49 + 1.37 (Q4 KV) + 0.5 = 4.4 GB | Fits with quantised KV only (not native) |

## 6. Speed estimate on RTX 3060 12 GB (ESTIMATES)

Formula: `output tok/s ≈ (360 GB/s × efficiency) / bytes read per token`, efficiency 65-80% → 234-288 GB/s. Bytes read per token = weights + KV cache read at that context. Prompt read calibrated from measured RTX 3060 runs.

| Context | Bytes read/token | Output tok/s (estimate) | Prompt read tok/s (estimate) |
| --- | --- | --- | --- |
| 4k | 2.49 + 0.21 = 2.70 GB | 87-107 | 2,500-4,000 |
| 32k | 2.49 + 0.79 = 3.28 GB | 71-88 | 1,200-2,200 |
| 128k | 2.49 + 2.80 = 5.29 GB | 44-54 | 400-800 |

Measured cross-check: Llama 3.1 8B Q4_K_M on RTX 3060 12 GB measures about 2,100 tok/s prompt and 52-63 tok/s output (llama.cpp scoreboard; specpicks). A 4B model reads about half the bytes, so faster than that is expected.

## 7. What can be edited

| Edit | Difficulty | Notes |
| --- | --- | --- |
| Weights (fine-tune) | Easy | QLoRA fits the card comfortably (see section 10) |
| Experts | N/A | Dense model |
| Layers (add/drop) | Medium-Hard | No KV sharing; needs healing training |
| Attention (window, pattern, type) | Medium | Config values; type change needs retraining |
| KV cache layout | Easy | Quantise KV in llama.cpp |
| Tokenizer | Medium-Hard | 262K vocab; resize + embedding training |
| Embeddings | Medium | Tied input/output embeddings |
| Context extension | Hard | 128K trained; 256K needs RoPE scaling plus long-context training |
| Architecture changes | Hard | Open code and weights; runtimes must follow |
| Full retraining | Not on this card | Full FFT needs about 74 GB (kojen.ai estimate, 2K seq) |

## 8. What it already has

- MoE: No (dense).
- Hybrid attention: Yes (5:1 sliding-window/global, window 1024).
- MTP: No.
- Reasoning mode: No built-in thinking mode.
- Tool calling: Yes, function calling via the chat template.
- Vision / audio: Vision yes; audio no.
- Long context: 128K.
- Chat template: Yes (`<start_of_turn>` format).

## 9. What cannot be added / limits

- Context is trained to 128K.
- No thinking mode, no MTP, no audio.
- Gemma Terms of Use, not Apache 2.0: derivatives must carry the terms; use restrictions apply.
- Unsloth has float16 fixes for Gemma 3 (needed on old T4 cards; RTX 3060 has bf16).
- Support: llama.cpp supports Gemma 3 (text + vision via mmproj); Unsloth has 4B text and vision notebooks; transformers 4.51+ per config.

## 10. Fine-tune support on RTX 3060 12 GB

- Unsloth Gemma 3 notebooks: 4B text and 4B vision. Source: https://unsloth.ai/docs/models/tutorials/gemma-3-how-to-run-and-fine-tune
- Unsloth minimum table: 3B QLoRA 3.5 GB / LoRA 8 GB; 7B QLoRA 5 GB / LoRA 19 GB. A 4B model sits between: about 4-4.5 GB minimum QLoRA; 16-bit LoRA around 11-12 GB (tight on 12 GB). Source: https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
- Third-party estimate for Gemma 3 4B (2K tokens, batch 1, rank 16): QLoRA 8.6 GB; LoRA 14 GB; full fine-tune 74 GB. On 12 GB: QLoRA fits; 16-bit LoRA does not. Source: https://kojen.ai/vram/gemma-3-4b

## 11. Fit with BubbaAI

- Memory: 128K native, 5.8 GB total VRAM at 128k. Too small to be the 256K main brain, but a cheap memory/summariser worker.
- Coding: weak. LiveCodeBench 12.6; HumanEval 71.3, MBPP 63.2.
- Agentic workflow: weak. Arena Hard 0.318, WildBench 49.1; no tau-bench data.
- Sub-agents: in the right speed band (87-107 tok/s at 4k estimate) for small workers (routing, classification, memory extraction).
- Reasoning: weak-to-modest (GPQA 30.8, BBH 72.2); no thinking mode.
- Tool usage: function calling via chat template; less reliable than Gemma 4.
- Sidecar fit: good fast helper, not a planner. Best for throughput on simple tasks.
- Speed vs 50+ tok/s goal: meets it at 4k and 32k (estimate 87-107 and 71-88). 200-300 aspirational is not reachable without speculative decoding.

## 12. Sources

- Model card (gated on HF): https://huggingface.co/google/gemma-3-4b-it
- Config (Unsloth mirror): https://huggingface.co/unsloth/gemma-3-4b-it/raw/main/config.json
- Gemma 3 model card docs: https://ai.google.dev/gemma/docs/core/model_card_3
- Gemma 3 launch blog (12 Mar 2025): https://blog.google/technology/developers/gemma-3/
- Gemma Terms of Use: https://ai.google.dev/gemma/terms
- Gemma 3 technical report: https://arxiv.org/abs/2503.19786
- Unsloth GGUF sizes: https://huggingface.co/unsloth/gemma-3-4b-it-GGUF
- Unsloth run/fine-tune guide: https://unsloth.ai/docs/models/tutorials/gemma-3-how-to-run-and-fine-tune
- Unsloth VRAM table: https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
- Third-party fine-tune memory: https://kojen.ai/vram/gemma-3-4b
- Comparison benchmarks: https://huggingface.co/mistralai/Ministral-3-8B-Instruct-2512
- RTX 3060 calibration: https://github.com/ggml-org/llama.cpp/discussions/15013 ; https://specpicks.com/reviews/rtx-3060-12gb-ollama-vs-llama-cpp-vs-vllm-2026

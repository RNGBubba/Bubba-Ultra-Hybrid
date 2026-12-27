# deepseek-ai/DeepSeek-R1-Distill-Llama-8B — DeepSeek R1 Distill Llama 8B

Batch 2 report. Read-only research. Speed numbers are ESTIMATES unless marked "measured". KV cache numbers are calculated from `config.json` with the formula shown.

## 1. Identity and licence

| Field | Value |
| --- | --- |
| Exact HF repo id | `deepseek-ai/DeepSeek-R1-Distill-Llama-8B` |
| Author | DeepSeek-AI (distilled from DeepSeek-R1 onto Llama-3.1-8B-Base) |
| Release date | January 2025 (with DeepSeek-R1, 20 Jan 2025) |
| Licence (exact) | MIT (DeepSeek code and weights) **plus** Llama 3.1 Community License (base model). DeepSeek card section 7 says so explicitly |
| Rename allowed | Not freely. The Llama 3.1 licence requires derivative model names to begin with "Llama", and requires carrying the Llama licence and a "Built with Llama" notice. You cannot cleanly rename this to a pure "BubbaAI" model. |
| Redistribute allowed | Yes, with both notices and compliance with the Llama 3.1 licence (including its 700M monthly active users clause and acceptable use policy). |
| Limits to know | Two licences stack. MIT alone is not enough for this checkpoint. |

## 2. Size and architecture

| Field | Value | Source |
| --- | --- | --- |
| Params total | 8.03B | config.json / bartowski GGUF page |
| Params active | Dense (no MoE) | config.json |
| Layers | 32 | config.json |
| Attention | Full attention on all 32 layers. GQA: 32 query heads, 8 KV heads, head_dim 128. RoPE theta 500,000 with Llama-3 RoPE scaling (factor 8, original max 8192) | config.json |
| Other | Hidden 4096, intermediate 14,336, SiLU, no biases | config.json |
| MoE / MTP / hybrid | No MoE. No MTP. No hybrid attention | config.json |
| Context length | 131,072 tokens (config) | config.json |
| Vocab size / tokenizer | 128,256; Llama 3 tokenizer | config.json |
| Modalities | Text only | model card |
| Distillation | Fine-tuned on about 800k samples curated with DeepSeek-R1 | model card |

## 3. Benchmarks (with links)

From the DeepSeek-R1 Distill evaluation table.

| Area | Benchmark | Score | Link |
| --- | --- | --- | --- |
| Math | AIME 2024 pass@1 / cons@64 | 50.4 / 80.0 | https://huggingface.co/deepseek-ai/DeepSeek-R1-Distill-Llama-8B |
| Math | MATH-500 pass@1 | 89.1 | same |
| Reasoning | GPQA Diamond pass@1 | 49.0 | same |
| Coding | LiveCodeBench pass@1 | 39.6 | same |
| Coding | Codeforces rating | 1205 | same |
| Tool / agentic | No tau-bench, SWE-bench or function-calling benchmarks | — | — |

## 4. Download size

| Format | Size | Source |
| --- | --- | --- |
| BF16 / F16 | 16.07 GB (f16 GGUF) | bartowski/DeepSeek-R1-Distill-Llama-8B-GGUF |
| Q4_K_M | 4.92 GB | same |
| Q4_K_S | 4.69 GB | same |
| Q5_K_M | 5.73 GB | same |
| Q6_K | 6.6 GB | same |
| Q8_0 | 8.54 GB | same |
| Unsloth 4-bit bnb | exists | unsloth/DeepSeek-R1-Distill-Llama-8B-unsloth-bnb-4bit |

## 5. KV cache and VRAM

Formula (bf16 KV, 2 bytes per value):
`KV bytes = layers × tokens × 2 (K and V) × n_kv_heads × head_dim × 2 bytes`
All 32 layers are full attention.

- Per layer: 2 × 8 KV heads × 128 dim × 2 bytes = 4 KiB per token.
- 32 layers → 128 KiB per token.

| Context | KV cache bf16 | Calculation |
| --- | --- | --- |
| 4k | 0.54 GB | 128 KiB × 4096 = 512 MiB |
| 32k | 4.29 GB | 128 KiB × 32768 = 4096 MiB (4 GiB) |
| 128k | 17.18 GB | 128 KiB × 131072 = 16 GiB |
| 256k | 34.40 GB (extrapolated, beyond native 128K) | 128 KiB × 262144 = 32 GiB |

VRAM estimate = Q4_K_M weights + KV cache + ~0.5 GB runtime/compute buffer (assumption).

| Context | Total VRAM (Q4_K_M 4.92 GB, bf16 KV) | Fits RTX 3060 12 GB? |
| --- | --- | --- |
| 4k | 4.92 + 0.54 + 0.5 = 6.0 GB | Yes |
| 32k | 4.92 + 4.29 + 0.5 = 9.7 GB | Yes |
| 128k | 4.92 + 4.29 (Q4 KV) + 0.5 = 9.7 GB | Yes with Q4 KV cache |
| 256k | 4.92 + 8.59 (Q4 KV) + 0.5 = 14.0 GB | No |

## 6. Speed estimate on RTX 3060 12 GB (ESTIMATES)

Formula: `output tok/s ≈ (360 GB/s × efficiency) / bytes read per token`, efficiency 65-80% → 234-288 GB/s. Bytes read per token = weights + KV cache read at that context. Prompt read calibrated from measured RTX 3060 runs.

| Context | Bytes read/token | Output tok/s (estimate) | Prompt read tok/s (estimate) |
| --- | --- | --- | --- |
| 4k | 4.92 + 0.54 = 5.46 GB | 43-53 | 1,600-2,100 |
| 32k | 4.92 + 4.29 = 9.21 GB | 25-31 | 700-1,100 |
| 128k (Q4 KV cache) | 4.92 + 4.29 = 9.21 GB | 25-31 | 250-450 |

Measured cross-check: Llama 3.1 8B Q4_K_M (4.9 GB file) on RTX 3060 12 GB: about 2,100 tok/s prompt and 52-63 tok/s output (llama.cpp scoreboard; rinrin.pages.dev; specpicks). DeepSeek-R1-Distill-Llama-8B uses the same backbone and a 4.92 GB file, so 43-53 at 4k is consistent.

Caution: R1 distills write long chains of thought; visible answer speed is lower than token rate.

## 7. What can be edited

| Edit | Difficulty | Notes |
| --- | --- | --- |
| Weights (fine-tune) | Easy | Unsloth table 8B: QLoRA 6 GB / LoRA 22 GB. QLoRA fits 12 GB |
| Experts | N/A | Dense model |
| Layers (add/drop) | Medium-Hard | Needs healing training |
| Attention (window, pattern, type) | Medium | All full attention; adding windows needs retraining |
| KV cache layout | Easy | Quantise KV in llama.cpp |
| Tokenizer | Medium-Hard | 128K Llama 3 vocab |
| Embeddings | Medium | Untied embeddings |
| Context extension | Hard | 128K via Llama-3 RoPE scaling; beyond needs long-context training |
| Architecture changes | Hard | Open code and weights; runtimes must follow |
| Full retraining | Not on this card | Far above 12 GB |

## 8. What it already has

- MoE: No (dense).
- Hybrid attention: No. Full attention on every layer.
- MTP: No.
- Reasoning mode: Yes. ` thinking` ... `</think>`; card recommends forcing ` thinking\n` at the start.
- Tool calling: No. Not trained for function calling.
- Vision / audio: No. Text only.
- Long context: 128K in config; DeepSeek evaluated with 32,768 max generation.
- Chat template: Yes. R1 template; Unsloth DeepSeek-R1 page lists Llama distill token IDs (e.g. ` thinking` 128013, `</think>` 128014, ` begin_of_sentence` 128000).

## 9. What cannot be added / limits

- Llama 3.1 licence: derivative models must be named "Llama ..." and carry notices; 700M MAU clause. Blocks a clean rename.
- No function calling or agentic training.
- Text only.
- Card usage notes: temperature 0.5-0.7 (0.6 recommended); avoid a system prompt; the model sometimes skips thinking.
- Unsloth notes the distills shipped with the end-of-sequence token as padding, causing endless generations when fine-tuning; Unsloth's versions fix the padding token (Llama uses `<|finetune_right_pad_id|>`).
- Support: llama.cpp supports it (bartowski GGUF); vLLM works; transformers supports Llama.

## 10. Fine-tune support on RTX 3060 12 GB

- Unsloth 4-bit build exists: `unsloth/DeepSeek-R1-Distill-Llama-8B-unsloth-bnb-4bit`.
- Unsloth minimum table: 8B QLoRA 6 GB / LoRA 22 GB. QLoRA fits 12 GB; 16-bit LoRA does not. Source: https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
- Unsloth R1 guide (token mappings, padding-token bug): https://unsloth.ai/docs/models/tutorials/deepseek-r1-how-to-run-locally.md

## 11. Fit with BubbaAI

- Memory: 128K config; 32k native-ish fits (9.7 GB); 128k only with Q4 KV cache. Not the 256K brain.
- Coding: modest (LiveCodeBench 39.6, Codeforces 1205).
- Agentic workflow: weak on its own: no tool-calling training.
- Sub-agents: 43-53 tok/s at 4k (estimate), near the 50 minimum.
- Reasoning: strong for 8B: MATH-500 89.1, AIME 2024 50.4, GPQA 49.0.
- Tool usage: none natively.
- Sidecar fit: reasoning sub-agent at 4k-32k; the Llama 3.1 naming rule is a problem for a BubbaAI-branded derivative.
- Speed vs 50+ tok/s goal: borderline at 4k (43-53 estimate), misses at 32k (25-31).

## 12. Sources

- Model card: https://huggingface.co/deepseek-ai/DeepSeek-R1-Distill-Llama-8B
- Config: https://huggingface.co/deepseek-ai/DeepSeek-R1-Distill-Llama-8B/raw/main/config.json
- GGUF sizes: https://huggingface.co/bartowski/DeepSeek-R1-Distill-Llama-8B-GGUF
- Unsloth 4-bit build: https://huggingface.co/unsloth/DeepSeek-R1-Distill-Llama-8B-unsloth-bnb-4bit
- Unsloth R1 guide: https://unsloth.ai/docs/models/tutorials/deepseek-r1-how-to-run-locally.md
- Unsloth VRAM table: https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
- RTX 3060 measured speeds: https://github.com/ggml-org/llama.cpp/discussions/15013 ; https://rinrin.pages.dev/blog/articles/20260701 ; https://specpicks.com/reviews/rtx-3060-12gb-ollama-vs-llama-cpp-vs-vllm-2026

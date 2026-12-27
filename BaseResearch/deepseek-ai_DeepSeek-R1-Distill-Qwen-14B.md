# deepseek-ai/DeepSeek-R1-Distill-Qwen-14B — DeepSeek R1 Distill Qwen 14B

Batch 2 report. Read-only research. Speed numbers are ESTIMATES unless marked "measured". KV cache numbers are calculated from `config.json` with the formula shown.

## 1. Identity and licence

| Field | Value |
| --- | --- |
| Exact HF repo id | `deepseek-ai/DeepSeek-R1-Distill-Qwen-14B` |
| Author | DeepSeek-AI (distilled from DeepSeek-R1 onto Qwen2.5-14B) |
| Release date | January 2025 (with DeepSeek-R1, 20 Jan 2025) |
| Licence (exact) | MIT (DeepSeek code and weights). Base model `Qwen/Qwen2.5-14B` is Apache 2.0 (DeepSeek card section 7) |
| Rename allowed | Yes. MIT lets you modify and rebrand; keep the copyright and licence notice. Apache 2.0 notices apply to the Qwen base. |
| Redistribute allowed | Yes, commercial and non-commercial. |
| Limits to know | MIT notice. The card says the series supports commercial use and derivatives including distillation. |

## 2. Size and architecture

| Field | Value | Source |
| --- | --- | --- |
| Params total | 14.8B (Qwen2.5-14B base) | HF model size listing; config.json |
| Params active | Dense (no MoE) | config.json |
| Layers | 48 | config.json |
| Attention | Full attention on all layers (`use_sliding_window: false`; `sliding_window: 131072` is configured but disabled). GQA: 40 query heads, 8 KV heads, head_dim 128 (= hidden 5120 / 40). RoPE theta 1M | config.json |
| Other | Hidden 5120, intermediate 13,824, SiLU | config.json |
| MoE / MTP / hybrid | No MoE. No MTP. No hybrid attention | config.json |
| Context length | 131,072 tokens (config). DeepSeek's eval used max generation length 32,768 | config.json; model card |
| Vocab size / tokenizer | 152,064; Qwen2 BPE tokenizer | config.json |
| Modalities | Text only | model card |
| Distillation | Fine-tuned on about 800k samples curated with DeepSeek-R1 | model card |

## 3. Benchmarks (with links)

From the DeepSeek-R1 Distill evaluation table.

| Area | Benchmark | Score | Link |
| --- | --- | --- | --- |
| Math | AIME 2024 pass@1 / cons@64 | 69.7 / 80.0 | https://huggingface.co/deepseek-ai/DeepSeek-R1-Distill-Qwen-14B |
| Math | MATH-500 pass@1 | 93.9 | same |
| Reasoning | GPQA Diamond pass@1 | 59.1 | same |
| Coding | LiveCodeBench pass@1 | 53.1 | same |
| Coding | Codeforces rating | 1481 | same |
| Tool / agentic | No tau-bench, SWE-bench or function-calling benchmarks | — | — |

## 4. Download size

| Format | Size | Source |
| --- | --- | --- |
| BF16 / F16 | 29.55 GB (f16 GGUF) | bartowski/DeepSeek-R1-Distill-Qwen-14B-GGUF |
| Q4_K_M | 8.99 GB | same |
| Q4_K_S | 8.57 GB | same |
| Q5_K_M | 10.5 GB | same |
| Q6_K | 12.1 GB | same |
| Q8_0 | 15.70 GB | same |
| Unsloth 4-bit bnb | exists | unsloth/DeepSeek-R1-Distill-Qwen-14B-unsloth-bnb-4bit |

## 5. KV cache and VRAM

Formula (bf16 KV, 2 bytes per value):
`KV bytes = layers × tokens × 2 (K and V) × n_kv_heads × head_dim × 2 bytes`
All 48 layers are full attention.

- Per layer: 2 × 8 KV heads × 128 dim × 2 bytes = 4 KiB per token.
- 48 layers → 192 KiB per token.

| Context | KV cache bf16 | Calculation |
| --- | --- | --- |
| 4k | 0.81 GB | 192 KiB × 4096 = 768 MiB |
| 32k | 6.44 GB | 192 KiB × 32768 = 6144 MiB (6 GiB) |
| 128k | 25.77 GB | 192 KiB × 131072 = 24 GiB |
| 256k | 51.50 GB (extrapolated, beyond native 128K) | 192 KiB × 262144 = 48 GiB |

VRAM estimate = Q4_K_M weights + KV cache + ~0.5 GB runtime/compute buffer (assumption).

| Context | Total VRAM (Q4_K_M 8.99 GB, bf16 KV) | Fits RTX 3060 12 GB? |
| --- | --- | --- |
| 4k | 8.99 + 0.81 + 0.5 = 10.3 GB | Yes |
| 32k | 8.99 + 6.44 + 0.5 = 15.9 GB | No with bf16 KV. With Q8 KV (3.22 GB): 12.7 GB, still no. With Q4 KV (1.61 GB): 8.99 + 1.61 + 0.5 = 11.1 GB, fits tight |
| 128k | 8.99 + 6.44 (Q4 KV) + 0.5 = 15.9 GB | No |

So on 12 GB: 4k comfortable, about 48k-50k with Q4 KV cache (48k = 8.99 + 2.42 + 0.5 = 11.9 GB; 56k = 12.3 GB is over). 128k and 256k are not on this card.

## 6. Speed estimate on RTX 3060 12 GB (ESTIMATES)

Formula: `output tok/s ≈ (360 GB/s × efficiency) / bytes read per token`, efficiency 65-80% → 234-288 GB/s. Bytes read per token = weights + KV cache read at that context. Prompt read calibrated from measured RTX 3060 runs.

| Context | Bytes read/token | Output tok/s (estimate) | Prompt read tok/s (estimate) |
| --- | --- | --- | --- |
| 4k | 8.99 + 0.81 = 9.80 GB | 24-29 | 950-1,300 |
| 32k (Q4 KV cache) | 8.99 + 1.61 = 10.60 GB | 22-27 | 450-700 |
| 32k (bf16 KV, would not fit) | 8.99 + 6.44 = 15.43 GB | 15-19 | 450-700 |

Measured cross-check: DeepSeek-R1 14B Q4 on RTX 3060 12 GB measures 29.4 tok/s (singhajit, cited by specpicks); Qwen3 14B Q4_K: 973 tok/s prompt, 31.2 tok/s at 4K and 678 / 22.7 at 16K (Hardware Corner). The estimate is consistent.

Caution: R1 distills write long chains of thought before the answer. The visible answer speed is lower than the token rate because many tokens are spent inside ` thinking`.

## 7. What can be edited

| Edit | Difficulty | Notes |
| --- | --- | --- |
| Weights (fine-tune) | Medium | Unsloth table 14B: QLoRA 8.5 GB / LoRA 33 GB. QLoRA fits 12 GB tight; 16-bit LoRA does not |
| Experts | N/A | Dense model |
| Layers (add/drop) | Medium-Hard | Needs healing training |
| Attention (window, pattern, type) | Medium | All full attention; adding windows needs retraining |
| KV cache layout | Easy | Quantise KV in llama.cpp |
| Tokenizer | Medium-Hard | 152K Qwen2 BPE vocab |
| Embeddings | Medium | Untied embeddings |
| Context extension | Hard | 128K config; 256K needs long-context training |
| Architecture changes | Hard | Open code and weights; runtimes must follow |
| Full retraining | Not on this card | Far above 12 GB |

## 8. What it already has

- MoE: No (dense).
- Hybrid attention: No. Full attention on every layer.
- MTP: No.
- Reasoning mode: Yes. R1-distilled reasoning with ` thinking` ... `</think>` tokens. The card recommends forcing the model to start with ` thinking\n`.
- Tool calling: No. Not trained for function calling; the card gives no tool-use recipe.
- Vision / audio: No. Text only.
- Long context: 128K in config; DeepSeek evaluated with 32,768 max generation.
- Chat template: Yes. R1 template with `<｜User｜>`, `<｜Assistant｜>`, `</think>`; the Unsloth DeepSeek-R1 page lists token ID mappings for the Qwen distill (e.g. ` thinking` 151648, `</think>` 151649).

## 9. What cannot be added / limits

- No function calling or agentic training: tools must be bolted on by prompting or fine-tuning.
- Text only: no vision, no audio.
- Card usage notes: temperature 0.5-0.7 (0.6 recommended); avoid a system prompt, put instructions in the user prompt; the model sometimes skips thinking unless forced.
- Long chains of thought make visible replies slower and burn context.
- Unsloth notes the distills were released with a padding token set to the end-of-sequence token, which causes endless generations when fine-tuning; Unsloth's versions fix the padding token (Qwen uses `<|vision_pad|>`).
- Licence: MIT + Apache 2.0 (Qwen base) notices.
- Support: llama.cpp supports it (bartowski GGUF, many others); vLLM works; transformers supports Qwen2.

## 10. Fine-tune support on RTX 3060 12 GB

- Unsloth 4-bit build exists: `unsloth/DeepSeek-R1-Distill-Qwen-14B-unsloth-bnb-4bit`.
- Unsloth minimum table: 14B QLoRA 8.5 GB / LoRA 33 GB. QLoRA fits 12 GB only with short sequences and batch 1; 16-bit LoRA does not. Source: https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
- Unsloth DeepSeek-R1 guide (run + template details): https://unsloth.ai/docs/models/tutorials/deepseek-r1-how-to-run-locally.md

## 11. Fit with BubbaAI

- Memory: 128K config, but on 12 GB only 4k-48k fits (Q4 KV cache at the top end). Not the 256K brain.
- Coding: decent for 14B (LiveCodeBench 53.1, Codeforces 1481).
- Agentic workflow: weak on its own: no tool-calling training.
- Sub-agents: 24-29 tok/s at 4k (estimate); below the 50 minimum.
- Reasoning: strong: AIME 2024 69.7, MATH-500 93.9, GPQA 59.1.
- Tool usage: none natively.
- Sidecar fit: reasoning sub-agent / "think hard about this" worker at 4k-48k; not a main brain.
- Speed vs 50+ tok/s goal: misses (24-29 at 4k estimate).

## 12. Sources

- Model card: https://huggingface.co/deepseek-ai/DeepSeek-R1-Distill-Qwen-14B
- Config: https://huggingface.co/deepseek-ai/DeepSeek-R1-Distill-Qwen-14B/raw/main/config.json
- GGUF sizes: https://huggingface.co/bartowski/DeepSeek-R1-Distill-Qwen-14B-GGUF
- Unsloth 4-bit build: https://huggingface.co/unsloth/DeepSeek-R1-Distill-Qwen-14B-unsloth-bnb-4bit
- Unsloth R1 guide (token mappings, padding-token bug): https://unsloth.ai/docs/models/tutorials/deepseek-r1-how-to-run-locally.md
- Unsloth VRAM table: https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
- RTX 3060 measured speeds: https://specpicks.com/reviews/rtx-3060-12gb-ollama-vs-llama-cpp-vs-vllm-2026 ; https://hardware-corner.net/gpu-llm-benchmarks/rtx-3060-12gb/ (via https://rigrunsai.com/gpu/rtx-3060-12gb)

# mistralai/Mistral-Nemo-Instruct-2407 — Mistral NeMo 12B Instruct

Batch 2 report. Read-only research. Speed numbers are ESTIMATES unless marked "measured". KV cache numbers are calculated from `config.json` with the formula shown.

## 1. Identity and licence

| Field | Value |
| --- | --- |
| Exact HF repo id | `mistralai/Mistral-Nemo-Instruct-2407` (base twin: `mistralai/Mistral-Nemo-Base-2407`) |
| Author | Mistral AI and NVIDIA |
| Release date | 18 July 2024 |
| Licence (exact) | Apache 2.0 (`license: apache-2.0`). HF repo is gated: you accept Mistral's privacy terms to download. |
| Rename allowed | Yes. Keep notices, state changes (Apache 2.0 §4). No trademark rights to "Mistral" or "NVIDIA" (Apache 2.0 §6). |
| Redistribute allowed | Yes, commercial and non-commercial. |
| Limits to know | Apache 2.0 notices. Card says the Instruct model has no moderation mechanisms. |

## 2. Size and architecture

| Field | Value | Source |
| --- | --- | --- |
| Params total | 12B (about 12.2B) | model card / localmodel.run |
| Params active | Dense (no MoE) | model card |
| Layers | 40 | config.json |
| Attention | Full attention on all 40 layers (no sliding window). GQA: 32 query heads, 8 KV heads, head_dim 128. RoPE theta 1M | config.json, model card |
| Other | Dim 5120, hidden dim 14,336, SwiGLU, head dim 128 | model card |
| MoE / MTP / hybrid | No MoE. No MTP. No hybrid attention | config.json |
| Context length | 131,072 tokens (128K) | config.json |
| Vocab size / tokenizer | 131,072 (2^17); Tekken tokenizer (`tekken.json`) | model card |
| Modalities | Text only. No vision, no audio | model card |
| Training | Quantization-aware trained for FP8 inference; trained jointly by Mistral AI and NVIDIA | launch blog |

## 3. Benchmarks (with links)

From the Mistral NeMo model card (instruction-tuned model).

| Area | Benchmark | Score | Link |
| --- | --- | --- | --- |
| General | MMLU (5-shot) | 68.0% | https://huggingface.co/mistralai/Mistral-Nemo-Instruct-2407 |
| Common sense | HellaSwag (0-shot) | 83.5% | same |
| Common sense | Winogrande (0-shot) | 76.8% | same |
| Common sense | OpenBookQA (0-shot) | 60.6% | same |
| Common sense | CommonSenseQA (0-shot) | 70.4% | same |
| Factuality | TruthfulQA (0-shot) | 50.3% | same |
| Trivia | TriviaQA (5-shot) | 73.8% | same |
| QA | NaturalQuestions (5-shot) | 31.2% | same |
| Multilingual MMLU | French / German / Spanish | 62.3 / 62.7 / 64.6 | same |
| Multilingual MMLU | Italian / Portuguese / Russian | 61.3 / 63.3 / 59.2 | same |
| Multilingual MMLU | Chinese / Japanese | 59.0 / 59.0 | same |
| Coding, tool, agentic | No LiveCodeBench, HumanEval, tau-bench or SWE-bench numbers in the card | — | — |

## 4. Download size

| Format | Size | Source |
| --- | --- | --- |
| BF16 / F16 | about 24.4 GB (estimate: 12.2B × 2 bytes); modelfit lists an F16 GGUF of 22.82 GB | localmodel.run; modelfit.io |
| Q4_K_M | 6.96 GB | bartowski/Mistral-Nemo-Instruct-2407-GGUF (via modelfit.io, probed 2026-09-02) |
| Q4_K_S | 6.63 GB | same |
| Q5_K_M | 8.13 GB | same |
| Q6_K | 9.37 GB | same |
| Q8_0 | 12.13 GB | same |

## 5. KV cache and VRAM

Formula (bf16 KV, 2 bytes per value):
`KV bytes = layers × tokens × 2 (K and V) × n_kv_heads × head_dim × 2 bytes`
All 40 layers are full attention.

- Per layer: 2 × 8 KV heads × 128 dim × 2 bytes = 4 KiB per token.
- 40 layers → 160 KiB per token. modelfit's "+KV (16k) 3.0 GB" matches (160 KiB × 16384 = 2.5 GiB = 2.69 GB plus overhead).

| Context | KV cache bf16 | Calculation |
| --- | --- | --- |
| 4k | 0.67 GB | 160 KiB × 4096 = 640 MiB |
| 32k | 5.37 GB | 160 KiB × 32768 = 5120 MiB (5 GiB) |
| 128k | 21.47 GB | 160 KiB × 131072 = 20 GiB |
| 256k | 42.90 GB (extrapolated, beyond native 128K) | 160 KiB × 262144 = 40 GiB |

VRAM estimate = Q4_K_M weights + KV cache + ~0.5 GB runtime/compute buffer (assumption).

| Context | Total VRAM (Q4_K_M 6.96 GB, bf16 KV) | Fits RTX 3060 12 GB? |
| --- | --- | --- |
| 4k | 6.96 + 0.67 + 0.5 = 8.1 GB | Yes |
| 32k | 6.96 + 5.37 + 0.5 = 12.8 GB | Slightly over. With Q8 KV (2.69 GB): 6.96 + 2.69 + 0.5 = 10.2 GB, fits |
| 128k | 6.96 + 5.37 (Q4 KV) + 0.5 = 12.8 GB | No. About 100k max with Q4 KV (96k = 6.96 + 4.03 + 0.5 = 11.5 GB; 108k = 12.0 GB is the edge) |
| 256k | 6.96 + 10.73 (Q4 KV) + 0.5 = 18.2 GB | No |

## 6. Speed estimate on RTX 3060 12 GB (ESTIMATES)

Formula: `output tok/s ≈ (360 GB/s × efficiency) / bytes read per token`, efficiency 65-80% → 234-288 GB/s. Bytes read per token = weights + KV cache read at that context. Prompt read calibrated from measured RTX 3060 runs.

| Context | Bytes read/token | Output tok/s (estimate) | Prompt read tok/s (estimate) |
| --- | --- | --- | --- |
| 4k | 6.96 + 0.67 = 7.63 GB | 31-38 | 1,100-1,500 |
| 32k (Q8 KV cache) | 6.96 + 2.69 = 9.65 GB | 24-30 | 500-800 |
| 32k (bf16 KV, would not fit) | 6.96 + 5.37 = 12.33 GB | 19-23 | 500-800 |

Measured cross-check: Mistral-Nemo-12B Q5_K_M (8.3 GB) on RTX 3060 12 GB: about 700 tok/s prompt, 40 tok/s output (specpicks). A Q4_K_M file is smaller, so 31-38 at 4k is consistent.

## 7. What can be edited

| Edit | Difficulty | Notes |
| --- | --- | --- |
| Weights (fine-tune) | Easy-Medium | Unsloth table 11B QLoRA 7.5 GB / LoRA 29 GB; 14B QLoRA 8.5 GB / LoRA 33 GB → 12B about 8 GB minimum QLoRA. Tight on 12 GB |
| Experts | N/A | Dense model |
| Layers (add/drop) | Medium-Hard | Needs healing training |
| Attention (window, pattern, type) | Medium | All full attention; adding windows needs retraining |
| KV cache layout | Easy | Quantise KV in llama.cpp |
| Tokenizer | Medium-Hard | 131K Tekken vocab; `tekken.json` |
| Embeddings | Medium | Untied embeddings (`tie_word_embeddings: false`) |
| Context extension | Hard | 128K trained; 256K needs long-context training |
| Architecture changes | Hard | Open code and weights; runtimes must follow |
| Full retraining | Not on this card | Far above 12 GB |

## 8. What it already has

- MoE: No (dense).
- Hybrid attention: No. Full attention on every layer.
- MTP: No.
- Reasoning mode: No built-in thinking mode.
- Tool calling: Yes. Card lists function calling with Mistral tool-call IDs (9 alphanumeric characters) and shows a `transformers` tools example.
- Vision / audio: No. Text only.
- Long context: 128K.
- Chat template: Yes (Mistral v3 / Tekken). Recommended temperature 0.3.

## 9. What cannot be added / limits

- Text only: no vision or audio.
- No built-in thinking mode.
- Context trained to 128K. On 12 GB about 27k fits at bf16 KV (32k needs 12.8 GB, over the card), about 54k with Q8 KV (48k = 6.96 + 4.03 + 0.5 = 11.5 GB; 54k is the edge), about 100k with Q4 KV (96k = 6.96 + 4.03 + 0.5 = 11.5 GB).
- Full attention: KV cache 160 KiB/token.
- Card: no moderation mechanisms; card says use lower temperature than earlier Mistral models (0.3).
- Apache 2.0 notice/trademark rules only.
- Support: llama.cpp supports it (bartowski GGUF, Ollama `mistral-nemo:12b`); transformers needs a version that supports Mistral-Nemo (card says install from source at release); Unsloth supports Mistral models generally; verify a Nemo-specific notebook.

## 10. Fine-tune support on RTX 3060 12 GB

- Unsloth minimum table: 11B QLoRA 7.5 GB / LoRA 29 GB; 14B QLoRA 8.5 GB / LoRA 33 GB. A 12B model sits between: about 8 GB minimum QLoRA; 16-bit LoRA far above 12 GB. Source: https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
- Practical on 12 GB: QLoRA with short sequences and batch 1 only. No Nemo-specific Unsloth guide page was verified in this session.

## 11. Fit with BubbaAI

- Memory: 128K native; 32k comfortable on 12 GB with Q8 KV (10.2 GB). On the card, Q8 KV reaches about 54k and Q4 KV about 100k. Weaker than Gemma 4 12B at long context (no hybrid attention to cap KV growth).
- Coding: no coding benchmarks in the card; 2024-era 12B, expect well below Gemma 4 12B / Ministral 3 8B.
- Agentic workflow: function calling supported, but no agentic benchmarks and no reasoning mode.
- Sub-agents: 31-38 tok/s at 4k; moderate.
- Reasoning: modest; no thinking mode.
- Tool usage: yes (Mistral tool-call format).
- Sidecar fit: a cheap text-only worker; not the main brain for a 256K, six-skill BubbaAI.
- Speed vs 50+ tok/s goal: misses at 4k (31-38 estimate).

## 12. Sources

- Model card: https://huggingface.co/mistralai/Mistral-Nemo-Instruct-2407
- Config: https://huggingface.co/mistralai/Mistral-Nemo-Instruct-2407/raw/main/config.json
- Launch blog (18 July 2024): https://mistral.ai/news/mistral-nemo
- GGUF quant sizes (modelfit): https://modelfit.io/quant-compare/mistral-nemo-12b
- VRAM/context: https://localmodel.run/model/mistral-nemo-12b
- Unsloth VRAM table: https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
- RTX 3060 measured speeds: https://specpicks.com/reviews/llama-cpp-rtx-3060-llama-bench-2026

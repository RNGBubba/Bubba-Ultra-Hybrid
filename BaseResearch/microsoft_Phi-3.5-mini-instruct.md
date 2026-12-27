# microsoft/Phi-3.5-mini-instruct

Batch 4 report. Machine target: Windows 10, RTX 3060 12 GB (360 GB/s), i5-6600K, 32 GB RAM, CUDA 13.5, llama.cpp/GGUF, QLoRA/bf16 LoRA. Speed numbers are **estimates** unless marked measured. GB = 10^9 bytes.

## 1. Identity and licence

| Field | Value |
|---|---|
| HF repo id | `microsoft/Phi-3.5-mini-instruct` |
| Author | Microsoft |
| Release date | August 2024 (card; tech report arXiv:2404.14219 / 2407.13833) |
| Licence (exact) | MIT |
| Rename allowed | Yes (MIT; keep copyright + permission notice; no Microsoft trademark endorsement). |
| Redistribute allowed | Yes. |
| Open data note | Weights MIT; training data = synthetic + filtered public web (3.4T tokens), not released; no training code/logs. |

## 2. Architecture (config.json, transformers; `Phi3ForCausalLM`)

- Params: 3.8B total, **dense** (HF page shows 4B).
- Layers: 32. Hidden 3072. MLP 8192. Heads 32, **KV heads 32 (full MHA, head_dim 96)**.
- Untied embeddings (`tie_word_embeddings: false`; separate input and output embeddings). Partial rotary factor (Phi-3 style).
- Position: RoPE theta 10000, LongRoPE (`longrope`, original 4096, max 131072).
- `sliding_window: 262144` in config → larger than the 128K context, so effectively full attention on all 32 layers.
- No MoE, no hybrid, no MTP.
- Context: 131072 (128K).
- Vocab: 32064 (card). Tokenizer: SentencePiece BPE (same as Phi-3 Mini), `<|system|>`, `<|user|>`, `<|assistant|>`, `<|end|>` tokens.
- Training: 512 H100-80G, 10 days, 3.4T tokens, trained Jun–Aug 2024, cutoff Oct 2023. 23 languages.

## 3. Benchmarks (from the HF model card)

| Skill | Benchmark | Phi-3.5-mini-instruct |
|---|---|---|
| General | MMLU (5-shot) | 69 |
| General | MMLU-Pro (0-shot CoT) | 47.4 |
| Reasoning | BigBenchHard CoT | 69 |
| Reasoning | GPQA (0-shot CoT) | 30.4 |
| Chat | Arena Hard | 37 |
| Math | GSM8K (8-shot CoT) | 86.2 |
| Math | MATH (0-shot CoT) | 48.5 |
| Coding | HumanEval (0-shot) | 62.8 |
| Coding | MBPP (3-shot) | 69.6 |
| IF | (not listed) | — |
| Multilingual | Multilingual MMLU | 55.4 |
| Multilingual | MGSM | 47.9 |
| Long context | RULER average (4k–128k) | 84.1 (128k: 63.6) |
| Long context | RepoQA code understanding | 77 |

No BFCL / tool-calling score on card.

## 4. Download size

| Format | Size | Source |
|---|---|---|
| BF16 | ~7.6 GB (3.8B × 2 bytes) | computed; HF shows 4B params |
| GGUF Q4_K_M | 2.39 GB | `bartowski/Phi-3.5-mini-instruct-GGUF` |
| GGUF Q4_K_L | 2.47 GB | bartowski |
| GGUF Q8_0 | ~4.0 GB | bartowski ("Q8" row; specpicks lists 4.0 GB) |

llama.cpp: arch `phi3`, supported since 2024 (many quantizations exist). Unsloth: `unsloth/Phi-3.5-mini-instruct-unsloth-bnb-4bit` exists (Phi-3.5 family tutorial).

## 5. KV cache and VRAM

Formula (bf16): `KV GB = tokens × layers × kv_heads × head_dim × 4 / 10^9`.
Per token = 4 × 32 × 32 × 96 = 393,216 bytes = **384 KiB/token** (big because full MHA with 32 KV heads).

| Context | KV bf16 | KV q8_0 (half) | KV q4_0 (quarter) |
|---|---|---|---|
| 4k | 1.61 GB | 0.81 GB | 0.40 GB |
| 32k | 12.88 GB | 6.44 GB | 3.22 GB |
| 128k | 51.5 GB | 25.8 GB | 12.9 GB |
| 256k | 103.0 GB | 51.5 GB | 25.8 GB |

Total VRAM, Q4_K_M 2.39 GB + KV + ~0.7 GB runtime (estimate):
- 4k: ~4.8 GB bf16 KV → fits easily.
- 32k: ~16.0 GB bf16 KV → **does not fit**; with q8_0 KV ~9.7 GB → fits; with q4_0 KV ~6.5 GB → fits.
- 128k: ~54.8 GB bf16 → no; q8_0 ~29 GB → no; q4_0 ~16.0 GB → no. Even q4_0 KV exceeds 12 GB at 128k.
- 256k: no.

## 6. Speed estimate (Q4_K_M, llama.cpp CUDA)

Decode: `tok/s ≈ (360 × eff) / (weights_GB + KV_read_GB)`, eff 65–80% → 234–288 GB/s.

| Case | Bytes read/token | Output tok/s estimate |
|---|---|---|
| 4k bf16 KV | 2.39 + 1.61 = 4.00 GB | **59–72 tok/s** |
| 32k bf16 KV | 2.39 + 12.88 = 15.27 GB | **15–19 tok/s** |
| 32k q8_0 KV | 2.39 + 6.44 = 8.83 GB | **27–33 tok/s** |
| 128k q4_0 KV | 2.39 + 12.88 = 15.27 GB | **15–19 tok/s** |

Measured anchor: community RTX 3060 table lists Phi-3.5-mini Q8_0 (~4.0 GB) at pp512 ~1,400 tok/s, tg128 ~72 tok/s (specpicks llama.cpp RTX 3060 bench page). Q4 should be a bit faster; 59–72 at 4k is consistent (estimate).

Prefill: estimate **~1,800–3,800 tok/s at short prompt**; **~400–1,000 tok/s at 32k** (estimate).

Verdict: **meets 50 tok/s at 4k** (estimate 59–72), fails at 32k with bf16 KV; at 32k with q8_0 KV gives ~27–33 (below floor). Aspirational 200–300: no.

## 7. What can be edited

| Part | Ease | Notes |
|---|---|---|
| Weights | Medium | 3.8B; QLoRA and bf16 LoRA both fit 12 GB at short seq |
| Experts | n/a (dense) | — |
| Layers / width | Hard | Phi-3 code open; retrain needed |
| Attention | Medium–Hard | MHA → GQA conversion would shrink KV 4× but needs merge + SFT |
| KV cache layout | Easy | KV quant is the main lever (q8_0 / q4_0); flash attention |
| Tokenizer | Medium | 32064 vocab; SentencePiece |
| Embeddings | Medium | untied (separate input and output embeddings) |
| Context extension | Medium | 128K via LongRoPE already; 256k needs LongRoPE retuning + long SFT |
| Architecture changes | Hard | no open pretraining data |
| Full retrain | Very hard on this PC | — |

## 8. What it already has

- MoE: no. Hybrid attention: no. MTP: no.
- Reasoning mode: no built-in thinking tags.
- Tool calling: no function-calling template/training documented on card (separate Phi-3.5-MoE / function-calling variants exist).
- Vision/audio: no (Phi-3.5-vision is separate).
- Long context: 128K via LongRoPE (RULER 128k 63.6; average 84.1).
- Chat template: yes. Multilingual: 23 languages.

## 9. What cannot be added / limits

- 32 KV heads (MHA) make the KV cache 384 KiB/token; 32k+ context is memory-heavy on 12 GB; 128k/256k not feasible on the card.
- No tool-calling training; no thinking mode; no vision.
- Older generation (Aug 2024): MMLU 69, HumanEval 62.8; weaker than Phi-4-mini and Granite 4.0-h-tiny.
- llama.cpp: supported (`phi3` arch). transformers: needs `trust_remote_code=True` per card (`auto_map`), older pattern.

## 10. Fine-tune support on the RTX 3060 12 GB

| Method | Minimum VRAM | Source | Fits 12 GB? |
|---|---|---|---|
| QLoRA 4-bit (3B row) | 3.5 GB | Unsloth requirements | Yes, comfortable (up to ~8k seq) |
| LoRA 16-bit (3B row) | 8 GB | Unsloth requirements | Yes at short context |
| Full FT | — | — | No |

Unsloth: `unsloth/Phi-3.5-mini-instruct-unsloth-bnb-4bit` exists; 4-bit QLoRA well tested in community.

## 11. Fit with BubbaAI

- Memory: medium (128K native but KV-heavy; use q8_0 KV at ≤32k).
- Coding: medium (HumanEval 62.8; RepoQA 77 is good for long code reading).
- Agentic workflow: low-medium (no tool training, no thinking).
- Sub-agents: good at short context (59–72 tok/s at 4k estimate; 4.8 GB used).
- Reasoning: medium (BBH 69, GPQA 30.4, MATH 48.5).
- Tool usage: low (no training/template).

Sidecar fit: good at 4k (4.8 GB used, ~7 GB free); at 32k with q8_0 KV ~9.7 GB leaves ~2.3 GB. 256k impossible on card. Superseded by Phi-4-mini-instruct in the same footprint (Phi-4-mini has GQA 8 KV heads → 4× smaller KV, 200K vocab). Keep only for multilingual or LongRoPE experiments.

## 12. Sources

- HF card: https://huggingface.co/microsoft/Phi-3.5-mini-instruct
- config.json: https://huggingface.co/microsoft/Phi-3.5-mini-instruct/raw/main/config.json
- bartowski GGUF: https://huggingface.co/bartowski/Phi-3.5-mini-instruct-GGUF
- Unsloth 4-bit: https://huggingface.co/unsloth/Phi-3.5-mini-instruct-unsloth-bnb-4bit
- Unsloth requirements: https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
- RTX 3060 llama.cpp community bench table: https://specpicks.com/reviews/llama-cpp-rtx-3060-llama-bench-2026
- RTX 3060 specs: https://www.techpowerup.com/gpu-specs/geforce-rtx-3060-12-gb.c3682

# microsoft/phi-4

Batch 4 report. Machine target: Windows 10, RTX 3060 12 GB (360 GB/s), i5-6600K, 32 GB RAM, CUDA 13.5, llama.cpp/GGUF, QLoRA/bf16 LoRA. Speed numbers are **estimates** unless marked measured. GB = 10^9 bytes.

## 1. Identity and licence

| Field | Value |
|---|---|
| HF repo id | `microsoft/phi-4` |
| Author | Microsoft Research |
| Release date | December 12, 2024 (card; paper arXiv:2412.08905) |
| Licence (exact) | MIT |
| Rename allowed | Yes (MIT: modify, rename, redistribute; keep copyright + permission notice; no Microsoft trademark endorsement). |
| Redistribute allowed | Yes. |
| Open data note | Weights open (MIT); training data = synthetic + filtered public domain web + acquired academic books/Q&A; data summary card exists, corpus not released; no training code/logs. |

## 2. Architecture (config.json, transformers 4.47.0; `Phi3ForCausalLM`)

- Params: 14.7B total, **dense** (card says 14B; HF page shows 15B params).
- Layers: 40. Hidden 5120. MLP 17920. Heads 40, KV heads 10 (GQA, head_dim 128).
- Untied embeddings (`tie_word_embeddings: false`). Full rotary (no partial factor).
- Position: RoPE theta 250000, **no rope scaling**, max_position_embeddings 16384.
- `sliding_window: null` (full attention on all 40 layers).
- No MoE, no hybrid/Mamba, no MTP.
- Context: **16384 (16K) only**.
- Vocab: 100352. Tokenizer: tiktoken-based BPE (o200k/`<|im_start|>`-style phi-4 format with `<|im_sep|>`; vocab 100352).
- Chat template: `<|im_start|>role<|im_sep|>...<|im_end|>` (note the extra `<|im_sep|>` token vs other ChatML models).
- Training: 1920 H100-80G, 21 days, 9.8T tokens, cutoff June 2024, English-focused.

## 3. Benchmarks (from the HF model card; OpenAI simple-evals)

| Skill | Benchmark | phi-4 (14B) |
|---|---|---|
| General | MMLU | 84.8 |
| Science QA | GPQA | 56.1 |
| Math | MATH | 80.4 |
| Math | MGSM | 80.6 |
| Coding | HumanEval | 82.6 |
| Reasoning | DROP | 75.5 |
| Factual | SimpleQA | 3.0 |

Card comparison: GPT-4o-mini MMLU 81.8, HumanEval 86.2, MATH 73.0; Llama-3.3-70B MMLU 86.3. HF eval-results tab lists MMLU-Pro 70.4 (from discussion #62).

## 4. Download size

| Format | Size | Source |
|---|---|---|
| BF16 | 29.3 GB | Unsloth GGUF F16 29.3 GB; `microsoft/phi-4-gguf` BF16 29.32 GB |
| GGUF Q4_K_M | 8.89 GB (Unsloth); 8.43 GB (bartowski) | `unsloth/phi-4-GGUF`, `bartowski/Phi-4-GGUF` |
| GGUF Q4_K_S | 8.44 GB | `microsoft/phi-4-gguf` (named `Q4_K_S`) |
| GGUF Q5_K_M | 10.4 GB | Unsloth |
| GGUF Q8_0 | 15.6 GB | Unsloth / Microsoft |

llama.cpp: arch `phi3` (Unsloth GGUF page tags it `llama` family; either way it runs in llama.cpp). Official Microsoft GGUF exists. Unsloth phi-4 (bug-fixed) exists.

## 5. KV cache and VRAM

Formula (bf16): `KV GB = tokens × layers × kv_heads × head_dim × 4 / 10^9`.
Per token = 4 × 40 × 10 × 128 = 204,800 bytes = 200 KiB/token.

| Context | KV bf16 | KV q8_0 (half) |
|---|---|---|
| 4k | 0.839 GB | 0.419 GB |
| 8k | 1.68 GB | 0.84 GB |
| 16k (max) | 3.36 GB | 1.68 GB |
| 32k (untrained) | 6.71 GB | 3.36 GB |
| 128k (untrained) | 26.84 GB | 13.42 GB |
| 256k (untrained) | 53.69 GB | 26.84 GB |

Total VRAM, Q4_K_M 8.89 GB + KV bf16 + ~0.8 GB runtime (estimate):
- 4k: ~10.5 GB → fits 12 GB, tight (leave ~1.5 GB).
- 8k: ~11.4 GB → very tight, may OOM with desktop/other apps.
- 16k (max trained): ~13.1 GB → does not fit with bf16 KV; with q8_0 KV ~11.4 GB → borderline fits.
- 32k: ~16.4 GB → no.
- 256k: no (KV alone 53.7 GB).

## 6. Speed estimate (Q4_K_M, llama.cpp CUDA)

Decode: `tok/s ≈ (360 × eff) / (weights_GB + KV_read_GB)`, eff 65–80% → 234–288 GB/s.

| Case | Bytes read/token | Output tok/s estimate |
|---|---|---|
| 4k | 8.89 + 0.84 = 9.73 GB | **24–30 tok/s** |
| 8k | 8.89 + 1.68 = 10.57 GB | **22–27 tok/s** |
| 16k | 8.89 + 3.36 = 12.25 GB | **19–24 tok/s** |
| 16k, q8_0 KV | 8.89 + 1.68 = 10.57 GB | **22–27 tok/s** |

Prefill: estimate **~450–1,000 tok/s at short prompt** (anchor: community RTX 3060 run Qwen2.5-14B-Instruct Q4_K_M pp512 ~650 t/s, tg ~42 t/s; llama.cpp #15013 7B anchor scaled down); **~150–400 tok/s at 16k** (estimate).

Verdict: **below the 50 tok/s floor everywhere** (estimate 19–30 tok/s). Meets aspirational 200–300: no.

## 7. What can be edited

| Part | Ease | Notes |
|---|---|---|
| Weights | Hard on 1 GPU | LoRA/QLoRA realistic |
| Experts | n/a (dense) | — |
| Layers / width | Hard | Phi-4 code (MIT) but no open pretraining data |
| Attention | Medium–Hard | GQA 10 KV heads; retrain needed |
| KV cache layout | Easy | KV quant; 10 KV heads already moderate |
| Tokenizer | Medium | 100352 vocab |
| Embeddings | Medium | untied |
| Context extension | Hard | 16K trained; no RoPE scaling configured; extending to 32k+ needs RoPE/YaRN + long-context training |
| Architecture changes | Hard | research-level |
| Full retrain | No on this PC | no open pretraining corpus |

## 8. What it already has

- MoE: no. Hybrid attention: no. MTP: no.
- Reasoning mode: no built-in thinking tags (Phi-4-reasoning is separate).
- Tool calling: no dedicated function-calling template/training documented (the chat format is `<|im_start|>...<|im_sep|>` for chat).
- Vision/audio: no.
- Long context: **16K only**.
- Chat template: yes. Multilingual: no (English-focused, ~8% multilingual data; card says not intended for multilingual use).

## 9. What cannot be added / limits

- Context cap 16K trained, no scaling in config; 256k goal is far away.
- Weights 8.89 GB at Q4 + KV leave ≤1.5 GB headroom at 4k on 12 GB → tight for sidecars.
- Speed 19–30 tok/s is below the owner's 50 tok/s floor.
- No tool-calling training; no thinking mode; no multilingual; no vision.
- Card: training data mostly Python-centric code; factual knowledge weak (SimpleQA 3.0), recommends RAG.
- Licence is MIT, so editing/renaming/redistribution are the easiest of the whole batch legally; the block is memory/context/speed, not law.

## 10. Fine-tune support on the RTX 3060 12 GB

| Method | Minimum VRAM | Source | Fits 12 GB? |
|---|---|---|---|
| QLoRA 4-bit (14B row) | 8.5 GB | Unsloth requirements | Yes, small batch/seq (2k) |
| LoRA 16-bit (14B row) | 33 GB | Unsloth requirements | No |
| Full FT | — | — | No |

Unsloth: `unsloth/phi-4-unsloth-bnb-4bit` and `unsloth/phi-4-GGUF`; Phi-4 fine-tuning notebook documented. QLoRA fits 12 GB at ~2k seq (8.5 GB minimum + activations).

## 11. Fit with BubbaAI

- Memory: low (16K only).
- Coding: medium-good (HumanEval 82.6; Python-centric).
- Agentic workflow: low (no tool training, 16K context, slow on card).
- Sub-agents: low-medium (24–30 tok/s at 4k estimate, 10.5 GB used leaves little sidecar room).
- Reasoning: strong for 14B (MMLU 84.8, GPQA 56.1, MATH 80.4) — best non-thinking knowledge score in batch 4.
- Tool usage: low (no documented template/training).

Sidecar fit: poor at 4k only ~1.5 GB VRAM left; 32k+ cannot fit. 256k impossible. Keep as possible English reasoning/knowledge fallback or fine-tune base; not the Ultra Hybrid base on this card.

## 12. Sources

- HF card: https://huggingface.co/microsoft/phi-4
- config.json: https://huggingface.co/microsoft/phi-4/raw/main/config.json
- Technical report: https://huggingface.co/papers/2412.08905
- Official Microsoft GGUF: https://huggingface.co/microsoft/phi-4-gguf
- Unsloth GGUF: https://huggingface.co/unsloth/phi-4-GGUF
- bartowski GGUF: https://huggingface.co/bartowski/Phi-4-GGUF
- Unsloth Phi-4 docs: https://unsloth.ai/docs/models/tutorials/phi-4-reasoning-how-to-run-and-fine-tune
- Unsloth requirements: https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
- RTX 3060 specs: https://www.techpowerup.com/gpu-specs/geforce-rtx-3060-12-gb.c3682
- RTX 3060 community runs: https://specpicks.com/reviews/llama-cpp-rtx-3060-llama-bench-2026

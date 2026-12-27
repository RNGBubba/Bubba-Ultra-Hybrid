# allenai/OLMoE-1B-7B-0125-Instruct

Batch 4 report. Machine target: Windows 10, RTX 3060 12 GB (360 GB/s), i5-6600K, 32 GB RAM, CUDA 13.5, llama.cpp/GGUF, QLoRA/bf16 LoRA. Speed numbers are **estimates** unless marked measured. GB = 10^9 bytes.

## 1. Identity and licence

| Field | Value |
|---|---|
| HF repo id | `allenai/OLMoE-1B-7B-0125-Instruct` |
| Base checkpoint | `allenai/OLMoE-1B-7B-0125` (paper: arXiv:2409.02060; post-training Tülu 3: arXiv:2411.15124) |
| Author | Allen Institute for AI (Ai2) |
| Release date | January 2025 (0125 revision of OLMoE; base model Sep 2024) |
| Licence (exact) | Apache 2.0. Card also says "OLMoE is intended for research and educational use" and: "This model has been fine-tuned using a dataset mix with outputs generated from third party models and are subject to additional terms: Gemma Terms of Use." |
| Rename allowed | Yes under Apache 2.0 (keep licence, state changes, no Ai2 endorsement). Check the additional Gemma Terms note for the post-training data lineage. |
| Redistribute allowed | Yes under Apache 2.0. |
| "Fully open" claim check | Card: "We are releasing all code, checkpoints, logs (coming soon), and associated training details." Pretraining data: Dolma; post-training data: Tülu 3 / RLVR-GSM style datasets. Logs marked coming soon on the card. |

## 2. Architecture (config.json, transformers 4.47.1)

- Params: 6.9B total, **1.3B active** per token (HF page shows 7B). MoE model.
- `OlmoeForCausalLM`, decoder-only, RMSNorm, SwiGLU, no shared expert.
- Layers: 16. Hidden 2048. Heads 16, KV heads 16 (MHA, head_dim 128).
- MoE layout: 64 experts per layer, top-8 experts per token (`num_experts_per_tok = 8`), expert intermediate size 1024, router aux loss coefficient 0.01.
- No sliding window, no MTP, no Mamba/GDN/MLA.
- RoPE theta 10000, no rope scaling.
- Context length: **4096 only** (`max_position_embeddings = 4096`).
- Vocab: 50304. Tokenizer: BPE in OLMo 1 lineage (GPT-NeoX-style, vocab 50304) with `<|user|>`, `<|assistant|>`, `<|endoftext|>` chat tokens.
- Tied embeddings: no.
- Chat template: `<|endoftext|><|user|>\n...\n<|assistant|>\n...<|endoftext|>`. No default system prompt; card says the model was not trained with a specific system prompt.

## 3. Benchmarks (from the HF model card)

| Skill | Benchmark | OLMoE-1B-7B-0125-Instruct |
|---|---|---|
| General | MMLU (CoT) | 55.08 |
| Reasoning | BigBenchHard (CoT) | 38.61 |
| Reasoning | DROP | 47.87 |
| Math | MATH (Flex) | 21.41 |
| Math | GSM8K | 72.40 |
| Coding | HumanEval | 62.30 |
| Coding | HumanEval+ | 54.37 |
| IF | IFEval | 66.36 |
| Chat | AlpacaEval | 17.99 |
| QA | PopQA | 19.75 |
| QA | TruthfulQA | 50.56 |
| Safety | Safety average | 90.40 |

No tool-calling (BFCL), no agentic benchmark published on card.

## 4. Download size

| Format | Size | Source |
|---|---|---|
| BF16 | ~13.8 GB (6.9B × 2 bytes; HF model size 7B) | computed |
| GGUF Q4_K_M | 4.21 GB | `allenai/OLMoE-1B-7B-0125-Instruct-GGUF` (official Ai2 GGUF repo) |
| GGUF Q8_0 | 7.39 GB | Ai2 GGUF repo (Q6_K 5.71 GB, Q5_K_M 4.93 GB — see page) |

GGUF arch: `olmoe` (llama.cpp supported). transformers: current versions support `OlmoeForCausalLM`.

## 5. KV cache and VRAM

Formula (bf16): `KV GB = tokens × layers × kv_heads × head_dim × 4 / 10^9`.
Per token = 4 × 16 × 16 × 128 = 131,072 bytes = 128 KiB/token.

| Context | KV bf16 |
|---|---|
| 4k | 0.537 GB |
| 32k | 4.29 GB |
| 128k | 17.18 GB |
| 256k | 34.36 GB |

Trained context is only 4096, so 32k/128k/256k numbers are shown only to expose the cost; they are outside the trained window.

Total VRAM with Q4_K_M (4.21 GB, **all experts must be in memory**) + KV + 0.6–0.8 GB buffers:
- 4k: ~5.4 GB → fits 12 GB with ~6.5 GB spare.
- 32k (untrained): ~9.1 GB → fits, but quality outside 4k is not supported by training.
- 128k: ~22.2 GB → no.

## 6. Speed estimate (Q4_K_M, llama.cpp CUDA)

MoE decode is limited by bytes read for the **active** path, not the whole file. Active share ≈ 1.3B / 6.9B ≈ 19% (plus always-read embeddings/router/shared). Estimate active read ≈ 0.8–1.0 GB per token from the 4.21 GB Q4 file. Use 0.9 GB centre.

`tok/s ≈ (360 × eff) / (active_bytes_GB + KV_read_GB)`, eff 65–80% → 234–288 GB/s.

| Case | Bytes read/token (estimate) | Output tok/s estimate |
|---|---|---|
| 4k | 0.9 + 0.54 = 1.44 GB | 163–200 raw; **~120–200 tok/s** after MoE kernel overhead |
| 32k (untrained) | 0.9 + 4.29 = 5.19 GB | **~40–55 tok/s** |
| 128k (untrained) | 0.9 + 17.18 = 18.08 GB | **~13–16 tok/s** |

Prefill estimate: active ~1.3B → **~1,500–3,500 tok/s at short prompt** (estimate; MoE prefill reads experts per token). Measured anchors on this card: Llama 7B dense pp512 ~2,111–2,137 t/s and tg128 72–76 t/s (llama.cpp #15013); 3B dense models reach ~128 tok/s decode in community runs (tyolab). MoE on a 3060 is often faster than a same-total-param dense model, not slower.

Meets 50 tok/s at 4k: yes (estimate). At 32k: meets 50 only at the top of the ~40–55 tok/s estimate range, and 32k is untrained context. Aspirational 200–300: only the top of the raw estimate at 4k.

## 7. What can be edited

| Part | Ease | Notes |
|---|---|---|
| Weights | Hard on 1 GPU | 6.9B total; LoRA/QLoRA only (all experts loaded) |
| Experts | Medium (research) | Router, expert count, top-k are config values and code is open; altering experts needs retraining |
| Layers / width | Hard | open OLMo code base |
| Attention | Medium | MHA with 16 KV heads; changing to GQA needs merge + SFT |
| KV cache layout | Easy | llama.cpp KV quant; could add SWA only with retraining |
| Tokenizer | Medium–Hard | tokenizer files open |
| Embeddings | Medium | untied |
| Context extension | Medium–Hard | 4k → 32k+ needs RoPE scaling (e.g. YaRN) plus long-context fine-tune; 256k unrealistic |
| Architecture changes | Hard | full training code and data public (OLMo) |
| Full retrain | Very hard on this PC | Partial retraining (fine-tune router or experts) is a real research option here because the model is small-active |

## 8. What it already has

- MoE: yes (64 experts, top-8, 1.3B active of 6.9B).
- Hybrid attention: no (plain full attention). MTP: no.
- Reasoning mode: no.
- Tool calling: no dedicated training or template.
- Vision/audio: no.
- Long context: no (4K).
- Chat template: yes, minimal `<|user|>/<|assistant|>` template embedded.

## 9. What cannot be added / limits

- Context is trained to only 4096. 256k is far out of reach without new long-context training.
- Weak general quality by 2026 standards (MMLU 55.1, MATH 21.4, HumanEval 62.3); not competitive for coding/agentic work.
- No tool calling, no reasoning mode, no vision.
- MoE quant quality: expert layers can degrade more at Q4 than dense; test Q5_K_M (4.93 GB) if Q4 feels weak.
- Card notes limited safety training; can produce problematic outputs.
- Unsloth support for OLMoE not confirmed in the sources I checked (mapper lists Olmo 2/3, not OLMoE); use PEFT/TRL or HF Trainer.

## 10. Fine-tune support on the RTX 3060 12 GB

| Method | Minimum VRAM | Source | Fits 12 GB? |
|---|---|---|---|
| QLoRA 4-bit (7B-class row) | 5 GB | Unsloth requirements | Yes (all experts loaded at 4-bit; small batch, short seq) |
| LoRA 16-bit (7B row) | 19 GB | Unsloth requirements | No |
| Full FT | — | — | No |

Practical note: MoE QLoRA needs router gradients and all experts in memory; expect ~8–11 GB at 2k seq. Use 4-bit + small micro-batch.

## 11. Fit with BubbaAI

- Memory: low (4k only; would rely fully on sidecar for memory).
- Coding: low-medium (HumanEval 62.3).
- Agentic workflow: low (no tool training).
- Sub-agents: medium-high value as a very fast small model (4.2 GB Q4, ~120–200 tok/s at 4k estimate) — good for cheap routing/classification sub-tasks.
- Reasoning: low (BBH 38.6).
- Tool usage: low (not trained).

Sidecar fit: excellent memory headroom (~6.5 GB free at 4k Q4) for memory sidecar, J-Space and graph RAG, but the model's 4k window means the sidecar must feed it short, retrieved contexts. Good candidate as a "small fast helper" sub-agent, not as the main 256k model.

## 12. Sources

- HF card: https://huggingface.co/allenai/OLMoE-1B-7B-0125-Instruct
- config.json: https://huggingface.co/allenai/OLMoE-1B-7B-0125-Instruct/raw/main/config.json
- Official GGUF: https://huggingface.co/allenai/OLMoE-1B-7B-0125-Instruct-GGUF
- OLMoE paper: https://arxiv.org/abs/2409.02060
- Tülu 3 paper: https://arxiv.org/abs/2411.15124
- Unsloth requirements: https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
- RTX 3060 specs: https://www.techpowerup.com/gpu-specs/geforce-rtx-3060-12-gb.c3682
- llama.cpp CUDA bench: https://github.com/ggml-org/llama.cpp/discussions/15013
- RTX 3060 community runs: https://www.tyolab.com/blog/2026/05/11-64gb-ram-12gb-vram-the-honest-local-llm-benchmark

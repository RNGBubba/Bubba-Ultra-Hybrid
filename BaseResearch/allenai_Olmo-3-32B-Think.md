# allenai/Olmo-3-32B-Think

Batch 4 report. Machine target: Windows 10, RTX 3060 12 GB (360 GB/s), i5-6600K, 32 GB RAM, CUDA 13.5, llama.cpp/GGUF, QLoRA/bf16 LoRA. Speed numbers are **estimates** unless marked measured. GB = 10^9 bytes.

## 1. Identity and licence

| Field | Value |
|---|---|
| HF repo id | `allenai/Olmo-3-32B-Think` |
| Base checkpoint | `allenai/Olmo-3-1125-32B` |
| Author | Allen Institute for AI (Ai2) |
| Release date | 2025-11-20 (Olmo 3 launch) |
| Newer sibling | HF card banner: "A newer version of this model is available: `allenai/Olmo-3.1-32B-Think`" (announced 2025-12-12, longer RL run). |
| Licence (exact) | Apache 2.0, with the Ai2 Responsible Use Guidelines note. |
| Rename allowed | Yes (Apache 2.0 conditions: keep licence, state changes, no Ai2 endorsement). |
| Redistribute allowed | Yes. |
| "Fully open" claim check | Card: "all code, checkpoints, logs (coming soon), and associated training details". Data public (Dolma 3, Dolci-Think). Logs marked coming soon on the card. |

## 2. Architecture (config.json, transformers 4.57.1)

- Params: ~32.2B total, dense.
- `Olmo3ForCausalLM`: 64 layers, hidden 5120, MLP 27648, heads 40, KV heads 8 (GQA, head_dim 128).
- Attention: sliding window 4096 on 48 of 64 layers; full attention on 16 layers (every 4th).
- No MoE, no MTP, no Mamba/GDN/MLA.
- RoPE theta 500000; YaRN factor 8.0 over original 8192.
- Context: 65536 (64K).
- Vocab: 100278. Tokenizer: cl100k-derived Dolma 2/OLMo 2 tokenizer (byte-level BPE).
- Tied embeddings: no.
- Reasoning mode: yes, ` thinking ... </think>` long CoT. Default system: "You are a helpful AI assistant." Recommended: temperature 0.6, top_p 0.95, max_tokens 32768.

## 3. Benchmarks (from the HF model card)

| Skill | Benchmark | Olmo 3 Think 32B |
|---|---|---|
| Math | MATH | 96.1 |
| Math | AIME 2024 / 2025 | 76.8 / 72.5 |
| Reasoning | BigBenchHard | 89.8 |
| Reasoning | ZebraLogic | 76.0 |
| Reasoning | AGI Eval English | 88.2 |
| Coding | HumanEvalPlus | 91.4 |
| Coding | MBPP+ | 68.0 |
| Coding | LiveCodeBench v3 | 83.5 |
| IF | IFEval / IFBench | 89.0 / 47.6 |
| General | MMLU | 85.4 |
| QA | GPQA | 58.1 |
| Chat | AlpacaEval 2 LC | 74.2 |
| Safety | Safety | 68.8 |

Card comparison: Qwen 3 32B MMLU 88.8, LCB v3 90.2, GPQA 67.3. No BFCL / tool-use score on card.

## 4. Download size

| Format | Size | Source |
|---|---|---|
| BF16 safetensors | ~64.5 GB (32.2B × 2 bytes) | computed from params; Unsloth GGUF lists 32B params |
| GGUF Q4_K_M | 19.5 GB | `unsloth/Olmo-3-32B-Think-GGUF` |
| GGUF Q4_K_S | 18.4 GB | Unsloth |
| GGUF Q8_0 | ~34+ GB | Unsloth page (cut off; Q6_K 26.4 GB) |
| GGUF IQ2_XXS | 8.91 GB (low quality) | Unsloth |

Important: Q4_K_M (19.5 GB) is bigger than the 12 GB VRAM. Full GPU fit is impossible on this card.

## 5. KV cache and VRAM

Formula (bf16): `KV GB = tokens × layers × kv_heads × head_dim × 4 / 10^9`.
Per token = 4 × 64 × 8 × 128 = 262,144 bytes = 0.25 MiB/token.

| Context | KV bf16 (all 64 layers) | With 4096 window kept on 48 SWA layers |
|---|---|---|
| 4k | 1.07 GB (1 GiB) | 1.07 GB |
| 32k | 8.59 GB (8 GiB) | 2.95 GB |
| 128k | 34.36 GB (32 GiB) | 9.40 GB |
| 256k | 68.72 GB (64 GiB) | 17.98 GB |

Total VRAM, Q4_K_M 19.5 GB + KV + 0.8–1.2 GB runtime (estimate):
- 4k: ~21.5 GB → **does not fit** 12 GB. Needs ~10–12 GB offloaded to RAM/CPU, which drops speed hard.
- 32k: ~28.9–29.3 GB full cache (19.5 + 8.59 = 28.09 GB + 0.8–1.2 GB runtime) / ~23.5 GB windowed → does not fit.
- 256k: no.

Even IQ2_XXS 8.91 GB + 1.07 GB KV + ~0.8 GB ≈ 10.8 GB would fit at 4k, but 2-bit quality loss is large (not recommended as a base).

## 6. Speed estimate (Q4_K_M)

Decode formula: `tok/s ≈ (360 × eff) / (weights_GB + KV_read_GB)`, eff 65–80% → 234–288 GB/s. These assume the whole model is on the card (hypothetical for this GPU):

| Case | Bytes read/token | Output tok/s estimate |
|---|---|---|
| 4k | 19.5 + 1.07 = 20.57 GB | **11–14 tok/s** |
| 32k full KV | 28.09 GB | **8–10 tok/s** |
| 32k windowed | 22.45 GB | **10–13 tok/s** |

With offload (real case on 12 GB, ~10–12 GB on CPU over PCIe + 32 GB DDR4 system RAM): estimate **~2–5 tok/s**. Estimate only.

Prefill: estimate **250–500 tok/s at short prompt**, **~100–200 tok/s at 32k** (scaled from the RTX 3060 7B anchor, estimate).

Verdict: **cannot be the main Bubba model on this machine** (does not fit, and ~11–14 tok/s even if it did). Useful as an offline teacher run on another GPU, or at IQ2 with quality loss.

## 7. What can be edited

| Part | Ease | Notes |
|---|---|---|
| Weights | Very hard on 1 GPU | 32B full FT impossible on 12 GB |
| Experts | n/a (dense) | — |
| Layers / width | Hard | Open OLMo-core code; needs retraining |
| Attention (SWA/GQA) | Medium | config + code open; retrain needed |
| KV cache layout | Easy | KV quant; already GQA (8 KV heads) |
| Tokenizer | Medium–Hard | open tokenizer files |
| Embeddings | Medium | untied |
| Context extension | Medium–Hard | YaRN factor change + long-context SFT; 256k not trained |
| Architecture changes | Hard | full code/data/checkpoints public |
| Full retrain | No on this PC | — |

## 8. What it already has

- MoE: no. Hybrid attention: yes (3:1 SWA/full). MTP: no.
- Reasoning mode: yes, native long CoT.
- Tool calling: not on card.
- Vision/audio: no. Long context: 64K. Chat template: yes.

## 9. What cannot be added / limits

- Does not fit 12 GB at usable quant; 256k not trained.
- No tool-calling training documented; text only; English only.
- Logs "coming soon" on card.
- llama.cpp: GGUF exists (Unsloth, arch tag `olmo2`).
- Fine-tune on 12 GB: see below.

## 10. Fine-tune support on the RTX 3060 12 GB

| Method | Minimum VRAM | Source | Fits 12 GB? |
|---|---|---|---|
| QLoRA 4-bit (32B row) | 26 GB | Unsloth requirements | No |
| LoRA 16-bit (32B row) | 76 GB | Unsloth requirements | No |

Unsloth mapper lists `unsloth/Olmo-3-32B-Think-unsloth-bnb-4bit`, so Unsloth supports it, but not on a 12 GB card. No fine-tuning of this model on the RTX 3060 except tiny partial-layer/CPU-offload experiments (very slow).

## 11. Fit with BubbaAI

- Memory: low on this card (64K context, KV 8.6 GB at 32k, weights 19.5 GB).
- Coding: high (LCB v3 83.5, HumanEval+ 91.4) — best coding in this batch, but not runnable here at usable speed.
- Agentic workflow: medium (no tool-use evidence).
- Sub-agents: no on this card.
- Reasoning: very strong (AIME 2025 72.5, BBH 89.8, MMLU 85.4, GPQA 58.1).
- Tool usage: unverified.

Sidecar fit: none on 12 GB (no room at Q4; only IQ2/Q3 + offload). Best role: offline reasoning teacher / benchmark reference, not a local deployment target on this PC.

## 12. Sources

- HF card: https://huggingface.co/allenai/Olmo-3-32B-Think
- config.json: https://huggingface.co/allenai/Olmo-3-32B-Think/raw/main/config.json
- Unsloth GGUF: https://huggingface.co/unsloth/Olmo-3-32B-Think-GGUF
- Olmo 3 paper: https://arxiv.org/abs/2512.13961
- Ai2 blog (with 3.1 update): https://allenai.org/blog/olmo3
- Unsloth requirements: https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
- RTX 3060 specs: https://www.techpowerup.com/gpu-specs/geforce-rtx-3060-12-gb.c3682

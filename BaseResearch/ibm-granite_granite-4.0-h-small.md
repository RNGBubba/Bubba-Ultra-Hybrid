# ibm-granite/granite-4.0-h-small

Batch 4 report. Machine target: Windows 10, RTX 3060 12 GB (360 GB/s), i5-6600K, 32 GB RAM, CUDA 13.5, llama.cpp/GGUF, QLoRA/bf16 LoRA. Speed numbers are **estimates** unless marked measured. GB = 10^9 bytes.

## 1. Identity and licence

| Field | Value |
|---|---|
| HF repo id | `ibm-granite/granite-4.0-h-small` |
| Base model | `Granite-4.0-H-Small-Base` |
| Author | Granite Team, IBM |
| Release date | October 2, 2025 (card) |
| Licence (exact) | Apache 2.0 |
| Rename allowed | Yes (Apache 2.0; keep licence, state changes, no IBM trademark endorsement). |
| Redistribute allowed | Yes. |
| Open data note | Instruction data: permissive open datasets + internal synthetic data. Weights + code open; training logs not published. |

## 2. Architecture (config.json, transformers 4.56.0; card table)

- Params: **32B total, 9B active** (MoE, HF page shows "32B params").
- `GraniteMoeHybridForCausalLM`, decoder-only hybrid: 40 layers = **36 Mamba2 + 4 attention** (attention at config indices 5, 15, 25, 35), 9:1 pattern.
- Hidden 4096. Attention: 32 heads, 8 KV heads (GQA, head_dim 128), **NoPE**.
- Mamba2: 128 heads, head dim 64, state 128, expand 2, conv width 4, chunk 256.
- MoE: **72 experts per layer, top-10 active**, expert hidden 768, shared expert intermediate 1536. Tied input/output embeddings. RMSNorm, SwiGLU.
- Embedding multiplier 12, residual multiplier 0.22, logits scaling 16, attention multiplier 0.0078125.
- Context: 131072 (128K). No sliding window, no MTP.
- Vocab: 100352. Granite byte-level BPE tokenizer; chat template with roles/tools as H-Tiny.
- Recommended sampling: temperature 0.0, top_p 1.0, top_k 0. Default system prompt added 2025-10-07.

## 3. Benchmarks (from the HF card table; **H Small MoE** column)

| Skill | Benchmark | Granite-4.0-H-Small |
|---|---|---|
| General | MMLU (5-shot) | 78.44 |
| General | MMLU-Pro (5-shot CoT) | 55.47 |
| Reasoning | BBH (3-shot CoT) | 81.62 |
| Reasoning | AGI Eval | 70.63 |
| Science QA | GPQA | 40.63 |
| Chat | AlpacaEval 2.0 | 42.48 |
| IF | IFEval average | 87.55 |
| Chat | ArenaHard | 46.48 |
| Math | GSM8K | 87.27 |
| Math | Minerva Math | 74 |
| Math | DeepMind Math | 59.33 |
| Coding | HumanEval | 88 |
| Coding | HumanEval+ | 83 |
| Coding | MBPP | 84 |
| Coding | MBPP+ | 71 |
| Coding | CRUXEval-O | 50.25 |
| Coding | BigCodeBench | 46.23 |
| Tool calling | BFCL v3 | 64.69 |
| Multilingual | MMMLU | 69.69 |
| Safety | SALAD-Bench | 97.3 |

## 4. Download size

| Format | Size | Source |
|---|---|---|
| BF16 | 64.4 GB | `unsloth/granite-4.0-h-small-GGUF` BF16 row; `ibm-granite/granite-4.0-h-small-GGUF` F16 64.4 GB |
| GGUF Q4_K_M | 19.5 GB (IBM) / 19.6 GB (Unsloth) | official IBM GGUF repo, Unsloth |
| GGUF Q4_K_S | 18.4 GB | IBM GGUF |
| GGUF Q8_0 | 34.3 GB | IBM GGUF |
| GGUF IQ2_XXS | 10.9 GB | Unsloth |

Important: Q4_K_M 19.5 GB is **larger than the 12 GB VRAM**. Cannot run fully on the card at 4-bit.

## 5. KV cache and VRAM

Attention layers only (4 layers, 8 KV heads, head_dim 128), bf16:
`per token = 4 × 4 × 8 × 128 = 16,384 bytes = 16 KiB/token`.
Mamba2 state fixed per sequence: per layer = 128 heads × 64 × 128 × 2 = 2,097,152 bytes = 2 MiB; × 36 layers = 72 MiB ≈ **0.075 GB** (plus small conv state).

| Context | Attention KV bf16 | Fixed Mamba state | Total cache |
|---|---|---|---|
| 4k | 0.067 GB | 0.075 GB | 0.142 GB |
| 32k | 0.537 GB | 0.075 GB | 0.61 GB |
| 128k | 2.147 GB | 0.075 GB | 2.22 GB |
| 256k | 4.295 GB | 0.075 GB | 4.37 GB |

Total VRAM, Q4_K_M 19.5 GB + cache + ~1 GB runtime (estimate):
- 4k: ~20.6 GB → **does not fit** 12 GB. Needs ~9 GB offload.
- 32k: ~21.1 GB → does not fit.
- 128k: ~22.7 GB → does not fit.
- 256k: ~24.9 GB → does not fit; also beyond trained 128K.

Even IQ2_XXS (10.9 GB) + 0.14 GB + ~0.8 GB ≈ 11.8 GB leaves almost no headroom at 4k; quality at 2-bit on MoE is risky.

## 6. Speed estimate

Decode reads the active path: 9B of 32B active ≈ 28% of params → estimate active bytes ≈ 0.28–0.35 × 19.5 GB ≈ **5.5–6.5 GB per token** (use 6.0 GB).

Hypothetical fully-on-card (it is not, 19.5 GB weights > 12 GB):
`tok/s ≈ (360 × eff) / (active_bytes + cache)`, eff 65–80% → 234–288 GB/s.
- 4k: 6.0 + 0.14 = 6.14 GB → **38–47 tok/s**
- 32k: 6.0 + 0.61 = 6.61 GB → **35–44 tok/s**
- 128k: 6.0 + 2.22 = 8.22 GB → **28–35 tok/s**

Real case on 12 GB with ~9 GB experts offloaded to CPU over PCIe + DDR4: estimate **~3–10 tok/s** (estimate; offloaded MoE experts are read from system RAM each token). Estimate only.

Prefill: estimate **700–1,600 tok/s at short prompt** hypothetical; with offload far lower.

Verdict: **not runnable at usable speed on this card**; does not meet 50 tok/s and does not fit.

## 7. What can be edited

| Part | Ease | Notes |
|---|---|---|
| Weights | Hard | 32B total; not on 12 GB |
| Experts | Medium (research) | 72 experts top-10 + shared; code open; retrain needed |
| Layers | Hard | Mamba2/attention mix in config |
| Attention | Hard | only 4 NoPE attention layers |
| KV cache layout | Easy | tiny KV; 4 layers |
| Tokenizer | Medium | open tokenizer files |
| Embeddings | Medium | tied |
| Context extension | Medium | 128K native; 256k untested |
| Architecture changes | Hard | custom hybrid MoE |
| Full retrain | No on this PC | — |

## 8. What it already has

- MoE: yes (72 experts, top-10 + shared, 32B/9B active).
- Hybrid attention: yes (Mamba2 + NoPE attention 9:1).
- MTP: no. Reasoning mode: no.
- Tool calling: yes (BFCL v3 64.69).
- Vision/audio: no. Long context: 128K native. Chat template: yes. Multilingual: 12 languages.

## 9. What cannot be added / limits

- Weights 19.5 GB at Q4 do not fit 12 GB; needs offload with big speed loss.
- 256k beyond trained 128K and beyond card memory.
- No reasoning mode, no vision/audio.
- Unsloth notes H-Small is designed for "multiple long-context sessions on entry GPUs like L40S" — i.e. it targets 48 GB-class cards, not 12 GB.
- Same Mamba2 tooling caveats as H-Tiny.

## 10. Fine-tune support on the RTX 3060 12 GB

| Method | Minimum VRAM | Source | Fits 12 GB? |
|---|---|---|---|
| QLoRA 4-bit (32B row) | 26 GB | Unsloth requirements table | No |
| LoRA 16-bit (32B row) | 76 GB | Unsloth requirements table | No |

Unsloth supports fine-tuning Granite 4.0 H-Small, but 26 GB QLoRA minimum exceeds 12 GB. Not fine-tunable on this card (except slow CPU-offload experiments).

## 11. Fit with BubbaAI

- Memory: good (128K, tiny KV) if it could run.
- Coding: strong (HumanEval 88, BigCodeBench 46.23).
- Agentic workflow: strong (BFCL v3 64.69, IFEval 87.55).
- Sub-agents: no on this card (does not fit).
- Reasoning: medium (BBH 81.62, GPQA 40.63, no thinking mode).
- Tool usage: strong (BFCL v3 64.69).

Sidecar fit: none on 12 GB (weights alone exceed VRAM at Q4). Useful only as a server/other-GPU reference model, or with heavy offload at ~3–10 tok/s estimate.

## 12. Sources

- HF card: https://huggingface.co/ibm-granite/granite-4.0-h-small
- config.json: https://huggingface.co/ibm-granite/granite-4.0-h-small/raw/main/config.json
- Official GGUF: https://huggingface.co/ibm-granite/granite-4.0-h-small-GGUF
- Unsloth GGUF: https://huggingface.co/unsloth/granite-4.0-h-small-GGUF
- IBM Granite 4.0 announcement: https://www.ibm.com/new/announcements/ibm-granite-4-0-hyper-efficient-high-performance-hybrid-models
- Unsloth Granite 4.0 docs: https://docs.unsloth.ai/models/tutorials/ibm-granite-4.0
- Unsloth requirements: https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
- RTX 3060 specs: https://www.techpowerup.com/gpu-specs/geforce-rtx-3060-12-gb.c3682

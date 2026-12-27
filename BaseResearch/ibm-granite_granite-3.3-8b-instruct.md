# ibm-granite/granite-3.3-8b-instruct

Batch 4 report. Machine target: Windows 10, RTX 3060 12 GB (360 GB/s), i5-6600K, 32 GB RAM, CUDA 13.5, llama.cpp/GGUF, QLoRA/bf16 LoRA. Speed numbers are **estimates** unless marked measured. GB = 10^9 bytes.

## 1. Identity and licence

| Field | Value |
|---|---|
| HF repo id | `ibm-granite/granite-3.3-8b-instruct` |
| Base model | `ibm-granite/granite-3.3-8b-base` |
| Author | Granite Team, IBM |
| Release date | April 16, 2025 (card) |
| Licence (exact) | Apache 2.0 |
| Rename allowed | Yes (Apache 2.0; keep licence, state changes, no IBM trademark endorsement). |
| Redistribute allowed | Yes. |
| Open data note | Card: "carefully balanced combination of permissively licensed data and curated synthetic tasks"; base model also used "select proprietary data". Weights + code open; no full open training data/logs. |

## 2. Architecture (config.json, transformers 4.49.0)

- Params: 8.17B total, **dense** (HF page shows 8B).
- `GraniteForCausalLM`, decoder-only dense transformer. RMSNorm, SwiGLU, **tied input/output embeddings**.
- Layers: 40. Hidden 4096. MLP 12800. Heads 32, KV heads 8 (GQA, head_dim 128).
- Granite multipliers: embedding_multiplier 12, residual_multiplier 0.22, attention_multiplier 0.0078125, logits_scaling 16.
- RoPE theta 10,000,000, no rope scaling.
- No MoE, no hybrid/Mamba, no MTP, no sliding window.
- Context: 131072 (128K).
- Vocab: 49159 (config). Tokenizer: Granite BPE (tokenizer.json in repo; earlier 49K-vocab Granite lineage; chat template with roles and tools).
- Reasoning: structured thinking supported via `thinking=True` in chat template, producing ` thinking...</think>` then `<response>...</response>` tags (card example). Card: AlpacaEval/Arena-Hard scores are with thinking=True.

## 3. Benchmarks (from the HF model card)

| Skill | Benchmark | Granite-3.3-8B-Instruct |
|---|---|---|
| Chat | Arena-Hard | 57.56 |
| Chat | AlpacaEval-2.0 | 62.68 |
| General | MMLU | 65.54 |
| QA | PopQA | 26.17 |
| QA | TruthfulQA | 66.86 |
| Reasoning | BigBenchHard | 69.13 |
| Reasoning | DROP | 59.36 |
| Math | GSM8K | 80.89 |
| Math | AIME24 | 8.12 |
| Math | MATH-500 | 69.02 |
| Coding | HumanEval | 89.73 |
| Coding | HumanEval+ | 86.09 |
| IF | IFEval | 74.82 |
| Safety | AttaQ | 88.5 |

No BFCL / SWE-bench / agentic scores on the card. (Note: the OLMo 3 card's comparison table lists Granite 3.3 8B Instruct with MMLU 63.5, BBH 61.2, HumanEval+ 64.0, IFEval 77.5 — different eval harness.)

## 4. Download size

| Format | Size | Source |
|---|---|---|
| BF16 / F16 | 16.3 GB | `ibm-granite/granite-3.3-8b-instruct-GGUF` F16 row; `unsloth/granite-3.3-8b-instruct-GGUF` BF16 16.3 GB |
| GGUF Q4_K_M | 4.94 GB | official IBM GGUF repo |
| GGUF Q4_K_S | 4.69 GB | official IBM GGUF repo |
| GGUF Q8_0 | 8.68 GB | official IBM GGUF repo |

llama.cpp: arch `granite`, well supported since Granite 3.x. transformers ≥ 4.49.

## 5. KV cache and VRAM

Formula (bf16): `KV GB = tokens × layers × kv_heads × head_dim × 4 / 10^9`.
Per token = 4 × 40 × 8 × 128 = 163,840 bytes = 160 KiB/token.

| Context | KV bf16 | KV q8_0 (half) |
|---|---|---|
| 4k | 0.671 GB | 0.336 GB |
| 32k | 5.37 GB | 2.69 GB |
| 128k | 21.47 GB | 10.74 GB |
| 256k | 42.95 GB | 21.47 GB |

Total VRAM, Q4_K_M 4.94 GB + KV bf16 + ~0.8 GB runtime (estimate):
- 4k: ~6.4 GB → fits 12 GB.
- 32k: ~11.1 GB bf16 KV → tight; with q8_0 KV ~8.4 GB → fits.
- 128k: ~27.2 GB → does not fit (q8_0 KV ~16.5 GB → no).
- 256k: no (KV alone > 12 GB even q8_0).

## 6. Speed estimate (Q4_K_M, llama.cpp CUDA)

Decode: `tok/s ≈ (360 × eff) / (weights_GB + KV_read_GB)`, eff 65–80% → 234–288 GB/s.

| Case | Bytes read/token | Output tok/s estimate |
|---|---|---|
| 4k | 4.94 + 0.67 = 5.61 GB | **42–51 tok/s** |
| 32k | 4.94 + 5.37 = 10.31 GB | **23–28 tok/s** |
| 32k, q8_0 KV | 4.94 + 2.69 = 7.63 GB | **31–38 tok/s** |
| 128k | 4.94 + 21.47 = 26.41 GB | **9–11 tok/s** |

Prefill: estimate **800–1,900 tok/s at short prompt** (anchor: measured ~2,100 tok/s pp512 for 7B Q4_0 on RTX 3060, llama.cpp #15013); **~300–700 tok/s at 32k** (estimate).

Verdict: right at the 50 tok/s floor at 4k (estimate range 42–51, top edge only). 200–300 aspirational: no.

## 7. What can be edited

| Part | Ease | Notes |
|---|---|---|
| Weights | Hard on 1 GPU | LoRA/QLoRA realistic |
| Experts | n/a (dense) | — |
| Layers / width | Hard | code open (IBM Granite); retrain needed |
| Attention | Medium–Hard | standard GQA; retrain needed |
| KV cache layout | Easy | GQA 8 KV heads; KV quant + flash attention |
| Tokenizer | Medium | 49159 vocab, tokenizer files open |
| Embeddings | Medium | tied embeddings |
| Context extension | Medium–Hard | 128K native; 256k needs long-context extension |
| Architecture changes | Hard | research-level |
| Full retrain | Very hard on this PC | — |

## 8. What it already has

- MoE: no. Hybrid attention: no. MTP: no.
- Reasoning mode: yes — optional thinking via `thinking=True` (` thinking...</think><response>...</response>`).
- Tool calling: yes — Granite function-calling template (tools JSON inside chat template); no BFCL score published on card.
- Vision/audio: no.
- Long context: 128K native.
- Chat template: yes. Multilingual: 12 languages.

## 9. What cannot be added / limits

- 256k not native; impossible on 12 GB even at q8_0 KV.
- No MoE, no vision/audio, no MTP.
- Weak math competition (AIME24 8.12) and no agentic/SWE scores.
- Older generation than Granite 4.2-8b (Apr 2025 vs Aug 2026); 4.2 is better for coding/agentic/tools.
- Tied embeddings make input embedding edits also change the output layer.
- Unsloth: Granite 3.3 fine-tuning recipes exist (Granite Snack Cookbook Unsloth notebook for 3.3 2B; 8B same family). QLoRA fits 12 GB.

## 10. Fine-tune support on the RTX 3060 12 GB

| Method | Minimum VRAM | Source | Fits 12 GB? |
|---|---|---|---|
| QLoRA 4-bit (8B row) | 6 GB | Unsloth requirements | Yes, small batch/seq |
| LoRA 16-bit (8B row) | 22 GB | Unsloth requirements | No |
| Full FT | — | — | No |

Granite Snack Cookbook has a FineTuning-with-Unsloth recipe for Granite 3.3. Practical QLoRA on 12 GB: 2k–4k seq, micro-batch 1–2.

## 11. Fit with BubbaAI

- Memory: medium-good (128K native, RULER not published on card; KV at 32k 5.37 GB).
- Coding: good (HumanEval 89.73, HumanEval+ 86.09).
- Agentic workflow: medium (no SWE-bench/agentic scores; older generation).
- Sub-agents: medium (42–51 tok/s at 4k estimate; borderline for 50 floor).
- Reasoning: medium (BBH 69.13, AIME24 8.12; thinking mode available but weak on competition math).
- Tool usage: medium (function-calling template, no published BFCL score).

Sidecar fit: at Q4 4k ~6.4 GB leaves ~5.5 GB; at 32k with q8_0 KV ~8.4 GB leaves ~3.5 GB. 256k not viable. Granite 4.2-8b supersedes it in the same footprint (5.35 GB Q4, better benchmarks, same 128K native, same KV size), so 3.3-8b is only worth keeping if you prefer its smaller 49K vocabulary or its thinking-tag format.

## 12. Sources

- HF card: https://huggingface.co/ibm-granite/granite-3.3-8b-instruct
- config.json: https://huggingface.co/ibm-granite/granite-3.3-8b-instruct/raw/main/config.json
- Official GGUF: https://huggingface.co/ibm-granite/granite-3.3-8b-instruct-GGUF
- Unsloth GGUF: https://huggingface.co/unsloth/granite-3.3-8b-instruct-GGUF
- Granite 3.3 collection: https://huggingface.co/collections/ibm-granite/granite-33
- Granite Snack Cookbook Unsloth recipe: https://github.com/ibm-granite-community/granite-snack-cookbook/blob/main/recipes/Fine_Tuning/FineTuning_with_Unsloth.ipynb
- Unsloth requirements: https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
- RTX 3060 specs: https://www.techpowerup.com/gpu-specs/geforce-rtx-3060-12-gb.c3682
- llama.cpp CUDA bench: https://github.com/ggml-org/llama.cpp/discussions/15013

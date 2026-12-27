# ibm-granite/granite-4.2-8b

Batch 4 report. Machine target: Windows 10, RTX 3060 12 GB (360 GB/s), i5-6600K, 32 GB RAM, CUDA 13.5, llama.cpp/GGUF, QLoRA/bf16 LoRA. Speed numbers are **estimates** unless marked measured. GB = 10^9 bytes.

## 1. Identity and licence

| Field | Value |
|---|---|
| HF repo id | `ibm-granite/granite-4.2-8b` |
| Base model | `ibm-granite/granite-4.1-8b-base` |
| Author | Granite Team, IBM |
| Release date | August 25, 2026 (card; HF blog same date) |
| Licence (exact) | Apache 2.0 (`https://www.apache.org/licenses/LICENSE-2.0`) |
| Rename allowed | Yes. Apache 2.0: modify, rename, redistribute, commercial use; keep licence text, state changes, keep NOTICE if present, do not use IBM trademarks/logo to imply endorsement. |
| Redistribute allowed | Yes. |
| Open data note | Not a "fully open data" model like OLMo: card says training data is a mix of open datasets and internal synthetic data; full dataset listing is in the Granite 4.2 GitHub repo. Weights + code open; training logs not published. |

## 2. Architecture (config.json, transformers 4.57.1)

- Params: 8.8B total, **dense** (HF page shows "9B params").
- `GraniteForCausalLM`, decoder-only dense transformer. RMSNorm, SwiGLU, separate input/output embeddings (not tied).
- Layers: 40. Hidden 4096. MLP hidden 12800. Heads 32, KV heads 8 (GQA, head_dim 128).
- RoPE theta 10,000,000, default rope type, no rope scaling in config.
- Granite multipliers present: `embedding_multiplier`, `residual_multiplier`, `attention_multiplier` 0.0078125, `logits_scaling` 1.0.
- No MoE, no Mamba/hybrid, no MTP, no sliding window.
- Context length: 131072 (128K) natively supported; card and blog claim long-context extension to 512K (needs extension config/training; not in base config).
- Vocab: 100352. Tokenizer: Granite byte-level BPE (tokenizer.json in repo; ChatML-like `<|im_start|>`/`<|im_end|>` tags, `<tool_call>` support).
- Reasoning mode: built-in ` thinking...</think>`, with three modes in the chat template: thinking (`enable_thinking=True`, default), non-thinking (`enable_thinking=False`), low-effort (`low_effort=True`, appends `{reasoning effort: low}`).
- Recommended generation: temperature 1.0, top_p 0.95 for all tasks. History thinking truncation on by default (`truncate_history_thinking=True`).

## 3. Benchmarks (from the HF model card; 8B Dense column)

| Skill | Benchmark | Granite-4.2-8B |
|---|---|---|
| Agentic coding | SWE Bench Verified | 47.67 |
| Agentic coding | SWE Bench Multilingual | 30.78 |
| Agentic coding | SWE Bench Pro | 19.11 |
| Agentic coding | Terminal-Bench 2.1 | 20.56 |
| Agentic general | τ³-bench (AVG) | 58.06 |
| Tool calling | BFCL (v4) | 52.39 |
| Agentic general | ProfBench | 41.20 |
| Agentic general | BirdBench | 41.07 |
| Agentic general | GDPval | 1189 |
| Reasoning | AIME25 | 86.67 |
| Reasoning | HMMT Feb25 | 78.33 |
| Reasoning | GPQA | 64.14 |
| Coding/reasoning | LiveCodeBench v6 | 73.24 |
| Coding | SciCode | 36.09 |
| General | MMLU-Pro | 74.04 |
| Chat | Arena-Hard-V2 | 65.19 |
| IF | IFBench (prompt) | 79.33 |
| Long context | RULER 64K | 80.99 |
| Long context | RULER 128K | 71.41 |

Best agentic/tool scores in this whole batch (SWE-bench Verified 47.67, BFCL v4 52.39).

BFCL note: the HF card lists BFCL (v4) 52.39 for the 8B. IBM's HF blog "Granite 4.2 LLMs: How They're Built" (and IBM's model page) lists 50.29 for the 8B dense model (52.41 is the 3B dense). Both IBM figures are shown; treat BFCL as 50.29–52.39.

## 4. Download size

| Format | Size | Source |
|---|---|---|
| BF16 | 17.6 GB | `ibm-granite/granite-4.2-8b-GGUF` BF16 row |
| GGUF Q4_K_M | 5.35 GB | official IBM GGUF repo |
| GGUF Q4_K_S | 5.09 GB | official IBM GGUF repo |
| GGUF Q8_0 | 9.35 GB | official IBM GGUF repo |

llama.cpp: official IBM GGUF is converted with llama.cpp; arch `granite`. transformers ≥ 4.57.1.

## 5. KV cache and VRAM

Formula (bf16): `KV GB = tokens × layers × kv_heads × head_dim × 4 / 10^9`.
Per token = 4 × 40 × 8 × 128 = 163,840 bytes = 160 KiB/token.

| Context | KV bf16 | KV q8_0 (half) |
|---|---|---|
| 4k | 0.671 GB | 0.336 GB |
| 32k | 5.37 GB | 2.69 GB |
| 128k | 21.47 GB | 10.74 GB |
| 256k | 42.95 GB | 21.47 GB |

Total VRAM, Q4_K_M 5.35 GB + KV bf16 + ~0.8 GB runtime (estimate):
- 4k: ~6.8 GB → fits 12 GB comfortably.
- 32k: ~11.5 GB bf16 KV → very tight on 12 GB; with `-ctk q8_0 -ctv q8_0` ~8.8 GB → fits.
- 128k: ~27.6 GB → does not fit (even q8_0 KV ~16.9 GB → no).
- 256k: KV alone exceeds 12 GB even at q8_0.

## 6. Speed estimate (Q4_K_M, llama.cpp CUDA)

Decode: `tok/s ≈ (360 × eff) / (weights_GB + KV_read_GB)`, eff 65–80% → 234–288 GB/s.

| Case | Bytes read/token | Output tok/s estimate |
|---|---|---|
| 4k | 5.35 + 0.67 = 6.02 GB | **39–48 tok/s** |
| 32k | 5.35 + 5.37 = 10.72 GB | **22–27 tok/s** |
| 32k with q8_0 KV read | 5.35 + 2.69 = 8.04 GB | **29–36 tok/s** |
| 128k | 5.35 + 21.47 = 26.82 GB | **9–11 tok/s** |

Prefill: estimate **800–1,900 tok/s at short prompt** (anchor: measured ~2,100 tok/s pp512 for a 7B Q4_0 on RTX 3060, llama.cpp #15013; 8.8B is ~20% heavier); **~300–700 tok/s at 32k** (estimate).

Verdict: **just under the 50 tok/s floor at 4k** (top of range 48); thinking tokens add output length; 200–300 aspirational: no.

## 7. What can be edited

| Part | Ease | Notes |
|---|---|---|
| Weights | Hard on 1 GPU | 8.8B full FT not on 12 GB; LoRA/QLoRA realistic |
| Experts | n/a (dense) | — |
| Layers / width | Hard | Granite code on GitHub; retrain needed |
| Attention (GQA → different ratio, SWA) | Medium–Hard | standard transformer code; retrain needed |
| KV cache layout | Easy | GQA 8 KV heads; KV quant + flash attention in llama.cpp |
| Tokenizer | Medium | tokenizer.json open (100352 vocab) |
| Embeddings | Medium | untied emb + lm_head |
| Context extension | Medium | 128K native; 512K claim needs long-context extension recipe/training (see IBM blog) |
| Architecture changes | Hard | open training pipeline (GitHub) but huge data requirements |
| Full retrain | Very hard on this PC | not feasible locally |

## 8. What it already has

- MoE: no (dense transformer). Hybrid attention: no (plain GQA). MTP: no.
- Reasoning mode: yes — full thinking, non-thinking, low-effort, controlled by chat template kwargs.
- Tool calling: yes — reasoning-augmented tool calling (thinks before the tool call), OpenAI function schema, `<tool_call>` template.
- Vision/audio: no (text only).
- Long context: 128K native; 512K extension claimed.
- Chat template: yes, with thinking controls and tool calling.
- Multilingual: 12 tested languages (English, German, Spanish, French, Japanese, Portuguese, Arabic, Czech, Italian, Korean, Dutch, Chinese).

## 9. What cannot be added / limits

- 256k context: not native (128K native, 512K via extension). On 12 GB even KV q8_0 at 256k is 21.5 GB, so 256k is impossible on this GPU regardless of training.
- No vision/audio, no MoE, no MTP.
- Reasoning traces consume many tokens (card recommends max_new_tokens 8192 in thinking mode).
- Dense 8.8B means 5.35 GB Q4 read every token: the 50 tok/s floor is only reached at short context in the optimistic case.
- Open weights, not fully open data/logs.
- Unsloth: Granite 4.2 not explicitly listed in the Unsloth docs I read (Granite 4.1 is documented; same `GraniteForCausalLM` family). Standard TRL/PEFT QLoRA with transformers works; verify Unsloth support before relying on it.

## 10. Fine-tune support on the RTX 3060 12 GB

| Method | Minimum VRAM | Source | Fits 12 GB? |
|---|---|---|---|
| QLoRA 4-bit (8B row) | 6 GB | Unsloth requirements | Yes, small batch/seq (2k–4k) |
| LoRA 16-bit (8B row) | 22 GB | Unsloth requirements | No |
| Full FT | — | — | No |

Granite 4.1 8B is documented as an Unsloth fine-tune target (same architecture family); Granite 4.0 fine-tune notebook exists. For 4.2 use PEFT/TRL or Unsloth with latest transformers; check VRAM at 2k–4k seq first.

## 11. Fit with BubbaAI

- Memory: good (128K native, RULER 128K 71.41; 256k not on this card).
- Coding: strong (SWE-bench Verified 47.67, LCB v6 73.24) — best in batch 4.
- Agentic workflow: strong (τ³-bench 58.06, Terminal-Bench 2.1 20.56, ProfBench 41.20).
- Sub-agents: good; ~6.8 GB-class footprint at 4k (Q4_K_M 5.35 GB + 0.67 GB KV + ~0.8 GB runtime) fits alongside sidecar at 4k; ~39–48 tok/s estimate is near the 50 floor.
- Reasoning: strong (AIME25 86.67, GPQA 64.14) with switchable thinking modes.
- Tool usage: strong (BFCL v4 52.39 on card; IBM blog 50.29; trained reasoning-augmented tool calling).

Sidecar fit: at Q4 4k ~6.8 GB VRAM leaves ~5 GB; 32k with q8_0 KV ~8.8 GB leaves ~3 GB. 256k not possible on card. Best overall fit in batch 4 for coding + agentic + tools + reasoning together, if ~40–48 tok/s at 4k is acceptable.

## 12. Sources

- HF card: https://huggingface.co/ibm-granite/granite-4.2-8b
- config.json: https://huggingface.co/ibm-granite/granite-4.2-8b/raw/main/config.json
- Official GGUF: https://huggingface.co/ibm-granite/granite-4.2-8b-GGUF
- IBM HF blog "Granite 4.2 LLMs: How They're Built": https://huggingface.co/blog/ibm-granite/granite-4-2
- Granite 4.2 GitHub: https://github.com/ibm-granite/granite-4.2-language-models
- Unsloth Granite 4.1 docs: https://unsloth.ai/docs/models/tutorials/ibm-granite-4.1
- Unsloth Granite 4.0 docs: https://docs.unsloth.ai/models/tutorials/ibm-granite-4.0
- Unsloth requirements: https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
- RTX 3060 specs: https://www.techpowerup.com/gpu-specs/geforce-rtx-3060-12-gb.c3682

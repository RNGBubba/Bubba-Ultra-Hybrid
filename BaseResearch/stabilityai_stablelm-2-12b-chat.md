# StableLM-2-12B-Chat — Batch 5 research report

**Quick verdict for the RTX 3060 12 GB:** Fits at Q4_K_M (7.37 GB) at its full 4k context, but decode is about 29–35 tok/s (**Estimate**), below the 50 tok/s target. **Licence red flag: non-commercial research licence only** — no production or commercial use, no hosted service, and redistribution requires a copy of the agreement plus an exact notice. 2024 English-only model with 4k context, no reasoning mode and no real tool-calling API. Do not build the Ultra Hybrid on it.

## 1. Identity and licence

| Item | Value |
|---|---|
| HF repo id | `stabilityai/stablelm-2-12b-chat` |
| Author / org | Stability AI |
| Release date | April 2024; HF repo created 4 April 2024 (HF API) |
| Licence | **Stability AI Non-Commercial Research Community License Agreement** (dated 6 December 2023; card tag `license: other`) |
| Licence link | https://huggingface.co/stabilityai/stablelm-2-12b-chat/blob/main/LICENSE |
| Related repos | `stabilityai/stablelm-2-12b` (base), `stabilityai/stablelm-2-12b-chat-GGUF` (official GGUF), `stabilityai/stablelm-2-1_6b-chat`, technical report arXiv:2402.17834 |

**Rename:** You may create derivative works for non-commercial use and add your own attribution notices, but the licence grants **no trademark licence**; you may not use Stability AI names or marks except for reasonable, customary description of the work. Any derivative must be distributed under the same agreement with the required notice and a statement that you changed the model.

**Redistribute:** Allowed for non-commercial uses only. If you distribute the model or derivatives, you must (1) include a copy of the agreement and (2) keep this exact notice in a NOTICE text file: "This Stability AI Model is licensed under the Stability AI Non-Commercial Research Community License, Copyright (c) Stability AI Ltd. All Rights Reserved." You must also state that you changed the model and what you changed. Distributing weights for download without a service is explicitly not a violation.

**Commercial use:** **Not allowed** without a separate licence. "Non-Commercial Uses" excludes production use and excludes hosted services or APIs that let third parties use the model. Stability AI says to contact them for commercial or production use. This licence automatically terminates on breach.

**Lineage:** From-scratch 12B model by Stability AI, instruction-tuned with SFT and DPO on public and synthetic datasets, plus an internal safety dataset.

## 2. Architecture

Source: `config.json` (https://huggingface.co/stabilityai/stablelm-2-12b-chat/raw/main/config.json) and HF API safetensors metadata.

| Field | Value |
|---|---|
| Parameters | **12,143,185,920 total, dense** (HF safetensors metadata) |
| Architecture class | `StableLmForCausalLM` (native transformers `stablelm` architecture) |
| Layers | 40 |
| Hidden size | 5120 |
| Attention | GQA, 32 query heads, **8 KV heads**, head_dim 160 (5120 ÷ 32); full attention, no sliding window; QK LayerNorm (`qk_layernorm: true`) |
| MLP | SwiGLU, intermediate size 13824, no bias |
| Residual | Parallel attention/MLP residual (`use_parallel_residual: true`) |
| MoE | No |
| MTP | No |
| Hybrid / Mamba / GDN / linear attention | No, plain Transformer |
| Context | **4,096 tokens** (`max_position_embeddings` 4096, `model_max_length` 4096) |
| Vocab size | 100,352 |
| Tokenizer | `GPT2TokenizerFast` (BPE, GPT-NeoX-style vocab: `vocab.json` + `merges.txt`) |
| Positional encoding | Partial RoPE, 25% of head dim (`partial_rotary_factor: 0.25`), `rope_theta` 10000 |
| Embeddings | Untied (`tie_word_embeddings: false`) |

## 3. Benchmarks (with links)

Vendor self-reported on the HF card (English tasks).

| Category | Benchmark | Score |
|---|---|---|
| General | MMLU (5-shot) | 61.14 |
| General | ARC Challenge (25-shot) | 65.02 |
| General | HellaSwag (10-shot) | 86.06 |
| General | Winogrande (5-shot) | 78.77 |
| Truthfulness | TruthfulQA (0-shot) | 62.00 |
| Math | GSM8K (5-shot) | 57.70 |
| Open LLM Leaderboard average | Average of the six above | 68.45 |
| Chat | MT-Bench (Inflection-corrected) | 8.15 |

| Category not published | Status |
|---|---|
| Tool calling (BFCL, TAU) | **Not published**; card shows a text-based function-calling prompt example only |
| Agentic workflow / SWE-bench / Terminal-Bench | **Not published** |
| Long context | **Not published** (4k only) |
| Hard reasoning / GPQA / AIME | **Not published** |

Source: https://huggingface.co/stabilityai/stablelm-2-12b-chat (Performance section)

## 4. Download size

| Format | Size | Repo / source |
|---|---|---|
| BF16 | **24.29 GB** (12.143B × 2 bytes; official fp16 GGUF is 24,291,290,848 bytes = 24.29 GB) | HF API + `stabilityai/stablelm-2-12b-chat-GGUF` |
| Q4_K_M GGUF | **7.37 GB** (7,367,642,912 bytes) | `stabilityai/stablelm-2-12b-chat-GGUF/stablelm-2-12b-chat-Q4_K_M.gguf` (official) |
| Q4_0 GGUF | 6.97 GB | same repo |
| Q5_K_M GGUF | 8.63 GB | same repo |
| Q6_K GGUF | 9.97 GB | same repo |
| Q8_0 GGUF | 12.91 GB | same repo |
| Q3_K_M GGUF | 5.99 GB | same repo |
| Q2_K GGUF | 4.70 GB | same repo |

Stability AI publishes the official GGUF repo (llama.cpp format). Source: https://huggingface.co/api/models/stabilityai/stablelm-2-12b-chat-GGUF/tree/main

## 5. KV cache and VRAM math

Formula (FP16 KV, full attention): `bytes/token = 4 × n_kv_heads × head_dim × n_layers`.
StableLM-2-12B: head_dim = 5120 ÷ 32 = 160; `4 × 8 × 160 = 5,120 bytes/token/layer × 40 layers = 204,800 bytes/token = 200 KiB/token = 0.2048 MB/token`.

| Context | KV cache FP16 (GB, decimal) | Notes |
|---|---|---|
| 4k | **0.839 GB** (0.781 GiB) | model's max |
| 32k | N/A (6.71 GB if forced) | not trained |
| 128k | N/A (26.8 GB if forced) | not trained |
| 256k | N/A (53.7 GB if forced) | not trained |

**Total VRAM with Q4_K_M weights** (assume ~0.7 GB CUDA/llama.cpp/display overhead; usable budget about 11.0 GB):

| Context | Weights | KV | Overhead | Total (**Estimate**) | Fits? |
|---|---|---|---|---|---|
| 4k | 7.37 GB | 0.84 GB | 0.7 GB | **8.9 GB** | **Fits fully** (tight) |

Q5_K_M at 4k totals about 10.2 GB (fits only with low overhead); Q6_K (9.97 GB weights) and Q8_0 (12.91 GB) do not fit.

## 6. Speed estimates on the RTX 3060 12 GB (all **Estimate**)

Inputs: RTX 3060 12 GB bandwidth 360 GB/s; efficiency 0.65–0.80 → **234–288 GB/s effective**. FP16 tensor peak about 51 TFLOPS; effective 20–35% for Q4 dequant + GEMM → **10.2–17.9 TFLOPS**.

**Decode (output tok/s):** `tok/s ≈ effective bandwidth ÷ (Q4 weights + KV bytes read per token)`.

| Context | Bytes read per token | Formula (low–high) | Estimate |
|---|---|---|---|
| 4k | 7.368 GB + 0.839 GB = 8.207 GB | 234 ÷ 8.207 = 28.5; 288 ÷ 8.207 = 35.1 | **29–35 tok/s** |

This is **below the owner's 50 tok/s minimum**. A 12B model at Q4 on a 360 GB/s card cannot reach 50 tok/s decode even at 80% efficiency with zero KV cost (288 ÷ 7.37 = 39 tok/s ceiling).

**Prompt read (tok/s):** `tok/s ≈ (effective TFLOPS × 1e12) ÷ (2 × active params)`.
`2 × 12.143e9 = 24.29 GFLOP/token`. Low: 10.2e12 ÷ 24.29e9 = 420; high: 17.9e12 ÷ 24.29e9 = 737. → **~420–740 tok/s** at short prompts. Not measured.

These are estimates from the bandwidth/FLOP model, not measurements on this PC.

## 7. What Bubba can edit (and how easy)

| Edit | Possible? | Ease | Reason |
|---|---|---|---|
| Weights | QLoRA/LoRA fine-tune | Medium | Native StableLm class; fits QLoRA |
| Experts | Not applicable | N/A | Dense model |
| Layers | Prune/add layers | Hard | Retrain needed |
| Attention | Change heads/KV heads/sliding window | Hard | Retrain needed; parallel residual + partial RoPE quirks |
| KV cache layout | Q8_0 KV, F16, Flash Attention flags | Easy–Medium | 8 KV heads keep cache moderate (200 KiB/token) |
| Tokenizer | Extend/replace vocab | Hard | 100k BPE; resize + retrain |
| Embeddings | Add tokens, train rows | Medium | Untied embeddings |
| Context extension | RoPE scaling + long-context fine-tune | Hard | Partial rotary (25%) and 4k training; needs new long-context data |
| Architecture changes | Mamba/MoE/sliding window | Very hard | New architecture needs pretraining |
| Full retraining | bf16 full fine-tune | Not feasible on 12 GB | BF16 weights 24.3 GB alone |
| Partial retraining | QLoRA/LoRA | Medium | Fits 12 GB; see section 10; licence limits apply to outputs |

## 8. What it already has

- **MoE:** No (dense).
- **Hybrid attention:** No, full GQA in all 40 layers (uses partial RoPE, QK norm and parallel residual).
- **MTP:** No.
- **Reasoning mode:** No.
- **Tool calling:** Partial. The card documents a **function-calling prompt example** and the SFT data includes `glaiveai/glaive-function-calling-v2`, but there is no structured tool API or tool-calling benchmark.
- **Vision / audio:** No, text-only, English only.
- **Long context:** 4k only.
- **Chat template:** ChatML: `<|im_start|>role\n...<|im_end|>\n`, default system message "You are a helpful assistant.", `eos_token = <|im_end|>`, `bos = <|endoftext|>`; tokenizer_config.json.

## 9. What cannot be added / limits

- **Architecture limits:** Dense 40-layer Transformer with GQA (8 KV heads), partial RoPE, parallel residual. No MoE, Mamba, sliding window or MTP.
- **Context training limit:** 4,096 tokens. 256k would need 53.7 GB FP16 KV and was never trained.
- **Skills never trained:** No long context, no real tool API, no reasoning/thinking mode, no vision, weak math (GSM8K 57.7) and 2024-level general knowledge (MMLU 61.1). English only.
- **Licence limits:** **Non-commercial, research-only** base licence; no production use, no hosted service/API to third parties, no trademark licence, share-alike notice requirements, revocable. Commercial use needs a separate agreement with Stability AI. Any BubbaAI distribution would be non-commercial and must carry the exact notice and a change statement.
- **llama.cpp / transformers / Unsloth gaps:**
  - llama.cpp: official GGUF repo exists; `stablelm` is a supported llama.cpp architecture.
  - transformers: native `StableLmForCausalLM` (requires transformers ≥ 4.40.0 per card).
  - Unsloth: StableLM is **not listed** in Unsloth's model catalog; support not confirmed. Use PEFT + TRL + bitsandbytes; QLoRA should work with the native class but is untested here.

## 10. Fine-tune support on the card (Unsloth / QLoRA / LoRA)

- **Unsloth:** Not confirmed. StableLM does not appear in the Unsloth model catalog tabs.
- **Unsloth published minimums:** 11B — QLoRA 4-bit **7.5 GB**, LoRA 16-bit **29 GB**. (12B is not listed; interpolating between 11B and 14B gives roughly 8 GB QLoRA / 31 GB LoRA, **Estimate**.) Source: https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
- **Estimate for 12.14B model, QLoRA 4-bit:** 4-bit weights ≈ 12.143B × 0.55 bytes ≈ 6.7 GB; adapters + optimizer ≈ 0.1–0.4 GB; activations at 2k–4k with gradient checkpointing ≈ 1–2 GB; overhead ≈ 0.5–1 GB → **≈ 8.5–10.5 GB**. Fits 12 GB only with batch size 1, short sequences (1k–2k) and gradient checkpointing; at 4k it is tight and may OOM on Windows.
- **bf16 LoRA (16-bit base):** weights alone 24.3 GB → **does not fit** 12 GB (Unsloth minimum 29 GB for 11B).

## 11. Fit with Bubba (Ultra Hybrid target)

| Speciality | Score | Why |
|---|---|---|
| Memory | No | 4k context only |
| Coding | Partial | Card gives no code benchmarks; 2024 12B model, GSM8K 57.7 only |
| Agentic workflow | No | 4k context, no agent training |
| Sub-agents | Partial | Could be a general chat helper, but 7.37 GB weights + 29–35 tok/s is too heavy for a sidecar on 12 GB |
| Reasoning | No | No thinking mode; MMLU 61.1, GSM8K 57.7 (2024 level) |
| Tool usage | Partial | Function-calling example in prompt only; no benchmark |

**Sidecar fit:**
- **Memory system:** Weak; 4k context.
- **J-Space:** No thinking mode.
- **Graph RAG:** Weak; English-only, 4k cap, licence blocks production use.
- **256k context:** No. Needs 53.7 GB KV FP16 and was never trained.

**Role recommendation:** Not for BubbaAI. It fails the 50 tok/s target, has only 4k context, and the non-commercial licence blocks any commercial product. Keep only as a research comparison.

## 12. Sources

1. https://huggingface.co/stabilityai/stablelm-2-12b-chat
2. https://huggingface.co/stabilityai/stablelm-2-12b-chat/blob/main/LICENSE
3. https://huggingface.co/stabilityai/stablelm-2-12b-chat/raw/main/config.json
4. https://huggingface.co/stabilityai/stablelm-2-12b-chat/raw/main/tokenizer_config.json
5. https://huggingface.co/api/models/stabilityai/stablelm-2-12b-chat
6. https://huggingface.co/stabilityai/stablelm-2-12b-chat-GGUF
7. https://huggingface.co/api/models/stabilityai/stablelm-2-12b-chat-GGUF/tree/main
8. https://arxiv.org/abs/2402.17834
9. https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements

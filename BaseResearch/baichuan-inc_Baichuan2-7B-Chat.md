# Baichuan2-7B-Chat — Batch 5 research report

**Quick verdict for the RTX 3060 12 GB:** Fits at Q4_K_M (4.61 GB) but has old, heavy MHA attention: KV cache is 512 KiB per token, so 4k context alone costs 2.15 GB. About 35–43 tok/s at 4k (**Estimate**). The **Baichuan2 Community Licence** needs an email application for commercial use and sets conditions. 2023 model: 4k context, no tool calling, weak coding/math. Legacy Chinese chat model only; not for the Ultra Hybrid base.

## 1. Identity and licence

| Item | Value |
|---|---|
| HF repo id | `baichuan-inc/Baichuan2-7B-Chat` |
| Author / org | Baichuan Intelligence Inc. (baichuan-inc / 百川智能) |
| Release date | September 2023; HF repo created 29 August 2023 (HF API); technical report arXiv:2309.10305 |
| Licence | **Baichuan2 Community License** (`license_name: baichuan2-community-license`; card says use requires Apache-2.0 **and** the "Community License for Baichuan2 Model" PDF) |
| Licence link | https://huggingface.co/baichuan-inc/Baichuan2-7B-Chat/blob/main/Community%20License%20for%20Baichuan2%20Model.pdf ; GitHub licence: https://github.com/baichuan-inc/Baichuan2/blob/main/LICENSE |
| Related repos | `baichuan-inc/Baichuan2-7B-Base`, `baichuan-inc/Baichuan2-7B-Chat-4bits`, `baichuan-inc/Baichuan2-13B-Chat`, intermediate checkpoints; community GGUF: `mradermacher/Baichuan2-7B-Chat-GGUF`, `shaowenchen/baichuan2-7b-chat-gguf`, `CHE-72/Baichuan2-7B-Chat-*-GGUF` |

**Rename:** Apache-2.0 allows modified works and renaming; however the Baichuan2 Community License adds terms in a PDF that was not read here. No explicit rename ban appears on the model card. Treat rename as allowed for academic/non-commercial use with attribution; for commercial use, confirm with Baichuan's licence text and approval email.

**Redistribute:** Academic research use is "fully open" per the card. Quantized/derivative redistribution is common on HF (many GGUF repos), but the licence PDF may impose notice conditions; keep the licence and attribution.

**Commercial use:** Requires an **application by email** to `opensource@baichuan-inc.com` for free commercial permission. The card's conditions: (1) the entity's daily active users (DAU) are under 1 million; (2) the entity is not a software service provider or cloud service provider; (3) no re-sublicensing to third parties without Baichuan's permission. After approval, Baichuan grants a non-exclusive, worldwide, non-transferable, non-sublicensable, revocable commercial copyright licence. The card also asks users not to use it for internet services without proper safety review and filing (China-specific).

**Lineage:** From-scratch Baichuan2 model trained on 2.6 trillion tokens (Base and Chat versions for 7B and 13B).

## 2. Architecture

Source: `config.json` (https://huggingface.co/baichuan-inc/Baichuan2-7B-Chat/raw/main/config.json) and GitHub technical report.

| Field | Value |
|---|---|
| Parameters | **~7.0B total, dense** (card says 7B; README lists bf16 memory 14.0 GB → ~7B weights at 2 bytes; exact safetensors count not available because the repo stores `pytorch_model.bin`, not safetensors) |
| Architecture class | `BaichuanForCausalLM` (custom remote code: `trust_remote_code=True`) |
| Layers | 32 |
| Hidden size | 4096 |
| Attention | **MHA: 32 query heads, 32 KV heads** (no GQA), head_dim 128; full attention, no sliding window; ALiBi was in Baichuan1/2-Base, the Chat config carries no RoPE fields (custom code) |
| MLP | SwiGLU, intermediate size 11008, no bias |
| MoE | No |
| MTP | No |
| Hybrid / Mamba / GDN / linear attention | No, plain Transformer |
| Context | **4,096 tokens** (`max_position_embeddings` 4096, `model_max_length` 4096) |
| Vocab size | 125,696 |
| Tokenizer | `BaichuanTokenizer` (SentencePiece, custom `tokenization_baichuan.py`; `tokenizer.model` in repo) |
| Embeddings | Untied (`tie_word_embeddings: false`) |

## 3. Benchmarks (with links)

The lab publishes **Base-model** 5-shot benchmark tables in the GitHub README and only a small **Chat** table (C-Eval/MMLU/CMMLU from the quantization comparison). Numbers are vendor self-reported.

| Category | Benchmark | Baichuan2-7B-Base | Baichuan2-7B-Chat (where published) |
|---|---|---|---|
| General (Chinese) | C-Eval (5-shot) | 54.00 | 54.35 (val, 5-shot) |
| General | MMLU (5-shot) | 54.16 | 52.93 (5-shot) |
| General (Chinese) | CMMLU (5-shot) | 57.07 | 54.99 (5-shot) |
| Chinese exam | Gaokao (5-shot) | 47.47 | Not published |
| Chinese exam | AGIEval (5-shot) | 42.73 | Not published |
| Reasoning | BBH (3-shot) | 41.56 | Not published |
| Math | GSM8K (4-shot) | 24.49 | Not published |
| Math | MATH (4-shot) | 5.58 | Not published |
| Coding | HumanEval (0-shot) | 18.29 | Not published |
| Coding | MBPP (3-shot) | 24.20 | Not published |
| Translation | Flores-101 7-pair average (8-shot) | 13.25 | Not published |
| Multi-choice 4-bit | C-Eval / MMLU / CMMLU (Chat 4bits) | — | 53.04 / 51.72 / 52.84 |

| Category not published | Status |
|---|---|
| Tool calling | **Not published**; no tool training claimed |
| Agentic workflow / SWE-bench | **Not published** |
| Long context (RULER etc.) | **Not published** (4k only) |
| Modern reasoning (GPQA, AIME) | **Not published** |

Source: https://github.com/baichuan-inc/Baichuan2/blob/main/README_EN.md and https://huggingface.co/baichuan-inc/Baichuan2-7B-Chat

## 4. Download size

| Format | Size | Repo / source |
|---|---|---|
| BF16 | **14.0 GB** (README memory table for Baichuan2-7B bf16/fp16) | GitHub README |
| Q4_K_M GGUF | **4.61 GB** (4,613,837,248 bytes) | `mradermacher/Baichuan2-7B-Chat-GGUF/Baichuan2-7B-Chat.Q4_K_M.gguf` (third party) |
| Q4_K_S GGUF | 4.39 GB | same repo |
| Q5_K_M GGUF | 5.36 GB | same repo |
| Q6_K GGUF | 6.16 GB | same repo |
| Q8_0 GGUF | 7.98 GB | same repo |
| IQ4_XS GGUF | 4.17 GB | same repo |
| Q2_K GGUF | 2.98 GB | same repo |
| f16 GGUF | 15.02 GB | same repo |

No official GGUF from baichuan-inc; the org ships a 4-bit (NF4, bitsandbytes) HF repo `baichuan-inc/Baichuan2-7B-Chat-4bits` (5.1 GB GPU memory per README). Source: https://huggingface.co/api/models/mradermacher/Baichuan2-7B-Chat-GGUF/tree/main

## 5. KV cache and VRAM math

Formula (FP16 KV, full attention): `bytes/token = 4 × n_kv_heads × head_dim × n_layers`.
Baichuan2-7B has full MHA (32 KV heads): `4 × 32 × 128 = 16,384 bytes/token/layer × 32 layers = 524,288 bytes/token = 512 KiB/token = 0.524288 MB/token`.

| Context | KV cache FP16 (GB, decimal) | Notes |
|---|---|---|
| 4k | **2.147 GB** (2 GiB) | model's max |
| 8k (forced) | 4.29 GB | not trained |
| 32k | N/A (17.2 GB if forced) | not trained |
| 128k | N/A (68.7 GB if forced) | not trained |
| 256k | N/A (137 GB if forced) | not trained |

**Total VRAM with Q4_K_M weights** (assume ~0.7 GB CUDA/llama.cpp/display overhead; usable budget about 11.0 GB):

| Context | Weights | KV | Overhead | Total (**Estimate**) | Fits? |
|---|---|---|---|---|---|
| 4k | 4.61 GB | 2.15 GB | 0.7 GB | **7.5 GB** | **Fits fully** |

You can shrink the 2.15 GB KV with Q8_0 KV (about half) or quantized KV in llama.cpp, but quality loss at Q4 KV is larger on old MHA models. Context cannot exceed 4k without degradation.

## 6. Speed estimates on the RTX 3060 12 GB (all **Estimate**)

Inputs: RTX 3060 12 GB bandwidth 360 GB/s; efficiency 0.65–0.80 → **234–288 GB/s effective**. FP16 tensor peak about 51 TFLOPS; effective 20–35% for Q4 dequant + GEMM → **10.2–17.9 TFLOPS**.

**Decode (output tok/s):** `tok/s ≈ effective bandwidth ÷ (Q4 weights + KV bytes read per token)`.

| Context | Bytes read per token | Formula (low–high) | Estimate |
|---|---|---|---|
| 4k | 4.614 GB + 2.147 GB = 6.761 GB | 234 ÷ 6.761 = 34.6; 288 ÷ 6.761 = 42.6 | **35–43 tok/s** |

The KV cache is nearly half the bytes read at 4k because of MHA, so decode is slower than newer 7–9B GQA models.

**Prompt read (tok/s):** `tok/s ≈ (effective TFLOPS × 1e12) ÷ (2 × active params)`.
Use ~7.0B params: `2 × 7.0e9 = 14.0 GFLOP/token`. Low: 10.2e12 ÷ 14.0e9 = 729; high: 17.9e12 ÷ 14.0e9 = 1,275. → **~730–1,270 tok/s** at short prompts. Attention cost at 4k is larger than on GQA models; not measured.

These are estimates from the bandwidth/FLOP model, not measurements on this PC.

## 7. What Bubba can edit (and how easy)

| Edit | Possible? | Ease | Reason |
|---|---|---|---|
| Weights | QLoRA/LoRA fine-tune | Medium | Needs `trust_remote_code` and an older-compatible training stack |
| Experts | Not applicable | N/A | Dense model |
| Layers | Prune/add layers | Hard | Custom code; retraining needed |
| Attention | Convert MHA to GQA / add sliding window | Hard | Needs major retraining; KV layout is MHA |
| KV cache layout | Quantize KV (Q8_0, Q4_0) in llama.cpp | Easy–Medium | Biggest win available: halves the 2.15 GB at 4k; FP8 not usable on Ampere |
| Tokenizer | Extend/replace vocab | Hard | 125,696 SentencePiece vocab; custom tokenizer class; resize + retrain |
| Embeddings | Add tokens, train rows | Medium | Untied embeddings; custom code must be patched |
| Context extension | RoPE/ALiBi scaling + long-context tuning | Hard | 4k training only; ALiBi/RoPE setup is custom code |
| Architecture changes | Mamba/MoE/sliding window | Very hard | New pretraining, not practical on 12 GB |
| Full retraining | bf16 full fine-tune | Not feasible on 12 GB | 14 GB weights alone exceed the card |
| Partial retraining | QLoRA/LoRA | Medium | Fits 12 GB; see section 10 |

## 8. What it already has

- **MoE:** No (dense).
- **Hybrid attention:** No, MHA in all 32 layers.
- **MTP:** No.
- **Reasoning mode:** No.
- **Tool calling:** No. No function-calling format or benchmark.
- **Vision / audio:** No, text-only.
- **Long context:** 4k only.
- **Chat template:** No standard `chat_template` in `tokenizer_config.json`. Chat is handled by the custom `model.chat(tokenizer, messages)` method and `generation_config.json` (`trust_remote_code=True`). `eos_token = </s>`, `unk/pad = <unk>`, `bos = 1`. Languages: English and Chinese per card metadata.

## 9. What cannot be added / limits

- **Architecture limits:** Classic MHA Transformer with 32 layers; no MoE, Mamba, sliding window or MTP. The 32 KV heads make long context expensive in memory (512 KiB/token FP16).
- **Context training limit:** 4,096 tokens. Longer context needs new training and RoPE/ALiBi changes in the remote code.
- **Skills never trained:** Tool calling, agentic coding, long context, vision, reasoning mode. Base scores are 2023-level: MATH 5.58, HumanEval 18.29, GSM8K 24.49. Chinese knowledge (C-Eval 54.00, CMMLU 57.07) is the main strength.
- **Licence limits:** Academic use open; commercial use needs emailed approval and the DAU/cloud-provider conditions; no re-sublicensing. Keep the licence PDF notice and attribution. Read the licence PDF before any release plan.
- **llama.cpp / transformers / Unsloth gaps:**
  - llama.cpp: Baichuan (7B/13B) is a supported llama.cpp architecture; many community GGUF builds exist (mradermacher, shaowenchen, CHE-72).
  - transformers: needs `trust_remote_code=True`; the custom `modeling_baichuan.py` may break with newer transformers versions. Test before relying on it.
  - Unsloth: Baichuan2 is **not listed** in Unsloth's model catalog; support not confirmed. QLoRA would use PEFT + TRL + bitsandbytes with custom code.

## 10. Fine-tune support on the card (Unsloth / QLoRA / LoRA)

- **Unsloth:** Not confirmed. Baichuan2 does not appear in Unsloth's model catalog (DeepSeek, Llama, Gemma, Qwen, Mistral, Phi, Yi tabs).
- **Card numbers:** Baichuan2-7B memory: bf16/fp16 14.0 GB, 8-bit 8.0 GB, **4-bit 5.1 GB** (NF4, bitsandbytes; GitHub README table).
- **Unsloth published minimums:** 7B — QLoRA 4-bit **5 GB**, LoRA 16-bit **19 GB**. (Absolute minimums; some models need more.) Source: https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
- **Estimate for 7B, QLoRA 4-bit:** 4-bit weights ≈ 3.5–4.2 GB; adapters + optimizer ≈ 0.1–0.3 GB; activations at 2k–4k with gradient checkpointing ≈ 1–2 GB; overhead ≈ 0.5–1 GB → **≈ 5.5–7.5 GB**. Fits 12 GB.
- **bf16 LoRA (16-bit base):** weights alone 14.0 GB → **does not fit** 12 GB (Unsloth minimum 19 GB for 7B).

## 11. Fit with Bubba (Ultra Hybrid target)

| Speciality | Score | Why |
|---|---|---|
| Memory | No | 4k context; no long-context training |
| Coding | No | HumanEval 18.29, MBPP 24.20 (base, 2023) — far below 2026 models |
| Agentic workflow | No | No tools, 4k context |
| Sub-agents | Partial | Small Q4 file, but heavy KV and weak instruction/tool skills |
| Reasoning | No | GSM8K 24.49, MATH 5.58 |
| Tool usage | No | Never trained for tools |

**Sidecar fit:**
- **Memory system:** Weak; 4k context and Chinese-only strength.
- **J-Space:** No thinking mode.
- **Graph RAG:** Weak; 4k context, 2.15 GB KV at 4k eats VRAM that a sidecar should save for the main model.
- **256k context:** No. Would need 137 GB KV at FP16 and was never trained past 4k.

**Role recommendation:** Legacy Chinese chat fallback only. Do not build BubbaAI on Baichuan2-7B-Chat; the licence paperwork, old architecture and weak skills all work against it.

## 12. Sources

1. https://huggingface.co/baichuan-inc/Baichuan2-7B-Chat
2. https://huggingface.co/baichuan-inc/Baichuan2-7B-Chat/raw/main/config.json
3. https://huggingface.co/baichuan-inc/Baichuan2-7B-Chat/raw/main/tokenizer_config.json
4. https://huggingface.co/baichuan-inc/Baichuan2-7B-Chat/raw/main/README.md
5. https://huggingface.co/api/models/baichuan-inc/Baichuan2-7B-Chat
6. https://raw.githubusercontent.com/baichuan-inc/Baichuan2/main/README_EN.md
7. https://huggingface.co/api/models/mradermacher/Baichuan2-7B-Chat-GGUF/tree/main
8. https://arxiv.org/abs/2309.10305
9. https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
10. https://huggingface.co/baichuan-inc/Baichuan2-7B-Chat/blob/main/Community%20License%20for%20Baichuan2%20Model.pdf

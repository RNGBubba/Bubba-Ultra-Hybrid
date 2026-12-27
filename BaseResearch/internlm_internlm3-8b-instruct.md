# InternLM3-8B-Instruct — Batch 5 research report

**Quick verdict for the RTX 3060 12 GB:** Fits fully at Q4_K_M (5.36 GB) with room for its full 32k context. About 42–52 tok/s decode at 4k (**Estimate**). Clean Apache-2.0 licence: rename, modify, quantize and redistribute are allowed with notice. Dated (Jan 2025): no native tool-calling API, no vision, config max is 32k (not 256k). Good as a cheap bilingual reasoning/memory sidecar. Not strong enough to be the main Ultra Hybrid model.

## 1. Identity and licence

| Item | Value |
|---|---|
| HF repo id | `internlm/internlm3-8b-instruct` |
| Author / org | Shanghai AI Laboratory (InternLM / Shanghai_AI_Laboratory) |
| Release date | 15 January 2025 (InternLM GitHub model zoo); HF repo created 13 January 2025 (HF API) |
| Licence | **Apache-2.0** (`license: apache-2.0` on the card and in the HF API) |
| Licence link | https://huggingface.co/internlm/internlm3-8b-instruct (card section "Open Source License"); LICENSE.txt in the repo |
| Related repos | `internlm/internlm3-8b-instruct-gguf` (official GGUF), `internlm/internlm3-8b-instruct-awq`, `-gptq-int4`, `-smoothquant-int8` |

**Rename:** Allowed. Apache-2.0 permits derivative works and redistribution under a new name, as long as you keep the licence, copyright notices and NOTICE-style attribution and do not use the licensor's trademarks. (Standard Apache-2.0 terms; no extra restriction on the card.)

**Redistribute:** Allowed, including modified and quantized versions, under Apache-2.0 terms. Keep the licence text and state changes.

**Commercial use:** Allowed under Apache-2.0. No revenue cap or user cap on the card.

**Lineage:** New from-scratch 8B instruction model trained on about 4 trillion tokens; not a fine-tune of Llama. Transformers notes the architecture is the same as Llama with different bias naming (`attention_bias`, `mlp_bias`) and requires `trust_remote_code=True` for the custom code files.

**Family note (2026):** No newer small from-scratch InternLM model was found. In 2026 the InternLM org mostly publishes models built on other bases, such as `internlm/Sage-Decision-1.5-9B` (a fine-tune of `Qwen/Qwen3.5-9B`, 15 Dec 2026, Apache-2.0) and `internlm/Intern-Decision-4B` (a fine-tune of `Qwen/Qwen3.5-4B`, Apache-2.0). InternLM3-8B-Instruct is still the newest small InternLM base model found.

## 2. Architecture

Source: `config.json` (https://huggingface.co/internlm/internlm3-8b-instruct/raw/main/config.json) and HF API safetensors metadata.

| Field | Value |
|---|---|
| Parameters | **8,804,241,408 total, dense** (HF safetensors metadata `BF16: 8804241408`) |
| Architecture class | `InternLM3ForCausalLM` (Llama-style decoder, custom code) |
| Layers | 48 |
| Hidden size | 4096 |
| Attention | GQA, 32 query heads, **2 KV heads**, head_dim 128; no sliding window; full attention in every layer |
| MLP | SwiGLU, intermediate size 10240, no bias |
| MoE | No |
| MTP (multi-token prediction) | No |
| Hybrid / Mamba / GDN / linear attention | No, plain Transformer |
| Context | Config `max_position_embeddings` = **32,768**; `rope_scaling` dynamic, factor 6.0; `rope_theta` = 50,000,000 |
| Vocab size | 128,512 |
| Tokenizer | `InternLM3Tokenizer` (custom sentencepiece-based tokenizer; tokenizer.model is in the repo) |
| Embeddings | Untied (`tie_word_embeddings: false`) |
| Special tokens | `<\|im_start\|>`, `<\|im_end\|>`, `<\|action_start\|>`, `<\|action_end\|>`, `<\|plugin\|>`, `<\|interpreter\|>`, plus `<planning>`, `<recollection>`-style tags: `<restate>`, `<planning>`, `<recollect>`, `<execution>`, `<review>`, `<summarize>`, `<retry>`, `<conclude>` (from `tokenizer_config.json`) |

Notes:
- InternLM3 is designed for 32k context in the config. The model card also lists a **RULER (4–128K Average) score of 87.9**, which suggests the lab tested up to 128k, but the config max is 32,768. Do not assume 128k works on this card without testing; 32k is the safe, config-backed limit.
- The extra `<\|action_start\|>`, `<\|plugin\|>`, `<\|interpreter\|>` tokens show the tokenizer has hooks for plugin/agent formats, even though the card publishes no tool-calling benchmark or tool API.

## 3. Benchmarks (with links)

All scores below are **vendor self-reported** via OpenCompass, from the HF model card (also copied on the InternLM GitHub). `*` = evaluated with deep thinking mode.

| Category | Benchmark | InternLM3-8B-Instruct | Qwen2.5-7B-Instruct | Llama3.1-8B-Instruct | GPT-4o-mini (closed) |
|---|---|---|---|---|---|
| General | CMMLU (0-shot) | **83.1** | 75.8 | 53.9 | 66.0 |
| General | MMLU (0-shot) | 76.6 | **76.8** | 71.8 | 82.7 |
| General | MMLU-Pro (0-shot) | **57.6** | 56.2 | 48.1 | 64.1 |
| Reasoning | GPQA-Diamond (0-shot) | **37.4** | 33.3 | 24.2 | 42.9 |
| Reasoning | DROP (0-shot) | **83.1** | 80.4 | 81.6 | 85.2 |
| Reasoning | HellaSwag (10-shot) | **91.2** | 85.3 | 76.7 | 89.5 |
| Reasoning | KOR-Bench (0-shot) | **56.4** | 44.6 | 47.7 | 58.2 |
| Math | MATH-500 (0-shot) | **83.0\*** | 72.4 | 48.4 | 74.0 |
| Math | AIME2024 (0-shot) | **20.0\*** | 16.7 | 6.7 | 13.3 |
| Coding | HumanEval (Pass@1) | 82.3 | **85.4** | 72.0 | 86.6 |
| Coding | LiveCodeBench (2407–2409 Pass@1) | **17.8** | 16.8 | 12.9 | 21.8 |
| Instruction | IFEval (Prompt-Strict) | **79.3** | 71.7 | 75.2 | 79.7 |
| Long context | RULER (4–128K Average) | 87.9 | 81.4 | **88.5** | 90.7 |
| Chat | AlpacaEval 2.0 (LC WinRate) | **51.1** | 30.3 | 25.0 | 50.7 |
| Chat | WildBench (Raw Score) | **33.1** | 23.3 | 1.5 | 40.3 |
| Chat | MT-Bench-101 (1–10) | **8.59** | 8.49 | 8.37 | 8.87 |

| Category not published | Status |
|---|---|
| Tool calling (BFCL, TAU, etc.) | **Not published** on the card |
| Agentic workflow / SWE-bench / Terminal-Bench | **Not published** |
| Multimodal | Not applicable, text-only |

Source link: https://huggingface.co/internlm/internlm3-8b-instruct (Performance Evaluation section) and https://github.com/InternLM/InternLM

## 4. Download size

| Format | Size | Repo / source |
|---|---|---|
| BF16 | **17.61 GB** (8.804B × 2 bytes; official f16 GGUF is 17,612,430,528 bytes = 17.61 GB) | HF API + `internlm/internlm3-8b-instruct-gguf` |
| Q4_K_M GGUF | **5.36 GB** (5,358,623,936 bytes) | `internlm/internlm3-8b-instruct-gguf/internlm3-8b-instruct-q4_k_m.gguf` (official) |
| Q8_0 GGUF | 9.36 GB | same repo |
| Q6_K GGUF | 7.23 GB | same repo |
| Q5_K_M GGUF | 6.26 GB | same repo |
| Q4_0 GGUF | 5.09 GB | same repo |
| Q3_K_M GGUF | 4.39 GB | same repo |
| Q2_K GGUF | 3.45 GB | same repo |

The organisation publishes an official GGUF repo (llama.cpp format), so no third-party converter is needed. Source: https://huggingface.co/api/models/internlm/internlm3-8b-instruct-gguf/tree/main

## 5. KV cache and VRAM math

Formula (FP16 KV, full attention):
`bytes per token = 2 (K and V) × n_kv_heads × head_dim × 2 bytes = 4 × n_kv_heads × head_dim` per layer, times number of layers.

InternLM3: `4 × 2 × 128 = 1,024 bytes/token/layer × 48 layers = 49,152 bytes/token = 48 KiB/token = 0.049152 MB/token`.

| Context | KV cache FP16 (GB, decimal) | Notes |
|---|---|---|
| 4k | **0.201 GB** (0.1875 GiB) | 49,152 × 4,096 bytes |
| 32k | **1.61 GB** (1.5 GiB) | model's config max |
| 128k | N/A (6.44 GB if forced) | above config max |
| 256k | N/A (12.9 GB if forced) | above config max |

KV dtype notes: FP8 KV halves this, but the RTX 3060 is Ampere and has no FP8 support; Q8_0 KV in llama.cpp is roughly half of FP16 and is the practical way to save cache.

**Total VRAM with Q4_K_M weights** (assume ~0.7 GB CUDA/llama.cpp/display overhead; usable budget about 11.0 GB on a 12 GB card):

| Context | Weights | KV | Overhead | Total (**Estimate**) | Fits? |
|---|---|---|---|---|---|
| 4k | 5.36 GB | 0.20 GB | 0.7 GB | **6.3 GB** | **Fits fully** |
| 32k | 5.36 GB | 1.61 GB | 0.7 GB | **7.7 GB** | **Fits fully** |

At 128k even F16 KV would need ~12.5 GB total, which does not fit 11 GB usable.

## 6. Speed estimates on the RTX 3060 12 GB (all **Estimate**)

Inputs: RTX 3060 12 GB memory bandwidth 360 GB/s; efficiency 0.65–0.80 → **234–288 GB/s effective**. Tensor FP16 peak about 51 TFLOPS; effective 20–35% for Q4 dequant + GEMM → **10.2–17.9 TFLOPS**.

**Decode (output tok/s):** `tok/s ≈ effective bandwidth ÷ bytes read per token`. Bytes read = Q4_K_M weights + KV read (the model attends to the whole cache each new token).

| Context | Bytes read per token | Formula (low–high) | Estimate |
|---|---|---|---|
| 4k | 5.359 GB + 0.201 GB = 5.560 GB | 234 ÷ 5.560 = 42.1; 288 ÷ 5.560 = 51.8 | **42–52 tok/s** |
| 32k | 5.359 GB + 1.610 GB = 6.969 GB | 234 ÷ 6.969 = 33.6; 288 ÷ 6.969 = 41.3 | **34–41 tok/s** |

Practical note: the high end assumes 80% bandwidth efficiency, which is optimistic at 4k once sampling and kernel overhead are added. Expect the lower half of each range on Windows.

**Prompt read (tok/s):** `tok/s ≈ (effective TFLOPS × 1e12) ÷ (2 × active params)`.
`2 × 8.804e9 = 17.61 GFLOP per token`. Low: 10.2e12 ÷ 17.61e9 = 579; high: 17.9e12 ÷ 17.61e9 = 1,015. → **~580–1,000 tok/s** for short prompts. Long prompts (32k) fall below this because full-attention cost grows with length; real 32k prefill is unverified here.

These are bandwidth/compute estimates, not measurements on this PC.

## 7. What Bubba can edit (and how easy)

| Edit | Possible? | Ease | Reason |
|---|---|---|---|
| Weights | Fine-tune via QLoRA/LoRA | Medium | Standard Transformer; works with PEFT/TRL |
| Experts | Not applicable | N/A | Dense model, no experts |
| Layers | Prune or add layers | Hard | Needs retraining and surgery on the custom code |
| Attention | Change heads/KV heads | Hard | GQA layout is baked into weights; retrain needed |
| KV cache layout | Quantize to Q8_0 KV, F16, Flash Attention flags in llama.cpp | Easy–Medium | No sliding window, so cache grows linearly; no built-in sparse attention |
| Tokenizer | Replace or extend vocab | Hard | Vocab change needs embedding resize plus retraining; tokenizer is custom InternLM3Tokenizer |
| Embeddings | Add tokens, train new rows | Medium | Standard resize + fine-tune; untied embeddings help |
| Context extension | RoPE scaling (YaRN/NTK), long-context fine-tune | Medium–Hard | Config already has dynamic rope factor 6 but max positions 32k; 256k would need new long-context training data |
| Architecture changes (Mamba, MoE, sliding window) | Rewrite architecture | Very hard | Needs new training from a checkpoint; not practical on 12 GB |
| Full retraining | bf16 full fine-tune | Not feasible on 12 GB | BF16 weights alone are 17.6 GB; optimizer states far beyond that |
| Partial retraining | QLoRA/LoRA on attention + MLP | Medium | See section 10; fits 12 GB |

## 8. What it already has

- **MoE:** No (dense).
- **Hybrid attention (Mamba/GDN/linear/sliding):** No, full GQA attention in all 48 layers.
- **MTP:** No.
- **Reasoning mode:** Partial. "Deep thinking mode" is triggered by a long system prompt (the card gives a mathematics thinking system prompt); there is no separate thinking token or model variant. MATH-500 83.0 and AIME2024 20.0 used this mode.
- **Tool calling:** Partial infrastructure only. Special tokens `<\|plugin\|>`, `<\|interpreter\|>`, `<\|action_start\|>`, `<\|action_end\|>` exist in the tokenizer, and KOR-Bench 56.4 is reported, but the card publishes no tool-calling format, no BFCL/TAU scores and no tool API. Treat tool calling as untrained/unsupported out of the box.
- **Vision / audio:** No, text-only.
- **Long context:** 32k per config; card reports RULER 4–128K average 87.9.
- **Chat template:** ChatML-like: `<|im_start|>role\ncontent<|im_end|>\n`, with BOS `<s>`; EOS is `</s>`, pad is `</s>`; the card uses `apply_chat_template` (tokenizer_config.json).

## 9. What cannot be added / limits

- **Architecture limits:** Plain decoder with 2 KV heads and 48 layers; no MoE, no Mamba/linear attention, no sliding window, no MTP. You cannot get sub-quadratic long-context cost without an architecture change.
- **Context training limit:** Config max is 32,768. The 128k RULER number on the card is not matched by the config; using 128k would need RoPE scaling and testing. 256k is far beyond training.
- **Skills never trained:** No published tool-calling or agentic coding training (no SWE-bench, Terminal-Bench, BFCL). No vision or audio. LiveCodeBench 17.8 and AIME2024 20.0 show math/coding reasoning is 2025-small-model level, well behind 2026 models.
- **Licence limits:** Apache-2.0 is permissive. You must keep copyright/licence notices and state modifications; no trademark rights. Rename and commercial use are allowed.
- **llama.cpp / transformers / Unsloth gaps:**
  - llama.cpp: official GGUF repo exists and the card lists Ollama and LMDeploy support. The custom `InternLM3ForCausalLM` needs `trust_remote_code=True` in transformers older than native support; transformers docs now document `InternLM3ForCausalLM`.
  - Unsloth: InternLM3 is **not listed** in Unsloth's model catalog (catalog tabs cover DeepSeek, Llama, Gemma, Qwen, Mistral, Phi and others); Unsloth support is not confirmed. Use PEFT + TRL + bitsandbytes with the model's custom code. Modern Unsloth/BitsAndBytes versions may need patching for the custom architecture. Not tested here.

## 10. Fine-tune support on the card (Unsloth / QLoRA / LoRA)

- **Unsloth:** Not confirmed. InternLM3 is absent from the Unsloth model catalog. Do not count on Unsloth's speedups.
- **Sourced memory figure:** The InternLM3 card says: "InternLM3 8B in 4bit will cost nearly **8 GB GPU memory**" (bitsandbytes load_in_4bit, inference load).
- **Unsloth published minimums** (for comparable sizes; Unsloth calls them absolute minimums and says some models need more): 8B model — QLoRA 4-bit **6 GB**, LoRA 16-bit **22 GB**; 9B — QLoRA **6.5 GB**, LoRA 16-bit **24 GB**. Source: https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
- **Estimate for this 8.8B model, QLoRA 4-bit:** 4-bit base weights ≈ 8.8B × 0.55 bytes ≈ 4.8 GB; LoRA adapters + AdamW states ≈ 0.1–0.3 GB; activations with gradient checkpointing at 2k–4k ≈ 1–2 GB; CUDA overhead ≈ 0.5–1 GB. Total **≈ 6.5–8.5 GB**. Fits 12 GB at 2k–4k sequence length with batch size 1 and gradient accumulation.
- **bf16 LoRA (16-bit base):** BF16 weights alone are 17.6 GB, above 11 GB usable. **Does not fit** the 12 GB card (Unsloth's 16-bit minimum for this size is 22–24 GB). Use QLoRA or smaller models.

## 11. Fit with Bubba (Ultra Hybrid target)

| Speciality | Score | Why |
|---|---|---|
| Memory | Partial | 32k context and bilingual (CMMLU 83.1) help; no native long-term memory system, and 256k not supported |
| Coding | Partial | HumanEval 82.3 is decent for 2024–2025, but LiveCodeBench 17.8 is weak for agentic coding |
| Agentic workflow | Partial | Special action tokens exist, but no published agentic/SWE scores and no tool API |
| Sub-agents | Partial | Cheap enough (5.36 GB Q4) to run alongside a main model, only if KV is kept small; 12 GB cannot hold two 8B models with long context at once |
| Reasoning | Yes (for its size) | GPQA-Diamond 37.4, MATH-500 83.0*, deep-thinking prompt mode; below 2026 models |
| Tool usage | No (untested/unpublished) | Tokens exist, but no trained tool-calling format or benchmark |

**Sidecar fit:**
- **Memory system:** OK as a lightweight summarizer/extractor at 32k, not as the 256k store.
- **J-Space (scratch/reasoning space):** Moderate. Deep-thinking mode works through a system prompt; no built-in think tag.
- **Graph RAG:** Moderate. 32k context and good Chinese/English knowledge; no vision.
- **256k context:** No. Max config is 32k; forcing 256k needs 12.9 GB KV alone (FP16), which exceeds the whole card.

**Role recommendation:** Cheap sidecar or fallback chat model. Not suitable as the main Ultra Hybrid base because it lacks 256k context, tool calling and modern coding/agent scores.

## 12. Sources

1. https://huggingface.co/internlm/internlm3-8b-instruct
2. https://huggingface.co/internlm/internlm3-8b-instruct/raw/main/config.json
3. https://huggingface.co/internlm/internlm3-8b-instruct/raw/main/tokenizer_config.json
4. https://huggingface.co/api/models/internlm/internlm3-8b-instruct
5. https://huggingface.co/internlm/internlm3-8b-instruct-gguf
6. https://huggingface.co/api/models/internlm/internlm3-8b-instruct-gguf/tree/main
7. https://github.com/InternLM/InternLM
8. https://huggingface.co/docs/transformers/main/en/model_doc/internlm3
9. https://whatmodel.sh/model/internlm3-8b-instruct
10. https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
11. https://huggingface.co/api/models?author=internlm&sort=lastModified&direction=-1&limit=30

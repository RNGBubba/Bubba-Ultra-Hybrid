# Yi-1.5-9B-Chat — Batch 5 research report

**Quick verdict for the RTX 3060 12 GB:** Fits fully at Q4_K_M (5.33 GB) and is fast (about 41–50 tok/s at 4k, **Estimate**). Apache-2.0 with an attribution request, so rename and redistribution are allowed with notice. But it is a 2024 model with **4k context**, no tool-calling training, no reasoning mode and no vision. Useful only as a cheap general/Chinese sidecar; not a base for the Ultra Hybrid 256k goal.

## 1. Identity and licence

| Item | Value |
|---|---|
| HF repo id | `01-ai/Yi-1.5-9B-Chat` |
| Author / org | 01.AI (01-ai) |
| Release date | 13 May 2024 (official Yi-1.5 GitHub news); HF repo created 10 May 2024 (HF API) |
| Licence | **Apache-2.0** (`license: apache-2.0` in the card and API) |
| Licence link | https://github.com/01-ai/Yi/blob/main/LICENSE ; https://huggingface.co/01-ai/Yi-1.5-9B-Chat |
| Related repos | `01-ai/Yi-1.5-9B-Chat-16K` (16k context variant), `01-ai/Yi-1.5-6B-Chat`, `01-ai/Yi-1.5-34B-Chat`, base models `01-ai/Yi-1.5-9B` / `-9B-32K`; community GGUF: `bartowski/Yi-1.5-9B-Chat-GGUF`, `lmstudio-community/Yi-1.5-9B-Chat-GGUF`, `mradermacher/Yi-1.5-9B-Chat-i1-GGUF` |

**Rename:** Allowed under Apache-2.0. The GitHub README adds an attribution request: "If you create derivative works based on this model, please include the following attribution in your derivative works: `This work is a derivative of [The Yi-1.5 Series Model You Base On] by 01.AI, used under the Apache 2.0 License.`" The repo also ships a NOTICE file; keep it and keep the Apache-2.0 licence text.

**Redistribute:** Allowed, including modified and quantized versions, with the attribution and licence notices.

**Commercial use:** Allowed under Apache-2.0; no revenue or user cap.

**Lineage:** Yi-1.5 is Yi continuously pre-trained on 500B extra high-quality tokens plus fine-tuning on 3M diverse samples (total pre-train 3.6T tokens per the card table).

## 2. Architecture

Source: `config.json` (https://huggingface.co/01-ai/Yi-1.5-9B-Chat/raw/main/config.json) and HF API safetensors metadata.

| Field | Value |
|---|---|
| Parameters | **8,829,407,232 total, dense** (HF safetensors metadata) |
| Architecture class | `LlamaForCausalLM` (standard Llama decoder, no custom code needed) |
| Layers | 48 |
| Hidden size | 4096 |
| Attention | GQA, 32 query heads, **4 KV heads**, head_dim 128; full attention, no sliding window |
| MLP | SwiGLU, intermediate size 11008, no bias |
| MoE | No |
| MTP | No |
| Hybrid / Mamba / GDN / linear attention | No, plain Transformer |
| Context | **4,096 tokens** for this repo (`max_position_embeddings` 4096, `model_max_length` 4096); a separate `Yi-1.5-9B-Chat-16K` repo covers 16k; base `Yi-1.5-9B-32K` exists. The card lists Yi-1.5 context options as 4K, 16K, 32K |
| Vocab size | 64,000 |
| Tokenizer | `LlamaTokenizer` (SentencePiece; `tokenizer.model` and `tokenizer.json` in repo) |
| Embeddings | Untied (`tie_word_embeddings: false`) |
| RoPE | `rope_theta` 5,000,000; no rope_scaling in this repo |

## 3. Benchmarks (with links)

Official Yi-1.5 model card publishes benchmark charts as images only (no text table). Third-party independent results are below.

| Category | Benchmark (independent source) | Score |
|---|---|---|
| General | MMLU-Redux (ZeroEval, 2,778 questions) | 65.0% |
| Math | GSM8K (ZeroEval, zero-shot) | 76.4% |
| Math | MATH Level 5 (ZeroEval, 721 problems) | 20.0% |
| Coding | BigCodeBench (Complete) | 42.2% |
| Coding | BigCodeBench (Instruct) | 34.3% |
| Coding | CRUXEval (ZeroEval, 800 problems) | 44.8% |
| Chat | WildBench v2 (WB-Score, task macro) | 38.67 |

Second independent summary (BenchmarkList, Open LLM Leaderboard v2): average 29.5%, IFEval 60.5%, BBH 37.0%, MATH Lvl 5 22.6%, GPQA 11.3%, MuSR 12.8%, MMLU-PRO 33.1%. (The archived Open LLM Leaderboard v2 results dataset gives IFEval prompt-level strict 55.1% / loose 59.7%, GPQA main 34.2% in one run; treat single-run numbers as noisy.)

| Category not published | Status |
|---|---|
| Tool calling (BFCL, TAU) | **Not published**; no tool-calling training claimed on the card |
| Agentic workflow / SWE-bench / Terminal-Bench | **Not published** |
| Reasoning (AIME/GPQA) | Only third-party GPQA 11.3% (Open LLM Leaderboard v2); no thinking mode |
| Long context (RULER, etc.) | **Not published** for this 4k repo |

Sources: https://whatmodel.sh/model/yi-1-5-9b-chat ; https://benchmarklist.com/models/01-ai-yi-1.5-9b-chat ; https://huggingface.co/datasets/open-llm-leaderboard/01-ai__Yi-1.5-9B-Chat-details ; https://huggingface.co/01-ai/Yi-1.5-9B-Chat

## 4. Download size

| Format | Size | Repo / source |
|---|---|---|
| BF16 | **17.66 GB** (8.829B × 2 bytes) | HF API safetensors metadata |
| Q4_K_M GGUF | **5.33 GB** (5,328,957,952 bytes) | `bartowski/Yi-1.5-9B-Chat-GGUF/Yi-1.5-9B-Chat-Q4_K_M.gguf` |
| Q4_K_S GGUF | 5.07 GB | same repo |
| Q5_K_M GGUF | 6.26 GB | same repo |
| Q6_K GGUF | 7.25 GB | same repo |
| Q8_0 GGUF | 9.38 GB | same repo |
| IQ4_XS GGUF | 4.79 GB | same repo |
| Q2_K GGUF | 3.35 GB | same repo |

The 01.AI org does **not** publish an official GGUF; bartowski, lmstudio-community, mradermacher and Ollama (`yi:v1.5`) provide llama.cpp builds. Source: https://huggingface.co/api/models/bartowski/Yi-1.5-9B-Chat-GGUF/tree/main

## 5. KV cache and VRAM math

Formula (FP16 KV, full attention): `bytes/token = 4 × n_kv_heads × head_dim × n_layers`.
Yi-1.5-9B: `4 × 4 × 128 = 2,048 bytes/token/layer × 48 layers = 98,304 bytes/token = 96 KiB/token = 0.098304 MB/token`.

| Context | KV cache FP16 (GB, decimal) | Notes |
|---|---|---|
| 4k | **0.403 GB** (0.375 GiB) | this repo's max |
| 16k | 1.61 GB (1.5 GiB) | only in `Yi-1.5-9B-Chat-16K` repo |
| 32k | N/A for this repo (3.22 GB if forced) | 32k only in base `Yi-1.5-9B-32K` |
| 128k | N/A (12.9 GB if forced) | not trained |
| 256k | N/A (25.8 GB if forced) | not trained |

**Total VRAM with Q4_K_M weights** (assume ~0.7 GB CUDA/llama.cpp/display overhead; usable budget about 11.0 GB):

| Context | Weights | KV | Overhead | Total (**Estimate**) | Fits? |
|---|---|---|---|---|---|
| 4k | 5.33 GB | 0.40 GB | 0.7 GB | **6.4 GB** | **Fits fully** |
| 16k (16K repo) | 5.33 GB | 1.61 GB | 0.7 GB | **7.6 GB** | **Fits fully** |

## 6. Speed estimates on the RTX 3060 12 GB (all **Estimate**)

Inputs: RTX 3060 12 GB bandwidth 360 GB/s; efficiency 0.65–0.80 → **234–288 GB/s effective**. FP16 tensor peak about 51 TFLOPS; effective 20–35% for Q4 dequant + GEMM → **10.2–17.9 TFLOPS**.

**Decode (output tok/s):** `tok/s ≈ effective bandwidth ÷ (Q4 weights + KV bytes read per token)`.

| Context | Bytes read per token | Formula (low–high) | Estimate |
|---|---|---|---|
| 4k | 5.329 GB + 0.403 GB = 5.732 GB | 234 ÷ 5.732 = 40.8; 288 ÷ 5.732 = 50.3 | **41–50 tok/s** |
| 16k (16K repo) | 5.329 GB + 1.610 GB = 6.939 GB | 234 ÷ 6.939 = 33.7; 288 ÷ 6.939 = 41.5 | **34–42 tok/s** |

**Prompt read (tok/s):** `tok/s ≈ (effective TFLOPS × 1e12) ÷ (2 × active params)`.
`2 × 8.829e9 = 17.66 GFLOP/token`. Low: 10.2e12 ÷ 17.66e9 = 578; high: 17.9e12 ÷ 17.66e9 = 1,011. → **~580–1,000 tok/s** at short prompts. Longer prompts cost more in attention; not measured.

These are estimates from the bandwidth/FLOP model, not measurements on this PC.

## 7. What Bubba can edit (and how easy)

| Edit | Possible? | Ease | Reason |
|---|---|---|---|
| Weights | QLoRA/LoRA fine-tune | Easy–Medium | Standard Llama architecture; large tooling ecosystem |
| Experts | Not applicable | N/A | Dense model |
| Layers | Prune/add layers | Hard | Needs retraining; depth changes break weights |
| Attention | Change heads/KV heads/sliding window | Hard | Retrain needed; no sliding window in the code |
| KV cache layout | Q8_0 KV, F16, Flash Attention in llama.cpp | Easy–Medium | Linear cache growth; 4 KV heads already modest |
| Tokenizer | Extend/replace vocab | Hard | Embedding resize + retraining; 64k SentencePiece tokenizer |
| Embeddings | Add special tokens, train new rows | Medium | Untied embeddings make resizing simpler |
| Context extension | RoPE scaling / NTK / YaRN + long-context tuning | Medium–Hard | This repo is 4k; the lab's own 16k/32k repos show it needs targeted long-context training |
| Architecture changes | Mamba/MoE/sliding window | Very hard | New architecture needs new pretraining; not feasible on one GPU |
| Full retraining | bf16 full fine-tune | Not feasible on 12 GB | BF16 weights are 17.66 GB before optimizer states |
| Partial retraining | QLoRA/LoRA | Medium | Fits 12 GB; see section 10 |

## 8. What it already has

- **MoE:** No (dense).
- **Hybrid attention:** No, full GQA attention in all 48 layers.
- **MTP:** No.
- **Reasoning mode:** No thinking toggle or thinking variant.
- **Tool calling:** No. No function-calling format or benchmark; trained for chat, math, coding and instruction following only.
- **Vision / audio:** No, text-only.
- **Long context:** 4k in this repo; 16k chat variant exists; card lists 4K/16K/32K options across the family.
- **Chat template:** ChatML-style with `<|im_start|>role\n...<|im_end|>\n`, `eos_token = <|im_end|>`, no BOS added (`add_bos_token: false`). System messages are prepended as raw text (template has no `<|im_start|>system`). Source: tokenizer_config.json.

## 9. What cannot be added / limits

- **Architecture limits:** Plain Llama-style dense model; no MoE, no Mamba/linear attention, no sliding window, no MTP, no vision.
- **Context training limit:** 4,096 tokens in this repo. Extending to 16k is the official sibling; 32k is a base model; 256k is far beyond what was trained.
- **Skills never trained:** No tool calling, no agentic workflows, no long-context RULER training for this repo, no reasoning mode, no multimodal. Third-party GPQA 11.3% and MATH Level 5 20.0% show weak hard reasoning by 2026 standards.
- **Licence limits:** Apache-2.0 is permissive; keep the attribution sentence requested in the README, the NOTICE file and the licence text. No trademark rights.
- **llama.cpp / transformers / Unsloth gaps:**
  - llama.cpp: fully supported as `llama` architecture; many GGUFs and Ollama builds exist.
  - transformers: native Llama support, no custom code.
  - Unsloth: the catalog lists Yi 1.5 **6B** and Yi 34B 4-bit builds (https://docs.unsloth.ai/get-started/all-our-models, https://huggingface.co/unsloth/Yi-1.5-6B-bnb-4bit). A dedicated Yi-1.5-9B listing was not found in the excerpt checked, but the 9B is the same Llama architecture, so standard Unsloth Llama loading should work. Unverified without running it.

## 10. Fine-tune support on the card (Unsloth / QLoRA / LoRA)

- **Unsloth:** Yi family is listed (6B v1.5 4-bit, 34B chat 4-bit). The 9B uses the same Llama class; treat support as very likely but not explicitly listed for this exact size.
- **Unsloth published minimums:** 9B — QLoRA 4-bit **6.5 GB**, LoRA 16-bit **24 GB**; 8B — QLoRA 6 GB, LoRA 16-bit 22 GB. Unsloth warns these are absolute minimums and some models need more. Source: https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
- **Estimate for this 8.83B model, QLoRA 4-bit:** 4-bit weights ≈ 8.83B × 0.55 bytes ≈ 4.9 GB; adapters + optimizer ≈ 0.1–0.3 GB; activations at 2k–4k with gradient checkpointing ≈ 1–2 GB; overhead ≈ 0.5–1 GB → **≈ 6.5–8.5 GB**. Fits 12 GB.
- **bf16 LoRA (16-bit base):** weights alone 17.66 GB → **does not fit** 12 GB (Unsloth minimum for 9B is 24 GB).

## 11. Fit with Bubba (Ultra Hybrid target)

| Speciality | Score | Why |
|---|---|---|
| Memory | No | 4k context only; no long-context memory ability |
| Coding | Partial | BigCodeBench 42.2 (Complete) / 34.3 (Instruct) is 2024-level; not strong for agentic coding |
| Agentic workflow | No | No tool calling, 4k context, no agent training |
| Sub-agents | Partial | Cheap and fast enough to run as a small helper, but weak on tools |
| Reasoning | Partial | GSM8K 76.4 zero-shot is decent; hard reasoning weak (GPQA 11.3%, MATH L5 20%) |
| Tool usage | No | Never trained for tools |

**Sidecar fit:**
- **Memory system:** Weak. 4k context limits summarization/RAG chunks; 16k variant exists.
- **J-Space:** Weak. No thinking mode.
- **Graph RAG:** Limited. Can answer from short context in English/Chinese, but 4k cap and missing citations; no vision.
- **256k context:** No. Would need 25.8 GB KV alone at FP16, and the model was never trained past 4k–32k.

**Role recommendation:** Legacy fallback or tiny chat helper only. Do not build the Ultra Hybrid on Yi-1.5-9B-Chat.

## 12. Sources

1. https://huggingface.co/01-ai/Yi-1.5-9B-Chat
2. https://huggingface.co/01-ai/Yi-1.5-9B-Chat/raw/main/config.json
3. https://huggingface.co/01-ai/Yi-1.5-9B-Chat/raw/main/tokenizer_config.json
4. https://huggingface.co/api/models/01-ai/Yi-1.5-9B-Chat
5. https://raw.githubusercontent.com/01-ai/Yi-1.5/main/README.md
6. https://huggingface.co/api/models/bartowski/Yi-1.5-9B-Chat-GGUF/tree/main
7. https://whatmodel.sh/model/yi-1-5-9b-chat
8. https://benchmarklist.com/models/01-ai-yi-1.5-9b-chat
9. https://huggingface.co/datasets/open-llm-leaderboard/01-ai__Yi-1.5-9B-Chat-details
10. https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
11. https://docs.unsloth.ai/get-started/all-our-models
12. https://huggingface.co/unsloth/Yi-1.5-6B-bnb-4bit

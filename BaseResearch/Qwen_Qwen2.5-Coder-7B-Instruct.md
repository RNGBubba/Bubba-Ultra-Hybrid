# Qwen/Qwen2.5-Coder-7B-Instruct

Research date: 2026-12-17. Read-only research; no GPU use, no model load.

## 1. Identity and licence

| Item | Value |
| --- | --- |
| HF repo id | `Qwen/Qwen2.5-Coder-7B-Instruct` |
| Author | Qwen team, Alibaba Cloud |
| Release date | 2024-09-19 (first Qwen2.5-Coder release; HF repo created 2024-09-17) |
| Licence | Apache-2.0 (exact; LICENSE file in repo) |
| Rename allowed | Yes, with copyright, licence, NOTICE and change statement. |
| Redistribute allowed | Yes, including commercial use. No trademark grant; no warranty. |

Licence note: Qwen2.5-Coder-3B uses a Qwen Research licence; this 7B is Apache-2.0.

Sources: https://huggingface.co/Qwen/Qwen2.5-Coder-7B-Instruct ; https://huggingface.co/Qwen/Qwen2.5-Coder-7B-Instruct/blob/main/LICENSE ; https://huggingface.co/api/models/Qwen/Qwen2.5-Coder-7B-Instruct

## 2. Parameters, architecture, context, tokenizer

- **Total parameters:** 7,615,616,512 (7.62B). **Dense** (no MoE).
- **Architecture:** Qwen2-style decoder-only Transformer. 28 layers, hidden size 3584, 28 query heads, 4 KV heads, head dim 128 (GQA), FFN intermediate 18,944 (SwiGLU), RMSNorm. QKV bias present. `tie_word_embeddings=false`.
  - Full attention, no sliding window, no GDN/Mamba/MLA.
  - No MTP, no vision.
  - RoPE theta 1,000,000.
- **Context length:** 32,768 native; extensible to 131,072 with YaRN. Official GGUF card notes context 32,768 and says only vLLM supports YaRN; Unsloth collection mentions 128K context variants. **Conflict flagged** — test in llama.cpp before relying on >32k.
- **Vocab / tokenizer:** 152,064 byte-level BPE (`Qwen2Tokenizer`); 119 languages.
- **Mode:** non-thinking instruct. Code generation, repair and code reasoning; not tool-call or agentic focused. No official tool-calling/agentic benchmark on the card.

Sources: HF card and config; Qwen2.5-Coder blog https://qwen.ai/blog?id=qwen2.5-coder ; technical report https://arxiv.org/abs/2409.12186

## 3. Benchmarks

Official Qwen2.5-Coder-7B-Instruct coding scores (from Qwen2.5-Coder report/blog; LiveCodeBench version is 2024, not comparable to 2025-2026 v5/v6):

| Area | Benchmark | Score |
| --- | --- | --- |
| Coding | HumanEval | 88.4 |
| Coding | HumanEval+ | 84.1 |
| Coding | MBPP | 83.5 |
| Coding | MBPP+ | 71.7 |
| Coding | BigCodeBench Full | 40.4 |
| Coding | BigCodeBench Hard | 18.2 |
| Coding | LiveCodeBench (2024 version) | 18.2 |

General scores reported by Qwen for the 7B Instruct (labelled; from the Qwen2.5-Coder blog):

| Area | Benchmark | Score |
| --- | --- | --- |
| General | MMLU | 68.7 |
| General | MMLU-Pro | 45.6 |
| Instruction | IFEval | 58.6 |
| Reasoning | GPQA | 35.6 |
| Math | GSM8K | 86.7 |
| Math | MATH | 66.8 |
| Math | AIME24 | 10.0 |

**Tool-calling and agentic scores are not published** on the card. The general table shows this is a code specialist with modest general reasoning.

Sources: https://huggingface.co/Qwen/Qwen2.5-Coder-7B-Instruct ; Qwen2.5-Coder blog https://qwen.ai/blog?id=qwen2.5-coder ; https://arxiv.org/abs/2409.12186

## 4. Download size

| Format | Size | Source |
| --- | --- | --- |
| BF16 safetensors | **15.23 GB** | HF API |
| Q4_K_M GGUF | **4.68 GB** | official Qwen2.5-Coder-7B-Instruct-GGUF |
| Q8_0 GGUF | 8.1 GB | official GGUF repo |

Sources: https://huggingface.co/Qwen/Qwen2.5-Coder-7B-Instruct-GGUF ; HF API

## 5. KV cache and VRAM

**Formula (fp16 full attention):**

`KV bytes = 2 (K,V) x L x n_kv_heads x head_dim x 2 bytes x tokens`

Here: `2 x 28 x 4 x 128 x 2 = 57,344 bytes/token` = 56 KiB/token.

| Context | FP16 KV cache (GiB) | q8_0 KV (about half) | q4_0 KV (about quarter) |
| --- | --- | --- | --- |
| 4k | 0.219 GiB (224 MiB) | ~0.11 GiB | ~0.05 GiB |
| 32k | 1.75 GiB | ~0.88 GiB | ~0.44 GiB |
| 128k | 7.0 GiB | ~3.5 GiB | ~1.75 GiB |
| 256k | 14.0 GiB | ~7.0 GiB | ~3.5 GiB (unsupported context) |

**Total VRAM with Q4_K_M (4.68 GB) plus +0.80 GB runtime (estimate):**

| Context | Weights | KV fp16 | Runtime | Total (estimate) | Fits 12 GB? |
| --- | --- | --- | --- | --- | --- |
| 4k | 4.68 GB | 0.23 GB | 0.80 GB | **5.7 GB** | **Yes** |
| 32k | 4.68 GB | 1.88 GB | 0.80 GB | **7.4 GB** | **Yes** |
| 128k | 4.68 GB | 7.52 GB | 0.80 GB | **13.0 GB** | No with fp16 KV; **yes with q8 KV** (~9.2 GB) |
| 256k, q8_0 KV | 4.68 GB | ~7.52 GB | 0.80 GB | **13.0 GB** | No; also unsupported context |

## 6. Estimated speed on the owner's machine

GPU bandwidth 360 GB/s; 65-80% efficiency = **234-288 GB/s**.
**Formula (decode):** `tok/s = (360 x efficiency) / bytes_read_per_token`.

Third-party measurement (tyolab, RTX 3060 12 GB, Qwen2.5-Coder-7B-Instruct Q4_K_M, llama.cpp): **69.3 tok/s generation at 4k**. Prompt speed was not in the read excerpt; estimate **1,200-1,800 tok/s prompt at 4k** (similar 7-8B dense class; Qwen3-8B measured 1,697 tok/s on the same test machine).

Bandwidth check at 4k: bytes = 4.68 + 0.23 = **4.92 GB** → 234/4.92 to 288/4.92 = **48-59 tok/s** by formula; measured 69.3 is near 95% of the 360 GB/s ceiling. Use **65-72 tok/s at 4k** as the observed range (72 is the 360 GB/s ceiling: 360 / 4.92).

**32k:** bytes = 4.68 + 1.88 = **6.56 GB** → 234/6.56 to 288/6.56 = **36-44 tok/s** by formula; **estimate 36-46 tok/s at 32k** (the 4k run reached about 95% of the 360 GB/s ceiling; attention cost pulls the top below that line, and 46 tok/s is still under the ceiling). Prompt at 32k: **500-900 tok/s** (estimate). **128k with q8 KV** (total about 9.2 GB): estimate **25-35 tok/s decode**; prompt 250-450 tok/s (estimate). These are estimates, not measured.

**All figures are estimates or third-party observations, not tests on his PC.**

Sources: https://www.tyolab.com/blog/2026/05/11-64gb-ram-12gb-vram-the-honest-local-llm-benchmark ; https://rigrunsai.com/gpu/rtx-3060-12gb

## 7. What can be edited and how easy

| Part | Editable? | Ease | Notes |
| --- | --- | --- | --- |
| Weights | Yes, full safetensors | Easy | Apache-2.0. |
| Experts | No experts (dense) | n/a | Cannot add MoE without retraining. |
| Layers | Yes in code | Hard | Depth pruning needs retraining. |
| Attention | Standard Qwen2 attention (GQA, QKV bias) | Moderate | Simple code; changing heads/pattern needs retraining. |
| KV cache layout | Quantize/offload | Easy | q8 KV fits 128k; fp16 fits 32k. |
| Tokenizer | 152,064 BPE | Moderate | Resize/add tokens; new tokens need training. |
| Embeddings | Yes, untied | Moderate | Input/output separate. |
| Context extension | YaRN to 128k (vLLM); llama.cpp conflict | Moderate | Official card says GGUF 32,768 and only vLLM supports YaRN; Unsloth says 128K GGUFs. Test. |
| Architecture changes | Source available | Hard | Retraining required; feasible for experiments at 7.6B on rented hardware, not on 12 GB for full training. |
| Full retraining | Not on this card | No | 7.62B full training exceeds 12 GB VRAM. |
| Partial retraining | QLoRA fits; bf16 LoRA no | Easy/moderate | QLoRA minimum 5 GB; bf16 LoRA minimum 19 GB. |

## 8. What it already has

- Dense Qwen2 Transformer with GQA and QKV bias.
- Strong code generation/repair for its size (HumanEval 88.4, HumanEval+ 84.1).
- 32k native context; 128k YaRN claimed (vLLM, disputed for GGUF).
- 119 languages and broad code-language coverage.
- ChatML template.
- **Does not have:** thinking mode, tool-calling training, agentic tuning, vision, MoE, MTP.

## 9. What cannot be added / limits

- **No thinking, tool-calling or agentic training:** general reasoning is modest (MMLU-Pro 45.6, GPQA 35.6, AIME24 10.0). Not a good primary agent/reasoner.
- **Context:** 32k native; 128k YaRN support differs between vLLM and llama.cpp/GGUF; 256k unsupported.
- **Speed:** above 50 at 4k (69.3 measured), but drops to an estimated 36-46 at 32k and about 25-35 at 128k with q8 KV; at short context it meets the speed goal.
- **Fine-tune:** QLoRA fits at 5 GB minimum (good), but bf16 LoRA needs 19 GB (does not fit), so deep high-quality training on the card is limited to QLoRA.
- **Old benchmark version:** LiveCodeBench 18.2 is from 2024; do not compare to 2025-2026 LCB v5/v6 scores.
- **llama.cpp:** official/Unsloth GGUF works; YaRN flag testing needed; tool parsing not built in.
- **Licence:** Apache-2.0 notice/trademark/warranty limits.

## 10. Fine-tune support on his card

Sources: https://unsloth.ai/docs/get-started/fine-tuning-for-beginners/unsloth-requirements ; https://unsloth.ai/docs/models/tutorials/qwen2-5-coder

| Method | Minimum VRAM (Unsloth general table) | Fits 12 GB? |
| --- | --- | --- |
| bf16 LoRA (16-bit) | **19 GB** | **No** |
| 4-bit QLoRA | **5 GB** | **Yes** |

- Unsloth supports Qwen2.5-Coder fine-tuning with free notebooks for the family; the 7B-class QLoRA minimum is 5 GB, leaving headroom on 12 GB for longer sequences and larger batches.
- QLoRA needs the 15.23 GB BF16 checkpoint downloaded first.
- Practical config: 4-bit QLoRA, target attention + MLP projections, sequence 2048-4096, batch 1-2, gradient accumulation. This is an estimate based on the minimum figure, not a measured recipe.

## 11. Fit with Bubba

**Fit score: 6.8/10.**

| Skill / need | Fit | Evidence |
| --- | --- | --- |
| Memory | Weak/moderate | 32k native; 128k q8 KV fits at about 9.2 GB; no 256k. |
| Coding | Strong for code generation | HumanEval 88.4, HumanEval+ 84.1, MBPP+ 71.7. |
| Agentic workflow | Weak | No agentic/tool training or scores. |
| Sub-agents | Strong as a code sub-agent | 65-72 tok/s at 4k; good for fast code drafting/fixing under a stronger planner. |
| Reasoning | Weak/moderate | MMLU-Pro 45.6, GPQA 35.6, AIME24 10.0; no thinking. |
| Tool usage | Weak | No tool-calling training. |
| Sidecar fit | Moderate | 32k fits easily; 128k with q8 KV fits; no GDN/vision/MTP; no 256k. |
| Editability | Good | QLoRA 5 GB fits; simple architecture; Apache-2.0. |

**Verdict:** the best pure code model per GB in this batch: fast, QLoRA-trainable, Apache-2.0, 32k native (128k with q8 KV claimed from Unsloth but disputed for GGUF). It is not a general Bubba brain: no agentic/tool training, no thinking, modest general reasoning. Use it as a **coding sub-agent** alongside a stronger main model (e.g. Qwen3.5-9B or 4B), not as the base itself.

## 12. Sources

1. HF model card: https://huggingface.co/Qwen/Qwen2.5-Coder-7B-Instruct
2. HF config: https://huggingface.co/Qwen/Qwen2.5-Coder-7B-Instruct/blob/main/config.json
3. HF licence: https://huggingface.co/Qwen/Qwen2.5-Coder-7B-Instruct/blob/main/LICENSE
4. Official GGUF: https://huggingface.co/Qwen/Qwen2.5-Coder-7B-Instruct-GGUF
5. Qwen2.5-Coder blog: https://qwen.ai/blog?id=qwen2.5-coder
6. Qwen2.5-Coder technical report: https://arxiv.org/abs/2409.12186
7. Unsloth Qwen2.5-Coder guide: https://unsloth.ai/docs/models/tutorials/qwen2-5-coder
8. Unsloth requirements: https://unsloth.ai/docs/get-started/fine-tuning-for-beginners/unsloth-requirements
9. 3060 speed (tyolab): https://www.tyolab.com/blog/2026/05/11-64gb-ram-12gb-vram-the-honest-local-llm-benchmark
10. RTX 3060 bandwidth: https://rigrunsai.com/gpu/rtx-3060-12gb

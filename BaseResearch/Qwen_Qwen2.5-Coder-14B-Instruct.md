# Qwen/Qwen2.5-Coder-14B-Instruct

Research date: 2026-12-17. Read-only research; no GPU use, no model load.

## 1. Identity and licence

| Item | Value |
| --- | --- |
| HF repo id | `Qwen/Qwen2.5-Coder-14B-Instruct` |
| Author | Qwen team, Alibaba Cloud |
| Release date | 2024-11-12 (HF repo created 2024-11-06) |
| Licence | Apache-2.0 (exact; LICENSE file in repo) |
| Rename allowed | Yes, with copyright, licence, NOTICE and change statement. |
| Redistribute allowed | Yes, including commercial use. No trademark grant; no warranty. |

Licence note: Qwen2.5-Coder-3B uses a Qwen Research licence, but the 0.5B/1.5B/7B/14B/32B models are Apache-2.0. This 14B is Apache-2.0.

Sources: https://huggingface.co/Qwen/Qwen2.5-Coder-14B-Instruct ; https://huggingface.co/Qwen/Qwen2.5-Coder-14B-Instruct/blob/main/LICENSE ; https://huggingface.co/api/models/Qwen/Qwen2.5-Coder-14B-Instruct

## 2. Parameters, architecture, context, tokenizer

- **Total parameters:** 14,770,033,664 (14.77B). **Dense** (no MoE).
- **Architecture:** Qwen2-style decoder-only Transformer. 48 layers, hidden size 5120, 40 query heads, 8 KV heads, head dim 128 (GQA), FFN intermediate 13,824 (SwiGLU), RMSNorm. QKV bias present. `tie_word_embeddings=false`.
  - Full attention, no sliding window, no GDN/Mamba/MLA.
  - No MTP, no vision.
  - RoPE theta 1,000,000 (`use_sliding_window=false`).
- **Context length:** 32,768 native; extensible to 131,072 with YaRN. Official GGUF card notes context 32,768 and says only vLLM supports YaRN; Unsloth's collection mentions 128K context variants. **Conflict flagged** — test in llama.cpp before relying on >32k.
- **Vocab / tokenizer:** 152,064 byte-level BPE (`Qwen2Tokenizer`); 119 languages.
- **Mode:** non-thinking instruct. Trained for code generation, code repair, code reasoning and repository-level coding; no explicit thinking mode. Tool calling was not the focus of this model (no official tool-calling/agentic benchmark on the card).
- Pretraining/fine-tuning corpus: 5.5T tokens; 70% code, 20% text, 10% math. Code-specific training data expanded to about 5.2T tokens in the 14B/32B update.

Sources: HF card and config; Qwen2.5-Coder blog https://qwen.ai/blog?id=qwen2.5-coder-family ; technical report https://arxiv.org/abs/2409.12186

## 3. Benchmarks

Official Qwen2.5-Coder-14B-Instruct scores (from the Qwen2.5-Coder technical report/blog; LiveCodeBench version is the 2024 one, not comparable to 2025-2026 v5/v6):

| Area | Benchmark | Score |
| --- | --- | --- |
| Coding | HumanEval | 89.6 |
| Coding | HumanEval+ | 87.2 |
| Coding | MBPP | 86.2 |
| Coding | MBPP+ | 72.8 |
| Coding | BigCodeBench Full | 48.4 |
| Coding | BigCodeBench Hard | 22.2 |
| Coding | LiveCodeBench (2024 version) | 23.4 |

**General, reasoning, tool calling and agentic scores are not listed on the model card.** Do not assume strong general/tool ability. For comparison, smaller Qwen3 models in this batch have official BFCL/tool and reasoning tables, which this model lacks.

Sources: https://huggingface.co/Qwen/Qwen2.5-Coder-14B-Instruct ; https://arxiv.org/abs/2409.12186 ; Qwen2.5-Coder blog https://qwen.ai/blog?id=qwen2.5-coder-family

## 4. Download size

| Format | Size | Source |
| --- | --- | --- |
| BF16 safetensors | **29.54 GB** | HF API |
| Q4_K_M GGUF | **8.99 GB** | official Qwen2.5-Coder-14B-Instruct-GGUF |
| Q4_0 GGUF | 8.52 GB | official GGUF repo |
| Q8_0 GGUF | 15.7 GB | official GGUF repo |

Sources: https://huggingface.co/Qwen/Qwen2.5-Coder-14B-Instruct-GGUF ; https://huggingface.co/Qwen/Qwen2.5-Coder-14B-Instruct

## 5. KV cache and VRAM

**Formula (fp16 full attention):**

`KV bytes = 2 (K,V) x L x n_kv_heads x head_dim x 2 bytes x tokens`

Here: `2 x 48 x 8 x 128 x 2 = 196,608 bytes/token` = 192 KiB/token.

| Context | FP16 KV cache (GiB) | q8_0 KV (about half) | q4_0 KV (about quarter) |
| --- | --- | --- | --- |
| 4k | 0.75 GiB (768 MiB) | ~0.38 GiB | ~0.19 GiB |
| 32k | 6.00 GiB | ~3.0 GiB | ~1.5 GiB |
| 128k | 24.0 GiB | ~12.0 GiB | ~6.0 GiB |
| 256k | 48.0 GiB | ~24.0 GiB | ~12.0 GiB (unsupported context) |

**Total VRAM with Q4_K_M (8.99 GB) plus +0.80 GB runtime (estimate):**

| Context | Weights | KV fp16 | Runtime | Total (estimate) | Fits 12 GB? |
| --- | --- | --- | --- | --- | --- |
| 4k | 8.99 GB | 0.81 GB | 0.80 GB | **10.6 GB** | **Yes**, tight |
| 32k | 8.99 GB | 6.44 GB | 0.80 GB | **16.2 GB** | **No** (needs ~4.2 GB RAM offload) |
| 32k, q8_0 KV | 8.99 GB | ~3.22 GB | 0.80 GB | **13.0 GB** | No / borderline |
| 32k, q4_0 KV | 8.99 GB | ~1.61 GB | 0.80 GB | **11.4 GB** | Yes, tight (q4 KV quality loss) |
| 128k, q4 KV | 8.99 GB | ~6.44 GB | 0.80 GB | **16.2 GB** | No |
| 256k | 8.99 GB | up to 51.5 GB | 0.80 GB | **61+ GB** | No; unsupported context |

## 6. Estimated speed on the owner's machine

GPU bandwidth 360 GB/s; 65-80% efficiency = **234-288 GB/s**.
**Formula (decode):** `tok/s = (360 x efficiency) / bytes_read_per_token`.

Third-party measurement (tyolab, RTX 3060 12 GB, Qwen2.5-Coder-14B-Instruct Q4_K_M, llama.cpp): **35.8 tok/s generation at 4k**. Prompt speed was not in the read excerpt; Qwen3-14B on the same test machine measured 972.6 tok/s prompt, so **estimate 900-1,000 tok/s prompt at 4k** for this similar 14B dense model.

Bandwidth check at 4k: bytes = 8.99 + 0.81 = **9.80 GB** → 234/9.80 to 288/9.80 = **24-29 tok/s** by formula. Measured 35.8 is above the 80% line (near 97% of 360 GB/s), so use **30-36 tok/s at 4k** as the observed range.

**32k estimate:** fp16 KV total 16.2 GB does not fit, so partial offload is needed; **10-18 tok/s** decode is realistic. With q4 KV (total 11.4 GB, tight) **20-28 tok/s** may be possible. Prompt at 32k: **350-550 tok/s** with q4/q8 KV and light offload; lower if fp16 KV is offloaded. These are estimates, not measured.

**All figures are estimates or third-party observations, not tests on his PC.** Even at 4k, this model is below the 50+ tok/s goal.

Sources: https://www.tyolab.com/blog/2026/05/11-64gb-ram-12gb-vram-the-honest-local-llm-benchmark ; https://rigrunsai.com/gpu/rtx-3060-12gb

## 7. What can be edited and how easy

| Part | Editable? | Ease | Notes |
| --- | --- | --- | --- |
| Weights | Yes, full safetensors | Easy | Apache-2.0. |
| Experts | No experts (dense) | n/a | Cannot add MoE without retraining. |
| Layers | Yes in code | Hard | Depth pruning needs retraining. |
| Attention | Standard Qwen2 attention (GQA, QKV bias) | Moderate | Simple code; changing heads/pattern needs retraining. |
| KV cache layout | Quantize/offload | Easy | q4/q8 KV needed for 32k on 12 GB. |
| Tokenizer | 152,064 BPE | Moderate | Resize/add tokens; new tokens need training. |
| Embeddings | Yes, untied | Moderate | Input/output separate. |
| Context extension | YaRN to 128k (vLLM), llama.cpp conflict | Moderate | Official card says GGUF context 32,768 and only vLLM supports YaRN; Unsloth says 128K GGUFs. Must test. |
| Architecture changes | Source available | Hard | Retraining required. |
| Full retraining | Not on this card | No | 14.77B. |
| Partial retraining | QLoRA minimum 8.5 GB | Moderate/tight | Fits 12 GB only at the minimum; short sequences; bf16 LoRA 33 GB no. |

## 8. What it already has

- Dense Qwen2 Transformer with GQA and QKV bias.
- Strong code completion/generation/repair/reasoning from 5.5T token code-heavy training.
- 32k native context; 128k YaRN claimed (vLLM, disputed for GGUF).
- 119 languages, broad code language coverage.
- ChatML template.
- **Does not have:** thinking mode, tool-calling training, agentic benchmark tuning, vision, MoE, MTP.

## 9. What cannot be added / limits

- **Not an agentic/tool model:** no official tool-calling or agentic training/scores; tool use needs external prompting and is unproven.
- **No thinking mode.**
- **Context:** 32k native; 128k YaRN support differs between vLLM and llama.cpp/GGUF. 256k is unsupported.
- **VRAM/speed at 32k:** fp16 KV is 6 GiB; total 16.2 GB > 12 GB. Use q4 KV or offload; both cost speed/quality.
- **Speed:** about 35.8 tok/s at 4k on a 3060; below 50+.
- **No 14B LoRA/QLoRA comfort:** QLoRA minimum is 8.5 GB (Unsloth's general table), so 12 GB is tight and may need sequence 1024-2048 and batch 1; bf16 LoRA needs 33 GB.
- **Old benchmark version:** LiveCodeBench 23.4 is from the 2024 test set; do not compare directly to Qwen3.5 LCB v6 65.6 or Qwen3-Coder LCB v6 43.2.
- **llama.cpp:** use official/Unsloth GGUF; tool parsing not built in; YaRN flag testing needed.
- **Licence:** Apache-2.0 notice/trademark/warranty limits.

## 10. Fine-tune support on his card

Sources: https://unsloth.ai/docs/get-started/fine-tuning-for-beginners/unsloth-requirements ; https://unsloth.ai/docs/models/tutorials/qwen2-5-coder

| Method | Minimum VRAM (Unsloth general table) | Fits 12 GB? |
| --- | --- | --- |
| bf16 LoRA (16-bit) | **33 GB** | **No** |
| 4-bit QLoRA | **8.5 GB** | **Yes, tight** |

- Unsloth supports Qwen2.5-Coder fine-tuning (free Colab notebooks for the family). The requirements table gives 8.5 GB for 14B-class QLoRA and 33 GB for bf16 LoRA.
- QLoRA requires the full 29.54 GB BF16 download first.
- Real 12 GB runs may need sequence length 1024-2048, batch size 1, gradient accumulation 8-16, and gradient checkpointing. Some users report about 12+ GB at seq 2048; that was not independently verified here. Budget for possible out-of-memory errors.

## 11. Fit with Bubba

**Fit score: 5.9/10.**

| Skill / need | Fit | Evidence |
| --- | --- | --- |
| Memory | Weak | 32k native; 256k unsupported; 32k fp16 KV needs 16.2 GB total. |
| Coding | Strong for code generation/repair | HumanEval 89.6, HumanEval+ 87.2, BigCodeBench Full 48.4; 2024-vintage benchmarks. |
| Agentic workflow | Weak | No official agentic/tool scores; non-thinking; not trained for agents. |
| Sub-agents | Weak on speed | 35.8 tok/s at 4k; below 50. |
| Reasoning | Unclear/official not listed | Code reasoning trained, but no official reasoning table; no thinking mode. |
| Tool usage | Weak | No tool-calling training or benchmark on card. |
| Sidecar fit | Weak/moderate | 32k only, needs q4 KV to fit; no GDN/vision/MTP. |
| Editability | Moderate | QLoRA fits at 8.5 GB minimum (tight); simple architecture; Apache-2.0. |

**Verdict:** a strong 2024 code specialist, but a poor fit for Bubba's Ultra Hybrid needs in 2026: no 256k, no agentic/tool tuning, no thinking, slow, and tight to QLoRA. Qwen2.5-Coder-7B is the more practical size on this card. Keep this 14B only if he wants a pure code-generation/repair model and will offload at 32k.

## 12. Sources

1. HF model card: https://huggingface.co/Qwen/Qwen2.5-Coder-14B-Instruct
2. HF config: https://huggingface.co/Qwen/Qwen2.5-Coder-14B-Instruct/blob/main/config.json
3. HF licence: https://huggingface.co/Qwen/Qwen2.5-Coder-14B-Instruct/blob/main/LICENSE
4. Official GGUF: https://huggingface.co/Qwen/Qwen2.5-Coder-14B-Instruct-GGUF
5. Qwen2.5-Coder blog: https://qwen.ai/blog?id=qwen2.5-coder-family
6. Qwen2.5-Coder technical report: https://arxiv.org/abs/2409.12186
7. Unsloth Qwen2.5-Coder guide: https://unsloth.ai/docs/models/tutorials/qwen2-5-coder
8. Unsloth requirements: https://unsloth.ai/docs/get-started/fine-tuning-for-beginners/unsloth-requirements
9. 3060 speed (tyolab): https://www.tyolab.com/blog/2026/05/11-64gb-ram-12gb-vram-the-honest-local-llm-benchmark
10. RTX 3060 bandwidth: https://rigrunsai.com/gpu/rtx-3060-12gb

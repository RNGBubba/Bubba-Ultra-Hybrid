# Qwen/Qwen3-Coder-30B-A3B-Instruct

Research date: 2026-12-17. Read-only research; no GPU use, no model load.

## 1. Identity and licence

| Item | Value |
| --- | --- |
| HF repo id | `Qwen/Qwen3-Coder-30B-A3B-Instruct` |
| Author | Qwen team, Alibaba Cloud |
| Release date | 2025-07-31 |
| Licence | Apache-2.0 (exact; LICENSE file in repo) |
| Rename allowed | Yes, with copyright, licence, NOTICE and change statement. |
| Redistribute allowed | Yes, including commercial use. No trademark grant; no warranty. |

Sources: https://huggingface.co/Qwen/Qwen3-Coder-30B-A3B-Instruct ; https://huggingface.co/Qwen/Qwen3-Coder-30B-A3B-Instruct/blob/main/LICENSE ; https://huggingface.co/api/models/Qwen/Qwen3-Coder-30B-A3B-Instruct

## 2. Parameters, architecture, context, tokenizer

- **Total parameters:** 30,532,122,624 (30.53B). **Active:** 3.3B per token.
- **Architecture:** Sparse MoE decoder-only Transformer (Qwen3 MoE architecture). 48 layers, hidden size 2048.
  - Attention: 32 query heads, 4 KV heads, head dim 128 (GQA), full attention. No sliding window, no GDN/Mamba/MLA.
  - MoE: **128 experts**, top-8 routed, **no shared expert**, expert intermediate size 768; every layer is MoE.
  - SwiGLU, RMSNorm, `tie_word_embeddings=false`.
  - No MTP, no vision.
  - RoPE theta 10,000,000.
- **Context length:** **262,144 native**. Card says extensible to **1,010,000 tokens** with extrapolation (YaRN-style); long-context quality at 1M was not measured here. Qwen trained 7.5T tokens with 70% code.
- **Vocab / tokenizer:** 151,936 byte-level BPE (`Qwen2Tokenizer`); 119 languages.
- **Mode:** **non-thinking only.** Tuned for agentic coding and tool calling, with a dedicated function-call format in the chat template.

Sources: https://huggingface.co/Qwen/Qwen3-Coder-30B-A3B-Instruct ; config; Qwen3-Coder blog https://qwen.ai/blog?id=qwen3-coder ; Unsloth guide https://unsloth.ai/docs/models/tutorials/qwen3-coder-how-to-run-locally

## 3. Benchmarks

Official Qwen3-Coder-30B-A3B-Instruct card:

| Area | Benchmark | Score |
| --- | --- | --- |
| Coding | SWE-bench Verified (OpenHands, 500 turns) | 51.6 |
| Coding | SWE-bench Multilingual | 34.7 |
| Coding | Aider-Polyglot | 33.3 |
| Coding agent | Terminal-Bench | 31.3 |
| Coding | Spider2 | 21.4 |
| Coding | SWE-bench Live | 20.7 |

Third-party Artificial Analysis values (labelled; different settings from Qwen's table):

| Area | Benchmark | Score |
| --- | --- | --- |
| Coding | LiveCodeBench | 40.3 |
| Coding agent | Terminal-Bench Hard | 15.2 |
| Agentic | tau2 Telecom | 34.5 |
| Tool/instruction | IFBench | 32.7 |
| General | MMLU-Pro | 70.6 |
| Reasoning | GPQA Diamond | 51.6 |
| Reasoning | AIME25 | 29.0 |
| Math | MATH-500 | 89.3 |
| Long context | AA-LCR | 32.7 |

Sources: https://huggingface.co/Qwen/Qwen3-Coder-30B-A3B-Instruct ; https://artificialanalysis.ai/models/qwen3-coder-30b-a3b-instruct

## 4. Download size

| Format | Size | Source |
| --- | --- | --- |
| BF16 safetensors | **61.07 GB** | HF API / card |
| Q4_K_M GGUF | **18.6 GB** | Unsloth GGUF |
| UD-Q4_K_XL GGUF | 17.7 GB | Unsloth GGUF |
| UD-Q3_K_XL GGUF | 13.8 GB | Unsloth GGUF |
| UD-Q2_K_XL GGUF | 11.8 GB | Unsloth GGUF |
| Q8_0 GGUF | 32.5 GB | Unsloth GGUF |

Sources: https://huggingface.co/unsloth/Qwen3-Coder-30B-A3B-Instruct-GGUF ; HF API

## 5. KV cache and VRAM

**Formula (fp16 full attention):**

`KV bytes = 2 (K,V) x L x n_kv_heads x head_dim x 2 bytes x tokens`

Here: `2 x 48 x 4 x 128 x 2 = 98,304 bytes/token` = 96 KiB/token (same layout as Qwen3-30B-A3B-Instruct-2507).

| Context | FP16 KV cache (GiB) | q8_0 KV (about half) | q4_0 KV (about quarter) |
| --- | --- | --- | --- |
| 4k | 0.375 GiB (384 MiB) | ~0.19 GiB | ~0.09 GiB |
| 32k | 3.00 GiB | ~1.5 GiB | ~0.75 GiB |
| 128k | 12.0 GiB | ~6.0 GiB | ~3.0 GiB |
| 256k | 24.0 GiB | ~12.0 GiB | ~6.0 GiB |

**Total VRAM with Q4_K_M (18.6 GB) plus +0.80 GB runtime (estimate):**

| Context | Weights | KV fp16 | Runtime | Total (estimate) | Fits 12 GB? |
| --- | --- | --- | --- | --- | --- |
| 4k | 18.6 GB | 0.40 GB | 0.80 GB | **19.8 GB** | **No** (needs 12 GB VRAM + ~8 GB RAM) |
| 32k | 18.6 GB | 3.22 GB | 0.80 GB | **22.6 GB** | **No** (~11 GB RAM beyond VRAM) |
| 128k | 18.6 GB | 12.88 GB | 0.80 GB | **32.3 GB** | No |
| 256k | 18.6 GB | 25.77 GB | 0.80 GB | **45.2 GB** | No (fp16 KV exceeds 44 GB combined) |
| 256k, q8_0 KV | 18.6 GB | ~12.9 GB | 0.80 GB | **32.3 GB** | No; heavy offload |

Q4 weights alone (18.6 GB) do not fit in 12 GB VRAM. Offload is mandatory for Q4 on this card. The smaller UD-Q2_K_XL (11.8 GB) is close to VRAM size but needs q8/q4 KV to leave room.

## 6. Estimated speed on the owner's machine

MoE activates 3.3B parameters per token, but full Q4 weights (18.6 GB) exceed 12 GB VRAM, so part of each token's active experts must come from system RAM (i5-6600K + DDR4, bandwidth not recorded). Speed is limited by CPU/RAM.

- GPU bandwidth 360 GB/s; 234-288 GB/s at 65-80%.
- **Formula (decode):** `tok/s = (360 x efficiency) / bytes_read_per_token`.
- Active Q4 bytes per token ≈ 3.3B x 4.9 bits / 8 ≈ **2.0 GB** (estimate).
- **Full-VRAM ceiling (hypothetical, the model does not fit):** 234 / 2.0 to 288 / 2.0 = **117-144 tok/s**.
- RAM practical bandwidth assumed 20-30 GB/s (estimate; his exact DDR4 speed not recorded).

**Estimate (offloaded, below the ceiling):** **10-22 tok/s decode at 4k**, **8-18 tok/s at 32k**; prompt read **60-200 tok/s at 4k**, **40-140 tok/s at 32k** (rough). This is below the 50+ tok/s goal.

Reference: Unsloth's Qwen3-Coder guide says the 30B-A3B model can run with **18 GB unified memory** and achieve **6+ tok/s**. His PC has 12 GB VRAM + 32 GB RAM = 44 GB total, so total memory is enough, but the 3060 VRAM limit + slower CPU/RAM put it near the lower end. The 6+ tok/s figure is a floor, not a target. No 3060-specific Qwen3-Coder measurement was found.

Sources: https://unsloth.ai/docs/models/tutorials/qwen3-coder-how-to-run-locally ; https://rigrunsai.com/gpu/rtx-3060-12gb

## 7. What can be edited and how easy

| Part | Editable? | Ease | Notes |
| --- | --- | --- | --- |
| Weights | Yes, full safetensors | Easy | Apache-2.0. |
| Experts | 128 experts, top-8, no shared | Moderate (prune/merge) / hard (retrain) | Could prune toward 12 GB; quality recovery needs training. |
| Layers | Yes in code | Hard | 48 layers; depth pruning needs retraining. |
| Attention | Standard full attention, GQA | Moderate | Changing heads/layers needs retraining. |
| KV cache layout | Quantize/offload | Easy | q8/q4 KV cuts the 24 GiB 256k cache. |
| Tokenizer | 151,936 BPE | Moderate | Add/resize tokens; new tokens need training. |
| Embeddings | Yes, untied | Moderate | Input/output separate. |
| Context extension | 256k native; 1M via extrapolation | Moderate/hard | YaRN-style config; quality at 1M not validated here. |
| Architecture changes | Source available | Hard | Retraining required. |
| Full retraining | Not on this card | No | 30.53B. |
| Partial retraining | QLoRA only and needs more than 12 GB | No | Third-party QLoRA estimate about 19.8 GB; Unsloth supports fine-tuning but not on 12 GB. See section 10. |

## 8. What it already has

- Sparse MoE: 128 experts, top-8, 3.3B active.
- Agentic coding specialization: repository-scale reasoning, 7.5T pretraining tokens with 70% code.
- Tool calling with a dedicated function-call chat format (Qwen3-Coder style).
- 262,144 native context; card claims extrapolation to 1,010,000.
- Non-thinking only.
- 119 languages.
- No vision, no audio, no MTP, no hybrid attention.

## 9. What cannot be added / limits

- **VRAM/speed:** Q4 18.6 GB > 12 GB VRAM; estimated 10-22 tok/s at 4k; below 50+.
- **No thinking mode:** this checkpoint has no thinking table or mode. Use Qwen3.5-9B/4B or Qwen3-30B-A3B-Thinking-2507 if thinking is needed.
- **No 12 GB training:** Unsloth fine-tune/RL support exists but QLoRA needs more than 12 GB (about 19.8 GB per a third-party estimate); bf16 LoRA needs far more.
- **Context:** 256k native; 1M extrapolation is not validated; 256k fp16 KV is 24 GiB.
- **Benchmarks:** strong for agentic coding in its release window, but Qwen3.5-9B/35B-A3B beat it on several coding/reasoning scores.
- **Llama.cpp:** standard MoE GGUF works; tool-call format needs a compatible parser/template; partial offload flags required.
- **Licence:** Apache-2.0 notice/trademark/warranty limits.
- **Not verified:** exact speed on his PC; 256k with q8/q4 KV; pruning quality.

## 10. Fine-tune support on his card

Sources: https://unsloth.ai/docs/models/tutorials/qwen3-coder-how-to-run-locally ; https://unsloth.ai/docs/basics/faster-moe ; third-party QLoRA estimate https://everxcloud.com/blog/qwen3-coder-30b-a3b-instruct-fine-tuning

| Method | Minimum VRAM | Fits 12 GB? |
| --- | --- | --- |
| QLoRA (third-party estimate, Unsloth) | **~19.8 GB** (not an official Unsloth minimum) | **No** |
| bf16 LoRA | Unsloth Fast-MoE says Qwen3-Coder 30B-A3B fits on a single B200 (about 180 GB class GPU) when targeting experts; standard full fine-tune needs far more | No |

- Unsloth officially supports Qwen3-Coder-30B-A3B for fine-tuning and RL, but no 12 GB recipe exists. QLoRA requires downloading the 61 GB BF16 model first.
- The 19.8 GB figure comes from a third-party blog using Unsloth and is labelled as an estimate, not an official Unsloth number.

## 11. Fit with Bubba

**Fit score: 6.4/10.**

| Skill / need | Fit | Evidence |
| --- | --- | --- |
| Memory | Moderate | 256k native, but 24 GiB fp16 KV at 256k; no thinking-driven memory training improvements. |
| Coding | Very strong (release-window) | SWE-bench Verified 51.6, SWE-bench Multilingual 34.7, Aider-Polyglot 33.3; AA LiveCodeBench 40.3. |
| Agentic workflow | Strong | Terminal-Bench 31.3, SWE-bench, tool-call format. |
| Sub-agents | Weak on speed | 10-22 tok/s estimate; below 50. |
| Reasoning | Moderate | AA GPQA 51.6, AIME25 29.0; non-thinking only. |
| Tool usage | Strong | Dedicated function-call format; agentic tuning. |
| Sidecar fit | Moderate | 256k needs q8/q4 KV and offload; 18.6 GB Q4 does not fit VRAM. |
| Editability | Moderate | MoE pruning possible; no local training path; Apache-2.0. |

**Verdict:** a specialized agentic coding MoE that is excellent for code tasks in its size class, but on this card it misses speed and VRAM, has no thinking mode, and cannot be fine-tuned locally. Compared with Qwen3.5-9B, it is larger, slower and weaker on reasoning and general agentic work; its main advantage is the coding-specific training and tool-call format. Use only if coding-agent quality is the single priority and he accepts slow offloaded inference.

## 12. Sources

1. HF model card: https://huggingface.co/Qwen/Qwen3-Coder-30B-A3B-Instruct
2. HF config: https://huggingface.co/Qwen/Qwen3-Coder-30B-A3B-Instruct/blob/main/config.json
3. HF licence: https://huggingface.co/Qwen/Qwen3-Coder-30B-A3B-Instruct/blob/main/LICENSE
4. Qwen3-Coder blog: https://qwen.ai/blog?id=qwen3-coder
5. Unsloth GGUF: https://huggingface.co/unsloth/Qwen3-Coder-30B-A3B-Instruct-GGUF
6. Unsloth Qwen3-Coder guide: https://unsloth.ai/docs/models/tutorials/qwen3-coder-how-to-run-locally
7. Unsloth Fast-MoE: https://unsloth.ai/docs/basics/faster-moe
8. Artificial Analysis: https://artificialanalysis.ai/models/qwen3-coder-30b-a3b-instruct
9. Third-party QLoRA estimate: https://everxcloud.com/blog/qwen3-coder-30b-a3b-instruct-fine-tuning
10. RTX 3060 bandwidth: https://rigrunsai.com/gpu/rtx-3060-12gb

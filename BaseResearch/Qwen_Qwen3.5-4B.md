# Qwen/Qwen3.5-4B

Research date: 2026-12-17. Read-only research; no GPU use, no model load.

## 1. Identity and licence

| Item | Value |
| --- | --- |
| HF repo id | `Qwen/Qwen3.5-4B` |
| Author | Qwen team, Alibaba Cloud |
| Release date | 2026-03-02 (official release; HF repo created 2026-02-27) |
| Licence | Apache-2.0 (exact; LICENSE file in repo) |
| Rename allowed | Yes. Keep copyright, licence and NOTICE; state changes. |
| Redistribute allowed | Yes, including commercial use. No trademark grant; no warranty. |

Sources: https://huggingface.co/Qwen/Qwen3.5-4B ; https://huggingface.co/Qwen/Qwen3.5-4B/blob/main/LICENSE ; https://huggingface.co/Qwen/Qwen3.5-4B/blob/main/config.json

## 2. Parameters, architecture, context, tokenizer

- **Total parameters:** 4,659,865,088 (4.66B) including vision encoder and MTP block. **Dense** (no MoE).
- **Architecture:** Causal LM with vision encoder. 32 layers: 24 Gated DeltaNet (GDN) linear-attention + 8 full-attention (3:1). Hidden size 2560.
  - Full attention: 16 query heads, 4 KV heads, head dim 256 (GQA), output gate.
  - GDN: 32 value heads, 16 QK heads, head dim 128, conv kernel 4.
  - FFN: SwiGLU, intermediate size 9216.
  - No sliding window.
  - MTP: 1 MTP layer trained (`mtp.*` weights).
  - RoPE: mRoPE, partial rotary 0.25, theta 10,000,000, sections [11, 11, 10].
- **Context length:** 262,144 native; extensible to 1,010,000 via YaRN config. Quality at 1M is not validated by the card.
- **Vocab / tokenizer:** 248,320 (padded), byte-level BPE, `Qwen3_5Tokenizer`; tied embeddings: true; 201 languages.
- **Vision:** ViT, 24 layers, hidden 1024, patch 16; image and video input.

Sources: card and `config.json`; Qwen3.5 blog https://qwen.ai/blog?id=qwen3.5

## 3. Benchmarks (official card, thinking mode default)

| Area | Benchmark | Score |
| --- | --- | --- |
| General | MMLU-Pro | 79.1 |
| General | MMLU-Redux | 88.8 |
| General | C-Eval | 85.1 |
| General | SuperGPQA | 52.9 |
| Reasoning | GPQA Diamond | 76.2 |
| Reasoning | HMMT Feb / Nov 2025 | 74.0 / 76.8 |
| Reasoning | LiveCodeBench v6 | 55.8 |
| Instruction | IFEval | 89.8 |
| Instruction | IFBench | 59.2 |
| Instruction | MultiChallenge | 49.0 |
| Long context | AA-LCR | 57.0 |
| Long context | LongBench v2 | 50.0 |
| Tool calling | BFCL-V4 | 50.3 |
| Agentic | TAU2-Bench | 79.9 |
| Agentic | VITA | 22.0 |
| Agentic | DeepPlanning | 17.6 |
| Vision | MMMU / MMMU-Pro | 77.6 / 66.3 |
| Vision | MathVision / MathVista | 74.6 / 85.1 |
| Vision | OCRBench | 85.0 |
| Vision | ScreenSpot Pro | 60.3 |
| Vision agent | OSWorld-Verified | 35.6 |
| Vision agent | AndroidWorld | 58.6 |
| Tool-integrated reasoning | TIR-Bench | 38.9 thinking / 29.9 non-thinking |
| Visual grounding | V* | 84.3 thinking / 86.4 non-thinking |

Source: https://huggingface.co/Qwen/Qwen3.5-4B (benchmark tables).

## 4. Download size

| Format | Size | Source |
| --- | --- | --- |
| BF16 repo | 9.33 GB / weights about 8.42 GB | HF API: 4,659,859,456 BF16 params |
| Q4_K_M GGUF | **2.74 GB** | Unsloth GGUF / fitmyllm 3060 report |
| UD-Q4_K_XL GGUF | 2.94 GB | Unsloth GGUF |
| Q5_K_M GGUF | 3.26 GB | Unsloth GGUF |
| Q8_0 GGUF | 4.48 GB | Unsloth GGUF |

Sources: https://huggingface.co/unsloth/Qwen3.5-4B-GGUF ; https://fitmyllm.com/reports/rtx-3060-12gb

## 5. KV cache and VRAM

**Formula (fp16 KV, full-attention layers only):**

`KV bytes = 2 (K,V) x L_full x n_kv_heads x head_dim x 2 bytes x tokens`

Here: `2 x 8 x 4 x 256 x 2 = 32,768 bytes/token` = 32 KiB/token (same KV layout as 9B).
GDN state is fixed: `24 x 32 x 128 x 128 x 4 bytes` = 50.3 MB plus conv state about 3 MB = **~53 MB**, not growing with context.

| Context | FP16 KV cache (GiB) | q8_0 KV (about half) |
| --- | --- | --- |
| 4k | 0.125 GiB (128 MiB) | ~0.06 GiB |
| 32k | 1.00 GiB | ~0.50 GiB |
| 128k | 4.00 GiB | ~2.0 GiB |
| 256k | 8.00 GiB | ~4.0 GiB |

**Total VRAM with Q4_K_M weights (2.74 GB) plus +0.80 GB runtime overhead (estimate):**

| Context | Weights | KV fp16 | GDN state | Runtime | Total (estimate) | Fits 12 GB? |
| --- | --- | --- | --- | --- | --- | --- |
| 4k | 2.74 GB | 0.13 GiB | 0.05 GiB | 0.80 GB | **3.7 GB** | Yes |
| 32k | 2.74 GB | 1.07 GB | 0.05 GiB | 0.80 GB | **4.7 GB** | Yes |
| 256k, fp16 KV | 2.74 GB | 8.59 GB | 0.05 GiB | 0.80 GB | **12.2 GB** | Tight / no (about 12.0 GiB usable) |
| 256k, q8_0 KV | 2.74 GB | ~4.29 GB | 0.05 GiB | 0.80 GB | **7.9 GB** | Yes |

Text-only for 256k. Vision `mmproj` adds memory (estimate 0.5-1.5 GB; not measured).

## 6. Estimated speed on the owner's machine

GPU bandwidth about 360 GB/s; 65-80% efficiency = **234-288 GB/s**.
**Formula:** `tok/s = (360 x efficiency) / bytes_read_per_token`.

At 4k: bytes per token = 2.74 + 0.13 + 0.05 = **2.92 GB**.
Estimate = 234 / 2.92 to 288 / 2.92 = **80-99 tok/s**.
Third-party RTX 3060 measurements: **77.1 tok/s** (tyolab, UD-Q4_K_XL), **84.1 tok/s at 4k and 81.3 at 8k** (localmaxxing, llama.cpp Q4_K_M, experimental), and **95.0 tok/s** (llmrun 3060 12 GB). Use **77-95 tok/s** at 4k.

At 32k: bytes per token = 2.74 + 1.07 + 0.05 = **3.86 GB**.
Estimate = 234 / 3.86 to 288 / 3.86 = **61-75 tok/s**. A localmaxxing llama.cpp Q4_K_M run on RTX 3060 12 GB (marked "Not verified - experimental", f16 KV, dual Xeon CPU) measured **68.1 tok/s at 32k**, inside this range. Range: **60-75 tok/s**.

Prompt read speed (estimate, no direct measurement on his CPU): **1,200-2,500 tok/s at 4k**, **900-2,000 tok/s at 32k**. Localmaxxing Q4_K_M prefill measurements were 2,564.6 tok/s at 4k, 2,487.5 at 8k, and about 2,100 at 32k (experimental, dual Xeon). Hybrid GDN keeps long-context prompt cost down, but his 4-core i5 will be slower on CPU-side work.

**All speed figures are estimates or third-party observations, not measurements on his PC.**

Sources: https://rigrunsai.com/gpu/rtx-3060-12gb ; https://www.tyolab.com/blog/2026/05/11-64gb-ram-12gb-vram-the-honest-local-llm-benchmark ; https://llmrun.dev/model/qwen/qwen3.5-4b ; https://fitmyllm.com/reports/rtx-3060-12gb

## 7. What can be edited and how easy

| Part | Editable? | Ease | Notes |
| --- | --- | --- | --- |
| Weights | Yes, full safetensors | Easy | Apache-2.0; rename and republish with notice. |
| Experts | No experts (dense) | n/a | Adding MoE needs retraining. |
| Layers | Yes in code | Hard | Depth pruning or adding needs retraining. |
| Attention | Open code (GDN + full) | Hard | 3:1 ratio fixed in config; change needs retraining and kernels. |
| KV cache layout | Quantize/offload in llama.cpp | Easy | q8_0 KV fits 256k comfortably. |
| Tokenizer | 248,320 BPE | Moderate | Resize embeddings/add tokens easy; new tokens need training. |
| Embeddings | Yes, tied | Moderate | Tied to output head (`tie_word_embeddings=true`). |
| Context extension | YaRN config to 1,010,000 | Easy to set, unverified quality | 262,144 native. |
| Architecture changes | Source available | Hard | Requires retraining. |
| Full retraining | Not on this card | No | 4.66B still too large for full training on 12 GB. |
| Partial retraining (LoRA) | Yes | Moderate | Unsloth bf16 LoRA minimum 10 GB; fits 12 GB only with short sequence and small batch. |

## 8. What it already has

- Dense hybrid attention (GDN + full), not MoE.
- MTP block (needs runtime support).
- Thinking (default) and non-thinking via `enable_thinking`.
- Tool calling and agentic use; BFCL-V4 50.3, TAU2-Bench 79.9.
- Vision and video encoder.
- 262,144 native context; YaRN to 1,010,000.
- ChatML-style template with `<think>` and XML `<tool_call>` blocks.
- 201 languages.

## 9. What cannot be added / limits

- **Fixed architecture:** layers, heads, GDN/full ratio, hidden size and vocab are baked into weights.
- **No MoE, no audio:** dense text+vision only.
- **Context limit:** 262k trained native; 1M is YaRN config extension, not validated quality. At 256k use q8_0 KV (fp16 KV total about 12.2 GB, too tight for a 12 GB card).
- **Llama.cpp gaps:** needs recent llama.cpp (Qwen3.5 support PR #19468; MTP tensors PR #20533). Vision needs `mmproj`.
- **Fine-tune gap:** QLoRA is not recommended by Unsloth for Qwen3.5; bf16 LoRA minimum 10 GB is tight on a 12 GB card (short context, batch 1, no vision training).
- **Licence limits:** Apache-2.0 requires notice and change statement; no trademark grant; no warranty.
- **Not verified:** exact speed on his CPU, 256k speed, LoRA success at 10 GB on Windows 10 with CUDA 13.5.

## 10. Fine-tune support on his card

Sources: https://unsloth.ai/docs/models/qwen3.5/fine-tune ; https://unsloth.ai/docs/get-started/fine-tuning-for-beginners/unsloth-requirements

| Method | Minimum VRAM (Unsloth) | Fits 12 GB? |
| --- | --- | --- |
| bf16 LoRA (16-bit) | **10 GB** | **Yes, tight** (short sequence, batch 1, no vision tower training) |
| 4-bit QLoRA | "Not recommended" for Qwen3.5 | Do not rely on it |

- Unsloth lists Qwen3.5-4B at 10 GB for bf16 LoRA and provides free Colab notebooks for 0.8B/2B/4B.
- 10 GB leaves about 2 GB on the card. Windows desktop, CUDA context and long sequences can push it over. Lower sequence length and gradient accumulation help, but were not tested here.
- Because embeddings are tied and the model is small, LoRA on attention + MLP is the realistic path. Training the vision tower is not realistic on 12 GB.

## 11. Fit with Bubba

**Fit score: 8.5/10.**

| Skill / need | Fit | Evidence |
| --- | --- | --- |
| Memory | Strong | 256k native; LongBench v2 50.0, AA-LCR 57.0. 256k with q8 KV fits at about 7.9 GB. |
| Coding | Good | LiveCodeBench v6 55.8. |
| Agentic workflow | Good | BFCL-V4 50.3 (weaker than 9B), TAU2-Bench 79.9, DeepPlanning 17.6. |
| Sub-agents | Very strong | 77-95 tok/s at 4k, 60-75 at 32k (estimate); fast enough for parallel sub-agent loops. |
| Reasoning | Good | GPQA 76.2, MMLU-Pro 79.1, HMMT 74.0. |
| Tool usage | Good | BFCL-V4 50.3, TIR-Bench 38.9. |
| Sidecar fit | Very strong | 256k q8 KV leaves room for sidecar overhead; fast. |
| Editability | Very strong | Apache-2.0, rename allowed; one of the few strong Qwen3.5 models that bf16 LoRA can fit on 12 GB. |

**Verdict:** the best "train it and run it" base in this batch. It loses a little coding/tool-calling quality versus 9B, but it runs faster, fits 256k with q8 KV easily, and is the largest Qwen3.5 model whose bf16 LoRA fits 12 GB (10 GB, tight).

**Recommendation:** download `unsloth/Qwen3.5-4B-GGUF` UD-Q4_K_XL or Q4_K_M. Test 256k with q8_0 KV. For LoRA on the card, start with Unsloth's Qwen3.5-4B notebook, max sequence length 1024-2048, batch 1, gradient checkpointing, and watch VRAM.

## 12. Sources

1. HF model card: https://huggingface.co/Qwen/Qwen3.5-4B
2. HF config: https://huggingface.co/Qwen/Qwen3.5-4B/blob/main/config.json
3. HF licence: https://huggingface.co/Qwen/Qwen3.5-4B/blob/main/LICENSE
4. HF API metadata: https://huggingface.co/api/models/Qwen/Qwen3.5-4B
5. Qwen3.5 blog: https://qwen.ai/blog?id=qwen3.5
6. Unsloth GGUF: https://huggingface.co/unsloth/Qwen3.5-4B-GGUF
7. Unsloth Qwen3.5 fine-tune guide: https://unsloth.ai/docs/models/qwen3.5/fine-tune
8. Unsloth requirements: https://unsloth.ai/docs/get-started/fine-tuning-for-beginners/unsloth-requirements
9. llama.cpp Qwen3.5 PR: https://github.com/ggml-org/llama.cpp/pull/19468
10. llama.cpp MTP PR: https://github.com/ggml-org/llama.cpp/pull/20533
11. RTX 3060 bandwidth: https://rigrunsai.com/gpu/rtx-3060-12gb
12. 3060 speeds: https://www.tyolab.com/blog/2026/05/11-64gb-ram-12gb-vram-the-honest-local-llm-benchmark
13. 3060 speed: https://llmrun.dev/model/qwen-qwen3-5-4b
14. 3060 localmaxxing 4k run: https://www.localmaxxing.com/en/runs/cmrxqmx8r00teo4014gawkyl4/qwen3-5-4b-q4-k-m-rtx-3060-84-1-tps
15. 3060 localmaxxing 32k run: https://www.localmaxxing.com/en/runs/cmrxqmy1r00tno401xa4binzv/qwen3-5-4b-q4-k-m-rtx-3060-68-1-tps
16. 3060 report: https://fitmyllm.com/reports/rtx-3060-12gb

## 13. Pass 117 addendum (2026-12-27): measured on the owner's RTX 3060

This fills the earlier "no estimate at 128k/256k" gap with real measurements from the owner's PC. Source: `vault/10 Model/Main Brain - Bubba 4B.md` (Phase 9, 2026-12-19), read 2026-12-27. Setup: llama.cpp b13435, Q4_K_M GGUF, q8_0 KV cache, long-read prompt near the context limit plus 128 forced output tokens, median of 3 runs. These are Q4_K_M weights, not 8-bit.

| Context | Mode | Output tok/s | Prompt tok/s | Whole-GPU max |
| --- | --- | --- | --- | --- |
| 4k | plain | 77.68 | 3,144.5 | 3,771 MiB |
| 32k | plain | 59.94 | 2,730.3 | 4,377 MiB |
| 128k | plain | 31.45 | 1,548.1 | 6,535 MiB |
| 256k | plain | 19.60 | 1,006.7 | 9,352 MiB |
| 4k | MTP | 100.69 | 2,863.1 | 4,229 MiB |
| 32k | MTP | 75.82 | 2,444.8 | 4,903 MiB |
| 256k | MTP | 24.29 | 893.4 | 10,251 MiB |

128k with MTP was not run. MTP raises output speed but lowers prompt speed; at 256k the whole request is longer with MTP (297.8 s vs 266.2 s plain).

8-bit weights memory (Q8_0 file 4.48 GB; KV at q8_0, half of the fp16 figures; plus 0.8 GB buffer; estimate, not measured on his PC):

| Context | Q8_0 weights + q8_0 KV + buffer | Fits 12 GB? |
| --- | --- | --- |
| 8k | 5.41 GB | yes |
| 32k | 5.82 GB | yes |
| 128k | 7.43 GB | yes |
| 256k | 9.58 GB | yes |

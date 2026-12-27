# Xiaomi MiMo-V2.6-Distill-Qwen-9B

> Pass 117 research note. Read 2026-12-27. Research only: no model was downloaded, loaded or run on the owner's PC.

## 1. Identity and licence

| Item | Value |
| --- | --- |
| HF repo id | `XiaomiMiMo/MiMo-V2.6-Distill-Qwen-9B` |
| Author | Xiaomi MiMo |
| Release date | 2026-09-21 (HF API created) |
| Parameters | 9.41B stored, dense (SFT of Qwen3.5-9B) |
| Context | 262,144 native |
| Mode | Text + image in; reasoning/coding SFT; thinking mode |

**Licence in plain words:**

- MIT: commercial use, modification, rename and redistribution allowed; no revenue cap.
- Duties: keep copyright and licence notice. Xiaomi's use-restrictions notice is not part of the MIT licence (verify before shipping).

## 2. Parameters, architecture, context

- Qwen3.5 architecture: 32 layers, 24 Gated DeltaNet linear-attention + 8 full-attention (3:1), hidden 4096, 16 Q / 4 KV heads, head dim 256.
- Vision tower and MTP block are present in the `Qwen3_5ForConditionalGeneration` wrapper. Vocab 248,320; untied embeddings.
- Distilled/SFT from Qwen3.5-9B; SWE-bench Verified 61.1 vs base 60.0. Strong coding/security/office rows on the card.

## 3. Benchmarks (as published; not run here)

| Area | Benchmark | Score |
| --- | --- | --- |
| Agentic coding | SWE-bench Verified | 61.1 (base 60.0) |
| Agentic coding | SWE-bench Pro | 44.6 |
| Coding | MiMo Code mini | 51.6 |
| Terminal | Terminal-Bench 2.1 | 37.1 |
| Tools | Toolathlon | 35.2 |
| Security | MiMo Cyber | 31.3 |
| Automation | AutomationBench | 30.3 |
| Office | OfficeQA | 19.5 |
| Vision-coding | Visual Coding | 64.0 |
| General | MiMo General | 62.2 |

## 4. Weight file sizes (4-bit and 8-bit)

| File / quant | Size | Note |
| --- | --- | --- |
| Q4 GGUF | about 5.84 GB | rigperdollar; exact repo file not checked |
| Q8_0 (proxy) | 9.53 GB | Qwen3.5-9B Q8_0 file as same-architecture proxy; exact MiMo Q8_0 not checked |
| BF16 | about 18.8 GB | parameter estimate |

## 5. KV cache and memory at 8k, 32k, 128k and 256k

**KV formula (fp16, 2 bytes per value):** `KV = layers x tokens x 2 (K and V) x n_kv_heads x head_dim x 2 bytes`, plus any fixed window state.

Same attention shape as Qwen3.5-9B: 8 full layers x 4 KV heads x 256 dim x 2 x 2 bytes = 32 KiB per token. GDN layers keep a fixed small state (not counted; see Qwen3.5-9B file).

| Context | KV fp16 GB | KV q8 (about half) GB | Note |
| --- | --- | --- | --- |
| 8k | 0.27 | 0.13 |  |
| 32k | 1.07 | 0.54 |  |
| 128k | 4.29 | 2.15 |  |
| 256k | 8.59 | 4.29 |  |

Memory total = weights + fp16 KV + 0.8 GB runtime/compute buffer (assumption). Add the vision projector if used. Fits = total at or under 11.5 GB on a 12 GB card; tight = 11.5-12.3 GB.

| Context | 4-bit total GB | 4-bit on 12 GB? | 8-bit total GB | 8-bit on 12 GB? | Note |
| --- | --- | --- | --- | --- | --- |
| 8k | 6.91 | yes | 10.60 | yes |  |
| 32k | 7.71 | yes | 11.40 | yes |  |
| 128k | 10.93 | yes | 14.62 | no |  |
| 256k | 15.23 | no | 18.92 | no |  |

256k fits only with q8_0 KV: 5.84 + 4.29 + 0.8 = 10.9 GB. With fp16 KV at 256k the total is 15.2 GB (no). At 8-bit weights even 32k is 11.7 GB (no), so 8-bit is short-context only (8k total 10.6 GB, tight). rigperdollar states 153K fp16 or 256K with 8-bit KV on 12 GB; the 256K q8 total here agrees.

## 6. Speed on RTX 3060 12 GB: measured or published, and what is not measured

| Context | Output tok/s | Prompt tok/s | Source and type |
| --- | --- | --- | --- |
| 1k | 53.5 | 1,479 | Measured, RAMGPT EXL3 4.0bpw, RTX 3060-only run |
| 8k | 49.0 | 1,511 | Measured, same run |
| 16k | 50.3 | 1,440 | Measured, same run |
| 32k / 128k / 256k | not measured | not measured | No measured source; Q5_K_M 262K ~47 / ~1,600 is a community X claim, not replicated |

The real measurement is an EXL3 4.0bpw build on the RTX 3060 (not llama.cpp): about 49-54 tok/s output and 1,440-1,511 tok/s prefill from 1k to 16k. The short-prompt figure is 55.8 tok/s. Because EXL3 is a different engine, llama.cpp Q4_K_M speed on this card still needs its own measurement. rigperdollar's 45 tok/s is an estimate.

**Not measured / owner's decision:** llama.cpp Q4_K_M speed at 8k, 32k, 128k and 256k; output at 32k-256k; and quality of the image path are not measured. Measure Q4_K_M with q8_0 KV at 8k/32k/128k/256k, then compare with Qwen3.5-9B and Ornith 9B. No model runs on this PC without the owner's go.

## 7. What can be edited

| Edit | Answer | Notes |
| --- | --- | --- |
| Full fine-tune | No on 12 GB: 9.4B BF16 is about 18.8 GB. | 12 GB card limit; judge memory before any run. |
| LoRA / QLoRA | QLoRA only; Qwen3.5 QLoRA support is conflicting (Unsloth says not recommended for Qwen3.5), bf16 LoRA needs more than 12 GB. | Check Unsloth / Transformers support for this architecture first. |
| Vocab resize | 248,320 tokens; resize possible, new tokens need training. | Needs matching embedding and output head; new tokens must be trained. |
| Layer surgery | Hard: hybrid GDN/full-attention layout. | Prune/add needs retraining; hybrid layers make it harder. |
| Tool-calling format | Qwen3.5 chat template with tools and thinking toggle; vision via `mmproj`. | Test with the repo chat template; keep parser and template matched. |

## 8. What it is weak at

- Only EXL3 measurements exist; llama.cpp speed at Q4_K_M is unknown.
- Q4 + fp16 KV cannot reach 256k on 12 GB; 256k needs q8_0 KV (10.9 GB, fits tight).
- 9B dense at ~49 tok/s is on the 50 tok/s line; lower quants or offload will drop below it.
- Xiaomi use notice is separate from MIT; read it before commercial redistribution.

## 9. Verdict for BubbaAI

A solid, MIT, 9B coding/agent fine-tune on the already-supported Qwen3.5 architecture. It is more capable than Qwen3.5-9B on SWE/tools and reaches 256k with q8_0 KV (10.9 GB). Main coding/agent challenger to Ornith 1.5 9B and Nanbeige 4.3 3B; measure llama.cpp speed first.

## 10. Sources (all read 2026-12-27)

- https://huggingface.co/XiaomiMiMo/MiMo-V2.6-Distill-Qwen-9B
- https://huggingface.co/XiaomiMiMo/MiMo-V2.6-Distill-Qwen-9B/raw/main/config.json
- https://huggingface.co/ramgpt/MiMo-V2.6-Distill-Qwen-9B-EXL3-4.0bpw
- https://ramgpt.org/articles/mimo-v2-6-distill-qwen-9b-exl3-benchmark
- https://rigperdollar.com/guides/best-local-llm-12gb-vram

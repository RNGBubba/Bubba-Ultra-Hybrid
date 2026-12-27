# OpenEuroLLM Prelude 9B (base)

> Pass 117 research note. Read 2026-12-27. Research only: no model was downloaded, loaded or run on the owner's PC.

## 1. Identity and licence

| Item | Value |
| --- | --- |
| HF repo id | `OpenEuroLLM/prelude-base` |
| Author | OpenEuroLLM consortium |
| Release date | 2026-12-03 (announcement; HF API created 2026-07-20) |
| Parameters | 9.10B stored, dense |
| Context | 262,144 native (trained at 4K, extended to 256K) |
| Mode | Base model only; instruction-tuned version pending; 36 European languages |

**Licence in plain words:**

- Apache 2.0: commercial use, modification, rename and redistribution allowed; no revenue cap.
- Duties: keep copyright, licence and NOTICE; state changes. No warranty.

## 2. Parameters, architecture, context

- Qwen3 architecture: 36 layers, hidden 4096, 32 Q / 8 KV heads, head dim 128, FFN 12,288, vocab 262,145, all full attention.
- Trained on about 10T tokens across 36 languages on the LUMI supercomputer; base only, no chat template or tool format yet.
- Uses a 256K SentencePiece BPE tokenizer.

## 3. Benchmarks (as published; not run here)

No benchmark table was copied in this pass. Base model: no instruct, tool or reasoning benchmark table exists yet. Do not compare it to instruct models.

## 4. Weight file sizes (4-bit and 8-bit)

| File / quant | Size | Note |
| --- | --- | --- |
| BF16 | about 18.2 GB | parameter estimate; no official GGUF checked |
| Q4 (estimate) | about 5.3 GB | estimate from parameter count; no official GGUF checked |
| Q8 (estimate) | about 9.4 GB | estimate from parameter count; no official GGUF checked |

## 5. KV cache and memory at 8k, 32k, 128k and 256k

**KV formula (fp16, 2 bytes per value):** `KV = layers x tokens x 2 (K and V) x n_kv_heads x head_dim x 2 bytes`, plus any fixed window state.

36 full layers x 8 KV heads x 128 dim x 2 x 2 bytes = 144 KiB per token. No sliding window.

| Context | KV fp16 GB | KV q8 (about half) GB | Note |
| --- | --- | --- | --- |
| 8k | 1.21 | 0.60 |  |
| 32k | 4.83 | 2.42 |  |
| 128k | 19.33 | 9.66 |  |
| 256k | 38.65 | 19.33 |  |

Memory total = weights + fp16 KV + 0.8 GB runtime/compute buffer (assumption). Add the vision projector if used. Fits = total at or under 11.5 GB on a 12 GB card; tight = 11.5-12.3 GB.

| Context | 4-bit total GB | 4-bit on 12 GB? | 8-bit total GB | 8-bit on 12 GB? | Note |
| --- | --- | --- | --- | --- | --- |
| 8k | 7.31 | yes | 11.41 | yes |  |
| 32k | 10.93 | yes | 15.03 | no |  |
| 128k | 25.43 | no | 29.53 | no |  |
| 256k | 44.75 | no | 48.85 | no |  |

At 4-bit + fp16 KV: 8k is 7.3 GB (yes), 32k is 10.9 GB (tight, within 11.5), 128k is 29.0 GB (no), 256k is 54.0 GB (no). With q8_0 KV, 128k is 10.5 GB (tight, fits) and 256k is 20.2 GB (no). With q4_0 KV, 256k is 10.5 GB (fits by memory, unverified quality). At 8-bit weights + fp16 KV, 8k is 11.6 GB (no/tight). Weight sizes are estimates.

## 6. Speed on RTX 3060 12 GB: measured or published, and what is not measured

| Context | Output tok/s | Prompt tok/s | Source and type |
| --- | --- | --- | --- |
| all contexts | not measured | not measured | No RTX 3060 measurement or published run found |

No 3060 measurement was found. A 9.1B dense model with 144 KiB/token KV is memory-bound at long context; no speed is claimed.

**Not measured / owner's decision:** All speed rows and real quant sizes. If the owner wants a European base, measure Q4_K_M at 8k/32k, and test q8_0 KV at 128k. No model runs on this PC without the owner's go.

## 7. What can be edited

| Edit | Answer | Notes |
| --- | --- | --- |
| Full fine-tune | No on 12 GB with optimizer: 9.1B BF16 is 18.2 GB weights. | 12 GB card limit; judge memory before any run. |
| LoRA / QLoRA | QLoRA may fit on 12 GB (Qwen3 architecture); bf16 LoRA likely too big. | Check Unsloth / Transformers support for this architecture first. |
| Vocab resize | 262,145 SentencePiece tokens; resize is especially expensive, needs new token training. | Needs matching embedding and output head; new tokens must be trained. |
| Layer surgery | Hard: full-attention dense; 36 layers. | Prune/add needs retraining; hybrid/MoE layers make it harder. |
| Tool-calling format | No tool template yet; needs instruction tuning first. | Test with the repo chat template; keep parser and template matched. |

## 8. What it is weak at

- Base only: needs full instruction tuning before it can be a Bubba brain.
- Huge KV (144 KiB/token): 128k needs q8_0 KV on 12 GB, 256k needs q4_0 KV; fp16 caps at about 32k.
- No 3060 speed measurement; no instruct/tool benchmarks.
- New project (announcement Dec 2026); ecosystem support and GGUF sizes not yet checked.

## 9. Verdict for BubbaAI

Not a ready Bubba brain. It is an Apache-2.0 European-language base with good openness, but base-only status and 144 KiB/token KV make it a research/instruction-tuning project, not a 12 GB daily driver.

## 10. Sources (all read 2026-12-27)

- https://huggingface.co/OpenEuroLLM/prelude-base
- https://huggingface.co/OpenEuroLLM/prelude-base/raw/main/config.json
- https://openeurollm.eu/prelude
- https://openeurollm.eu/blog/prelude-announcement

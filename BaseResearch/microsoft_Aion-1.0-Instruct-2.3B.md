# Microsoft Aion-1.0-Instruct-2.3B

> Pass 117 research note. Read 2026-12-27. Research only: no model was downloaded, loaded or run on the owner's PC.

## 1. Identity and licence

| Item | Value |
| --- | --- |
| HF repo id | `microsoft/Aion-1.0-Instruct-2.3B` |
| Author | Microsoft |
| Release date | 2026-11-18 (HF API created) |
| Parameters | 2.29B stored, dense, tied embeddings |
| Context | 32,768 native |
| Mode | Chat/instruct; English + 7 languages; custom code (`trust_remote_code=True`) |

**Licence in plain words:**

- MIT: commercial use, modification, rename and redistribution allowed; no revenue cap.
- Duties: keep copyright and licence notice. No warranty.

## 2. Parameters, architecture, context

- 28 layers: 21 sliding-window (window 2,048) + 7 full-attention layers; hidden 2048; 24 Q / 8 KV heads, head dim 128; vocab 200,029; tied embeddings.
- Model type `aion_instruct`; needs `trust_remote_code=True` for Transformers. No MoE, no vision, no MTP.
- Context is only 32,768; the 128k/256k columns below are extrapolated and outside the trained window.

## 3. Benchmarks (as published; not run here)

| Area | Benchmark | Score |
| --- | --- | --- |
| General | MMLU | 55.15 |
| General | MMLU-Pro | 33.35 |
| Multilingual | MMMU | 45.51 |
| Science | GPQA | 28.18 |
| Math | GSM8K | 74.91 |
| Math | GSM-Plus | 49.56 |
| Math | MATH-500 | 48.00 |
| Instruction | IFEval | 83.90 |
| Instruction | IFBench | 32.00 |
| Multilingual | Multi-IF | 64.70 |
| Translation | chrF++ | 43.18 |

## 4. Weight file sizes (4-bit and 8-bit)

| File / quant | Size | Note |
| --- | --- | --- |
| BF16 | about 4.6 GB | gpuwerk lists 4.6 GB as smallest build checked; 2.29B x 2 bytes = 4.58 GB |
| Q4 (estimate) | about 1.4 GB | estimate from parameter count; no official GGUF size checked |
| Q8 (estimate) | about 2.5 GB | estimate from parameter count; no official GGUF size checked |

## 5. KV cache and memory at 8k, 32k, 128k and 256k

**KV formula (fp16, 2 bytes per value):** `KV = layers x tokens x 2 (K and V) x n_kv_heads x head_dim x 2 bytes`, plus any fixed window state.

7 full layers x 8 KV heads x 128 dim x 2 x 2 bytes = 28 KiB per token. Sliding layers: 21 x 4 KiB per token x 2,048 window = 168 MiB fixed.

| Context | KV fp16 GB | KV q8 (about half) GB | Note |
| --- | --- | --- | --- |
| 8k | 0.41 | 0.21 |  |
| 32k | 1.12 | 0.56 |  |
| 128k | 3.93 | 1.97 | beyond native context (extrapolated) |
| 256k | 7.69 | 3.85 | beyond native context (extrapolated) |

Memory total = weights + fp16 KV + 0.8 GB runtime/compute buffer (assumption). Add the vision projector if used. Fits = total at or under 11.5 GB on a 12 GB card; tight = 11.5-12.3 GB.

| Context | 4-bit total GB | 4-bit on 12 GB? | 8-bit total GB | 8-bit on 12 GB? | Note |
| --- | --- | --- | --- | --- | --- |
| 8k | 2.61 | yes | 3.71 | yes |  |
| 32k | 3.32 | yes | 4.42 | yes |  |
| 128k | 6.13 | yes | 7.23 | yes | beyond native context (extrapolated) |
| 256k | 9.89 | yes | 10.99 | yes | beyond native context (extrapolated) |

At 4-bit even 256k is 10.0 GB (fits estimate), but the model was only trained to 32k; do not expect usable quality there. 8-bit fits 256k at 11.1 GB. Weight sizes are estimates; verify any real GGUF.

## 6. Speed on RTX 3060 12 GB: measured or published, and what is not measured

| Context | Output tok/s | Prompt tok/s | Source and type |
| --- | --- | --- | --- |
| all contexts | not measured | not measured | No RTX 3060 measurement or published run found |

No real 3060 measurement was found. Do not use calculator numbers for a decision on this model.

**Not measured / owner's decision:** Everything speed-related on RTX 3060. If it is to be considered, measure Q4_K_M and Q8_0 at 4k/8k/32k with prompt and output tok/s and VRAM. No model runs on this PC without the owner's go.

## 7. What can be edited

| Edit | Answer | Notes |
| --- | --- | --- |
| Full fine-tune | No on 12 GB with optimizer: 2.29B BF16 is 4.6 GB weights; full state is larger. | 12 GB card limit; judge memory before any run. |
| LoRA / QLoRA | LoRA/QLoRA should fit easily; custom code must be supported by the trainer. | Check Unsloth / Transformers support for this architecture first. |
| Vocab resize | 200,029 tokens; resize possible, new tokens need training. | Needs matching embedding and output head; new tokens must be trained. |
| Layer surgery | Hard: custom sliding/full attention layout. | Prune/add needs retraining; hybrid layers make it harder. |
| Tool-calling format | Tool calling is not stated on the card; test the chat template before use. | Test with the repo chat template; keep parser and template matched. |

## 8. What it is weak at

- Weak scores: MMLU-Pro 33.35, GPQA 28.18, IFBench 32.00.
- Only 32K context; 256k columns are extrapolation only.
- No 3060 speed measurement at all.
- Requires `trust_remote_code=True`; small ecosystem.

## 9. Verdict for BubbaAI

Not a main brain. It is tiny and MIT, but scores are low for 2026 and there is no 3060 speed data. Keep as an optional very small utility/classifier candidate only after a real task test.

## 10. Sources (all read 2026-12-27)

- https://huggingface.co/microsoft/Aion-1.0-Instruct-2.3B
- https://huggingface.co/microsoft/Aion-1.0-Instruct-2.3B/raw/main/config.json
- https://gpuwerk.com/blog/open-weight-llm-releases-november-2026

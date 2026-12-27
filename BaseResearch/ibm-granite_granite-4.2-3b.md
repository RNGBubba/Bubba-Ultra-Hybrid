# IBM Granite 4.2 3B

> Pass 117 research note. Read 2026-12-27. Research only: no model was downloaded, loaded or run on the owner's PC.

## 1. Identity and licence

| Item | Value |
| --- | --- |
| HF repo ids | `ibm-granite/granite-4.2-3b`; GGUF `ibm-granite/granite-4.2-3b-GGUF` |
| Author | IBM |
| Release date | 2026-08-07 (HF API created; release Aug 25 2026) |
| Parameters | 3.66B stored (3B class, dense) |
| Context | 131,072 native; 512K extension claimed |
| Mode | Thinking / non-thinking / low-effort; tool calling; 12 languages |

**Licence in plain words:**

- Apache 2.0: commercial use, modification, rename and redistribution allowed; no revenue cap.
- Duties: keep copyright, licence and NOTICE; state changes. No warranty.

## 2. Parameters, architecture, context

- 40 layers, hidden 2560, 40 Q / 8 KV heads, head dim 64, MLP 8192, untied embeddings. All layers full attention (no sliding window).
- Thinking effort modes and tool calling built in; Granite 4.2 family also has an 8B sibling already covered by `ibm-granite_granite-4.2-8b.md`.
- KV is large for its size because 40 full-attention layers use 80 KiB/token; use q8_0 or q4_0 KV for long context.

## 3. Benchmarks (as published; not run here)

| Area | Benchmark | Score |
| --- | --- | --- |
| Agentic/tools | tau3-bench | 45.78 |
| Tools | BFCL v4 | 52.41 |
| Work | ProfBench | 32.10 |
| Math | AIME 2025 | 78.33 |
| Math | HMMT Feb 2025 | 66.67 |
| Science | GPQA | 54.80 |
| Coding | LiveCodeBench v6 | 69.71 |
| Coding | SciCode | 24.11 |
| General | MMLU-Pro | 67.84 |
| Instruction | IFBench | 74.33 |
| Long context | RULER 64K | 67.52 |
| Long context | RULER 128K | 55.30 |

## 4. Weight file sizes (4-bit and 8-bit)

| File / quant | Size | Note |
| --- | --- | --- |
| Q4_K_M GGUF | 2.24 GB | IBM GGUF; 4-bit table uses this |
| Q8_0 GGUF | 3.89 GB | IBM GGUF; 8-bit table uses this |
| Q4_0 / Q5_K_M / Q6_K | 2.13 / 2.61 / 3.01 GB | IBM GGUF ladder |
| BF16 | about 7.3 GB | parameter estimate |

## 5. KV cache and memory at 8k, 32k, 128k and 256k

**KV formula (fp16, 2 bytes per value):** `KV = layers x tokens x 2 (K and V) x n_kv_heads x head_dim x 2 bytes`, plus any fixed window state.

40 full layers x 8 KV heads x 64 dim x 2 x 2 bytes = 80 KiB per token. No sliding window; nothing is capped.

| Context | KV fp16 GB | KV q8 (about half) GB | Note |
| --- | --- | --- | --- |
| 8k | 0.67 | 0.34 |  |
| 32k | 2.68 | 1.34 |  |
| 128k | 10.74 | 5.37 |  |
| 256k | 21.47 | 10.74 | beyond native context (extrapolated) |

Memory total = weights + fp16 KV + 0.8 GB runtime/compute buffer (assumption). Add the vision projector if used. Fits = total at or under 11.5 GB on a 12 GB card; tight = 11.5-12.3 GB.

| Context | 4-bit total GB | 4-bit on 12 GB? | 8-bit total GB | 8-bit on 12 GB? | Note |
| --- | --- | --- | --- | --- | --- |
| 8k | 3.71 | yes | 5.36 | yes |  |
| 32k | 5.72 | yes | 7.37 | yes |  |
| 128k | 13.78 | no | 15.43 | no |  |
| 256k | 24.51 | no | 26.16 | no | beyond native context (extrapolated) |

With fp16 KV, 128k is 13.4 GB (no). Use q8_0 KV: 128k total is 2.24 + 5.24 + 0.8 = 8.3 GB (yes); 256k q8_0 KV is 2.24 + 10.49 + 0.8 = 13.5 GB (no). With q4_0 KV, 256k is 2.24 + 5.24 + 0.8 = 8.3 GB (fits), but 256k is far beyond the 128K native window (512K extension is claimed by IBM, quality unverified).

## 6. Speed on RTX 3060 12 GB: measured or published, and what is not measured

| Context | Output tok/s | Prompt tok/s | Source and type |
| --- | --- | --- | --- |
| Short, NVFP4 | 105.3 | not measured | Measured, localmaxxing RTX 3060, NVFP4 GGUF, llama.cpp |
| 8k / 16k / 32k / 64k / 80k | see rows | 2,775 / 2,277 / 1,683 / 1,104 / 941 | Measured prefill, localmaxxing RTX 3060 NVFP4 run |
| 16k | 70.4 | 2,277 | Measured, same run |
| 32k | 52.6 | 1,683 | Measured, same run |
| 64k / 80k | 34.7 / 29.8 | 1,104 / 941 | Measured, same run |
| 128k / 256k | not measured | not measured | No source |

LocalMaxxing has a full measured 3060 grid for the NVFP4 build: 105.3 tok/s at short prompt, 70.4 at 16k, 52.6 at 32k, 34.7 at 64k, 29.8 at 80k, with prefill 2,775 down to 941 tok/s. These are NVFP4, not Q4_K_M; Q4_K_M may differ. No measurement past 80k.

**Not measured / owner's decision:** Q4_K_M speed specifically (the grid is NVFP4); output/prompt at 128k and 256k; q8_0/q4_0 KV speed; the 512K extension. Measure Q4_K_M at 8k/32k/128k with q8_0 KV and at 256k with q4_0 KV. No model runs on this PC without the owner's go.

## 7. What can be edited

| Edit | Answer | Notes |
| --- | --- | --- |
| Full fine-tune | No on 12 GB with optimizer: 3.66B BF16 is about 7.3 GB weights. | 12 GB card limit; judge memory before any run. |
| LoRA / QLoRA | LoRA/QLoRA fits; Granite is supported in Unsloth for sibling models; confirm 4.2-3B. | Check Unsloth / Transformers support for this architecture first. |
| Vocab resize | Resize possible; new tokens need training (untied embeddings/head). | Needs matching embedding and output head; new tokens must be trained. |
| Layer surgery | Hard: dense full-attention; depth prune needs retraining. | Prune/add needs retraining; hybrid layers make it harder. |
| Tool-calling format | Granite chat template with built-in tools; test parser in llama.cpp/Ollama. | Test with the repo chat template; keep parser and template matched. |

## 8. What it is weak at

- KV is 80 KiB/token: fp16 128k does not fit; long context needs q8_0 or q4_0 KV.
- Only NVFP4 speed was measured; Q4_K_M speed is unmeasured.
- 512K extension is not verified and 256k needs q4 KV on 12 GB.
- 3.66B dense capacity; SciCode 24.11 and GPQA 54.8 trail larger models.

## 9. Verdict for BubbaAI

Best small all-round package after Nanbeige: measured 52.6 tok/s at 32k and 2,775 tok/s prefill at 8k, Q4_K_M 2.24 GB, 128k fits with q8_0 KV (8.3 GB), Apache 2.0, tools and thinking modes. A strong fast main-or-worker candidate; measure Q4_K_M and 128k speed first.

## 10. Sources (all read 2026-12-27)

- https://huggingface.co/ibm-granite/granite-4.2-3b
- https://huggingface.co/ibm-granite/granite-4.2-3b/raw/main/config.json
- https://huggingface.co/ibm-granite/granite-4.2-3b-GGUF
- https://www.localmaxxing.com/hi/inference-benchmarks/cmvvfsodz0q19s601zg2oj477
- https://www.localmaxxing.com/nl/inference-benchmarks/cmvwl0atc0475oa01f9qy2zr6
- https://gpt-compute.com/hardware/rtx-3060

# Mistral Ministral 3 3B Instruct 2512

> Pass 117 research note. Read 2026-12-27. Research only: no model was downloaded, loaded or run on the owner's PC.

## 1. Identity and licence

| Item | Value |
| --- | --- |
| HF repo ids | `mistralai/Ministral-3-3B-Instruct-2512`; GGUF `mistralai/Ministral-3-3B-Instruct-2512-GGUF` |
| Author | Mistral AI |
| Release date | 2 December 2025 (docs 25.12; HF API created 2025-10-31, updated Nov 2026) |
| Parameters | 3.85B stored: 3.4B language model + 0.4B vision encoder |
| Context | 262,144 (256K) |
| Mode | Text + image in; instruct; base and reasoning siblings exist |

**Licence in plain words:**

- Apache 2.0: commercial use, modification, rename and redistribution allowed; no revenue cap.
- Duties: keep copyright, licence and NOTICE; state changes. No warranty.

## 2. Parameters, architecture, context

- Language model: 26 layers, hidden 3072, 32 Q / 8 KV heads, head dim 128, FFN 9216, vocab 131,072, tied embeddings. All layers full attention (no sliding window).
- Vision encoder adds about 0.4B; text-only serving is possible if the runtime supports it. Context 256K; family includes Base, Instruct and Reasoning variants.
- Already covered sibling: `mistralai_Ministral-3-8B-Instruct-2512.md`.

## 3. Benchmarks (as published; not run here)

No benchmark table was copied in this pass. The family benchmark table was not copied in this pass; see the Mistral 3 paper and docs. The measured 3060 speed is the reason to include it.

## 4. Weight file sizes (4-bit and 8-bit)

| File / quant | Size | Note |
| --- | --- | --- |
| Q4_K_M GGUF | 2.15 GB | official Mistral GGUF; 4-bit table uses this |
| Q4_0 GGUF | 2.05 GB | unsloth GGUF |
| Q8_0 GGUF | 3.65 GB | official Mistral GGUF; 8-bit table uses this |
| BF16 | about 7.7 GB | parameter estimate |

## 5. KV cache and memory at 8k, 32k, 128k and 256k

**KV formula (fp16, 2 bytes per value):** `KV = layers x tokens x 2 (K and V) x n_kv_heads x head_dim x 2 bytes`, plus any fixed window state.

26 full layers x 8 KV heads x 128 dim x 2 x 2 bytes = 104 KiB per token. No sliding window; nothing capped.

| Context | KV fp16 GB | KV q8 (about half) GB | Note |
| --- | --- | --- | --- |
| 8k | 0.87 | 0.44 |  |
| 32k | 3.49 | 1.74 |  |
| 128k | 13.96 | 6.98 |  |
| 256k | 27.92 | 13.96 |  |

Memory total = weights + fp16 KV + 0.8 GB runtime/compute buffer (assumption). Add the vision projector if used. Fits = total at or under 11.5 GB on a 12 GB card; tight = 11.5-12.3 GB.

| Context | 4-bit total GB | 4-bit on 12 GB? | 8-bit total GB | 8-bit on 12 GB? | Note |
| --- | --- | --- | --- | --- | --- |
| 8k | 3.82 | yes | 5.32 | yes |  |
| 32k | 6.44 | yes | 7.94 | yes |  |
| 128k | 16.91 | no | 18.41 | no |  |
| 256k | 30.87 | no | 32.37 | no |  |

At 4-bit + fp16 KV: 32k is 6.5 GB (yes), 128k is 16.7 GB (no), 256k is 30.0 GB (no). With q8_0 KV: 128k is 2.15 + 6.8 + 0.8 = 9.8 GB (yes), 256k is 2.15 + 13.6 + 0.8 = 16.6 GB (no). With q4_0 KV, 256k is 2.15 + 6.8 + 0.8 = 9.8 GB (fits, estimated). At 8-bit weights: 32k fp16 KV total 7.9 GB (yes), 128k q8 KV 11.2 GB (tight), 256k q8 KV 18.0 GB (no).

## 6. Speed on RTX 3060 12 GB: measured or published, and what is not measured

| Context | Output tok/s | Prompt tok/s | Source and type |
| --- | --- | --- | --- |
| 512-token prompt | 115.0 | 4,114.4 | Measured, LocalMaxxing, RTX 3060 12 GB, llama.cpp, Q4_K_M, f16 KV, 512 depth |
| 8k depth | 90.0 | 3,454.0 | Measured, LocalMaxxing, RTX 3060 12 GB, llama.cpp, Q4_K_M, f16 KV, 8k context |
| 4.6k, Q8_0 | 77.9 | about 4,200 | Measured, LocalMaxxing, RTX 3060 12 GB, Q8_0, peak VRAM 5.7 GB |
| 32k / 128k / 256k | not measured | not measured | No source |

LocalMaxxing has several real RTX 3060 runs: Q4_K_M gives 115 tok/s output / 4,114 tok/s prompt at 512 depth and 90.0 / 3,454 at 8k depth; Q8_0 gives 77.9 / about 4,200 at 4.6k with 5.7 GB peak VRAM. The gpt-compute 86 tok/s figure is a calculator estimate, not a measurement. No measured rows past 8k.

**Not measured / owner's decision:** Output and prompt at 32k, 128k and 256k (with q8_0 and q4_0 KV); vision memory; Q4_K_M at 128k. Measure Q4_K_M at 8k/32k/128k with q8_0 KV and at 256k with q4_0 KV. No model runs on this PC without the owner's go.

## 7. What can be edited

| Edit | Answer | Notes |
| --- | --- | --- |
| Full fine-tune | No on 12 GB with optimizer: 3.4B LM BF16 is 6.8 GB, vision adds 0.8 GB. | 12 GB card limit; judge memory before any run. |
| LoRA / QLoRA | LoRA/QLoRA fits on the language tower; Mistral 3 support in Unsloth should be checked. | Check Unsloth / Transformers support for this architecture first. |
| Vocab resize | 131,072 tokens; resize possible, new tokens need training. | Needs matching embedding and output head; new tokens must be trained. |
| Layer surgery | Hard: full-attention dense LM; vision tower separate. | Prune/add needs retraining; hybrid/MoE layers make it harder. |
| Tool-calling format | Mistral tool-calling template; test parser; vision needs mmproj in llama.cpp. | Test with the repo chat template; keep parser and template matched. |

## 8. What it is weak at

- KV 104 KiB/token: fp16 128k does not fit; long context needs q8_0 or q4_0 KV.
- Measured only to 8k on the 3060; no 32k-256k speed data.
- 3.85B capacity; vision and tool quality not evaluated here.
- At 256k even q4_0 KV is an estimate and beyond proven speed; native 256K is trained but memory-bound.

## 9. Verdict for BubbaAI

Best fast vision-capable small model in this pass: measured 90 tok/s and 3,454 prefill at 8k with Q4_K_M, Apache 2.0, 256k window, 2.15 GB Q4 file. A strong fast worker/sidecar up to 32k-128k; verify long-context speed and q4 KV quality.

## 10. Sources (all read 2026-12-27)

- https://huggingface.co/mistralai/Ministral-3-3B-Instruct-2512
- https://huggingface.co/mistralai/Ministral-3-3B-Instruct-2512/raw/main/config.json
- https://huggingface.co/mistralai/Ministral-3-3B-Instruct-2512-GGUF
- https://www.localmaxxing.com/en/runs/cmryelza2030ao401m6hrbfii/ministral-3-3b-instruct-2512-q4-k-m-rtx-3060-90-tps
- https://www.localmaxxing.com/en/runs/cmryelyi30301o401ig5y4wwq/ministral-3-3b-instruct-2512-q4-k-m-rtx-3060-115-5-tps
- https://www.localmaxxing.com/en/runs/cmrz00gbc05hpo401wbctp4ko/ministral-3-3b-instruct-2512-q8-0-rtx-3060-77-9-tps
- https://docs.mistral.ai/models/ministral-3-3b-25-12
- https://mistral.ai/news/mistral-3

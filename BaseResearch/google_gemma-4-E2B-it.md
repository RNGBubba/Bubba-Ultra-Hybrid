# Gemma 4 E2B (google/gemma-4-E2B-it)

> Pass 117 research note. Read 2026-12-27. Research only: no model was downloaded, loaded or run on the owner's PC.

## 1. Identity and licence

| Item | Value |
| --- | --- |
| HF repo id | `google/gemma-4-E2B-it` |
| Author | Google DeepMind |
| Release date | 2026-03-02 (HF API created) |
| Parameters | 5.12B stored (gemma.ai: 2.3B effective, 5.1B with PLE embeddings) |
| Context | 131,072 native; 256k is extrapolated |
| Mode | Text, image and audio in; text out; thinking/non-thinking |

**Licence in plain words:**

- Apache 2.0: commercial use, modification, rename and redistribution are allowed, with no revenue cap.
- Duties: keep the copyright, licence and NOTICE text; state changes in modified files. No trademark rights; no warranty.

## 2. Parameters, architecture, context

- 35 layers: 28 sliding-window (window 512) and 7 full-attention layers. Only the first 15 layers hold KV (config `num_kv_shared_layers=20`), so KV is 12 sliding layers + 3 full layers.
- Hidden 1536. Sliding attention: 8 Q heads, 1 KV head, head dim 256. Full attention: 1 KV head, global head dim 512.
- Vision encoder (~150M) and audio encoder (~300M) are separate towers. Vocab 262,144; tied embeddings.
- Selective attention and Per-Layer Embeddings (PLE) are why stored 5.1B act like about 2.3B per token. This is dense, not MoE.

## 3. Benchmarks (as published; not run here)

| Area | Benchmark | Score |
| --- | --- | --- |
| General | MMLU-Pro | 60.0 |
| Coding | LiveCodeBench v6 | 44.0 |
| Science | GPQA | 43.4 |
| Tools | TAU2 | 24.5 |
| Vision | MMMU-Pro | 44.2 |
| Long context | MRCR v2, 128k | 19.1 |

## 4. Weight file sizes (4-bit and 8-bit)

| File / quant | Size | Note |
| --- | --- | --- |
| BF16 GGUF | 9.31 GB | unsloth |
| Q4_0 GGUF | 2.84 GB | ggml-org, measured in cherryquant run |
| Q4_K_M GGUF | 3.11 GB | unsloth; 4-bit table uses this |
| Q8_0 GGUF | 4.97 GB | ggml-org; 8-bit table uses this |
| mmproj Q8_0 (vision/audio) | 0.56 GB | adds to memory when multimodal is on |
| MTP head Q8_0 | 0.10 GB | speculative draft head, separate file |

## 5. KV cache and memory at 8k, 32k, 128k and 256k

**KV formula (fp16, 2 bytes per value):** `KV = layers x tokens x 2 (K and V) x n_kv_heads x head_dim x 2 bytes`, plus any fixed window state.

Sliding layers are capped at 512 tokens. Full layers: 3 x 1 KV head x 512 dim x 2 (K,V) x 2 bytes = 6 KiB per token. Sliding layers: 12 x 1 x 256 x 2 x 2 = 12 KiB per token, capped at 512 -> 6 MiB fixed.

| Context | KV fp16 GB | KV q8 (about half) GB | Note |
| --- | --- | --- | --- |
| 8k | 0.06 | 0.03 |  |
| 32k | 0.21 | 0.10 |  |
| 128k | 0.81 | 0.41 |  |
| 256k | 1.62 | 0.81 | beyond native context (extrapolated) |

Memory total = weights + fp16 KV + 0.8 GB runtime/compute buffer (assumption). Add the vision projector if used. Fits = total at or under 11.5 GB on a 12 GB card; tight = 11.5-12.3 GB.

| Context | 4-bit total GB | 4-bit on 12 GB? | 8-bit total GB | 8-bit on 12 GB? | Note |
| --- | --- | --- | --- | --- | --- |
| 8k | 3.97 | yes | 5.83 | yes |  |
| 32k | 4.12 | yes | 5.98 | yes |  |
| 128k | 4.72 | yes | 6.58 | yes |  |
| 256k | 5.53 | yes | 7.39 | yes | beyond native context (extrapolated) |

At 256k (beyond the 128K native window) the model still fits on the card at 4-bit and 8-bit. Multimodal use adds 0.56-0.99 GB for the projector.

## 6. Speed on RTX 3060 12 GB: measured or published, and what is not measured

| Context | Output tok/s | Prompt tok/s | Source and type |
| --- | --- | --- | --- |
| 512-token prompt | 149.13 | ~13,720 | Measured, cherryquant 2026-11-21, RTX 3060 12 GB, llama.cpp b12597, Q4_0 |
| 4k | 143.10 | not measured | Measured, same run |
| 16k | 132.16 | not measured | Measured, same run |
| 32k / 128k / 256k | not measured | not measured | No source found |

One measured 3060 run exists (cherryquant). It reports output speed at a short prompt, 4k and 16k, plus one prefill figure (~13,720 tok/s for a 512-token prompt). The canrunllm 133.3 tok/s figure is a calculator estimate, not a measurement.

**Not measured / owner's decision:** Prompt speed at 4k, 16k and 32k, and output at 32k, 128k and 256k, are not measured. Measure on the card with llama.cpp Q4_K_M and q8_0 KV at 8k, 32k, 128k and 256k, plus the multimodal projector memory. No model runs on this PC without the owner's go.

## 7. What can be edited

| Edit | Answer | Notes |
| --- | --- | --- |
| Full fine-tune | No on 12 GB: 5.12B BF16 is 9.3 GB before optimizer state. | 12 GB card limit; judge memory before any run. |
| LoRA / QLoRA | QLoRA is the practical route (Unsloth supports Gemma family; confirm E2B text-only target). | Check Unsloth / Transformers support for this architecture first. |
| Vocab resize | 262,144 tokens, tied embeddings; possible, needs retraining. | Needs matching embedding and output head; new tokens must be trained. |
| Layer surgery | Hard: attention layout and KV sharing are tied to the PLE design. | Prune/add needs retraining; hybrid layers make it harder. |
| Tool-calling format | Gemma chat template with native tool/function format; test parser in llama.cpp. | Test with the repo chat template; keep parser and template matched. |

## 8. What it is weak at

- Small effective capacity: LiveCodeBench 44 and MMLU-Pro 60 are below 4B-class leaders; MRCR at 128k is only 19.1.
- Only one RTX 3060 source; nothing measured past 16k or for prompt speed at long context.
- Audio/vision needs the extra projector; audio quality not evaluated here.
- 256k is extrapolation beyond the 128K native window.

## 9. Verdict for BubbaAI

Not a main brain. It is the fastest small multimodal helper found (143 tok/s at 4k, 132 at 16k) and the 18 KiB/token KV means 256k fits with Q8 weights (7.4 GB total). Useful as a vision/audio sidecar or fast drafter; do not expect top coding or agent scores.

## 10. Sources (all read 2026-12-27)

- https://huggingface.co/google/gemma-4-E2B-it
- https://huggingface.co/google/gemma-4-E2B-it/raw/main/config.json
- https://gemma.ai/models/gemma-4
- https://cherryquant.com/2026/11/21/rtx3060-gemma4-e2b-local-review-20261121
- https://huggingface.co/ggml-org/gemma-4-E2B-it-GGUF
- https://huggingface.co/unsloth/gemma-4-E2B-it-GGUF
- https://canrunllm.com/gpu/rtx-3060-12gb

# AllenAI OLMicro-2.7B (base)

> Pass 117 research note. Read 2026-12-27. Research only: no model was downloaded, loaded or run on the owner's PC.

## 1. Identity and licence

| Item | Value |
| --- | --- |
| HF repo id | `allenai/olmicro-2.7b-base` |
| Author | Allen Institute for AI (Ai2) |
| Release date | 2026-11-15 (HF API created; launch Nov 30 2026) |
| Parameters | 2.69B stored (2.53B non-embedding), dense hybrid |
| Context | 65,536 native |
| Mode | Base language model only; no instruct or safety tuning |

**Licence in plain words:**

- Apache 2.0: commercial use, modification, rename and redistribution allowed; no revenue cap.
- Duties: keep copyright, licence and NOTICE; state changes. No warranty.

## 2. Parameters, architecture, context

- 30 layers: 24 Gated DeltaNet linear-attention + 6 full-attention (4:1); hidden 1536; 16 Q / 8 KV heads, head dim 128; vocab 100,352; untied embeddings.
- Model type `olmicro`. Part of a 5-size family (275M, 450M, 810M, 1.4B, 2.7B) with 638 intermediate checkpoints and 5.27T training tokens.
- Full open recipe (data, code, checkpoints) per Ai2 blog. No vision, no MTP, no tool template.

## 3. Benchmarks (as published; not run here)

No benchmark table was copied in this pass. Base model only: no instruct/chat benchmark table is published. It needs instruction tuning before normal assistant use.

## 4. Weight file sizes (4-bit and 8-bit)

| File / quant | Size | Note |
| --- | --- | --- |
| BF16 | about 5.4 GB | 2.69B x 2 bytes; no official GGUF checked |
| Q4 (estimate) | about 1.5 GB | estimate from parameter count; no official GGUF checked |
| Q8 (estimate) | about 2.9 GB | estimate from parameter count; no official GGUF checked |

## 5. KV cache and memory at 8k, 32k, 128k and 256k

**KV formula (fp16, 2 bytes per value):** `KV = layers x tokens x 2 (K and V) x n_kv_heads x head_dim x 2 bytes`, plus any fixed window state.

6 full layers x 8 KV heads x 128 dim x 2 x 2 bytes = 24 KiB per token (matches Ai2's published 24 KiB/token at 16-bit). Linear layers hold fixed state not counted.

| Context | KV fp16 GB | KV q8 (about half) GB | Note |
| --- | --- | --- | --- |
| 8k | 0.20 | 0.10 |  |
| 32k | 0.81 | 0.40 |  |
| 128k | 3.22 | 1.61 | beyond native context (extrapolated) |
| 256k | 6.44 | 3.22 | beyond native context (extrapolated) |

Memory total = weights + fp16 KV + 0.8 GB runtime/compute buffer (assumption). Add the vision projector if used. Fits = total at or under 11.5 GB on a 12 GB card; tight = 11.5-12.3 GB.

| Context | 4-bit total GB | 4-bit on 12 GB? | 8-bit total GB | 8-bit on 12 GB? | Note |
| --- | --- | --- | --- | --- | --- |
| 8k | 2.50 | yes | 3.90 | yes |  |
| 32k | 3.11 | yes | 4.51 | yes |  |
| 128k | 5.52 | yes | 6.92 | yes | beyond native context (extrapolated) |
| 256k | 8.74 | yes | 10.14 | yes | beyond native context (extrapolated) |

At 4-bit, 64k native is 3.1 GB total (easy); 256k extrapolated is 8.7 GB (fits, but far beyond the trained 64K window). 8-bit at 64k is 4.5 GB. Weight sizes are estimates.

## 6. Speed on RTX 3060 12 GB: measured or published, and what is not measured

| Context | Output tok/s | Prompt tok/s | Source and type |
| --- | --- | --- | --- |
| all contexts | not measured | not measured | No RTX 3060 measurement or published run found |

No 3060 measurement was found. Expected to be fast at 2.69B, but no number is claimed here.

**Not measured / owner's decision:** All speed rows and real quant file sizes. Measure Q4_K_M at 8k/32k/64k if this base is chosen, including prompt tok/s. No model runs on this PC without the owner's go.

## 7. What can be edited

| Edit | Answer | Notes |
| --- | --- | --- |
| Full fine-tune | No on 12 GB with optimizer: 2.69B BF16 is 5.4 GB weights; full training state exceeds the card. | 12 GB card limit; judge memory before any run. |
| LoRA / QLoRA | LoRA/QLoRA fits easily at 4-bit; this is the intended use of a fully open base. | Check Unsloth / Transformers support for this architecture first. |
| Vocab resize | 100,352 tokens; resize is straightforward, new tokens need training. | Needs matching embedding and output head; new tokens must be trained. |
| Layer surgery | Hard: Gated DeltaNet + attention layout; code and checkpoints are open for research. | Prune/add needs retraining; hybrid layers make it harder. |
| Tool-calling format | No built-in tool format: add one in instruction tuning. | Test with the repo chat template; keep parser and template matched. |

## 8. What it is weak at

- Base only: it will not follow instructions or call tools without training.
- No 3060 speed measurement and no published GGUF sizes checked.
- 65K context; smaller than 2026 assistant models on knowledge tasks.
- English-centric? The release is a research base; check data mix before use.

## 9. Verdict for BubbaAI

Not a ready Bubba brain. It is the best base in this pass for research or further pretraining because the data, code and 638 checkpoints are open, and 24 KiB/token KV is good. Useful only if the owner wants to train a custom small model from scratch.

## 10. Sources (all read 2026-12-27)

- https://huggingface.co/allenai/olmicro-2.7b-base
- https://huggingface.co/allenai/olmicro-2.7b-base/raw/main/config.json
- https://allenai.org/blog/olmicro
- https://allenai.org/papers/olmicro

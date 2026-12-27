# SenseNova-Loop-9B

> Pass 117 research note. Read 2026-12-27. Research only: no model was downloaded, loaded or run on the owner's PC.

## 1. Identity and licence

| Item | Value |
| --- | --- |
| HF repo ids | `sensenova/SenseNova-Loop-9B`; GGUF `sensenova/SenseNova-Loop-9B-GGUF` |
| Author | SenseTime / SenseNova |
| Release date | 2026-11-17 (HF API created) |
| Parameters | 9.66B stored (~9B distinct) / ~14.6B inference-equivalent (looped) |
| Context | 524,288 (512K) native |
| Mode | Text + image in; text out; reasoning, coding, tool use |

**Licence in plain words:**

- Apache 2.0: commercial use, modification, rename and redistribution allowed; no revenue cap.
- Duties: keep copyright, licence and NOTICE; state changes. No trademark grant; no warranty.

## 2. Parameters, architecture, context

- 32 physical decoder layers; layers 4-27 are executed twice (24 layers x 2), so 56 layer executions per token; two-stream mHC residual mixing.
- Hybrid attention: 3 linear-attention layers + 1 full-attention layer in each group of four. Full attention: 16 Q / 4 KV heads, head dim 256; hidden 4096; FFN 12,288; vocab 248,320.
- Because layer boundaries align with complete groups, 8 distinct full-attention layers exist; 6 of them sit inside the loop and run twice -> 14 full-attention executions. The KV table below assumes each pass holds its own KV. The card's own memory table is higher (~10 GiB at 64K with 8-bit KV and 4-bit weights), so use the card table for a conservative estimate.
- Official AWQ 4-bit available at launch; llama.cpp support via PR #32588; MTP draft support in community recipe.

## 3. Benchmarks (as published; not run here)

| Area | Benchmark | Score |
| --- | --- | --- |
| Repo generation | NL2Repo | 41.36 |
| Data analysis | AIDABench | 65.31 |
| Terminal | Terminal-Bench 2.1 | 59.55 |
| Automation | AutomationBench | 36.67 |
| Web agent | GAIA | 69.90 |
| Text-to-SQL | BIRD | 72.34 |

## 4. Weight file sizes (4-bit and 8-bit)

| File / quant | Size | Note |
| --- | --- | --- |
| Q4_K_M GGUF | 5.82 GB | official GGUF; 4-bit table uses this |
| Q5_K_M GGUF | 6.67 GB | official GGUF |
| Q8_0 GGUF | 9.80 GB | official GGUF; 8-bit table uses this |
| BF16 GGUF | 18.42 GB | official GGUF |
| mmproj F16 (vision) | 0.92 GB | adds to memory when image input is on |
| AWQ 4-bit weights | about 4.9 GB | card figure; official AWQ |

## 5. KV cache and memory at 8k, 32k, 128k and 256k

**KV formula (fp16, 2 bytes per value):** `KV = layers x tokens x 2 (K and V) x n_kv_heads x head_dim x 2 bytes`, plus any fixed window state.

14 full-attention layer executions x 4 KV heads x 256 dim x 2 x 2 bytes = 56 KiB per token fp16 (assumption: loop passes do not share KV). Fixed linear-attention state is small and not counted.

| Context | KV fp16 GB | KV q8 (about half) GB | Note |
| --- | --- | --- | --- |
| 8k | 0.47 | 0.23 |  |
| 32k | 1.88 | 0.94 |  |
| 128k | 7.52 | 3.76 |  |
| 256k | 15.03 | 7.52 |  |

Memory total = weights + fp16 KV + 0.8 GB runtime/compute buffer (assumption). Add the vision projector if used. Fits = total at or under 11.5 GB on a 12 GB card; tight = 11.5-12.3 GB.

| Context | 4-bit total GB | 4-bit on 12 GB? | 8-bit total GB | 8-bit on 12 GB? | Note |
| --- | --- | --- | --- | --- | --- |
| 8k | 7.09 | yes | 11.07 | yes |  |
| 32k | 8.50 | yes | 12.48 | no |  |
| 128k | 14.14 | no | 18.12 | no |  |
| 256k | 21.65 | no | 25.63 | no |  |

Card's own minimum GPU memory table (4-bit weights, with overhead): 8-bit KV ~10 GiB at 64K, ~12 GiB at 128K, ~15 GiB at 256K; 4-bit KV ~9/10/12 GiB. On 12 GB this means 128K fits with 8-bit KV (measured recipe: 10.6 GB whole card) and 256K needs 4-bit KV and is marginal/over. The measured recipe at 242k used q4_0 KV.

## 6. Speed on RTX 3060 12 GB: measured or published, and what is not measured

| Context | Output tok/s | Prompt tok/s | Source and type |
| --- | --- | --- | --- |
| 8k / 128k profile | 33.5 thinking on; 31.7 thinking off | 829 | Measured, davidghatley 3060 recipe, RTX 3060 12 GB, q4 weights, q8_0 KV, MTP n=2; stock 24.4 output / 857 prefill |
| 32k | not measured | 759 | Measured prefill only, same recipe |
| 120k | 15.8 | 571 | Measured, same recipe |
| 242k (long profile) | 10.2 | not measured | Measured, q4_0 KV profile |

The 3060 recipe is a real measured run on the card: 128k total VRAM 10.6 GB including desktop, MTP draft saves output speed (33.5 thinking on, 31.7 off; stock 24.4). Long context is the cost: 15.8 tok/s at 120k and 10.2 at 242k with q4_0 KV. Prefill drops from 829 tok/s at 8k to 571 at 120k.

**Not measured / owner's decision:** Output at 32k and 256k; prompt at 256k; thinking-off vs on at long context; quality of q4_0 KV at 242k. Measure stock llama.cpp (no MTP) at 8k/32k/128k/256k, with q8_0 KV at 128k and q4_0 KV at 256k. No model runs on this PC without the owner's go.

## 7. What can be edited

| Edit | Answer | Notes |
| --- | --- | --- |
| Full fine-tune | No on 12 GB: 9.66B BF16 is 18.4 GB. | 12 GB card limit; judge memory before any run. |
| LoRA / QLoRA | LoRA/QLoRA on the custom looped architecture is not confirmed; budget 12 GB carefully. | Check Unsloth / Transformers support for this architecture first. |
| Vocab resize | 248,320 tokens; resize possible, new tokens need training. | Needs matching embedding and output head; new tokens must be trained. |
| Layer surgery | Hard: shared looped layers and mHC streams need custom code. | Prune/add needs retraining; hybrid layers make it harder. |
| Tool-calling format | Qwen-style tool parsers are the likely route (recipe uses Qwen3.5 style); verify the repository template. | Test with the repo chat template; keep parser and template matched. |

## 8. What it is weak at

- 256k does not fit at 8-bit KV on 12 GB; it needs q4_0 KV and is marginal (~15 GiB card figure).
- Loop doubles compute and full-attention KV; 56 layer executions make it slower than a dense 9B would be.
- Custom `sensenova_loop` architecture; llama.cpp support landed through a PR and MTP is a community recipe.
- All speed data comes from one community recipe, not upstream tests.

## 9. Verdict for BubbaAI

One of the best tested agent bases on this card: 128k at 31-33 tok/s and 10.6 GB measured, 242k at 10.2 tok/s, Apache 2.0, and agent scores near Qwen3.8-27B. It is a serious Ornith 9B / Qwen3.5-9B alternative if long agent sessions at 128k matter. Requires a recent llama.cpp build.

## 10. Sources (all read 2026-12-27)

- https://huggingface.co/sensenova/SenseNova-Loop-9B
- https://huggingface.co/sensenova/SenseNova-Loop-9B-GGUF
- https://github.com/OpenSenseNova/SenseNova-Loop
- https://github.com/davidghatley/3060-recipes/blob/main/sensenova-loop-9b/README.md
- https://github.com/davidghatley/3060-recipes/blob/main/sensenova-loop-9b/RESULTS.md

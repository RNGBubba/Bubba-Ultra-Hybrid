# Qwen4-35B-A3B

> Pass 117 research note. Read 2026-12-27. Research only: no model was downloaded, loaded or run on the owner's PC.

## 1. Identity and licence

| Item | Value |
| --- | --- |
| HF repo id | `Qwen/Qwen4-35B-A3B` |
| Author | Qwen team, Alibaba Cloud |
| Release date | 2026-12-04 (HF API created) |
| Parameters | 56.82B stored: 35B main + ~20.5B n-gram embedding table + MTP head; about 3.8B active per token |
| Context | 1,048,576 (1M) native |
| Mode | Text, image and video in; thinking with reasoning effort xhigh/high/low/off; MTP |

**Licence in plain words:**

- Apache 2.0: commercial use, modification, rename and redistribution allowed; no revenue cap.
- Duties: keep copyright, licence and NOTICE; state changes. No trademark grant; no warranty.

## 2. Parameters, architecture, context

- 40 blocks: 30 Gated DeltaNet linear-attention blocks + 10 Qwen Sparse Attention blocks (3:1). Hidden 2048; 16 Q / 2 KV heads, head dim 256; 256 routed experts (8 active) + 1 shared expert; MoE intermediate 512; vocab 248,320; untied embeddings.
- Extra 11.5 GB n-gram token embedding table can be read lazily from NVMe (`--lazy-mode on`) instead of held in RAM.
- Vision encoder and one-block MTP head included. llama.cpp support via PR #33626; MTP drafting `--spec-type draft-mtp`.

## 3. Benchmarks (as published; not run here)

No benchmark table was copied in this pass. The official card publishes results as images; they were not transcribed here to avoid copying errors. Read the card and blog for the full table.

## 4. Weight file sizes (4-bit and 8-bit)

| File / quant | Size | Note |
| --- | --- | --- |
| UD-Q4_K_M model shards | 23.66 GB | Unsloth dynamic GGUF (2 shards; first is model) |
| UD-Q4_K_M n-gram table shard | 11.52 GB | separate table file; can stream from NVMe; total 4-bit = 35.18 GB |
| Q8_0 weights | 59.99 GB | Unsloth Q8_0 (2 shards: 38.23 + 21.76 GB); total with table 71.5 GB |
| BF16 | about 113 GB | 3 shards (36.11 + 35.74 + 40.96 GB) |
| MTP GGUF | 1.58 GB (Q4_K) | optional draft head |

## 5. KV cache and memory at 8k, 32k, 128k and 256k

**KV formula (fp16, 2 bytes per value):** `KV = layers x tokens x 2 (K and V) x n_kv_heads x head_dim x 2 bytes`, plus any fixed window state.

10 full-attention layers x 2 KV heads x 256 dim x 2 (K,V) x 2 bytes = 20 KiB per token fp16. The 3060 recipe publishes 13.6 KB per token at q8_0 (including overhead), which is the number to use for memory planning. GDN layers hold a fixed recurrent state not counted here.

| Context | KV fp16 GB | KV q8 (about half) GB | Note |
| --- | --- | --- | --- |
| 8k | 0.17 | 0.08 |  |
| 32k | 0.67 | 0.34 |  |
| 128k | 2.68 | 1.34 |  |
| 256k | 5.37 | 2.68 |  |

Memory total = weights + fp16 KV + 0.8 GB runtime/compute buffer (assumption). Add the vision projector if used. Fits = total at or under 11.5 GB on a 12 GB card; tight = 11.5-12.3 GB.

| Context | 4-bit total GB | 4-bit on 12 GB? | 8-bit total GB | 8-bit on 12 GB? | Note |
| --- | --- | --- | --- | --- | --- |
| 8k | 36.15 | offload only (weights 35.18 GB) | 72.47 | no (weights 71.50 GB) |  |
| 32k | 36.65 | offload only (weights 35.18 GB) | 72.97 | no (weights 71.50 GB) |  |
| 128k | 38.66 | offload only (weights 35.18 GB) | 74.98 | no (weights 71.50 GB) |  |
| 256k | 41.35 | offload only (weights 35.18 GB) | 77.67 | no (weights 71.50 GB) |  |

Offload only. With the table streamed from NVMe, the model file is 23.66 GB; the measured tuned recipe used 11.8 GB VRAM + 29.4 GB RAM (host had 62 GB RAM), stock 11.05 GB VRAM + 24.8 GB RAM. On the owner's 32 GB RAM the stock profile is near the edge and the tuned profile (29.4 GB peak RAM + OS) is too tight. 1M context needs 13.6 GB KV at q8_0 and does not fit on this card; the recipe serves 131,072 tokens. Q8_0 (71.5 GB) is out of reach.

## 6. Speed on RTX 3060 12 GB: measured or published, and what is not measured

| Context | Output tok/s | Prompt tok/s | Source and type |
| --- | --- | --- | --- |
| Short / empty | 61.4 tuned (stock 37.2) | 617 nospec / 459 tuned at 8k | Measured, davidghatley 3060 recipe: stock llama.cpp master, experts in RAM + 3.8 GB MoE cache, q8_0 KV, MTP n=2, 131k context |
| 32k | 54.9 tuned (stock 35.7) | 430 | Measured, same recipe |
| 120k / 124.5k | 42.5 at 120k | 432 at 124.5k (459 at 8k; 430 at 32k) | Measured, same recipe; needles 3/3 at 124.5k |
| 3060-only run, short | 34.59 (stock, n-cpu-moe 22) | pp512 522; pp4096 517 | Measured, measuredllm.com one RTX 3060; peak VRAM 11,686 MiB; 16K did not fit |
| 256k | not measured | not measured | No source; recipe stops at 131k |

Tuned llama.cpp on a 3060 12 GB (with a 62 GB RAM host) gives 61.4 tok/s empty, 54.9 at 32k and 42.5 at 120k, with 459-432 tok/s prefill. The stock command gives 37.2 empty and 35.7 at 32k. With only the 3060 (measuredllm, CPU offload) it is 34.6 tok/s. The Ollama Q4_K_M report on a 64 GB RAM machine (3.3 tok/s) shows what a badly configured full-CPU offload looks like; do not use that as the expected best.

**Not measured / owner's decision:** 256k speed and memory on 12 GB + 32 GB; tuned recipe on a 32 GB RAM host (the published tuned run had 62 GB); vision and tool calls were not measured by the recipe; quality vs full precision is not measured. On the owner's PC, first test stock Q4_K_M with `--n-cpu-moe` and measure peak RAM before trying the tuned profile. No model runs on this PC without the owner's go.

## 7. What can be edited

| Edit | Answer | Notes |
| --- | --- | --- |
| Full fine-tune | No: 35B class, needs a server or multi-GPU. | 12 GB card limit; judge memory before any run. |
| LoRA / QLoRA | Unsloth documents LoRA for Qwen4-35B-A3B (MoE LoRA); exact 12 GB + 32 GB fit not verified; full merge needs big RAM. | Check Unsloth / Transformers support for this architecture first. |
| Vocab resize | 248,320 tokens; resize possible but table and embeddings are tied together. | Needs matching embedding and output head; new tokens must be trained. |
| Layer surgery | Hard: GDN + sparse attention + 256 experts; needs retraining. | Prune/add needs retraining; hybrid/MoE layers make it harder. |
| Tool-calling format | Qwen chat template with tools; `--jinja`; recipe did not test tool calls. | Test with the repo chat template; keep parser and template matched. |

## 8. What it is weak at

- Total 4-bit footprint is 35.18 GB (model 23.66 + table 11.52), so it must offload and the tuned run needs 29.4 GB RAM (host 62 GB).
- On a 32 GB RAM PC the tuned profile is too tight; stock profile is slower (37.2 tok/s).
- 1M native context cannot fit: q8_0 KV alone is 13.6 GB; practical cap is 131k.
- New architecture (llama.cpp PR #33626, recent master); vision/tools not measured in the 3060 recipe.

## 9. Verdict for BubbaAI

The strongest open MoE in this pass on paper, with real 3060 numbers (42.5 tok/s at 120k, 54.9 at 32k) but only on a 62 GB RAM host. It is a candidate only if the owner accepts offload and RAM pressure near 30 GB; on 32 GB, Ornith-1.5-35B-A3B and Qwen3.6-35B-A3B are safer. Owner's decision before any load.

## 10. Sources (all read 2026-12-27)

- https://huggingface.co/Qwen/Qwen4-35B-A3B
- https://huggingface.co/Qwen/Qwen4-35B-A3B/raw/main/config.json
- https://huggingface.co/blog/qwen4
- https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF
- https://github.com/davidghatley/3060-recipes/blob/main/qwen4-35b-a3b/README.md
- https://measuredllm.com/notebook/rtx3060-added-1070-desktop
- https://note.com/brave_ruff9757/n/nbc58c0223f66
- https://zenn.dev/bpf/articles/9cafbac491beb0

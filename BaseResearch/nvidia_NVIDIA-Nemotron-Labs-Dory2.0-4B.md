# NVIDIA Nemotron-Labs Dory2.0-4B

> Pass 117 research note. Read 2026-12-27. Research only: no model was downloaded, loaded or run on the owner's PC.

## 1. Identity and licence

| Item | Value |
| --- | --- |
| HF repo id | `nvidia/NVIDIA-Nemotron-Labs-Dory2.0-4B-BF16` |
| Author | NVIDIA Nemotron Labs |
| Release date | 2026-12-20 (HF API created; card dated Dec 22 2026) |
| Parameters | 4.12B (dense, looped hybrid) |
| Context | 262,144 native; English |
| Mode | Reasoning/coding; loop count k=1..4 per request, adaptive loop conditioning |

**Licence in plain words:**

- OpenMDW 1.1: free to use, modify, distribute and commercialise; no revenue cap.
- Duties: if you distribute the model or a derivative, keep a copy of the agreement and all copyright/notice files. Patent-lawsuit termination clause. Outputs have no restrictions.

## 2. Parameters, architecture, context

- 52 listed layer slots: 14 input layers + 24 recurrent layers (looped up to 4 passes) + 14 output layers; Gated DeltaProduct linear attention and full attention alternate. 7 full-attention layers, 8 KV heads, head dim 128, 24 Q heads, hidden 3072, vocab 131,072.
- Config exposes `n_loops` up to 4 (`--override-kv dory2.num_loops` in llama.cpp; vLLM PR #69214). Higher k raises scores and cost.
- Bench table is for k=1/2/3/4. Last-loop KV caching keeps attention KV at one-loop footprint.

## 3. Benchmarks (as published; not run here)

| Area | Benchmark | Score |
| --- | --- | --- |
| Agentic coding | SWE-bench Verified | 47.1 / 61.5 / 64.1 / 65.5 (k=1/2/3/4) |
| Coding | LiveCodeBench v6 | 57.8 / 72.8 / 76.0 / 77.4 |
| Math | AIME 2025 | 74.8 to 94.6 |
| Science | GPQA | 65.7 to 75.6 |
| Terminal | Terminal-Bench 2.1 | 14.5 to 30.1 |
| Long context | AA-LCR | 57 to 73.0 |
| Instruction | IFBench | 67 to 76.0 |
| Work | GDPval Elo | 651 to 943 |
| Tools | tau3-Banking | 10.7 to 19.7 |

## 4. Weight file sizes (4-bit and 8-bit)

| File / quant | Size | Note |
| --- | --- | --- |
| BF16 GGUF | 8.24 GB | NVIDIA GGUF repo; only file there |
| Q4 (estimate) | about 2.4 GB | estimate from 4.12B at ~4.5 bits/weight; no official Q4 file checked |
| Q8 (estimate) | about 4.4 GB | estimate about half of BF16; no official Q8 file checked |
| NVFP4 checkpoint | about 2.1 GB | card lists NVFP4; not checked in detail |

## 5. KV cache and memory at 8k, 32k, 128k and 256k

**KV formula (fp16, 2 bytes per value):** `KV = layers x tokens x 2 (K and V) x n_kv_heads x head_dim x 2 bytes`, plus any fixed window state.

7 full-attention layers x 8 KV heads x 128 dim x 2 x 2 bytes = 28 KiB per token fp16. Last-loop KV caching means the attention KV stays at the one-loop footprint even for k=4 (NVIDIA card). Linear-attention recurrent state is small and not published in bytes; it is not counted.

| Context | KV fp16 GB | KV q8 (about half) GB | Note |
| --- | --- | --- | --- |
| 8k | 0.23 | 0.12 |  |
| 32k | 0.94 | 0.47 |  |
| 128k | 3.76 | 1.88 |  |
| 256k | 7.52 | 3.76 |  |

Memory total = weights + fp16 KV + 0.8 GB runtime/compute buffer (assumption). Add the vision projector if used. Fits = total at or under 11.5 GB on a 12 GB card; tight = 11.5-12.3 GB.

| Context | 4-bit total GB | 4-bit on 12 GB? | 8-bit total GB | 8-bit on 12 GB? | Note |
| --- | --- | --- | --- | --- | --- |
| 8k | 3.43 | yes | 5.43 | yes |  |
| 32k | 4.14 | yes | 6.14 | yes |  |
| 128k | 6.96 | yes | 8.96 | yes |  |
| 256k | 10.72 | yes | 12.72 | no |  |

With 4-bit weights, 256k fits comfortably (about 10.8 GB total, left as tight but within 11.5 GB); with 8-bit weights 256k is 12.8 GB (no), while 128k is 9.0 GB (yes). Estimates depend on unverified Q4/Q8 file sizes; verify with the actual GGUF.

## 6. Speed on RTX 3060 12 GB: measured or published, and what is not measured

| Context | Output tok/s | Prompt tok/s | Source and type |
| --- | --- | --- | --- |
| Short, Q8_0, k=1 | 70.0 | not measured | Measured: llamaperf user report, RTX 3060 12 GB, custom Dory 2.0 CUDA engine (Pandora Station V2.2.1), no drafting, 98,304 context setting not filled |
| Short, Q8_0, k=4 | 40+ | not measured | Measured, same report |
| 8k / 32k / 128k / 256k | not measured | not measured | No source |

Only a user report in a custom Windows CUDA engine exists: 70.0 tok/s at one loop and 40+ at four loops, Q8_0. It leaves out prefill and tool time. A second llamaperf entry claims 143 tok/s with MTP in a custom engine, but that is a different build/setting; do not assume it. No mainline llama.cpp measurement was found.

**Not measured / owner's decision:** llama.cpp output and prompt speed at 1-4 loops; memory of the real GGUF Q4/Q8 files; long-context speed and VRAM; tool-call support. Measure in mainline llama.cpp with `--override-kv dory2.num_loops=1` and `4` at 8k, 32k, 128k, 256k. No model runs on this PC without the owner's go.

## 7. What can be edited

| Edit | Answer | Notes |
| --- | --- | --- |
| Full fine-tune | No on 12 GB: 4.12B BF16 is 8.24 GB before optimizer state; tight/no with optimizer. | 12 GB card limit; judge memory before any run. |
| LoRA / QLoRA | LoRA/QLoRA should fit at 4-bit, but custom Dory2 code needs support in the trainer; not confirmed. | Check Unsloth / Transformers support for this architecture first. |
| Vocab resize | 131,072 tokens; resize possible, new tokens need training. | Needs matching embedding and output head; new tokens must be trained. |
| Layer surgery | Hard: loop conditioning and recurrent loop control; k is an inference-time choice. | Prune/add needs retraining; hybrid/MoE layers make it harder. |
| Tool-calling format | Tool-call format is not specified on the card (English reasoning model); test the chat template and a parser. | Test with the repo chat template; keep parser and template matched. |

## 8. What it is weak at

- Only measured in a custom third-party Windows engine; mainline llama.cpp speed and memory are unmeasured.
- Looping costs speed: 70 tok/s at k=1 drops to 40+ at k=4, and higher k is where the scores are.
- English only; 262K context; custom Dory2 architecture and loop override reduce runtime maturity.
- Benchmarks are self-reported; no published Q4/Q8 GGUF sizes were checked.

## 9. Verdict for BubbaAI

Interesting small reasoning/coding base: Apache-free OpenMDW terms, 4.12B, strong k=4 scores and 70 tok/s k=1 on 3060 (custom engine). Because all 3060 speed data is non-standard engine, it is a research candidate to test in mainline llama.cpp after the safer picks.

## 10. Sources (all read 2026-12-27)

- https://huggingface.co/nvidia/NVIDIA-Nemotron-Labs-Dory2.0-4B-BF16
- https://huggingface.co/nvidia/NVIDIA-Nemotron-Labs-Dory2.0-4B-GGUF
- https://arxiv.org/abs/2610.12582
- https://llamaperf.com/gpu/rtx-3060-12gb
- https://openmdw.ai/license/1-1/

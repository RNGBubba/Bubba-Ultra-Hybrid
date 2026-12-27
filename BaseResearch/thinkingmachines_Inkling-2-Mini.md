# Inkling-2-Mini (Thinking Machines)

> Pass 117 research note. Read 2026-12-27. Research only: no model was downloaded, loaded or run on the owner's PC.

## 1. Identity and licence

| Item | Value |
| --- | --- |
| HF repo id | `thinkingmachines/Inkling-2-Mini`; GGUF `ggml-org/Inkling-2-Mini-GGUF` |
| Author | Thinking Machines Lab |
| Release date | 2026-11-17 (HF API created) |
| Parameters | 26.39B stored / 3.4B active (about 5.4B effective with 3 loops), MoE |
| Context | 1,048,576 (1M) native |
| Mode | Text + image in; agentic/reasoning with `reasoning_effort` none..max (default high) |

**Licence in plain words:**

- Apache 2.0: commercial use, modification, rename and redistribution allowed; no revenue cap.
- Duties: keep copyright, licence and NOTICE; state changes. No trademark grant; no warranty.

## 2. Parameters, architecture, context

- 24 layers: 20 local sliding-window (window 1,024) + 4 global attention layers. Middle core layers 6-17 run 3 passes (`loop_config`: core_start 6, core_end 18, num_passes 3).
- 128 routed experts, top-8 active, no shared expert; hidden 2304; 24 Q / 8 KV heads, head dim 128; vocab 201,024.
- Vision projector available; native checkpoint is NVFP4/MXFP8. llama.cpp support needs a recent master (layout fixes in 2026-11-30 build f6d944f6d according to recipe).
- 32 GB VRAM recommended by the card, but the community 3060 recipe runs it with experts in RAM and core layers on GPU.

## 3. Benchmarks (as published; not run here)

| Area | Benchmark | Score |
| --- | --- | --- |
| Agentic coding | SWE-bench Verified | 79.2 |
| Agentic coding | SWE-bench Pro Hard | 77.9 |
| Terminal | Terminal-Bench 2.1 | 71.6 |
| Agentic coding | DeepSWE | 48.2 |
| Search | BrowseComp | 79.0 |
| Agentic | MCP Atlas | 82.7 |
| Long context | LongBench v2 | 66.9 |
| Vision | MMMU Pro | 74.9 |

## 4. Weight file sizes (4-bit and 8-bit)

| File / quant | Size | Note |
| --- | --- | --- |
| IQ4_NL GGUF | 17.63 GB | ggml-org; recipe default; 4-bit table uses this |
| NVFP4 GGUF | 17.63 GB | ggml-org; best quality KLD in recipe (0.0029) |
| Q8_0 GGUF | 27.82 GB | does not fit 32 GB RAM + 12 GB VRAM with KV overhead; 8-bit table uses this |
| BF16 GGUF | 52.23 GB | ggml-org |
| mmproj Q8_0 (vision) | 0.35 GB | optional vision projector |

## 5. KV cache and memory at 8k, 32k, 128k and 256k

**KV formula (fp16, 2 bytes per value):** `KV = layers x tokens x 2 (K and V) x n_kv_heads x head_dim x 2 bytes`, plus any fixed window state.

4 global layers x 8 KV heads x 128 dim x 2 x 2 bytes = 16 KiB per token; 20 local layers x 4 KiB per token x 1,024 window = 80 MiB fixed. This counts unique layers only. Two global layers (11 and 17) sit in the 3x loop core; if the runtime keeps separate KV for loop passes, add up to 2 extra global layers x 3 passes. Treat 16 KiB/token as a lower bound and check VRAM.

| Context | KV fp16 GB | KV q8 (about half) GB | Note |
| --- | --- | --- | --- |
| 8k | 0.22 | 0.11 |  |
| 32k | 0.62 | 0.31 |  |
| 128k | 2.23 | 1.12 |  |
| 256k | 4.38 | 2.19 |  |

Memory total = weights + fp16 KV + 0.8 GB runtime/compute buffer (assumption). Add the vision projector if used. Fits = total at or under 11.5 GB on a 12 GB card; tight = 11.5-12.3 GB.

| Context | 4-bit total GB | 4-bit on 12 GB? | 8-bit total GB | 8-bit on 12 GB? | Note |
| --- | --- | --- | --- | --- | --- |
| 8k | 18.65 | offload only (weights 17.63 GB) | 28.84 | no (weights 27.82 GB) |  |
| 32k | 19.05 | offload only (weights 17.63 GB) | 29.24 | no (weights 27.82 GB) |  |
| 128k | 20.66 | offload only (weights 17.63 GB) | 30.85 | no (weights 27.82 GB) |  |
| 256k | 22.81 | offload only (weights 17.63 GB) | 33.00 | no (weights 27.82 GB) |  |

Offload only. IQ4_NL file is 17.63 GB; recipe peak was 11.8 GB VRAM after a 62k prompt including desktop, with experts of layers 0-5 and 18-23 in RAM (host had 62 GB RAM). On 32 GB RAM the 17.6 GB weights plus KV/cache/OS should fit, but the published test did not use a 32 GB host; owner's decision. 8-bit Q8_0 (27.8 GB) plus KV and page cache cannot fit 32 GB RAM + 12 GB VRAM safely.

## 6. Speed on RTX 3060 12 GB: measured or published, and what is not measured

| Context | Output tok/s | Prompt tok/s | Source and type |
| --- | --- | --- | --- |
| Short, 64k profile | 32.9 IQ4_NL (stock 17.5); 27.4 NVFP4; 40.8 with DFlash2 | 568 at 8k (stock 39) | Measured, davidghatley 3060 recipe, RTX 3060 12 GB, IQ4_NL, q8_0 KV, 64k ctx, stock llama.cpp master f6d944f6d |
| 32k | 29.0 | 470-481 | Measured, same recipe |
| 128k profile | 26.4 empty; 14.6 after 124k | 85 at 124k | Measured, same recipe, 128k profile (two core layers moved to RAM) |
| 256k | not measured | not measured | No source |

The recipe has real 3060 numbers: 32.9 tok/s default (IQ4_NL, 64k), 29.0 at 32k, 568 tok/s prefill at 8k. The 128k profile gives 26.4 empty and 14.6 after 124k with only 85 tok/s prefill. NVFP4 experts lift quality (KLD 0.0029 vs 0.0087) at 27.4 tok/s. The host had 62 GB RAM; 32 GB is not verified.

**Not measured / owner's decision:** Output at 256k; memory and speed on a 32 GB RAM host; vision with mmproj; tool-call support through llama.cpp. Measure IQ4_NL 64k and 128k at 8k/32k/128k on the actual PC, record peak RAM/VRAM, then try 256k with q8_0 KV. No model runs on this PC without the owner's go.

## 7. What can be edited

| Edit | Answer | Notes |
| --- | --- | --- |
| Full fine-tune | No: 26B class needs a server or multi-GPU. | 12 GB card limit; judge memory before any run. |
| LoRA / QLoRA | MoE LoRA at 26B is heavy; 12 GB + 32 GB fit not confirmed. | Check Unsloth / Transformers support for this architecture first. |
| Vocab resize | 201,024 tokens; resize possible, new tokens need training. | Needs matching embedding and output head; new tokens must be trained. |
| Layer surgery | Hard: 3x looped core and 128-expert MoE. | Prune/add needs retraining; hybrid/MoE layers make it harder. |
| Tool-calling format | Agentic card; recipe is text/OpenAI-style. Tool format and parser not verified in recipe; test. | Test with the repo chat template; keep parser and template matched. |

## 8. What it is weak at

- 17.63 GB IQ4_NL cannot fit in 12 GB; offload and recent llama.cpp master are required.
- All 3060 measurements used a 62 GB RAM host; 32 GB RAM has not been proven.
- Q8_0 (27.82 GB) cannot run on this PC.
- Long context is slow: 14.6 tok/s at 124k, 85 tok/s prefill there; 1M needs much more memory.

## 9. Verdict for BubbaAI

The strongest agent benchmark scores in this pass, and a usable 32.9 tok/s at 64k on a 3060 recipe. It is also the heaviest offload after Qwen4: 17.63 GB file, 62 GB test host, recent master build. A top capability candidate only if the owner accepts offload and first proves peak RAM on 32 GB.

## 10. Sources (all read 2026-12-27)

- https://huggingface.co/thinkingmachines/Inkling-2-Mini
- https://huggingface.co/thinkingmachines/Inkling-2-Mini/raw/main/config.json
- https://huggingface.co/ggml-org/Inkling-2-Mini-GGUF
- https://github.com/davidghatley/3060-recipes/blob/main/inkling-2-mini/README.md
- https://github.com/davidghatley/3060-recipes/blob/main/README.md

# LiquidAI LFM3-1.7B

> Pass 117 research note. Read 2026-12-27. Research only: no model was downloaded, loaded or run on the owner's PC.

## 1. Identity and licence

| Item | Value |
| --- | --- |
| HF repo ids | `LiquidAI/LFM3-1.7B`; GGUF `LiquidAI/LFM3-1.7B-GGUF` |
| Author | Liquid AI |
| Release date | 2026-10-23 (HF API created) |
| Parameters | 1.73B stored, dense hybrid |
| Context | 262,144 native (input + output) |
| Mode | Text; thinking default; tool calling and structured output; 17 languages |

**Licence in plain words:**

- LFM Open License v1.0 (not OSI open source): commercial use is allowed only while the legal entity's annual revenue is below US$10,000,000. Above that, commercial use is not licensed; ask Liquid AI for a separate licence.
- Redistribution and derivatives are allowed with duties: include the licence, mark modified files, keep copyright/patent/trademark notices and NOTICE text. No trademark rights; qualified non-profits exempt from the cap for non-commercial research.

## 2. Parameters, architecture, context

- 24 layers: 13 gated short convolutions, 5 sliding-window attention (window 256), 6 global attention layers. Hidden 2048; 16 Q / 4 KV heads, head dim 128; vocab 128,000; tied embeddings.
- Agentic post-training for Hermes Agent, Pi and OpenClaw; reasoning removed from older turns unless `preserve_thinking=True`.
- Tools are passed through the chat template; generated calls use XML. Works with vLLM/SGLang and LFM3-compatible llama.cpp builds.

## 3. Benchmarks (as published; not run here)

| Area | Benchmark | Score |
| --- | --- | --- |
| Coding | LiveCodeBench v6 | 73.46 |
| Agentic coding | SWE-bench Verified (OpenCode) | 43.40 |
| Tools | BFCL V4 | 71.39 |
| Tools | ToolSandbox | 80.36 |
| Agentic | Claw-Eval General | 68.64 |
| Agentic | LiveClaw | 45.60 |
| Agentic | AutomationBench | 41.29 |
| Agentic | EnterpriseOps-Gym | 28.20 |
| Long context | RULER 128K | 65.56 |
| Long context | AA-LCR | 52.83 |

## 4. Weight file sizes (4-bit and 8-bit)

| File / quant | Size | Note |
| --- | --- | --- |
| Q4_K_M GGUF | 1.10 GB | Liquid GGUF; 4-bit table uses this |
| QAD-Q4_0 GGUF | 1.05 GB | Liquid GGUF |
| NVFP4 GGUF | 1.28 GB | Liquid GGUF |
| Q8_0 GGUF | 1.85 GB | Liquid GGUF; 8-bit table uses this |
| BF16 GGUF | 3.47 GB | Liquid GGUF |

## 5. KV cache and memory at 8k, 32k, 128k and 256k

**KV formula (fp16, 2 bytes per value):** `KV = layers x tokens x 2 (K and V) x n_kv_heads x head_dim x 2 bytes`, plus any fixed window state.

6 global layers x 4 KV heads x 128 dim x 2 x 2 bytes = 12 KiB per token; 5 sliding layers x 2 KiB per token x 256 window = 2.5 MiB fixed; conv layers hold tiny fixed state not counted.

| Context | KV fp16 GB | KV q8 (about half) GB | Note |
| --- | --- | --- | --- |
| 8k | 0.10 | 0.05 |  |
| 32k | 0.41 | 0.20 |  |
| 128k | 1.61 | 0.81 |  |
| 256k | 3.22 | 1.61 |  |

Memory total = weights + fp16 KV + 0.8 GB runtime/compute buffer (assumption). Add the vision projector if used. Fits = total at or under 11.5 GB on a 12 GB card; tight = 11.5-12.3 GB.

| Context | 4-bit total GB | 4-bit on 12 GB? | 8-bit total GB | 8-bit on 12 GB? | Note |
| --- | --- | --- | --- | --- | --- |
| 8k | 2.00 | yes | 2.75 | yes |  |
| 32k | 2.31 | yes | 3.06 | yes |  |
| 128k | 3.51 | yes | 4.26 | yes |  |
| 256k | 5.12 | yes | 5.87 | yes |  |

Fits everything easily: at 4-bit even 256k is 5.3 GB total; at 8-bit 256k is 6.1 GB. The small KV (12 KiB/token) makes LFM3 the lowest-memory 256k model in this pass.

## 6. Speed on RTX 3060 12 GB: measured or published, and what is not measured

| Context | Output tok/s | Prompt tok/s | Source and type |
| --- | --- | --- | --- |
| 8k (thinking, measured) | 84.3 | 2,733.2 | Measured, llm-bench.io RTX 3060 12 GB, llama.cpp, 4.4 GB, context 8,192 (2026-10-27) |
| 32k / 128k / 256k | not measured | not measured | No raw source; card only says 2.5x faster prefill and 1.8x faster decode than peers at 32k on three devices |
| Short | not measured | not measured | No source; llamaperf laptop 6 GB Q8 gives 91.3 / 5,257.7 |

The llm-bench.io run is a real 3060 measurement at 8k: 84.3 tok/s output and 2,733.2 tok/s prompt. Card's own edge benchmark says at 32k it is at least 2.5x faster prefill and 1.8x faster decode than compared models on three devices, but the raw 3060 numbers are not listed in the text read here. Memory is the lowest of any 256k model in this pass.

**Not measured / owner's decision:** Raw 3060 output and prompt speed at 32k, 128k and 256k. Measure Q4_K_M at those depths with q8_0 KV; check LFM3 support in the current llama.cpp build. No model runs on this PC without the owner's go.

## 7. What can be edited

| Edit | Answer | Notes |
| --- | --- | --- |
| Full fine-tune | Probably no on 12 GB with optimizer: 1.73B BF16 is 3.47 GB weights; small batch full tune may be borderline. | 12 GB card limit; judge memory before any run. |
| LoRA / QLoRA | LoRA/QLoRA fits easily; card says quick single-GPU fine-tuning for domains/tools. | Check Unsloth / Transformers support for this architecture first. |
| Vocab resize | 128,000 tokens; resize possible, new tokens need training. | Needs matching embedding and output head; new tokens must be trained. |
| Layer surgery | Hard: conv/sliding/global layout needs LFM3 code. | Prune/add needs retraining; hybrid layers make it harder. |
| Tool-calling format | XML tool calls via chat template; vLLM/SGLang/LFM3 llama.cpp builds only. | Test with the repo chat template; keep parser and template matched. |

## 8. What it is weak at

- Licence cap: commercial use ends at US$10M annual revenue; not OSI open source.
- Card says it is not recommended for agentic coding or complex multi-step reasoning; 1.7B capacity.
- No raw 3060 measurement past 8k; 32k/128k/256k speeds are unmeasured on this card.
- Custom LFM3 architecture needs a current llama.cpp build.

## 9. Verdict for BubbaAI

Best speed/memory package in this pass for a small agent or tool-call front end: 84.3 tok/s and 2,733 tok/s prefill at 8k measured, 12 KiB/token KV, 256k fits at 5-6 GB. The US$10M revenue cap and small size mean it should be a sidecar/router/tool worker, not the main brain for a commercial BubbaAI.

## 10. Sources (all read 2026-12-27)

- https://huggingface.co/LiquidAI/LFM3-1.7B
- https://huggingface.co/LiquidAI/LFM3-1.7B-GGUF
- https://huggingface.co/LiquidAI/LICENSE
- https://www.liquid.ai/blog/lfm3
- https://arxiv.org/abs/2612.00514
- https://llm-bench.io/benchmarks/cmvr10yjq00f301lartlnnb2f
- https://llamaperf.com/gpu/rtx-3060-12gb
- https://huggingface.co/LiquidAI/LFM2.5-8B-A1B/raw/main/LICENSE

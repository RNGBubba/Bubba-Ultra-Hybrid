# Mellum2.1 12B-A2.5B (JetBrains)

> Pass 117 research note. Read 2026-12-27. Research only: no model was downloaded, loaded or run on the owner's PC.

## 1. Identity and licence

| Item | Value |
| --- | --- |
| HF repo ids | `JetBrains/Mellum2.1-12B-A2.5B-Instruct`; sibling `...-Thinking` |
| Author | JetBrains |
| Release date | 2026-11-13 (HF API created) |
| Parameters | 12.15B total / 2.5B active (MoE) |
| Context | 131,072 native |
| Mode | Instruct: direct answers, no chain of thought; Thinking sibling: long reasoning |

**Licence in plain words:**

- Apache 2.0: commercial use, modification, rename and redistribution allowed; no revenue cap.
- Duties: keep copyright, licence and NOTICE; state changes. No trademark grant; no warranty.

## 2. Parameters, architecture, context

- 28 layers: 21 sliding-window (window 1,024) and 7 full-attention layers.
- 64 experts, 8 active per token; MoE intermediate 896; hidden 2304; 32 Q heads, 4 KV heads, head dim 128; vocab 98,304; untied embeddings.
- Architecture `mellum` needs Transformers 5.11+; llama.cpp/vLLM support must be checked in the build. vLLM tool calling uses `--tool-call-parser hermes`.
- Card reports HumanEval 97.0% in a third-party RTX 3060 review and strong repo-level RL training (SWE-bench Verified 40.4 Instruct / 47.0 Thinking).

## 3. Benchmarks (as published; not run here)

| Area | Benchmark | Score |
| --- | --- | --- |
| Coding | LiveCodeBench v6 | 53.7 Instruct / 82.0 Thinking |
| Coding | HumanEval+ | 89.1 / 91.5 |
| Coding | MBPP+ | 74.3 / 79.4 |
| Agentic coding | SWE-bench Verified | 40.4 / 47.0 |
| Terminal | Terminal-Bench 2.1 | 8.2 / 17.4 |
| Tools | BFCL v4 | 46.5 / 62.3 |
| Instruction | IFEval | 87.2 / 90.6 |
| Science | GPQA | 48.6 / 64.6 |
| General | MMLU-Redux | 82.8 / 87.8 |
| Math | AIME 25/26 | 61.1 / 83.3 |

## 4. Weight file sizes (4-bit and 8-bit)

| File / quant | Size | Note |
| --- | --- | --- |
| BF16 GGUF | 24.31 GB | JetBrains GGUF |
| MXFP4_MOE GGUF | 7.03 GB | 4-bit class, smaller than Q4_K_M |
| Q4_K_M GGUF | 8.07 GB | JetBrains GGUF; 4-bit table uses this |
| Q6_K GGUF | 10.88 GB | JetBrains GGUF |
| Q8_0 GGUF | 12.93 GB | does not fit 12 GB with KV; 8-bit table uses this |

## 5. KV cache and memory at 8k, 32k, 128k and 256k

**KV formula (fp16, 2 bytes per value):** `KV = layers x tokens x 2 (K and V) x n_kv_heads x head_dim x 2 bytes`, plus any fixed window state.

Full layers: 7 x 4 KV heads x 128 dim x 2 x 2 bytes = 14 KiB per token. Sliding layers: 21 x 2 KiB = 42 KiB per token, capped at 1,024 tokens -> 42 MiB fixed.

| Context | KV fp16 GB | KV q8 (about half) GB | Note |
| --- | --- | --- | --- |
| 8k | 0.16 | 0.08 |  |
| 32k | 0.51 | 0.26 |  |
| 128k | 1.92 | 0.96 |  |
| 256k | 3.80 | 1.90 | beyond native context (extrapolated) |

Memory total = weights + fp16 KV + 0.8 GB runtime/compute buffer (assumption). Add the vision projector if used. Fits = total at or under 11.5 GB on a 12 GB card; tight = 11.5-12.3 GB.

| Context | 4-bit total GB | 4-bit on 12 GB? | 8-bit total GB | 8-bit on 12 GB? | Note |
| --- | --- | --- | --- | --- | --- |
| 8k | 9.03 | yes | 13.89 | no |  |
| 32k | 9.38 | yes | 14.24 | no |  |
| 128k | 10.79 | yes | 15.65 | no |  |
| 256k | 12.67 | no | 17.53 | no | beyond native context (extrapolated) |

Q4_K_M fits the full 128K native context on 12 GB (10.8 GB total, left as tight but within 11.5 GB). At 256k it goes over. Q8_0 weights alone are 12.93 GB, so 8-bit does not run on the card at any context.

## 6. Speed on RTX 3060 12 GB: measured or published, and what is not measured

| Context | Output tok/s | Prompt tok/s | Source and type |
| --- | --- | --- | --- |
| Short / default | ~127 | not measured | Measured, ban.com 2026-10-16, RTX 3060 12 GB, fits 12 GB (quant not stated) |
| 8k / 32k / 128k / 256k | not measured | not measured | No measurement found; studiotvai ~123 Q5 8k is a calculator estimate |

The ban.com RTX 3060 review measured about 127 tok/s output and confirmed the model fits 12 GB. That is the only real 3060 run found. The 94.2 tok/s (willitrunai) and ~123 tok/s (studiotvai) figures are calculators, not measurements. Instruct (no chain of thought) generates about half the tokens of Thinking, so wall time is lower in practice.

**Not measured / owner's decision:** Prompt speed at every context and output at 8k, 32k, 128k and 256k are not measured. Measure Q4_K_M at 8k/32k/128k with q8_0 KV, test Instruct and Thinking, and record prompt tok/s and VRAM. No model runs on this PC without the owner's go.

## 7. What can be edited

| Edit | Answer | Notes |
| --- | --- | --- |
| Full fine-tune | No on 12 GB: 12.1B BF16 is 24.3 GB. | 12 GB card limit; judge memory before any run. |
| LoRA / QLoRA | Check Unsloth support for `mellum`; LoRA on a 12B MoE at 4-bit may fit but is not confirmed. | Check Unsloth / Transformers support for this architecture first. |
| Vocab resize | 98,304 tokens; possible, new tokens need training. | Needs matching embedding and output head; new tokens must be trained. |
| Layer surgery | Hard: MoE and sliding-window layout; expert prune/add needs retraining. | Prune/add needs retraining; hybrid layers make it harder. |
| Tool-calling format | Hermes tool format in vLLM; card ships chat template; test llama.cpp parser. | Test with the repo chat template; keep parser and template matched. |

## 8. What it is weak at

- Only one real 3060 speed source, and it gives no prompt speed or context depth.
- Q8_0 (12.93 GB) does not fit the card; long context is Q4 only.
- Thinking sibling can keep thinking when asked to stop (ban.com review); Instruct avoids this but loses reasoning depth.
- Card/community note weak Japanese and geography knowledge; newer `mellum` architecture needs a recent runtime.

## 9. Verdict for BubbaAI

Strong 12B-class coding and agent base for this card: Q4_K_M fits 128k at about 10.8 GB and measured ~127 tok/s short output. It beats most dense 12B models on speed and code scores. Keep it as a main coding/agent candidate and measure prompt speed and 32k-128k output on the card before a switch.

## 10. Sources (all read 2026-12-27)

- https://huggingface.co/JetBrains/Mellum2.1-12B-A2.5B-Instruct
- https://huggingface.co/JetBrains/Mellum2.1-12B-A2.5B-Thinking
- https://huggingface.co/JetBrains/Mellum2.1-12B-A2.5B-Instruct-GGUF
- https://arxiv.org/abs/2605.31268
- http://www.ban.com/gatsby/blog/mellum2-1-rtx3060-evaluation
- https://studiotvai.com/vram-requirements/mellum2-1-12b-a2-5b
- https://willitrunai.com/can-run/mellum2.1-12b-a2.5b-thinking-on-rtx-3060-12gb

# Nanbeige4.3-3B

> Pass 117 research note. Read 2026-12-27. Research only: no model was downloaded, loaded or run on the owner's PC.

## 1. Identity and licence

| Item | Value |
| --- | --- |
| HF repo ids | `Nanbeige/Nanbeige4.3-3B`; GGUF `Nanbeige/Nanbeige4.3-3B-GGUF` |
| Author | Nanbeige |
| Release date | 2026-12-08 (HF API created) |
| Parameters | 4.17B stored; 3B non-embedding (looped dense Transformer, 22 layers x 2 loops) |
| Context | 524,288 (512K) native |
| Mode | Thinking (default) and non-thinking; XML tool calls recommended, JSON also |

**Licence in plain words:**

- Apache 2.0: commercial use, modification, rename and redistribution allowed; no revenue cap.
- Duties: keep copyright, licence and NOTICE; state changes. No trademark grant; no warranty.

## 2. Parameters, architecture, context

- 22 physical layers, `num_loops=2`, so 44 layer executions per token; hidden 3072; 48 Q / 8 KV heads, head dim 128; vocab 166,144; untied embeddings; custom `NanbeigeForCausalLM` code (`trust_remote_code=True`).
- Distilled on-policy from Nanbeige4.3-33B. Thinking on by default; `enable_thinking=False` gives fast tool-calling mode; `preserve_thinking=True` recommended for multi-turn tool use.
- Card recommends `tool_call_format="xml"`; supports XML and JSON tools.

## 3. Benchmarks (as published; not run here)

| Area | Benchmark | Score |
| --- | --- | --- |
| Agentic coding | SWE-bench Pro | 67.85 |
| Terminal | Terminal-Bench 2.1 | 68.57 |
| Coding | LiveCodeBench v6 | 80.15 |
| Science | GPQA Diamond | 89.40 |
| Math | AIME 2026 | 95.08 |
| Math | HMMT | 82.81 |
| Math | IMO | 75.94 |
| Long context | AA-LCR | 79.12 |
| Agentic | Claw-Eval | 71.97 |
| Automation | AutomationBench | 57.17 |

## 4. Weight file sizes (4-bit and 8-bit)

| File / quant | Size | Note |
| --- | --- | --- |
| Q4_K_M GGUF | 2.79 GB | Nanbeige GGUF; 4-bit table uses this |
| Q6_K GGUF | 3.72 GB | Nanbeige GGUF |
| Q8_0 GGUF | 4.43 GB | Nanbeige GGUF; 8-bit table uses this |
| BF16 GGUF | 8.34 GB | Nanbeige GGUF |

## 5. KV cache and memory at 8k, 32k, 128k and 256k

**KV formula (fp16, 2 bytes per value):** `KV = layers x tokens x 2 (K and V) x n_kv_heads x head_dim x 2 bytes`, plus any fixed window state.

Per layer: 8 KV heads x 128 dim x 2 x 2 bytes = 4 KiB per token. With 22 layers executed twice, assume 44 layer executions each holding KV: 44 x 4 KiB = 176 KiB per token. Cross-check: at 32k that is 5.9 GB KV + 2.79 GB weights + buffer, about 9.5 GB; the measured note reports 8.7 GiB whole-card use at 32k, so the real engine is slightly leaner (or shares some KV). Treat 176 KiB/token as the safe upper estimate.

| Context | KV fp16 GB | KV q8 (about half) GB | Note |
| --- | --- | --- | --- |
| 8k | 1.48 | 0.74 |  |
| 32k | 5.91 | 2.95 |  |
| 128k | 23.62 | 11.81 |  |
| 256k | 47.24 | 23.62 |  |

Memory total = weights + fp16 KV + 0.8 GB runtime/compute buffer (assumption). Add the vision projector if used. Fits = total at or under 11.5 GB on a 12 GB card; tight = 11.5-12.3 GB.

| Context | 4-bit total GB | 4-bit on 12 GB? | 8-bit total GB | 8-bit on 12 GB? | Note |
| --- | --- | --- | --- | --- | --- |
| 8k | 5.07 | yes | 6.71 | yes |  |
| 32k | 9.50 | yes | 11.14 | yes |  |
| 128k | 27.21 | no | 28.85 | no |  |
| 256k | 50.83 | no | 52.47 | no |  |

256k is not reachable on 12 GB: even with q4 KV the total is about 2.79 + 11.8 + 0.8 = 15.4 GB. 128k fits with q4 KV only (about 9.5 GB); q8 KV at 128k needs 15.4 GB (no). At Q4_K_M + q8 KV, the card limit is roughly 80k-100k; at Q4_K_M + fp16 KV, roughly 40k-45k. 512K is native on paper but off-card here.

## 6. Speed on RTX 3060 12 GB: measured or published, and what is not measured

| Context | Output tok/s | Prompt tok/s | Source and type |
| --- | --- | --- | --- |
| 32k | ~49.0 | not measured | Measured, note.com SahiroPC 2026-12-14, RTX 3060 12 GB, ~8.7 GiB VRAM at 32k (quant not named in snippet; likely Q4) |
| Q6_K (depth not stated) | 37.9 | not measured | Measured, rigbench RTX 3060 list |
| short / 8k / 128k / 256k | not measured | not measured | No source found |

The note.com run is the useful one: about 49 tok/s steady at 32k with 8.7 GiB VRAM on a 12 GB 3060, so it fits. rigbench lists 37.9 tok/s for Q6_K (depth/settings unknown). No prompt speed was found. Benchmark scores are self-reported by Nanbeige and are far above other 3-4B models; verify quality before trusting them.

**Not measured / owner's decision:** Prompt speed at any context; output at short prompt, 8k, 128k and 256k; q4_0 KV speed at 128k; thinking vs non-thinking cost. Measure on the card at 8k and 32k first, then q4_0 KV at 128k. No model runs on this PC without the owner's go.

## 7. What can be edited

| Edit | Answer | Notes |
| --- | --- | --- |
| Full fine-tune | No on 12 GB: 4.17B BF16 is 8.34 GB before optimizer state. | 12 GB card limit; judge memory before any run. |
| LoRA / QLoRA | LoRA/QLoRA should fit; Unsloth support for `NanbeigeForCausalLM` is not confirmed. | Check Unsloth / Transformers support for this architecture first. |
| Vocab resize | 166,144 tokens; resize possible, new tokens need training. | Needs matching embedding and output head; new tokens must be trained. |
| Layer surgery | Hard: looped custom code and doubled KV path; changes need retraining. | Prune/add needs retraining; hybrid layers make it harder. |
| Tool-calling format | XML recommended (`tool_call_format="xml"`), JSON also; thinking toggle and preserve_thinking flags. | Test with the repo chat template; keep parser and template matched. |

## 8. What it is weak at

- KV is doubled by the two loops (176 KiB/token safe estimate), so the 512K window is not usable on 12 GB past about 128K with q4 KV.
- Only one community 3060 run; no prompt speed and no long-context speed.
- Benchmarks are self-reported and look unusually strong for 3B; test real code/agent tasks before choosing it.
- Custom looped architecture needs `trust_remote_code` and recent runtime support.

## 9. Verdict for BubbaAI

The highest-upside 3B in this pass: 49 tok/s at 32k on the 3060, Q4_K_M only 2.79 GB, 512K native, Apache 2.0, and self-reported agent/coding scores near 35B models. It is also the least independently verified. Best used as a fast main/sidecar candidate after a real task test at 32k and 128k.

## 10. Sources (all read 2026-12-27)

- https://huggingface.co/Nanbeige/Nanbeige4.3-3B
- https://huggingface.co/Nanbeige/Nanbeige4.3-3B/raw/main/config.json
- https://huggingface.co/Nanbeige/Nanbeige4.3-3B-GGUF
- https://note.com/brave_ruff9757/n/n31efd342b6ae?hl=en
- https://rigbench.pages.dev/gpu/nvidia-rtx-3060
- https://llm.build/models/best-small-language-models

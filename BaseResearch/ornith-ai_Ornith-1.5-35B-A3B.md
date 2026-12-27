# Ornith-1.5-35B-A3B

> Pass 117 research note. Read 2026-12-27. Research only: no model was downloaded, loaded or run on the owner's PC.

## 1. Identity and licence

| Item | Value |
| --- | --- |
| HF repo ids | `ornith-ai/Ornith-1.5-35B-A3B`; GGUF `ornith-ai/Ornith-1.5-35B-A3B-GGUF` (also AtomicChat) |
| Author | Ornith AI |
| Release date | 2026-08-18 (HF API created) |
| Parameters | 35.95B total / about 3B active (MoE) |
| Context | 262,144 native; YaRN x4 to 1,000,000 |
| Mode | Reasoning model (thinking by default); tool calls via `<tool_call>` / qwen3_xml parser |

**Licence in plain words:**

- MIT: commercial use, modification, rename and redistribution allowed; no revenue cap.
- Duties: keep copyright and licence notice. No warranty.

## 2. Parameters, architecture, context

- Same family shape as Qwen3.6-35B-A3B: 40 layers (30 GDN linear + 10 full attention), 256 experts top-8, 1 shared expert, hidden 2048, 16 Q / 2 KV heads, head dim 256, vocab 248,320, hidden 2048.
- No vision tower is claimed on the card; treat as text model. Thinking mode default; server recipes use `qwen3` reasoning parser and `qwen3_xml` / `qwen3_coder` tool parser.
- The card compares it directly with Qwen3.6-35B-A3B and reports much higher coding, terminal and agent scores. 262K native; YaRN x4 is a config override, quality not validated.

## 3. Benchmarks (as published; not run here)

| Area | Benchmark | Score |
| --- | --- | --- |
| Agentic coding | SWE-bench Verified | 79.0 |
| Agentic coding | SWE-bench Pro | 59.6 |
| Agentic coding | SWE-bench Multilingual | 71.4 |
| Terminal | Terminal-Bench 2.1 (Terminus-2) | 67.8 |
| Terminal | Terminal-Bench 2.1 (Claude Code) | 68.5 |
| Science | GPQA Diamond | 89.2 |
| Reasoning | HLE no tools | 25.6 |
| Reasoning | HLE with tools | 33.4 |
| Agentic | MCP-Atlas | 70.2 |
| Repo generation | NL2Repo | 46.2 |
| Agentic coding | DeepSWE | 22.0 |

## 4. Weight file sizes (4-bit and 8-bit)

| File / quant | Size | Note |
| --- | --- | --- |
| IQ4_XS-IQ3_S (mixed) | about 16.4 GB | Ajay9o9 measured file; RAM floor 16 GB |
| Q4_K-IQ4_XS (mixed) | about 18.7 GB | Ajay9o9; RAM floor 24 GB |
| Q4_K_M | about 20.2 GB | Ajay9o9; 4-bit table uses this; RAM floor 24 GB |
| Q6_K | about 28 GB | Ajay9o9; RAM floor 32 GB |
| Q8_0 (estimate) | about 36.9 GB | same architecture as Qwen3.6-35B-A3B Q8_0; not checked for Ornith; 8-bit table placeholder |
| BF16 | about 71.9 GB | parameter estimate |

## 5. KV cache and memory at 8k, 32k, 128k and 256k

**KV formula (fp16, 2 bytes per value):** `KV = layers x tokens x 2 (K and V) x n_kv_heads x head_dim x 2 bytes`, plus any fixed window state.

10 full-attention layers x 2 KV heads x 256 dim x 2 x 2 bytes = 20 KiB per token fp16; about 10.6 KiB/token at q8_0 KV (Ajay9o9 measured with q8_0 KV). Linear layers have fixed state not counted.

| Context | KV fp16 GB | KV q8 (about half) GB | Note |
| --- | --- | --- | --- |
| 8k | 0.17 | 0.08 |  |
| 32k | 0.67 | 0.34 |  |
| 128k | 2.68 | 1.34 |  |
| 256k | 5.37 | 2.68 |  |

Memory total = weights + fp16 KV + 0.8 GB runtime/compute buffer (assumption). Add the vision projector if used. Fits = total at or under 11.5 GB on a 12 GB card; tight = 11.5-12.3 GB.

| Context | 4-bit total GB | 4-bit on 12 GB? | 8-bit total GB | 8-bit on 12 GB? | Note |
| --- | --- | --- | --- | --- | --- |
| 8k | 21.17 | offload only (weights 20.20 GB) | 37.87 | no (weights 36.90 GB) |  |
| 32k | 21.67 | offload only (weights 20.20 GB) | 38.37 | no (weights 36.90 GB) |  |
| 128k | 23.68 | offload only (weights 20.20 GB) | 40.38 | no (weights 36.90 GB) |  |
| 256k | 26.37 | offload only (weights 20.20 GB) | 43.07 | no (weights 36.90 GB) |  |

Offload only. Measured RAM floors on the 3060 test: 16 GB for IQ4_XS-IQ3_S, 24 GB for Q4_K-IQ4_XS and Q4_K_M, 32 GB for Q6_K. On the owner's 32 GB PC, IQ4_XS-IQ3_S leaves the most room and Q4_K_M is the sensible ceiling; Q6_K is too tight with OS and apps. 8-bit Q8_0 cannot fit in 32 GB RAM + 12 GB VRAM with KV and overhead.

## 6. Speed on RTX 3060 12 GB: measured or published, and what is not measured

| Context | Output tok/s | Prompt tok/s | Source and type |
| --- | --- | --- | --- |
| 8k | 56.4 IQ4_XS-IQ3_S; 55.4 Q4_K_M; 53.8 Q4_K-IQ4_XS; 47.7 Q6_K | not measured | Measured, Ajay9o9 runs-on-a-3060, RTX 3060 12 GB + 64 GB RAM, q8_0 KV, 131k context; ncmoe 22/24/25/28 |
| 32k | 47.7 / 47.6 / 44.0 / 41.2 (same order) | not measured | Measured, same report |
| 112k | 30.5 / 30.6 / 29.1 / 27.6 (same order) | not measured | Measured, same report, q8_0 KV |
| short / 128k / 256k | not measured | not measured | No source |

These are real RTX 3060 12 GB decode numbers at 8k, 32k and 112k, from one detailed report (64 GB RAM host). The IQ4_XS-IQ3_S and Q4_K_M rows are nearly equal: 55-56 tok/s at 8k, 47.6-47.7 at 32k, 30.5 at 112k. Prompt speed and short-prompt output were not reported. The 16 GB RAM floor for IQ4_XS-IQ3_S is the key number for a 32 GB PC.

**Not measured / owner's decision:** Prompt speed at any context; short-prompt output; 128k and 256k output/memory; behavior on a 32 GB RAM host (the reported test had 64 GB); tool-call quality through llama.cpp; YaRN 1M. Measure IQ4_XS-IQ3_S and Q4_K_M at 8k/32k/112k/256k, with q8_0 KV at 128k and q4_0 KV at 256k, and watch RAM peak. No model runs on this PC without the owner's go.

## 7. What can be edited

| Edit | Answer | Notes |
| --- | --- | --- |
| Full fine-tune | No: 36B class needs a server or multi-GPU. | 12 GB card limit; judge memory before any run. |
| LoRA / QLoRA | MoE LoRA may work with Unsloth/Qwen3.5 tooling (same architecture family); 12 GB + 32 GB fit not verified. | Check Unsloth / Transformers support for this architecture first. |
| Vocab resize | 248,320 tokens; resize possible, new tokens need training. | Needs matching embedding and output head; new tokens must be trained. |
| Layer surgery | Hard: GDN + sparse attention + 256 experts. | Prune/add needs retraining; hybrid/MoE layers make it harder. |
| Tool-calling format | Reasoning parser `qwen3`; tool parser `qwen3_xml` (vLLM) or `qwen3_coder` (SGLang); output is well-formed `<tool_call>` blocks. | Test with the repo chat template; keep parser and template matched. |

## 8. What it is weak at

- Cannot fit in 12 GB VRAM: experts must stay in RAM; measured host had 64 GB RAM and RAM floor is 24 GB for Q4_K_M.
- Prompt speed is not reported anywhere in the 3060 report.
- 256k needs more KV (q8_0 ~2.8 GB) and more RAM; only 112k was tested.
- YaRN 1M is a config override; reasoning mode writes long chains and uses more tokens/time.

## 9. Verdict for BubbaAI

The best capability-per-token that still runs on a 12 GB 3060 with 32 GB RAM: MIT, 35B-class SWE/Terminal/GPQA scores, measured 55.4 tok/s at 8k, 47.6 at 32k and 30.6 at 112k on Q4_K_M, with a 24 GB RAM floor. If the owner accepts offload and tests it on the actual 32 GB machine, this is the first upgrade candidate for coding and agentic work.

## 10. Sources (all read 2026-12-27)

- https://huggingface.co/ornith-ai/Ornith-1.5-35B-A3B
- https://huggingface.co/ornith-ai/Ornith-1.5-35B-A3B-GGUF
- https://huggingface.co/AtomicChat/Ornith-1.5-35B-A3B-GGUF
- https://github.com/Ajay9o9/runs-on-a-3060/blob/main/RESULTS.md

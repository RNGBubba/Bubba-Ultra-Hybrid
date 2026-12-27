# Qwen3.6-35B-A3B

> Pass 117 research note. Read 2026-12-27. Research only: no model was downloaded, loaded or run on the owner's PC.

## 1. Identity and licence

| Item | Value |
| --- | --- |
| HF repo id | `Qwen/Qwen3.6-35B-A3B` |
| Author | Qwen team, Alibaba Cloud |
| Release date | 2026-04-15 (HF API created) |
| Parameters | 35.95B total / about 3B active (MoE) |
| Context | 262,144 native; YaRN to 1,010,000 |
| Mode | Text + vision; thinking preservation; MTP |

**Licence in plain words:**

- Apache 2.0: commercial use, modification, rename and redistribution allowed; no revenue cap.
- Duties: keep copyright, licence and NOTICE; state changes. No trademark grant; no warranty.

## 2. Parameters, architecture, context

- 40 layers: 30 linear-attention + 10 full-attention (3:1); hidden 2048; 16 Q / 2 KV heads, head dim 256; 256 routed experts (8 active) + 1 shared; MoE intermediate 512; vocab 248,320; untied embeddings.
- Vision encoder and MTP head included. Hybrid architecture same family as Qwen3.5 and Qwen4 but earlier generation.
- llama.cpp mainline supports it; community tests use `--n-cpu-moe` (ncmoe 16-48) and q8_0 or q4_0 KV.

## 3. Benchmarks (as published; not run here)

| Area | Benchmark | Score |
| --- | --- | --- |
| Agentic coding | SWE-bench Verified | 73.4 (as listed by Ornith-1.5 card) |
| Agentic coding | SWE-bench Pro | 49.5 (same comparison table) |
| Terminal | Terminal-Bench 2.1 (Terminus-2) | 52.5 (same table) |
| Science | GPQA Diamond | 86.0 (same table) |
| Agentic | MCP-Atlas | 62.8 (same table) |
| Repo generation | NL2Repo | 29.4 (same table) |

## 4. Weight file sizes (4-bit and 8-bit)

| File / quant | Size | Note |
| --- | --- | --- |
| UD-Q4_K_M GGUF | 22.13 GB | Unsloth; 4-bit table uses this |
| MXFP4_MOE GGUF | 21.71 GB | Unsloth 4-bit class |
| UD-IQ4_XS GGUF | 17.73 GB | smaller 4-bit option |
| Q8_0 GGUF | 36.90 GB | does not fit 32 GB RAM + 12 GB VRAM |
| BF16 GGUF | 69.37 GB | 2 shards (49.91 + 19.46 GB) |

## 5. KV cache and memory at 8k, 32k, 128k and 256k

**KV formula (fp16, 2 bytes per value):** `KV = layers x tokens x 2 (K and V) x n_kv_heads x head_dim x 2 bytes`, plus any fixed window state.

10 full-attention layers x 2 KV heads x 256 dim x 2 x 2 bytes = 20 KiB per token fp16; about 10.6 KiB/token at q8_0 KV. Linear layers hold fixed state not counted here.

| Context | KV fp16 GB | KV q8 (about half) GB | Note |
| --- | --- | --- | --- |
| 8k | 0.17 | 0.08 |  |
| 32k | 0.67 | 0.34 |  |
| 128k | 2.68 | 1.34 |  |
| 256k | 5.37 | 2.68 |  |

Memory total = weights + fp16 KV + 0.8 GB runtime/compute buffer (assumption). Add the vision projector if used. Fits = total at or under 11.5 GB on a 12 GB card; tight = 11.5-12.3 GB.

| Context | 4-bit total GB | 4-bit on 12 GB? | 8-bit total GB | 8-bit on 12 GB? | Note |
| --- | --- | --- | --- | --- | --- |
| 8k | 23.10 | offload only (weights 22.13 GB) | 37.87 | no (weights 36.90 GB) |  |
| 32k | 23.60 | offload only (weights 22.13 GB) | 38.37 | no (weights 36.90 GB) |  |
| 128k | 25.61 | offload only (weights 22.13 GB) | 40.38 | no (weights 36.90 GB) |  |
| 256k | 28.30 | offload only (weights 22.13 GB) | 43.07 | no (weights 36.90 GB) |  |

Offload only. Q4_K_M 22.13 GB + q8_0 KV at 256k (2.8 GB) + overhead is about 26 GB; that is under the 44 GB combined total (12 VRAM + 32 RAM) on paper, but the measured runs used a 64 GB RAM host and RAM/VRAM split depends on ncmoe. 8-bit Q8_0 (36.9 GB) plus KV exceeds 32 GB RAM by itself. Practical on this PC only at 4-bit with care; owner's decision.

## 6. Speed on RTX 3060 12 GB: measured or published, and what is not measured

| Context | Output tok/s | Prompt tok/s | Source and type |
| --- | --- | --- | --- |
| 4k | ~54 TQ3_4S / ~48 Q5 mainline | ~600-620 TQ3_4S / ~500 Q5 mainline at pp4096 | Measured, Ajay9o9 runs-on-a-3060, RTX 3060 12 GB + 64 GB RAM: TQ3_4S ncmoe 32; Q5 Unsloth ncmoe 32, q8_0 KV |
| 128k | ~58-60 TQ3_4S | ~500-530 at pp131072 | Measured, same report, TQ3_4S ncmoe 16-24, q4_0/tq3_0 KV |
| Short with MTP | ~31-36 with MTP n=2-3; ~20-22 no MTP | not measured | Measured, same report, Qwen 35B MTP Q6; KV q8_0 |
| 256k | not measured | not measured | No source |

The Ajay9o9 report is the best 3060 evidence: five quant/engine combinations on a 12 GB 3060. Mainline Q5 gives ~48 tok/s output and ~500 tok/s prefill at 4k; the TQ3_4S fork gives ~54 at 4k and ~58-60 at 128k with slightly lower-tier 3/4-bit KV. Q4_K_XL with turboquant gives ~43 at 4k (horizontal) or ~30 (vertical). A separate zenn report on a different setup gave only 7.7-8.1 tok/s with Ollama Q4, which shows engine/offload setup matters hugely.

**Not measured / owner's decision:** 256k output and prompt speed on 12 GB + 32 GB; RAM peak on a 32 GB host (report used 64 GB); tool-call and vision support in llama.cpp; quality of TQ3_4S 3/4-bit KV. Measure Q5/Q4 with ncmoe 32 at 8k, 32k, 128k, 256k and record VRAM + RAM. No model runs on this PC without the owner's go.

## 7. What can be edited

| Edit | Answer | Notes |
| --- | --- | --- |
| Full fine-tune | No: 35.9B requires a server or multi-GPU. | 12 GB card limit; judge memory before any run. |
| LoRA / QLoRA | Unsloth documents MoE LoRA for Qwen models; exact Qwen3.6-35B-A3B 12 GB + 32 GB fit not confirmed. | Check Unsloth / Transformers support for this architecture first. |
| Vocab resize | 248,320 tokens; resize possible, new tokens need training. | Needs matching embedding and output head; new tokens must be trained. |
| Layer surgery | Hard: 256 experts + hybrid attention. | Prune/add needs retraining; hybrid/MoE layers make it harder. |
| Tool-calling format | Qwen chat template; reasoning and tool parsers exist in vLLM/SGLang; check llama.cpp build. | Test with the repo chat template; keep parser and template matched. |

## 8. What it is weak at

- 22.13 GB Q4 file cannot fit in 12 GB; all runs offload experts and need a large-RAM host (measured on 64 GB).
- 32 GB RAM is not verified and may be tight at 128k-256k with KV and page cache.
- Q8_0 (36.9 GB) cannot run on this PC.
- Older than Qwen4 and Ornith 1.5 35B-A3B; Ornith has much higher SWE/Terminal scores at similar speed.

## 9. Verdict for BubbaAI

A known-good 35B MoE for the 3060, with measured ~54 tok/s at 4k and ~58-60 at 128k using a TQ3 fork. It is superseded on scores by Ornith-1.5-35B-A3B and Qwen4, and its 64 GB-host measurements do not prove the 32 GB case. Keep as a proven fallback, not the first pick.

## 10. Sources (all read 2026-12-27)

- https://huggingface.co/Qwen/Qwen3.6-35B-A3B
- https://huggingface.co/Qwen/Qwen3.6-35B-A3B/raw/main/config.json
- https://qwen.ai/blog?id=qwen3.6-35b-a3b
- https://github.com/Ajay9o9/runs-on-a-3060/blob/main/RESULTS.md
- https://zenn.dev/bpf/articles/9cafbac491beb0
- https://huggingface.co/unsloth/Qwen3.6-35B-A3B-GGUF

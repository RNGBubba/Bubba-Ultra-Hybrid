# NVIDIA Nemotron-Labs Cascade-3 30B-A3B

> Pass 117 research note. Read 2026-12-27. Research only: no model was downloaded, loaded or run on the owner's PC.

## 1. Identity and licence

| Item | Value |
| --- | --- |
| HF repo id | `nvidia/Nemotron-Labs-Cascade-3-30B-A3B` |
| Author | NVIDIA Nemotron Labs |
| Release date | 2026-12-18 (HF API created) |
| Parameters | 31,577,937,344 (31.58B) / about 3B active (MoE) |
| Context | 1,048,576 (1M) native |
| Mode | Agentic coding/reasoning; post-trained from Nemotron-3-Nano-30B-A3B-Base |

**Licence in plain words:**

- OpenMDW 1.1: free to use, modify, distribute and commercialise; no revenue cap.
- Duties: if you distribute the model or a derivative, keep a copy of the agreement and all copyright/notice files. Patent-lawsuit termination clause. Outputs have no restrictions.

## 2. Parameters, architecture, context

- NemotronH architecture: 52 layers (23 Mamba-2, 23 MoE, 6 full attention); hidden 2688; 128 routed experts top-6 + 1 shared; MoE intermediate 1856; 32 Q / 2 KV heads, head dim 128; vocab 131,072; untied embeddings.
- Mamba layers hold a fixed recurrent state (~50 MB FP32 per sequence per the sibling 30B file), so KV is tiny (6 KiB/token) but weights dominate.
- Serving support is via vLLM/Nemotron tooling; check llama.cpp support for Cascade-3 specifically before planning a local load.

## 3. Benchmarks (as published; not run here)

| Area | Benchmark | Score |
| --- | --- | --- |
| Agentic coding | SWE-bench Verified | 75.7 (NVIDIA) |
| Reasoning | HLE | 15.4 (card) |

## 4. Weight file sizes (4-bit and 8-bit)

| File / quant | Size | Note |
| --- | --- | --- |
| BF16 | about 63.2 GB | card figure; 31.58B x 2 bytes |
| Q4_K_M (estimate) | about 20-25 GB | no exact Cascade-3 Q4 size checked; sibling Nemotron-3-Nano-30B-A3B Q4_K_M is 24.57 GB; 4-bit table uses 22 GB as a planning midpoint |
| Q8 (estimate) | about 34 GB | estimate about half of BF16 plus embeddings; no official file checked |

## 5. KV cache and memory at 8k, 32k, 128k and 256k

**KV formula (fp16, 2 bytes per value):** `KV = layers x tokens x 2 (K and V) x n_kv_heads x head_dim x 2 bytes`, plus any fixed window state.

6 full-attention layers x 2 KV heads x 128 dim x 2 x 2 bytes = 6 KiB per token. Mamba-2 state: about 50 MB FP32 per sequence (sibling 30B card/config figure).

| Context | KV fp16 GB | KV q8 (about half) GB | Note |
| --- | --- | --- | --- |
| 8k | 0.05 | 0.03 |  |
| 32k | 0.20 | 0.10 |  |
| 128k | 0.81 | 0.40 |  |
| 256k | 1.61 | 0.81 |  |

Memory total = weights + fp16 KV + 0.8 GB runtime/compute buffer (assumption). Add the vision projector if used. Fits = total at or under 11.5 GB on a 12 GB card; tight = 11.5-12.3 GB.

| Context | 4-bit total GB | 4-bit on 12 GB? | 8-bit total GB | 8-bit on 12 GB? | Note |
| --- | --- | --- | --- | --- | --- |
| 8k | 22.85 | offload only (weights 22.00 GB) | 34.85 | no (weights 34.00 GB) |  |
| 32k | 23.00 | offload only (weights 22.00 GB) | 35.00 | no (weights 34.00 GB) |  |
| 128k | 23.61 | offload only (weights 22.00 GB) | 35.61 | no (weights 34.00 GB) |  |
| 256k | 24.41 | offload only (weights 22.00 GB) | 36.41 | no (weights 34.00 GB) |  |

Offload only. With Q4 about 22 GB (assumed) + KV under 2 GB at 256k + overhead, total is about 23-25 GB across VRAM and RAM. On 12 GB VRAM + 32 GB RAM the total fits on paper, but the Q4 size is unverified (range 20-25 GB) and 8-bit (~34 GB) exceeds RAM. The 1M context at 6 KiB/token needs 6.4 GB KV plus the Mamba state. Owner's decision; no 3060 measurement exists.

## 6. Speed on RTX 3060 12 GB: measured or published, and what is not measured

| Context | Output tok/s | Prompt tok/s | Source and type |
| --- | --- | --- | --- |
| all contexts | not measured | not measured | No RTX 3060 measurement found |

No 3060 measurement was found for Cascade-3. The sibling Nemotron-3-Nano-30B-A3B file has bandwidth estimates (84-103 tok/s only if fully on GPU), but that model does not fit 12 GB and is not a measurement. Do not transfer those numbers to Cascade-3.

**Not measured / owner's decision:** All speed rows and the exact Q4 file size. If it is tested, first confirm llama.cpp/vLLM support, then measure Q4 at 8k/32k/128k with peak VRAM and RAM; check whether 32 GB RAM survives. No model runs on this PC without the owner's go.

## 7. What can be edited

| Edit | Answer | Notes |
| --- | --- | --- |
| Full fine-tune | No: 31.6B class requires a server or multi-GPU. | 12 GB card limit; judge memory before any run. |
| LoRA / QLoRA | MoE LoRA via NVIDIA NeMo is possible in principle; 12 GB + 32 GB fit not verified. | Check Unsloth / Transformers support for this architecture first. |
| Vocab resize | 131,072 tokens; resize possible, new tokens need training. | Needs matching embedding and output head; new tokens must be trained. |
| Layer surgery | Hard: Mamba-2 + attention + MoE hybrid. | Prune/add needs retraining; hybrid/MoE layers make it harder. |
| Tool-calling format | Agentic coding post-train; tool format from the Nemotron template; verify parser. | Test with the repo chat template; keep parser and template matched. |

## 8. What it is weak at

- Offload only; Q4 size unverified (20-25 GB) and 32 GB RAM is tight.
- No 3060 speed measurement at all.
- HLE 15.4 is low for 2026; strong coding is the only clear reason to take it.
- Custom NemotronH hybrid; runtime support for Cascade-3 may lag.

## 9. Verdict for BubbaAI

High-capability agentic coding model (SWE-bench Verified 75.7) under permissive OpenMDW terms, but it is an offload project with no 3060 data and a tight 32 GB RAM budget. Put it behind Ornith-1.5-35B-A3B, SenseNova-Loop-9B and Qwen4 until its real Q4 size and 3060 speed are measured.

## 10. Sources (all read 2026-12-27)

- https://huggingface.co/nvidia/Nemotron-Labs-Cascade-3-30B-A3B
- https://huggingface.co/nvidia/Nemotron-Labs-Cascade-3-30B-A3B/raw/main/config.json
- https://www.llm.build/research/nemotron-cascade-3-30b-a3b-sovereign-teardown
- https://modelbrief.app/cascade-3-30b-a3b
- https://openmdw.ai/license/1-1/

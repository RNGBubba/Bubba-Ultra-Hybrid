# NVIDIA Nemotron 3.5 Lightning 30B-A3B

> Pass 117 research note. Read 2026-12-27. Research only: no model was downloaded, loaded or run on the owner's PC.

## 1. Identity and licence

| Item | Value |
| --- | --- |
| HF repo id | `nvidia/NVIDIA-Nemotron-3.5-Lightning-30B-A3B-BF16` |
| Author | NVIDIA |
| Release date | 2026-08-11 (HF API created; launch Aug 2026) |
| Parameters | 31.58B stored / about 3.6B active (docs say 30B / 3B) |
| Context | 262,144 native per docs; extensible to 1,048,576 (1M) |
| Mode | Text-only reasoning model; hybrid Mamba-Transformer MoE + MTP |

**Licence in plain words:**

- OpenMDW 1.1: free to use, modify, distribute and commercialise; no revenue cap.
- Duties: if you distribute the model or a derivative, keep a copy of the agreement and all copyright/notice files. Patent-lawsuit termination clause. Outputs have no restrictions.

## 2. Parameters, architecture, context

- NemotronH architecture: 52 layers (23 Mamba-2, 23 MoE, 6 attention); hidden 2688; 128 routed experts top-6 + 1 shared; MoE intermediate 1856; 32 Q / 2 KV heads, head dim 128; vocab 131,072; untied embeddings; MTP head.
- Hybrid Mamba-Transformer keeps KV small (6 KiB/token) plus fixed Mamba state; weights dominate.
- Card benchmarks include strong long-context RULER and reasoning, but coding is weaker than Cascade-3 and Ornith-1.5-35B-A3B.

## 3. Benchmarks (as published; not run here)

| Area | Benchmark | Score |
| --- | --- | --- |
| Agentic coding | SWE-bench Verified | 52.20 |
| Agentic coding | SWE Multilingual | 37.13 |
| Telecom tools | Tau2 Telecom | 59.65 |
| Terminal | Terminal-Bench 2.1 | 24.44 |
| Science | GPQA | 76.45 |
| Long context | AA-LCR | 52.38 |
| Long context | RULER-v1, 1M | 91.52 |
| Instruction | IFBench | 72.00 |
| General | MMLU | 78.63 |
| General | MMLU-Pro | 67.50 |
| Coding base | LiveCodeBench (base) | 29.77 |

## 4. Weight file sizes (4-bit and 8-bit)

| File / quant | Size | Note |
| --- | --- | --- |
| BF16 | about 63.2 GB | parameter estimate; card/repo BF16 |
| Q4_K_M (estimate) | about 20-25 GB | no exact size checked; sibling Nemotron-3-Nano-30B-A3B Q4_K_M 24.57 GB; 4-bit table uses 22 GB midpoint |
| Q8 (estimate) | about 34 GB | estimate about half of BF16 plus embeddings |

## 5. KV cache and memory at 8k, 32k, 128k and 256k

**KV formula (fp16, 2 bytes per value):** `KV = layers x tokens x 2 (K and V) x n_kv_heads x head_dim x 2 bytes`, plus any fixed window state.

6 full-attention layers x 2 KV heads x 128 dim x 2 x 2 bytes = 6 KiB per token. Mamba-2 state about 50 MB FP32 per sequence (sibling 30B figure).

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

Offload only. Q4 about 22 GB (assumed) + under 2 GB KV at 256k + overhead is about 24-25 GB across VRAM and RAM. On 12 GB + 32 GB the total fits on paper, but the Q4 size is unverified and 8-bit (~34 GB) exceeds RAM. 1M context needs 6.4 GB KV plus Mamba state, which is too much combined with weights on 32 GB. Owner's decision; no 3060 measurement exists.

## 6. Speed on RTX 3060 12 GB: measured or published, and what is not measured

| Context | Output tok/s | Prompt tok/s | Source and type |
| --- | --- | --- | --- |
| all contexts | not measured | not measured | No RTX 3060 measurement found |

No 3060 measurement was found. Do not reuse sibling Nemotron estimates: they assume the model is fully on the GPU, which is false for a 31.6B model on a 12 GB card.

**Not measured / owner's decision:** All speed rows and exact Q4 file size. Test Q4 at 8k/32k/128k with VRAM/RAM peaks if the owner wants a long-context reasoning model; first confirm Nemotron 3.5 support in llama.cpp or vLLM. No model runs on this PC without the owner's go.

## 7. What can be edited

| Edit | Answer | Notes |
| --- | --- | --- |
| Full fine-tune | No: 31.6B class needs a server or multi-GPU. | 12 GB card limit; judge memory before any run. |
| LoRA / QLoRA | MoE LoRA via NeMo possible in principle; 12 GB + 32 GB fit not verified. | Check Unsloth / Transformers support for this architecture first. |
| Vocab resize | 131,072 tokens; resize possible, new tokens need training. | Needs matching embedding and output head; new tokens must be trained. |
| Layer surgery | Hard: Mamba + attention + MoE hybrid. | Prune/add needs retraining; hybrid/MoE layers make it harder. |
| Tool-calling format | Reasoning model; tool calling is not clearly claimed on the rows read; test template. | Test with the repo chat template; keep parser and template matched. |

## 8. What it is weak at

- Offload only; Q4 size unverified (20-25 GB) and 32 GB RAM is tight.
- No 3060 speed measurement.
- Coding is mid-tier (SWE Verified 52.2) versus Ornith 1.5 35B (79.0) and Cascade-3 (75.7).
- 1M context is not reachable with 22 GB weights on 32 GB RAM; native 262k is the realistic ceiling.

## 9. Verdict for BubbaAI

A long-context hybrid reasoning model with good RULER/GPQA rows, but on this PC it is an unmeasured offload project and weaker at coding than Ornith 1.5 35B-A3B and Cascade-3. Not a first pick; keep as a research reference for Mamba-MoE efficiency.

## 10. Sources (all read 2026-12-27)

- https://huggingface.co/nvidia/NVIDIA-Nemotron-3.5-Lightning-30B-A3B-BF16
- https://huggingface.co/nvidia/NVIDIA-Nemotron-3.5-Lightning-30B-A3B-BF16/raw/main/config.json
- https://research.nvidia.com/labs/nemotron/Nemotron-3.5-Super-and-Lightning
- https://docs.nvidia.com/nemotron/latest/nemotron/lightning35/README.html
- https://artificialanalysis.ai/articles/nemotron-3-5-lightning-launch
- https://openmdw.ai/license/1-1/

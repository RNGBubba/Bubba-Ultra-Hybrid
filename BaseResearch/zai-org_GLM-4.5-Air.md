# zai-org/GLM-4.5-Air

Batch 3 report (GLM family). Research date: December 17, 2026. Read-only study; no model was loaded or run on the target PC.

## 1. Identity and licence

| Item | Value |
|---|---|
| HF repo id | `zai-org/GLM-4.5-Air` |
| Author | Z.ai (Zhipu AI) |
| Release date | July 28, 2025 |
| Params | 106B total (paper: 107B), **12B active** (13.4B counting shared/embeddings per third-party anatomy) |
| Licence | **MIT** |
| Gated repo | No |

**Rename / redistribute:** Yes. MIT — commercial use, modification, redistribution, private use with copyright and permission notice. Bubba may rename.

## 2. Architecture

- Layers: 46 (1 dense lead layer + 45 MoE layers).
- Hidden size 4096. Attention: GQA, 96 query heads, 8 KV heads, head_dim 128; **partial rotary** (0.5). **Not MLA.**
- **MoE:** 128 routed experts + 1 shared expert, **8 active per token**.
- **MTP:** 1 MTP layer (multi-token prediction) in the checkpoint.
- Context: 128K (131,072).
- Vocab: 151,552. Tokenizer: GLM-4 BPE.
- Hybrid thinking / non-thinking mode. Tool calls supported in chat template.
- Paper: https://arxiv.org/abs/2508.06471

## 3. Benchmarks (Z.ai blog / paper)

| Area | Benchmark | Score |
|---|---|---|
| General | MMLU-Pro | 81.4 |
| Reasoning | AIME 24 | 89.4 |
| Reasoning | MATH 500 | 98.1 |
| Reasoning | GPQA | 75.0 (HF eval 71.72) |
| Reasoning | HLE | 8.12 |
| Coding | SciCode | 37.3 |
| Coding | SWE-bench Verified | 57.6 |
| Agentic | Terminal-Bench | 30.0 |
| Agentic | BrowseComp | 21.3 |
| Tool calling | TAU-Retail | 77.9 |
| Tool calling | TAU-Airline | 60.8 |
| Tool calling | BFCL v3 | 76.4 |

Links: https://z.ai/blog/glm-4.5 ; https://arxiv.org/abs/2508.06471 ; https://huggingface.co/zai-org/GLM-4.5-Air

## 4. Download size

| Format | Size |
|---|---|
| bf16 safetensors | ~212 GB |
| Q4_K_M GGUF (unsloth) | 73.0 GB |
| UD-Q4_K_XL GGUF | 67.7 GB |
| Q2_K GGUF | 45.3 GB |

## 5. KV cache and total VRAM

Formula (fp16 KV): `KV bytes/token = 2 × layers × KV heads × head_dim × 2` = 2 × 46 × 8 × 128 × 2 = **188,416 B/token (184 KiB)**.
Total VRAM = Q4 weights + KV + ~0.7 GB.

| Context | KV fp16 GB | Total Q4 + KV + 0.7 GB |
|---|---|---|
| 4k | 0.77 | **69.17 GB** (UD-Q4_K_XL 67.7 → 69.2) |
| 32k | 6.17 | **74.57 GB** |
| 128k | 24.70 | 93.10 GB |
| 256k | 49.39 | 117.79 GB |

**Does not fit 12 GB VRAM + 32 GB RAM (~36 GB usable).** Q4 is 68–73 GB. Even Q2_K (45.3 GB) exceeds fast memory. Not runnable at target speed on this PC.

## 6. Speed estimates (RTX 3060 12 GB + 32 GB RAM)

**Formula (decode):** `tok/s ≈ BW_eff / bytes_read_per_token`; active experts for Q4 ≈ 70 × (12 / 106) ≈ 7.9 GB per token, plus shared/attention. With ~10 GB VRAM, rest streams from RAM/SSD. `tok/s ≈ 1 / (active_GPU/250 + active_RAM/25 + active_SSD/3)`. **Prompt:** `tok/s ≈ F_eff / (2 × 12B)`; prompt processing is CPU/offload-bound, so **F_eff = 0.05–0.15 TFLOPS** → 0.05e12 / 24e9 to 0.15e12 / 24e9 = **2.1–6.3 tok/s**.

Estimates only (model spills to RAM/SSD):

| Context | Output tok/s (estimate) | Prompt read tok/s (estimate) |
|---|---|---|
| 4k | **< 1–2** | **2.1–6.3** (F_eff 0.05–0.15 TFLOPS) |
| 32k | **< 1–2** | ~2.1–6.3 (estimate; same F_eff) |

**Not viable for 50 tok/s.** Needs ≥96 GB fast memory for a good experience.

## 7. What you can edit

| Change | Easy? | Notes |
|---|---|---|
| Rename / redistribute | **Easy** | MIT |
| Weights / finetune | Hard on this PC | Official LoRA recipe: H100 × 4 (Llama Factory); QLoRA est. ~79 GB |
| Experts | Hard | 128+1 experts; expert pruning needs tooling + eval |
| Layers | Hard | 46 layers |
| Attention | Hard | GQA + partial rotary |
| KV quantize | Easy but not enough | Still 68+ GB weights |
| Tokenizer / embeddings | Medium | 151K vocab |
| Context extension | Hard | 128K trained |
| Remove MTP layer | Medium | Possible for faster inference; hurts speculative decoding |
| Full retrain | Cloud only | 106B MoE |

## 8. What it already has

| Feature | Present? |
|---|---|
| MoE | Yes (128 routed + 1 shared, 8 active) |
| Hybrid attention | No (GQA full attention, partial rotary) |
| MTP | Yes (1 layer) |
| Reasoning mode | Yes: hybrid thinking / non-thinking |
| Tool calling | Yes (BFCL v3 76.4, τ-bench) |
| Vision / audio | No (siblings: GLM-4.5V) |
| Long context | 128K |
| Chat template | Yes (GLM-4.5 template with thinking toggle and tools) |

## 9. Limits / what cannot be added

- **Hardware:** 106B total, 68–73 GB Q4. Not runnable at target speed on 12 GB VRAM + 32 GB RAM.
- **Fine-tune:** QLoRA ≈ 79 GB VRAM (estimate, cloudgpu.app); official LoRA uses 4×H100. Not doable on the card.
- **Context:** 128K trained; 256k KV = 49.4 GB fp16 on top of 70 GB weights.
- No vision in this checkpoint.
- No MLA (so KV is larger than GLM-4.7-Flash); no KV-sharing trick.
- **Licence:** MIT — no restriction. Tooling: llama.cpp merged support via PR #14939 (Aug 2025); Unsloth/transformers support good.

## 10. Fine-tune support on RTX 3060 12 GB

- Official LoRA recipe uses Llama Factory on H100×4; NeMo needs 64×H100 for full training. https://github.com/zai-org/GLM-4.5
- Third-party QLoRA estimate ~78.6 GB VRAM: https://cloudgpu.app/vram/glm-4-5-air
- Unsloth requirements table (nearest rows): 90B QLoRA 53 GB / LoRA 212 GB; 81B QLoRA 48 GB / LoRA 192 GB. https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
- **On the 12 GB card: not possible.** Cloud only.

## 11. Fit with Bubba

| Bubba need | Fit | Why |
|---|---|---|
| Memory | No | Not runnable at speed |
| Coding | Strong scores, not runnable | SWE-bench Verified 57.6 |
| Agentic workflow | Good scores, not runnable | Terminal-Bench 30.0, BrowseComp 21.3 |
| Sub-agents | No | Too slow/large |
| Reasoning | Strong scores, not runnable | AIME24 89.4, GPQA 75.0 |
| Tool usage | Strong scores, not runnable | BFCL v3 76.4, TAU 77.9/60.8 |

**Sidecar fit:** none on this PC. **256k:** no.

**Verdict:** strong MIT-licensed MoE agent model for servers; **not runnable on the target card**. Its small sibling GLM-4.7-Flash is the one to test on this machine.

## 12. Sources

- HF model card: https://huggingface.co/zai-org/GLM-4.5-Air
- Config: https://huggingface.co/zai-org/GLM-4.5-Air/raw/main/config.json
- Licence: https://huggingface.co/zai-org/GLM-4.5-Air/raw/main/LICENSE
- Z.ai blog: https://z.ai/blog/glm-4.5
- Technical report: https://arxiv.org/abs/2508.06471
- GitHub: https://github.com/zai-org/GLM-4.5
- llama.cpp PR: https://github.com/ggml-org/llama.cpp/pull/14939
- GGUF sizes: https://huggingface.co/unsloth/GLM-4.5-Air-GGUF

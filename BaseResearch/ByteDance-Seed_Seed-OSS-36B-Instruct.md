# ByteDance-Seed/Seed-OSS-36B-Instruct

Batch 3 report (ByteDance Seed family). Research date: December 17, 2026. Read-only study; no model was loaded or run on the target PC.

## 1. Identity and licence

| Item | Value |
|---|---|
| HF repo id | `ByteDance-Seed/Seed-OSS-36B-Instruct` |
| Author | ByteDance Seed |
| Release date | August 20, 2025 |
| Params | 36.15B, **dense** |
| Licence | **Apache 2.0** |
| Gated repo | No |

**Rename / redistribute:** Yes, freely. Apache 2.0 — commercial use, modification, redistribution, private use; keep copyright, licence and NOTICE, state changes, patent grant. No naming or MAU limits. (A base model `Seed-OSS-36B-Base` also exists.)

## 2. Architecture

- Layers: 64. Hidden size 5120. Intermediate size 27,648.
- Attention: GQA, 80 query heads, 8 KV heads, head_dim 128. RoPE theta 10,000,000.
- MoE / MTP / hybrid / sliding window: none; full attention on all 64 layers.
- Context: **524,288 (512K native)**. Vocab: 155,136. Tokenizer: Seed BPE.
- **Thinking budget:** number of thinking tokens controlled at inference, must be a multiple of 512; **budget 0 = direct answer without thinking**.
- Trained by ByteDance Seed; focus on reasoning, coding, long context, tool use.

## 3. Benchmarks (HF model card / GitHub)

| Area | Benchmark | Score |
|---|---|---|
| General | MMLU | 87.4 |
| General | MMLU-Pro | 82.7 |
| Reasoning | GPQA-D | 71.4 |
| Reasoning | SuperGPQA | 55.7 |
| Reasoning | SimpleQA | 9.7 |
| Reasoning | AIME 24 | 91.7 |
| Reasoning | AIME 25 | 84.7 |
| Reasoning | BeyondAIME | 65 |
| Reasoning | HLE | 10.1 |
| Coding | LiveCodeBench v6 | 67.4 |
| Instruction | IFEval | 85.8 |
| Tool calling | TAU1-Retail | 70.4 |
| Coding/Agentic | SWE-bench Verified (AgentLess) | 47 |
| Coding | Multi-SWE-Bench | 17 |
| Long context | RULER 128K | 94.6 |
| Tool/long context | AIR-Bench | 75.6 |

Links: https://huggingface.co/ByteDance-Seed/Seed-OSS-36B-Instruct ; https://github.com/ByteDance-Seed/seed-oss

## 4. Download size

| Format | Size |
|---|---|
| bf16 safetensors | ~72.3 GB |
| Q4_K_M GGUF (unsloth) | 21.76 GB |
| UD-Q4_K_XL GGUF | 22.0 GB |
| Q8_0 GGUF | ~38.4 GB |

## 5. KV cache and total VRAM

Formula (fp16 KV): `KV bytes/token = 2 × layers × KV heads × head_dim × 2` = 2 × 64 × 8 × 128 × 2 = **262,144 B/token (256 KiB)**.
Total = Q4 weights + KV + ~0.7 GB.

| Context | KV fp16 GB | Total Q4 + KV + 0.7 GB |
|---|---|---|
| 4k | 1.07 | **23.53 GB** (needs RAM offload) |
| 32k | 8.59 | **31.05 GB** (fits PC total ~36 GB, tight) |
| 128k | 34.36 | 56.82 GB (not on this PC) |
| 256k | 68.72 | 91.18 GB (not on this PC) |
| 512k (native) | 137.4 | 159.9 GB |

Q8 KV halves the cache (128k → 17.2 GB, still too big with 21.8 GB weights on 12+32 GB). Q4 KV quarters it (128k → 8.6 GB, total ~31 GB — borderline; 256k → 17.2 GB, total ~40 GB, over budget).

## 6. Speed estimates (RTX 3060 12 GB, i5-6600K, 32 GB RAM)

**Formula (decode):** `tok/s ≈ BW_eff / bytes_read_per_token`. Dense 36B → all 21.76 GB of Q4 weights are read for every token. BW_eff in VRAM = 234–288 GB/s; RAM path ≈ 20–30 GB/s. With 21.76 GB weights and 12 GB VRAM, ~10 GB VRAM + ~11.8 GB RAM: time per token ≈ 10/250 + 11.8/25 ≈ 40 + 472 ms ≈ 0.51 s → ~2 tok/s.
**Formula (prompt):** `tok/s ≈ F_eff / (2 × 36.15B)`; F_eff ≈ 8–15 TFLOPS GPU but CPU side limited (~3–10 GFLOPS per GB on RAM).

**Estimates only:**

| Context | Output tok/s (estimate) | Prompt read tok/s (estimate) |
|---|---|---|
| 4k | **1.5–2.2** | **0.7–2.1** |
| 32k | **0.9–1.4** | ~0.5–1.5 (estimate) |

**Dense 36B cannot reach 50 tok/s on 12 GB VRAM + 32 GB RAM.** Needs 48 GB+ VRAM to be fast.

## 7. What you can edit

| Change | Easy? | Notes |
|---|---|---|
| Rename / redistribute | **Easy** | Apache 2.0 |
| Weights / QLoRA finetune | Medium (cloud/offload) | Axolotl QLoRA ~27.7 GiB VRAM; 12 GB too small |
| Experts | N/A | Dense |
| Layers | Medium | 64 layers; pruning hurts |
| Attention | Hard | Retraining (GQA 80/8) |
| KV quantize | Easy | Q4 KV brings 128k to ~8.6 GB, but weights still 21.8 GB |
| Tokenizer / embeddings | Medium | 155,136 vocab |
| Context extension | Hard | Already 512K native |
| Thinking budget | **Easy** | Runtime setting, multiples of 512; 0 = no thinking |
| Full retrain | Cloud only | 36B dense |

## 8. What it already has

| Feature | Present? |
|---|---|
| MoE | No (dense 36B) |
| Hybrid attention | No |
| MTP | No |
| Reasoning mode | **Yes: controllable thinking budget (multiples of 512; 0 = direct)** |
| Tool calling | Yes (vLLM `seed_oss` tool parser; TAU1-Retail 70.4) |
| Vision / audio | No |
| Long context | **512K native**; RULER 128K 94.6 |
| Chat template | Yes (Seed-OSS chat template) |
| Licence | Apache 2.0 |

## 9. Limits / what cannot be added

- **Dense 36B:** every token reads 21.76 GB (Q4). On this card ~1.5–2.2 tok/s. No MoE speedup. **Main blocker.**
- **Fine-tune:** Axolotl QLoRA ~27.7 GiB VRAM; 12 GB card is too small. Cloud or CPU-offload training only.
- **Context:** 512K native is excellent, but KV at 128k is 34.4 GB fp16 (8.6 GB Q4 KV). On this PC only 4k–32k is practical; 256k needs ~69 GB KV fp16.
- **Tooling:** llama.cpp supports Seed-OSS; tool-calling parser is in vLLM (`seed_oss`); verify llama.cpp tool template. SWE-bench score is 47 with AgentLess, Multi-SWE-Bench 17 (weak repo-level coding).
- No vision, no audio, no MoE, no MTP.
- **Licence:** none (Apache 2.0).
- Thinking budget: very large budgets slow output a lot on this card.

## 10. Fine-tune support on RTX 3060 12 GB

- Axolotl Seed-OSS page: **QLoRA ≈ 27.7 GiB VRAM** (8×H100-class recipes for larger settings; single-GPU QLoRA still needs >24 GB). https://docs.axolotl.ai/docs/models/seed-oss.html
- Unsloth has GGUF/4-bit conversions for Seed-OSS; no 12 GB training path documented.
- Unsloth requirements table nearest rows: 32B QLoRA 26 GB / LoRA 76 GB. https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
- **On the 12 GB card: not practical.** Inference only.

## 11. Fit with Bubba

| Bubba need | Fit | Why |
|---|---|---|
| Memory | Strong scores, too slow | 512K native, RULER 128K 94.6 |
| Coding | Medium | LCB v6 67.4, SWE-bench 47, Multi-SWE 17 |
| Agentic workflow | Weak–Medium | TAU1-Retail 70.4; agentic repo work weak |
| Sub-agents | No | 1.5–2.2 tok/s |
| Reasoning | **Strong** | AIME24 91.7, GPQA 71.4, controllable thinking budget |
| Tool usage | Medium | TAU1-Retail 70.4; tool parser in vLLM |

**Sidecar fit:** memory system — strong long-context capacity (RULER 94.6) but too slow on this card; J-Space — thinking budget is a nice fit for controllable reasoning, but speed kills it; graph RAG — tool calling medium; **256k** — native 512K but KV 68.7 GB fp16 (17.2 GB Q4), cannot fit with weights.

**Verdict:** good Apache-2.0 dense reasoning/long-context model for servers or bigger GPUs; **on this card it is too slow (1.5–2.2 tok/s) and too big to fine-tune**. Better as a cloud option or a later upgrade target.

## 12. Sources

- HF model card: https://huggingface.co/ByteDance-Seed/Seed-OSS-36B-Instruct
- Config: https://huggingface.co/ByteDance-Seed/Seed-OSS-36B-Instruct/raw/main/config.json
- Licence: https://huggingface.co/ByteDance-Seed/Seed-OSS-36B-Instruct/raw/main/LICENSE
- Paper: https://arxiv.org/abs/2508.10925
- GitHub: https://github.com/ByteDance-Seed/seed-oss
- Axolotl: https://docs.axolotl.ai/docs/models/seed-oss.html
- Unsloth requirements: https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
- GGUF: https://huggingface.co/unsloth/Seed-OSS-36B-Instruct-GGUF

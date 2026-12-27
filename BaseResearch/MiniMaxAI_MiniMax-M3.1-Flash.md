# MiniMaxAI/MiniMax-M3.1-Flash

Batch 3 report (MiniMax family, newest practical model). Research date: December 17, 2026. Read-only study; no model was loaded or run on the target PC.

## 1. Identity and licence

| Item | Value |
|---|---|
| HF repo id | `MiniMaxAI/MiniMax-M3.1-Flash` |
| Author | MiniMax |
| Release date | October 19, 2026 (HF repo October 23, 2026) |
| Params | **428B total, 23B active** (MoE) |
| Licence | **MiniMax Community License** (not MIT) |
| Gated repo | No |

**Rename / redistribute:** Community licence. **Non-commercial use is free.** Commercial use requires: (1) prominently display "Built with MiniMax M3.1-Flash" on the UI/product; (2) if yearly revenue is **≤ $20M**, send a one-time notice to api@minimax.io; (3) if yearly revenue is **> $20M**, a prior written authorisation from MiniMax is needed. Prohibited uses include military use. **Fine-tuned models and hosted APIs count as commercial use.** Renaming for redistribution is allowed only with the attribution and notice terms met.

## 2. Architecture

- Layers: 60 (**first 3 dense, 57 MoE**). Hidden size 6144.
- Attention: GQA, 64 query heads, 4 KV heads, head_dim 128, with **MSA sparse attention on all layers** — top-16 blocks of 128 tokens plus local blocks per query. Sparse attention reduces compute per token, **not the stored KV cache**.
- **MoE:** 128 routed experts + 1 shared, **4 active per token**.
- **DSpark** speculative draft head. **QAT** (quantisation-aware training) with MXFP8/NVFP4 checkpoints.
- **Native multimodal:** text, image, video input.
- Context: **1,048,576 (1M)**. Vocab: 200,064. Tokenizer: MiniMax BPE.
- Reasoning effort setting: low to max. Tool calling: yes.
- Newer sibling: MiniMax-M4 (Dec 3, 2026, 2.74T total / 66B active, 1M context, MSA2 + MFlashKV, native multimodal). Far larger.

## 3. Benchmarks (HF model card / MiniMax blog)

| Area | Benchmark | Score |
|---|---|---|
| Agentic | Automation-Bench | 62.8 |
| Tool calling | BankerToolBench | 76.2 |
| Agentic | Terminal Bench 4.0 | 38.1 |
| Long context | LOCA-Bench 256K | 60.3 |
| Agentic | Agents' Last Exam | 29.6 |
| Agentic | OSWorld 2.0 | 61.7 |
| Coding | DeepSWE v1.1 | 73.7 |
| Coding | NL2Repo | 61.2 |
| Coding | SWE Refactor | 23.0 |
| Security | CyberGym | 82.2 |
| Reasoning | HLE (no tools) | 43.4 |
| Vision | CharXiv RQ | 82.5 |
| Vision | GDP.pdf AA | 20.8 |
| General | PostTrain Bench | 39.3 |
| Vision | BabyVision (tools) | 91.0 |

Links: https://huggingface.co/MiniMaxAI/MiniMax-M3.1-Flash ; https://minimax.io/blog/minimax-m31f

## 4. Download size

| Format | Size |
|---|---|
| bf16 | ~856 GB |
| UD-Q4_K_XL GGUF (unsloth) | 249.4 GB |
| UD-Q2_K_XL GGUF | 143.9 GB |
| UD-IQ1_M GGUF | 129.4 GB |
| UD-Q8_K_XL GGUF | 259.1 GB (as listed; use as reported) |

## 5. KV cache and total VRAM

Formula (fp16 KV, full cache for 60 layers; MSA changes compute, not stored KV): `KV bytes/token = 2 × layers × KV heads × head_dim × 2` = 2 × 60 × 4 × 128 × 2 = **122,880 B/token (120 KiB)**.
Total = weights + KV + ~0.7 GB.

| Context | KV fp16 GB | Total with Q4 + KV + 0.7 GB |
|---|---|---|
| 4k | 0.50 | **~250.6 GB** |
| 32k | 4.03 | **~254.1 GB** |
| 128k | 16.11 | 266 GB |
| 256k | 32.21 | 282.3 GB (well inside the 1M native context; hardware is the limit) |

MSA keeps the KV memory the same as dense attention at these dims; only attention FLOPs drop (top-16 blocks of 128 = ~2,048 tokens per query plus local). So KV table above is a **full-cache estimate**; some sparse-attention implementations may store only selected blocks, not verified for llama.cpp.

**Does not fit 12 GB VRAM + 32 GB RAM.** Q4 ~249 GB; smallest 1-bit ~129 GB. Unsloth states 1-bit needs ~134 GB, 2-bit ~150 GB, 4-bit ~256 GB of RAM+VRAM. https://unsloth.ai/docs/models/minimax-m3.1-flash

## 6. Speed estimates (RTX 3060 12 GB + 32 GB RAM)

**Formula (decode):** `tok/s ≈ BW_eff / bytes_read_per_token`. Active params 23B / 428B → Q4 active bytes ≈ 249 × 23/428 ≈ 13.4 GB per token. Fast memory ~34 GB holds only the first layer slices; the rest streams from SSD (~2–5 GB/s).

Estimates only:

| Context | Output tok/s (estimate) | Prompt read tok/s (estimate) |
|---|---|---|
| 4k | **< 1** | **< 1** |
| 32k | **< 1** | < 1 |

**Not viable.** Needs a server with ≥150 GB RAM/VRAM for 2-bit, ≥256 GB for 4-bit (Unsloth figures).

## 7. What you can edit

| Change | Easy? | Notes |
|---|---|---|
| Rename | Allowed with conditions | Community licence: free for non-commercial use; commercial use needs the "Built with MiniMax M3.1-Flash" display plus notice to api@minimax.io (≤ $20M/year) or prior written authorisation (> $20M/year) |
| Weights / finetune | Impossible locally | QLoRA base weights ~249 GB (QDNA figure); cloud only |
| Experts | Hard | 128+1 experts |
| Layers | Hard | 60 layers |
| Attention (MSA sparse) | Very hard | Custom sparse kernels |
| KV quantize | Easy, not enough | Weights dominate |
| Tokenizer / embeddings | Medium on cloud | 200,064 vocab |
| Context extension | Hard | 1M trained |
| Remove DSpark head | Medium | Loses speculative decode speed |
| Full retrain | Cloud only | 428B |

## 8. What it already has

| Feature | Present? |
|---|---|
| MoE | Yes (128 routed + 1 shared, 4 active) |
| Hybrid attention | Sparse attention (MSA), not linear/hybrid; all layers sparse |
| MTP | No MTP; has **DSpark** speculative draft head |
| Reasoning mode | Yes (reasoning effort low–max) |
| Tool calling | Yes (BankerToolBench 76.2, Toolathlon-type tasks) |
| Vision / audio | Vision yes (image + video); no audio |
| Long context | 1M |
| Chat template | Yes (MiniMax M3.1 template) |
| QAT | Yes (MXFP8/NVFP4) |

## 9. Limits / what cannot be added

- **Size:** 249 GB Q4, 129 GB 1-bit. Not runnable on this PC.
- **Training:** QLoRA base weights ~249 GB (QDNA); cloud only. Unsloth integration was listed "in progress" on the card but Unsloth docs exist.
- **Context:** 1M trained; hardware cannot run it.
- **KV:** full-cache estimate 32.2 GB at 256k; MSA compute savings do not reduce stored KV in the estimate.
- **Licence:** Community licence — commercial attribution + notice to api@minimax.io (≤ $20M revenue) or prior authorisation (> $20M); fine-tuned models and hosted APIs count as commercial; military prohibited. **Not MIT.**
- **Tooling:** llama.cpp merged PR #31192 (Oct 26, 2026, merged Nov 19, 2026) — very new; use a current build. Unsloth GGUF available.
- No audio.

## 10. Fine-tune support on RTX 3060 12 GB

- QDNA (French doc): MiniMax with Unsloth — QLoRA base weights ~249 GB; cloud required. https://qdna.fr/en/architecture/servir/minimax-avec-unsloth
- Unsloth guide: https://unsloth.ai/docs/models/minimax-m3.1-flash — 1-bit ~134 GB, 2-bit ~150 GB, 4-bit ~256 GB RAM+VRAM for inference; finetune cloud-only.
- **On the 12 GB card: not possible.**

## 11. Fit with Bubba

| Bubba need | Fit | Why |
|---|---|---|
| Memory | Strong scores (LOCA 256K 60.3), not runnable | 1M context |
| Coding | Strong scores, not runnable | DeepSWE v1.1 73.7 |
| Agentic workflow | Strong scores, not runnable | OSWorld 61.7, Automation-Bench 62.8 |
| Sub-agents | 23B active is efficient in theory, not runnable | 249 GB Q4 |
| Reasoning | Strong scores, not runnable | HLE 43.4 |
| Tool usage | Strong scores, not runnable | BankerToolBench 76.2 |

**Sidecar fit:** none on this PC. **256k:** on paper yes (1M), hardware no.

**Verdict:** strong multimodal agent model with 1M context, **not runnable on the target card**, and the Community licence adds commercial attribution. Reference only.

## 12. Sources

- HF model card: https://huggingface.co/MiniMaxAI/MiniMax-M3.1-Flash
- Config: https://huggingface.co/MiniMaxAI/MiniMax-M3.1-Flash/raw/main/config.json
- Licence: https://huggingface.co/MiniMaxAI/MiniMax-M3.1-Flash/raw/main/LICENSE
- MiniMax blog: https://minimax.io/blog/minimax-m31f
- Unsloth guide: https://unsloth.ai/docs/models/minimax-m3.1-flash
- QDNA: https://qdna.fr/en/architecture/servir/minimax-avec-unsloth
- llama.cpp PR: https://github.com/ggml-org/llama.cpp/pull/31192
- GGUF: https://huggingface.co/unsloth/MiniMax-M3.1-Flash-GGUF
- M4 announcement: https://minimax.io/blog/m4

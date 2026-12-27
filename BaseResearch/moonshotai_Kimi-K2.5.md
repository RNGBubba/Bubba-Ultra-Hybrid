# moonshotai/Kimi-K2.5

Batch 3 report (Kimi family). Research date: December 17, 2026. Read-only study; no model was loaded or run on the target PC.

## 1. Identity and licence

| Item | Value |
|---|---|
| HF repo id | `moonshotai/Kimi-K2.5` |
| Author | Moonshot AI |
| Release date | January 27, 2026 (model card changelog Jan 29; paper Feb 2, 2026) |
| Params | **1T total, 32B active** (MoE) |
| Licence | **Modified MIT** |
| Gated repo | No |

**Rename / redistribute:** Mostly MIT, with one extra clause. If a commercial product or service built on it has **more than 100M monthly active users OR more than $20M monthly revenue**, the UI must prominently display "Kimi K2.5". Below those thresholds, MIT terms apply: rename allowed, keep copyright and permission notice. No restriction for internal/private use.

## 2. Architecture

- Layers: 61 (1 dense layer + 60 MoE layers). Hidden size 7168.
- Attention: **MLA** — 64 heads, q_lora_rank 1536, kv_lora_rank 512, qk_nope 128, qk_rope 64, v_head_dim 128.
- **MoE:** 384 routed experts + 1 shared, **8 active per token**.
- **Vision:** MoonViT ~400M parameters, image and video input.
- **Native INT4 MoE weights** in the original checkpoint (quantisation-aware training).
- Context: **256K (262,144)**. Vocab: 163,840. Tokenizer: Kimi tiktoken BPE.
- Thinking/Instant modes; interleaved thinking; multi-step tool calls; **Agent Swarm** (up to 100 sub-agents).
- Newer siblings (too large for this card): Kimi-K2.6 (Apr 2026, same size, better scores), Kimi-K3 (2.8T total / 104B active, 93 layers: 69 KDA + 24 Gated MLA, 896 experts + 2 shared, 16 active, 1M context, Kimi K3 License, weights July 27, 2026, 1.56 TB MXFP4, smallest GGUF 466 GB).

## 3. Benchmarks (HF model card)

| Area | Benchmark | Score |
|---|---|---|
| Reasoning | HLE | 30.1 (with tools 50.2) |
| Reasoning | AIME 25 | 96.1 |
| Reasoning | GPQA | 87.6 |
| General | MMLU-Pro | 87.1 |
| Coding | SWE-bench Verified | 76.8 |
| Coding | SWE-bench Pro | 50.7 |
| Coding | LiveCodeBench v6 | 85.0 |
| Agentic | Terminal-Bench 2.0 | 50.8 |
| Agentic | BrowseComp | 60.6 (74.9 with context management, 78.4 with Agent Swarm) |
| Long context | LongBench v2 | 61.0 |
| Long context | AA-LCR | 70.0 |
| Vision | MMMU-Pro | 78.5 |
| Vision | VideoMME | 87.4 |

Links: https://huggingface.co/moonshotai/Kimi-K2.5 (tech report link is on the HF card; exact arXiv id not re-verified here)

## 4. Download size

| Format | Size |
|---|---|
| bf16 | ~2.05 TB |
| Q4_K_M GGUF (unsloth) | 621.2 GB |
| UD-Q4_K_XL GGUF | 622 GB |
| 1.8-bit dynamic (UD-TQ1_0) | 240 GB |

## 5. KV cache and total VRAM

Formula (MLA, fp16): `KV bytes/token = layers × (kv_lora_rank + qk_rope_head_dim) × 2 bytes` = 61 × (512 + 64) × 2 = **70,272 B/token (68.6 KiB)**.
Total VRAM = weights + KV + ~0.7 GB.

| Context | KV fp16 GB | Total with Q4 + KV + 0.7 GB |
|---|---|---|
| 4k | 0.288 | **~623 GB** |
| 32k | 2.303 | **~625 GB** |
| 128k | 9.211 | 632 GB |
| 256k | 18.421 | 641 GB |

KV is modest (18.4 GB at 256k), but the weights are 621 GB at Q4. **Does not fit 12 GB VRAM + 32 GB RAM; even the 240 GB 1.8-bit quant is ~6× the total memory.** Needs ~256 GB RAM + 24 GB+ VRAM per Unsloth (they report ~10 tok/s at 1.8-bit on a 24 GB GPU + ~256 GB RAM). https://unsloth.ai/docs/models/kimi-k2.5

## 6. Speed estimates (RTX 3060 12 GB + 32 GB RAM)

**Formula (decode):** `tok/s ≈ BW_eff / bytes_read_per_token`. Active params 32B / 1T → Q4 active bytes ≈ 621 × 32/1000 ≈ 19.9 GB per token. With ~10 GB VRAM + ~24 GB usable RAM, even the active set does not fit fast memory; the rest streams from SSD (~2–5 GB/s) via mmap.

Estimate: active bytes from RAM/SSD dominate → roughly **< 1 tok/s** (likely 0.1–1 tok/s). **Not runnable for interactive use.**
**Prompt read:** `tok/s ≈ F_eff / (2 × 32B)` — CPU/SSD-bound, far below 1 tok/s.

| Context | Output tok/s (estimate) | Prompt read tok/s (estimate) |
|---|---|---|
| 4k | **< 1** | **< 1** |
| 32k | **< 1** | < 1 |

**Not viable on this machine.** Minimum realistic hardware: 24 GB GPU + ~256 GB RAM (1.8-bit, ~10 tok/s per Unsloth) or a server with ~640 GB VRAM for Q4.

## 7. What you can edit

| Change | Easy? | Notes |
|---|---|---|
| Rename | Mostly | Modified MIT: display "Kimi K2.5" only above 100M MAU / $20M monthly revenue |
| Weights / finetune | Impossible locally | 1T MoE; cloud multi-node only |
| Experts | Hard | 384+1 experts |
| Layers / attention (MLA) | Hard | 61 layers |
| KV quantize | Easy, not relevant | KV already small |
| Tokenizer / embeddings | Medium on cloud | 163,840 vocab |
| Context extension | Hard | 256K trained |
| Vision tower | Hard | MoonViT 400M |
| Full retrain | Impossible locally | 1T |

## 8. What it already has

| Feature | Present? |
|---|---|
| MoE | Yes (384+1 experts, 8 active) |
| Hybrid attention | No (MLA all layers) |
| MTP | No MTP module listed (native INT4 MoE, not MTP) |
| Reasoning mode | Yes: Thinking and Instant; interleaved thinking |
| Tool calling | Yes: multi-step tool calls, Agent Swarm up to 100 sub-agents |
| Vision / audio | Vision yes (image + video, MoonViT); no audio |
| Long context | 256K |
| Chat template | Yes (Kimi K2.5 template with thinking and tools) |

## 9. Limits / what cannot be added

- **Size:** 1T total. Q4 621 GB; even 1.8-bit 240 GB. Cannot run on 12 GB VRAM + 32 GB RAM at any usable speed.
- **Finetuning:** cloud multi-node only.
- **Vision in llama.cpp:** Unsloth notes vision is not supported in llama.cpp for K2.5 (llama.cpp issue #19127 / image PR). Text works. https://github.com/ggml-org/llama.cpp/issues/19127
- **Context:** 256K trained — meets Bubba's 256k target on paper, but hardware cannot hold it.
- **Licence:** Modified MIT attribution above thresholds; otherwise permissive.
- **Tooling:** Unsloth GGUF available; transformers support; llama.cpp text support yes.
- Agent Swarm / tool orchestration needs a capable host framework, not just llama.cpp.

## 10. Fine-tune support on RTX 3060 12 GB

- Unsloth: 1.8-bit dynamic quant (240 GB) runs with **24 GB GPU + ~256 GB RAM** at ~10 tok/s. https://unsloth.ai/docs/models/kimi-k2.5
- No 12 GB finetune path. QLoRA on a 1T MoE model is cloud-only (multi-GPU, hundreds of GB VRAM).
- **On the 12 GB card: inference not viable, finetune not possible.**

## 11. Fit with Bubba

| Bubba need | Fit | Why |
|---|---|---|
| Memory | Great scores, not runnable | 256K, AA-LCR 70.0 |
| Coding | Great scores, not runnable | SWE-bench Verified 76.8 |
| Agentic workflow | Great scores, not runnable | BrowseComp 60.6–78.4, TB2 50.8 |
| Sub-agents | Concept matches (Agent Swarm), not runnable | Needs server |
| Reasoning | Great scores, not runnable | AIME 96.1, GPQA 87.6 |
| Tool usage | Great scores, not runnable | Multi-step tool calls |

**Sidecar fit:** none on this PC. **256k:** yes on paper, no on hardware.

**Verdict:** one of the strongest open-weight agent models, **not a fit for the RTX 3060**. Reference only: useful to know what the cloud/remote option could do later, not a local base.

## 12. Sources

- HF model card: https://huggingface.co/moonshotai/Kimi-K2.5
- Config: https://huggingface.co/moonshotai/Kimi-K2.5/raw/main/config.json
- Licence (Modified MIT): https://huggingface.co/moonshotai/Kimi-K2.5/raw/main/LICENSE
- Unsloth guide: https://unsloth.ai/docs/models/kimi-k2.5
- llama.cpp vision issue: https://github.com/ggml-org/llama.cpp/issues/19127
- GGUF: https://huggingface.co/unsloth/Kimi-K2.5-GGUF
- Kimi K3 (newer, for reference): https://github.com/MoonshotAI/Kimi-K3 ; https://github.com/ggml-org/llama.cpp/pull/26185

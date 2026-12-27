# moonshotai/Kimi-K2.6

Batch 3 report (Kimi family, newer model). Research date: December 17, 2026. Read-only study; no model was loaded or run on the target PC.

## 1. Identity and licence

| Item | Value |
|---|---|
| HF repo id | `moonshotai/Kimi-K2.6` |
| Author | Moonshot AI |
| Release date | April 20, 2026 |
| Params | **1T total, 32B active** (MoE) |
| Licence | **Modified MIT** |
| Gated repo | No |

**Rename / redistribute:** Like K2.5. If a commercial product/service has more than **100M MAU or more than $20M monthly revenue**, the UI must prominently display "Kimi K2.6". Below thresholds MIT-style: rename allowed, keep copyright and permission notice. Internal/private use unrestricted.

## 2. Architecture

- Layers: 61. Hidden size 7168. Attention: **MLA** — 64 heads, q_lora_rank 1536, kv_lora_rank 512, qk_nope 128, qk_rope 64, v_head_dim 128.
- **MoE:** 384 routed experts + 1 shared, **8 active per token**. Active 32B.
- **Vision:** MoonViT ~400M (image + video).
- Context: **256K (262,144)**. Vocab: 163,840. Tokenizer: Kimi tiktoken BPE.
- Thinking mode, multi-step tool calls, Agent Swarm. Native INT4 MoE training per card.
- Newer: Kimi-K3 (2.8T total / 104B active, 93 layers: 69 KDA + 24 Gated MLA, 896 experts + 2 shared, 16 active, 1M context, Kimi K3 License, weights July 27, 2026, 1.56 TB MXFP4, smallest GGUF 466 GB, llama.cpp support PR #26185 Aug 15, 2026).

## 3. Benchmarks (HF model card / kimi.com blog)

| Area | Benchmark | Score |
|---|---|---|
| Reasoning | HLE | 34.7 (with tools 54.0) |
| Reasoning | AIME 2026 | 96.4 |
| Reasoning | GPQA | 90.5 |
| Coding | SWE-bench Verified | 80.2 |
| Coding | SWE-bench Pro | 58.6 |
| Coding | LiveCodeBench v6 | 89.6 |
| Agentic | Terminal-Bench 2.0 | 66.7 |
| Agentic | BrowseComp | 83.2 (Agent Swarm 86.3) |
| Tool calling | Toolathlon | 50.0 |
| Tool calling | MCPMark | 55.9 |
| Agentic | OSWorld-Verified | 73.1 |
| Vision | MMMU-Pro | 79.4 |

Links: https://huggingface.co/moonshotai/Kimi-K2.6 ; https://kimi.com/blog/kimi-k2-6

## 4. Download size

| Format | Size |
|---|---|
| bf16 | ~2.05 TB |
| Q4 (UD-Q4_K_XL, Unsloth file listing sum) | ~632 GB |
| Q4 disk figure quoted in Unsloth docs | 584 GB |
| Dynamic 2-bit | 340 GB |
| Q8 | 595 GB (Unsloth docs figure; likely a typo/quirk — use as reported) |

Note the Q4 figure discrepancy (584 vs ~632 GB) between Unsloth docs and the GGUF file listing. Treat it as **584–632 GB**.

## 5. KV cache and total VRAM

Formula (MLA, fp16): `KV bytes/token = layers × (kv_lora_rank + qk_rope_head_dim) × 2` = 61 × (512 + 64) × 2 = **70,272 B/token (68.6 KiB)**.
Total = weights + KV + ~0.7 GB.

| Context | KV fp16 GB | Total with Q4 + KV + 0.7 GB |
|---|---|---|
| 4k | 0.288 | **585–633 GB** |
| 32k | 2.303 | **587–635 GB** |
| 128k | 9.211 | 594–642 GB |
| 256k | 18.421 | 603–651 GB |

**Does not fit 12 GB VRAM + 32 GB RAM.** Even 2-bit (340 GB) is ~10× total memory.

## 6. Speed estimates (RTX 3060 12 GB + 32 GB RAM)

**Formula (decode):** `tok/s ≈ BW_eff / bytes_read_per_token`. Active params 32B / 1T → Q4 active bytes ≈ 20 GB per token; fast memory holds ~34 GB, so much of each token streams from SSD (~2–5 GB/s).

Estimates only:

| Context | Output tok/s (estimate) | Prompt read tok/s (estimate) |
|---|---|---|
| 4k | **< 1** | **< 1** |
| 32k | **< 1** | < 1 |

**Not viable.** Needs a server (≥340 GB RAM/VRAM for 2-bit, ~640 GB for Q4 with KV).

## 7. What you can edit

| Change | Easy? | Notes |
|---|---|---|
| Rename | Mostly | "Kimi K2.6" display above 100M MAU / $20M monthly revenue |
| Weights / finetune | Impossible locally | 1T MoE |
| Experts | Hard | 384+1 |
| Layers / MLA | Hard | 61 layers |
| KV quantize | Easy, irrelevant | KV small |
| Tokenizer / embeddings | Medium on cloud | 163,840 vocab |
| Context extension | Hard | 256K trained |
| Vision | Hard | MoonViT |
| Full retrain | Impossible locally | 1T |

## 8. What it already has

| Feature | Present? |
|---|---|
| MoE | Yes (384+1, 8 active) |
| Hybrid attention | No (MLA) |
| MTP | No MTP module listed |
| Reasoning mode | Yes (thinking, interleaved) |
| Tool calling | Yes (Toolathlon 50.0, MCPMark 55.9) |
| Vision / audio | Vision yes; no audio |
| Long context | 256K |
| Chat template | Yes (Kimi K2.6 template) |

## 9. Limits / what cannot be added

- **Size:** 1T total; 584–632 GB at Q4; 340 GB at 2-bit. Not runnable on 12 GB VRAM + 32 GB RAM.
- **Fine-tune:** cloud multi-node only.
- **Context:** 256K trained; beyond that untested.
- **Tooling:** Unsloth GGUF supports vision for K2.6; llama.cpp text yes. Host frameworks needed for Agent Swarm.
- **Licence:** Modified MIT attribution above thresholds.
- No audio. No hybrid attention.

## 10. Fine-tune support on RTX 3060 12 GB

- Unsloth guide: https://unsloth.ai/docs/models/kimi-k2.6 — GGUF inference only on typical hardware; full finetune needs multi-node cloud.
- **On the 12 GB card: not possible.**

## 11. Fit with Bubba

| Bubba need | Fit | Why |
|---|---|---|
| Memory | Top scores, not runnable | 256K |
| Coding | Top scores, not runnable | SWE-bench Verified 80.2 |
| Agentic workflow | Top scores, not runnable | BrowseComp 83.2–86.3 |
| Sub-agents | Agent Swarm, not runnable | Server only |
| Reasoning | Top scores, not runnable | GPQA 90.5, AIME 96.4 |
| Tool usage | Top scores, not runnable | MCPMark 55.9 |

**Sidecar fit:** none on this PC. **256k:** on paper yes, hardware no.

**Verdict:** best-scoring open-weight Kimi in this batch, **not a fit for the target machine**. Reference for future cloud/remote use only.

## 12. Sources

- HF model card: https://huggingface.co/moonshotai/Kimi-K2.6
- Config: https://huggingface.co/moonshotai/Kimi-K2.6/raw/main/config.json
- Licence: https://huggingface.co/moonshotai/Kimi-K2.6/raw/main/LICENSE
- Kimi blog: https://kimi.com/blog/kimi-k2-6
- Unsloth guide: https://unsloth.ai/docs/models/kimi-k2.6
- GGUF: https://huggingface.co/unsloth/Kimi-K2.6-GGUF
- Kimi K3 (newer): https://github.com/MoonshotAI/Kimi-K3 ; https://kimi.com/blog/kimi-k3

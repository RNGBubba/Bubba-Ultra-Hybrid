# MiniMaxAI/MiniMax-M2.1

Batch 3 report (MiniMax family). Research date: December 17, 2026. Read-only study; no model was loaded or run on the target PC.

## 1. Identity and licence

| Item | Value |
|---|---|
| HF repo id | `MiniMaxAI/MiniMax-M2.1` |
| Author | MiniMax |
| Release date | December 22–23, 2025 |
| Params | 230B total (~229B), **~10B active** (MoE) |
| Licence | **Modified MIT** |
| Gated repo | No |

**Rename / redistribute:** Modified MIT. Commercial products or services that use it must **prominently display "MiniMax M2.1" on the UI**. There is no MAU or revenue threshold (unlike Kimi). Rename/redistribution otherwise allowed under MIT-style terms with copyright notice; internal/private use unrestricted. Read the exact LICENSE file before shipping.

## 2. Architecture

- Layers: 62 (dense lead layer + MoE layers). Hidden size 3072.
- Attention: GQA, 48 query heads, 8 KV heads, head_dim 128, **full attention on all layers** (no MLA, no hybrid).
- **MoE:** 256 routed experts, **8 active**, **no shared expert**.
- **MTP:** 3 MTP modules (`mtp_transformer_layers` = 1 config entry, 3 heads).
- Context: **196,608 (192K)**. Vocab: 200,064. Tokenizer: MiniMax BPE.
- Checkpoint: mixed FP8/BF16 (native quantised weights). Reasoning model with thinking blocks.
- Newer: MiniMax-M2.7 (non-commercial licence, 204,800 context, SWE-Pro 56.22, SWE Multilingual 76.5, Terminal-Bench 2 57.0); MiniMax-M4 (Dec 3, 2026, 2.74T total / 66B active, 1M context, MSA2 + MFlashKV, native multimodal, open weights).

## 3. Benchmarks (HF model card / MiniMax blog)

| Area | Benchmark | Score |
|---|---|---|
| Coding | SWE-bench Verified | 74.0 |
| Coding | Multi-SWE-bench | 49.4 |
| Coding | SWE-bench Multilingual | 72.5 |
| Coding | LiveCodeBench | 81.0 |
| Coding | SciCode | 41.0 |
| Agentic | Terminal-Bench 2.0 | 47.9 |
| Agentic | BrowseComp | 47.4 (62.0 with context management) |
| Tool calling | Toolathlon | 43.5 |
| Tool calling | τ²-Bench Telecom | 87.0 |
| Reasoning | AIME 25 | 83.0 |
| Reasoning | GPQA-D | 83.0 |
| Reasoning | HLE | 22.2 |
| General | MMLU-Pro | 88.0 |
| Instruction | IFBench | 70.0 |
| Long context | AA-LCR | 62.0 |
| Coding | VIBE | 88.6 |

Links: https://huggingface.co/MiniMaxAI/MiniMax-M2.1 ; https://minimax.io/blog/minimax-m21 ; https://github.com/MiniMax-AI/MiniMax-M2.1

## 4. Download size

| Format | Size |
|---|---|
| bf16 | ~457.5 GB |
| Q4_K_M GGUF (unsloth) | 138.3 GB |
| UD-Q4_K_XL GGUF | 131.3 GB |
| UD-TQ1_0 (1-bit dynamic) | 55.7 GB |

## 5. KV cache and total VRAM

Formula (fp16 KV, all 62 layers full attention): `KV bytes/token = 2 × layers × KV heads × head_dim × 2` = 2 × 62 × 8 × 128 × 2 = **253,952 B/token (248 KiB)**.
Total = Q4 weights + KV + ~0.7 GB.

| Context | KV fp16 GB | Total Q4 + KV + 0.7 GB |
|---|---|---|
| 4k | 1.04 | **~133–140 GB** |
| 32k | 8.32 | **~140–147 GB** |
| 128k | 33.29 | ~165–172 GB |
| 256k | 66.57 | ~199–206 GB (past native 192K) |

**Does not fit 12 GB VRAM + 32 GB RAM.** Q4 is 131–138 GB; even the 55.7 GB 1-bit quant exceeds ~36 GB fast memory. KV is also large (no MLA/hybrid).

## 6. Speed estimates (RTX 3060 12 GB + 32 GB RAM)

**Formula (decode):** `tok/s ≈ BW_eff / bytes_read_per_token`. Active params ~10B / 230B → Q4 active bytes ≈ 138 × 10/230 ≈ 6 GB per token. With only ~34 GB fast memory vs 138 GB weights, most active experts come from SSD (~2–5 GB/s). Estimate ~1–3 tok/s in a best-case mmap setup, likely **< 2 tok/s**.
**Prompt read:** `tok/s ≈ F_eff / (2 × 10B)` — CPU/SSD-bound.

Estimates only:

| Context | Output tok/s (estimate) | Prompt read tok/s (estimate) |
|---|---|---|
| 4k | **< 2** | **< 1** |
| 32k | **< 2** | < 1 |

**Not viable for 50 tok/s.**

## 7. What you can edit

| Change | Easy? | Notes |
|---|---|---|
| Rename / redistribute | Easy-ish | Modified MIT: must display "MiniMax M2.1" on commercial UI |
| Weights / finetune | Impossible locally | 230B MoE; no Unsloth-specific VRAM number found |
| Experts | Hard | 256 experts, no shared |
| Layers / attention | Hard | 62 layers, full GQA attention |
| KV quantize | Easy, not enough | Still 131+ GB weights |
| Tokenizer / embeddings | Medium on cloud | 200,064 vocab |
| Context extension | Hard | 192K trained |
| Remove MTP heads | Medium | Saves small memory, loses speculative decode |
| Full retrain | Cloud only | 230B |

## 8. What it already has

| Feature | Present? |
|---|---|
| MoE | Yes (256 routed, 8 active, no shared expert) |
| Hybrid attention | No (GQA full attention every layer) |
| MTP | **Yes (3 MTP modules)** |
| Reasoning mode | Yes (thinking) |
| Tool calling | Yes (tool-call guide in repo; τ²-Bench 87.0) |
| Vision / audio | No |
| Long context | 192K |
| Chat template | Yes (MiniMax template with thinking/tools) |
| Licence | Modified MIT with UI attribution |

## 9. Limits / what cannot be added

- **Size:** 131–138 GB Q4; 1-bit 55.7 GB still > 36 GB fast memory. Not runnable on this card.
- **KV cache is large** (248 KiB/token; 66.6 GB at 256k) because every layer is full GQA.
- **No MTP-free speed trick**, no MLA/hybrid, no vision.
- **Fine-tune:** local not possible; MiniMax recommends SGLang/vLLM/KTransformers for serving. Unsloth has FP8/GGUF files but no 12 GB training path.
- **Context:** 192K native; 256k needs extension.
- **Licence:** commercial UI must display "MiniMax M2.1".
- **Tooling:** Unsloth GGUF and llama.cpp support exist; no gap found.

## 10. Fine-tune support on RTX 3060 12 GB

- MiniMax recommends SGLang / vLLM / KTransformers for deployment; fine-tuning tools not emphasised by vendor. https://github.com/MiniMax-AI/MiniMax-M2.1
- No Unsloth-specific QLoRA/LoRA VRAM number for M2.1 was found as of research date. Unsloth catalogue lists FP8/GGUF conversions.
- **On the 12 GB card: not possible.**

## 11. Fit with Bubba

| Bubba need | Fit | Why |
|---|---|---|
| Memory | Good scores, not runnable | 192K, AA-LCR 62.0 |
| Coding | Strong scores, not runnable | SWE-bench Verified 74.0 |
| Agentic workflow | Strong scores, not runnable | TB2 47.9, BrowseComp 47.4 |
| Sub-agents | 10B active is efficient in theory, not runnable | 138 GB |
| Reasoning | Strong scores, not runnable | GPQA 83.0, AIME 83.0 |
| Tool usage | Strong scores, not runnable | τ²-Bench 87.0, Toolathlon 43.5 |

**Sidecar fit:** none on this PC. **256k:** no (native 192K, KV 66.6 GB).

**Verdict:** strong coding/agent MoE for servers; **not a fit for the RTX 3060**. Newer M2.7 also not usable (and has a non-commercial licence); M4 is far larger still.

## 12. Sources

- HF model card: https://huggingface.co/MiniMaxAI/MiniMax-M2.1
- Config: https://huggingface.co/MiniMaxAI/MiniMax-M2.1/raw/main/config.json
- Licence: https://huggingface.co/MiniMaxAI/MiniMax-M2.1/raw/main/LICENSE
- Blog: https://minimax.io/blog/minimax-m21
- GitHub: https://github.com/MiniMax-AI/MiniMax-M2.1
- GGUF: https://huggingface.co/unsloth/MiniMax-M2.1-GGUF

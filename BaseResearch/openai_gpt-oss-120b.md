# openai/gpt-oss-120b

Batch 3 report (OpenAI gpt-oss family). Research date: December 17, 2026. Read-only study; no model was loaded or run on the target PC.

## 1. Identity and licence

| Item | Value |
|---|---|
| HF repo id | `openai/gpt-oss-120b` |
| Author | OpenAI |
| Release date | August 5, 2025 |
| Params | 116.83B total, **5.13B active** (MoE) |
| Licence | **Apache 2.0** |
| Gated repo | No |

**Rename / redistribute:** Yes, freely. Apache 2.0: commercial use, modification, redistribution, private use; keep copyright, licence, NOTICE; state changes; patent grant. No naming or MAU limits.

## 2. Architecture

- Layers: 36. Hidden size 2880.
- Attention: GQA, 64 query heads, 8 KV heads, head_dim 64. **Alternating attention**: 18 sliding-window layers (window 128) + 18 full-attention layers.
- **MoE:** 128 experts, **4 active per token**.
- MTP / hybrid Mamba / MLA: no.
- Context: **131,072 (128K)**. Vocab: 201,088. Tokenizer: **o200k_harmony**.
- Reasoning effort: low / medium / high. Built-in tools (browser, python). No vision.
- Native MXFP4 checkpoint (60.8 GiB ≈ 65.3 GB).

## 3. Benchmarks (model card)

| Area | Benchmark | High | Medium | Tools (high) |
|---|---|---|---|---|
| Reasoning | AIME 24 | 95.8 | — | 96.6 |
| Reasoning | AIME 25 | 92.5 | — | 97.9 |
| Reasoning | GPQA Diamond | 80.1 | 73.1 | 80.9 |
| Reasoning | HLE | 14.9 | — | 19.0 |
| General | MMLU | 90.0 | 88.0 | — |
| Coding | SWE-bench Verified | 62.4 | 52.6 | — |
| Coding | Aider Polyglot | 44.4 | — | — |
| Tool calling | Tau-Bench Retail | 67.8 | — | — |
| Tool calling | Tau-Bench Airline | 49.2 | — | — |
| Multilingual | MMMLU | 81.3 | — | — |

Links: https://huggingface.co/openai/gpt-oss-120b ; https://cdn.openai.com/pdf/419b6906-9da6-406c-a19d-1bb078ac7637/oai_gpt-oss_model_card.pdf

## 4. Download size

| Format | Size |
|---|---|
| Native MXFP4 checkpoint | 60.8 GiB (~65.3 GB) |
| Q4_K_M GGUF (unsloth) | 62.8 GB |
| UD-Q4_K_XL GGUF | 63.0 GB |
| F16 GGUF | 65.4 GB |

## 5. KV cache and total VRAM

Formula (fp16 KV, only full layers grow): `KV bytes/token = 2 × full_layers × KV heads × head_dim × 2` = 2 × 18 × 8 × 64 × 2 = **36,864 B/token**, plus SWA fixed `2 × 18 × 8 × 64 × 2 × 128 ≈ 4.7 MB`. If all 36 layers were full: 73,728 B/token.
Total = Q4 weights + KV + ~0.7 GB.

| Context | KV fp16 GB (incl. 4.7 MB) | Total Q4 + KV + 0.7 GB |
|---|---|---|
| 4k | 0.156 | **~63.7 GB** |
| 32k | 1.213 | **~64.7 GB** |
| 128k | 4.837 | ~68.3 GB |
| 256k | 9.668 | ~73.2 GB (past native 128K) |

**Does not fit 12 GB VRAM + 32 GB RAM.** Q4 is 62.8–65.3 GB. Still, 5.13B active makes it the closest big MoE to usable with SSD offload.

## 6. Speed estimates (RTX 3060 12 GB + 32 GB RAM)

**Formula (decode):** `tok/s ≈ BW_eff / bytes_read_per_token`. Active params 5.13B / 116.8B → active Q4 weights ≈ 62.8 × 5.13/116.8 ≈ **2.76 GB** per token. But only ~10 GB VRAM + ~24 GB usable RAM (~34 GB) hold part of the 62.8 GB model; ~29 GB is read from SSD on demand (~2–5 GB/s). Best case, the active experts touched per token mostly come from RAM/VRAM; llama.cpp mmap will page in expert tensors from SSD.
Rough time per token: active bytes split ~1.0 GB VRAM (4 ms) + ~1.0 GB RAM (40 ms) + ~0.76 GB SSD (250 ms) ≈ 0.3 s → ~3 tok/s; if the OS page cache keeps hot experts in RAM, 2–6 tok/s is possible.
**Prompt read:** `tok/s ≈ F_eff / (2 × 5.13B)` — SSD/RAM-bound.

**Estimates only:**

| Context | Output tok/s (estimate) | Prompt read tok/s (estimate) |
|---|---|---|
| 4k | **1–5** | **1–5** |
| 32k | **0.8–4** | ~0.8–4 (estimate) |

Unsloth reports the 120b running on a single **80 GB** GPU; with only 12 GB VRAM + 32 GB RAM it is a partial-offload experiment, not an interactive model. **Not viable for 50 tok/s.**

## 7. What you can edit

| Change | Easy? | Notes |
|---|---|---|
| Rename / redistribute | **Easy** | Apache 2.0 |
| Weights / finetune | Cloud only | QLoRA ≈ 65 GB VRAM (Unsloth) |
| Experts | Hard | 128 experts |
| Layers | Hard | 36 layers; SWA/full pattern in config |
| Attention | Hard | Changing sliding-window pattern needs retraining |
| KV quantize | Easy, not enough | Weights still 62.8 GB |
| Tokenizer / embeddings | Medium on cloud | 201,088 vocab; keep harmony format |
| Context extension | Hard | 128K trained |
| Reasoning effort | Easy | Runtime setting |
| Full retrain | Cloud only | 116.8B MoE |

## 8. What it already has

| Feature | Present? |
|---|---|
| MoE | Yes (128 experts, 4 active) |
| Hybrid attention | **Yes: alternating sliding-window (128) and full attention** |
| MTP | No |
| Reasoning mode | **Yes: low / medium / high** |
| Tool calling | **Yes: harmony tool format, built-in browser/python tools** |
| Vision / audio | No |
| Long context | 128K |
| Chat template | **Yes: harmony** (strict) |
| Licence | Apache 2.0 |

## 9. Limits / what cannot be added

- **Hardware:** 62.8–65.3 GB Q4 vs ~34 GB fast memory. Requires SSD offload → 1–5 tok/s estimate.
- **Fine-tune:** QLoRA ~65 GB VRAM; cloud only.
- **Context:** 128K native; 256k needs extension.
- No vision/audio; no explicit MTP.
- **Harmony format** must be used exactly.
- **MXFP4** base limits further quantisation gains.
- **Tooling:** llama.cpp / transformers / Unsloth support; the limit is hardware, not software.
- Licence: none (Apache 2.0).

## 10. Fine-tune support on RTX 3060 12 GB

- Unsloth gpt-oss guide: **gpt-oss-120b QLoRA ≈ 65 GB VRAM**, BF16 LoRA ≈ 210 GB. https://unsloth.ai/docs/models/gpt-oss-how-to-run-and-fine-tune
- Unsloth requirements table (nearest): 90B QLoRA 53 GB / LoRA 212 GB. https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
- **On the 12 GB card: not possible.**

## 11. Fit with Bubba

| Bubba need | Fit | Why |
|---|---|---|
| Memory | Good scores, too slow | 128K |
| Coding | Strong scores, too slow | SWE-bench 62.4, Aider 44.4 |
| Agentic workflow | Strong scores, too slow | Tau-Bench 67.8/49.2 |
| Sub-agents | No | 1–5 tok/s |
| Reasoning | Strong scores, too slow | GPQA 80.1, AIME 95.8 |
| Tool usage | Strong scores, too slow | Built-in tools, harmony |

**Sidecar fit:** none at target speed locally. **256k:** no (128K native, KV 9.7 GB).

**Verdict:** excellent Apache-2.0 reasoning/agent model for an 80 GB GPU or a 64 GB+ unified-memory box; **not a fit for 12 GB VRAM + 32 GB RAM**. On this machine the 20b sibling is the realistic gpt-oss choice.

## 12. Sources

- HF model card: https://huggingface.co/openai/gpt-oss-120b
- Config: https://huggingface.co/openai/gpt-oss-120b/raw/main/config.json
- Licence: https://huggingface.co/openai/gpt-oss-120b/raw/main/LICENSE
- Model card PDF: https://cdn.openai.com/pdf/419b6906-9da6-406c-a19d-1bb078ac7637/oai_gpt-oss_model_card.pdf
- Unsloth guide: https://unsloth.ai/docs/models/gpt-oss-how-to-run-and-fine-tune
- Unsloth requirements: https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
- GGUF: https://huggingface.co/unsloth/gpt-oss-120b-GGUF

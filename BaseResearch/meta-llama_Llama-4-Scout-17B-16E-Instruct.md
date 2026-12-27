# meta-llama/Llama-4-Scout-17B-16E-Instruct

Batch 3 report (Llama family). Research date: December 17, 2026. Read-only study; no model was loaded or run on the target PC.

## 1. Identity and licence

| Item | Value |
|---|---|
| HF repo id | `meta-llama/Llama-4-Scout-17B-16E-Instruct` |
| Author | Meta |
| Release date | April 5, 2025 |
| Params | 109B total, **17B active** (MoE, 16 experts, 1 active per token) |
| Licence | Llama 4 Community License Agreement (effective April 5, 2025) |
| Gated repo | Yes |

**Rename / redistribute:** Allowed with conditions: agreement copy, "Built with Llama" display, keep `Notice`, derivative model name must begin with "Llama", AUP, separate licence above 700M MAU. **Multimodal models:** the licence grant in section 1(a) is **not** granted to individuals domiciled in the EU or companies with principal place of business in the EU (for the multimodal weights) — end users are exempt. Local private use is not distribution.

## 2. Architecture

- 48 layers. Hidden size 5120. Intermediate size 8192.
- Attention: GQA, 40 query heads, 8 KV heads, head_dim 128. **iRoPE**: interleaved RoPE and NoPE (no positional encoding) layers; chunked attention with chunk size 8192. (Exact NoPE layer pattern is defined in the model code, not the config; not independently verified here.)
- **MoE**: 16 routed experts, 1 active per token (plus shared expert in the architecture; active params 17B).
- MTP: no. Hybrid Mamba/GDN/MLA: no.
- Vision: early-fusion multimodal encoder (34 layers, hidden 1408, patch 14), image input.
- Context: **10M tokens** (config `max_position_embeddings` = 10,485,760).
- Vocab: 202,048. Tokenizer: Llama 4 tiktoken BPE (200K base + 200 special tokens + 1024 image tokens).
- Languages: 12 officially supported. Knowledge cutoff: August 2024.

## 3. Benchmarks (HF model card)

| Area | Benchmark | Score |
|---|---|---|
| General | MMLU-Pro | 74.3 |
| Reasoning | GPQA Diamond | 57.2 |
| Coding | LiveCodeBench | 32.8 |
| Vision | MMMU | 69.4 |
| Vision | MMMU-Pro | 52.2 |
| Vision | MathVista | 70.7 |
| Vision | ChartQA | 88.8 |
| Vision | DocVQA | 94.4 |
| Multilingual | MGSM | 90.6 |
| Translation | MTOB (half) | 42.2 / 36.6 |

No tool-calling (BFCL) or agentic (SWE-bench) score on the card.

Links: https://huggingface.co/meta-llama/Llama-4-Scout-17B-16E-Instruct

## 4. Download size

| Format | Size |
|---|---|
| bf16 safetensors | ~218 GB |
| Q4_K_M GGUF (unsloth) | 65.4 GB |
| UD-Q4_K_XL GGUF | 62.0 GB |
| Q2_K GGUF | 39.6 GB |
| Unsloth Dynamic 1.78-bit | ~33.8 GB (Unsloth blog) |

## 5. KV cache and total VRAM

Formula (fp16 KV): `KV bytes/token = 2 × layers × KV heads × head_dim × 2` = 2 × 48 × 8 × 128 × 2 = **196,608 B/token (192 KiB)**.
Total VRAM = Q4 weights + KV + ~0.7 GB overhead. **Weight base for this table and for §6: UD-Q4_K_XL = 62.0 GB** (sum of the GGUF files on HF). Q4_K_M is 65.4 GB and adds ~3.4 GB to every total.

| Context | KV fp16 GB | Total Q4 (UD-Q4_K_XL 62.0 GB) + KV + 0.7 GB |
|---|---|---|
| 4k | 0.81 | **63.51 GB** |
| 32k | 6.44 | **69.14 GB** |
| 128k | 25.77 | 88.47 GB |
| 256k | 51.54 | 114.24 GB |
| 1M | 206.2 | 268.9 GB |
| 10M | 2,062 | 2,125 GB |

**This model does not fit 12 GB VRAM + 32 GB RAM (~36 GB usable).** Q4 (62–65 GB) is far over. Even Q2_K (39.6 GB) exceeds fast memory; Unsloth's 1.78-bit (~33.8 GB) is the only size that could nearly fit RAM+VRAM.

## 6. Speed estimates (RTX 3060 12 GB + 32 GB RAM)

**Formula (decode):** `tok/s ≈ BW_eff / bytes_read_per_token`. Weight base **UD-Q4_K_XL = 62.0 GB** (same as §5). Active bytes per token ≈ 62.0 × 17 / 109 = **9.67 GB**. With ~10 GB VRAM, about 10 / 62 = 16 % of the weights sit in VRAM: ~1.56 GB VRAM + ~8.11 GB RAM read per token. Time per token ≈ 1.56 / 234–288 + 8.11 / 20–30 = 5–7 ms + 270–405 ms ≈ 0.28–0.41 s → **2.4–3.6 tok/s**.
**Formula (prompt):** `tok/s ≈ F_eff / (2 × 17B)`. Prompt processing here is CPU/offload-bound, so **F_eff = 0.05–0.15 TFLOPS** → 0.05e12 / 34e9 to 0.15e12 / 34e9 = **1.5–4.4 tok/s**.

Estimates only (not measured):

| Context | Output tok/s (estimate) | Prompt read tok/s (estimate) |
|---|---|---|
| 4k | **2.4–3.6** | **1.5–4.4** (F_eff 0.05–0.15 TFLOPS) |
| 32k | **2.4–3.6** (estimate; KV 6.44 GB adds RAM reads) | ~1.5–4.4 (estimate; same F_eff) |

Unsloth reports Scout at 1.78-bit (~33.8 GB) runs on a **24 GB** GPU at ~20 tok/s — that needs 24 GB VRAM, not the 12 GB 3060. https://unsloth.ai/blog/llama4

## 7. What you can edit

| Change | Easy? | Notes |
|---|---|---|
| Rename | Easy (private) | Derivative name must start with "Llama" if distributed |
| Weights / finetune | Hard on this PC | QLoRA needs ~71 GB VRAM per Unsloth (H100 80 GB class) |
| Experts (prune / merge) | Hard | 16 experts; expert pruning research exists but needs tooling and eval |
| Layers | Hard | 48 layers; pruning may break chunked attention layout |
| Attention (iRoPE, chunked attention) | Hard | Specialized code; llama.cpp supports it, custom edits need porting |
| KV cache layout / quantization | Easy | llama.cpp KV quant works; q8/q4 reduces the KV table |
| Tokenizer / embeddings | Medium | 202K vocab; 1024 image tokens |
| Context extension | Very hard | Already 10M via iRoPE; beyond that untested |
| Vision tower | Hard | Separate encoder; can be frozen/removed for text-only finetune |
| Full retrain | Cloud only | 109B MoE |
| Partial retrain | Medium on cloud | LoRA on attention/experts |

## 8. What it already has

| Feature | Present? |
|---|---|
| MoE | Yes (16 experts, 1 active) |
| Hybrid attention | Yes: iRoPE + chunked attention (8192) |
| MTP | No |
| Reasoning mode | No explicit thinking toggle |
| Tool calling | Yes, Llama 4 chat template supports tools |
| Vision | Yes (early-fusion image encoder) |
| Audio | No |
| Long context | 10M (text) |
| Chat template | Yes (Llama 4) |
| Languages | 12 |

## 9. Limits / what cannot be added

- **Hardware is the main limit:** 109B MoE (17B active) needs 62–65 GB at Q4. 12 GB VRAM + 32 GB RAM cannot hold it; speed ≈ 2–4 tok/s at best.
- **Fine-tuning** on the 3060 is not possible (QLoRA ~71 GB VRAM). Cloud only.
- Vision: llama.cpp text support is standard; vision needs mmproj files (available in Unsloth GGUF), but memory is already too tight.
- Context: 10M claimed, but 256k KV alone is 51.5 GB fp16 (≈13 GB at Q4 KV). Cannot run long context on this PC. Long-context quality beyond a few hundred K is not well benchmarked publicly.
- No official tool-calling / agentic benchmark on the card.
- **Licence:** EU domicile/residence restriction for multimodal use; name prefix; notice; 700M MAU; AUP.
- **Tooling:** llama.cpp supports Scout text; transformers and Unsloth supported. Support is younger than Llama 3.

## 10. Fine-tune support on RTX 3060 12 GB

- Unsloth Llama 4 blog: Scout QLoRA needs about **71 GB VRAM** (H100 80 GB), bf16 LoRA ~222.6 GB. https://unsloth.ai/blog/llama4
- Unsloth requirements table has no 109B row; 70B row is QLoRA 41 GB / LoRA 164 GB. https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
- **On the 12 GB card: not possible.** Cloud GPU only.

## 11. Fit with Bubba

| Bubba need | Fit | Why |
|---|---|---|
| Memory | No | Does not fit / 2–4 tok/s |
| Coding | Medium scores, not usable | LiveCodeBench 32.8 |
| Agentic workflow | Untested, not usable | No card benchmark |
| Sub-agents | No | Too slow and too large |
| Reasoning | Good scores, not usable | GPQA-D 57.2, MMLU-Pro 74.3 |
| Tool usage | Likely okay, not usable | No card score; template supports tools |

**Sidecar fit:** none at usable speed on this PC. Vision + 10M context would fit a server with ≥128 GB VRAM/RAM. **256k:** no (KV 51.5 GB fp16 / ~13 GB Q4 KV on top of 65 GB weights).

**Verdict:** strong multimodal long-context MoE, **not runnable at target speed on this machine**. Needs a bigger GPU or a multi-GPU/Apple/cloud setup. Could only serve as an offline experiment at 1.78-bit on 24 GB+ hardware.

## 12. Sources

- HF model card: https://huggingface.co/meta-llama/Llama-4-Scout-17B-16E-Instruct
- Config: https://huggingface.co/meta-llama/Llama-4-Scout-17B-16E-Instruct/raw/main/config.json
- Licence: https://huggingface.co/meta-llama/Llama-4-Scout-17B-16E-Instruct/raw/main/LICENSE
- Llama 4 announcement: https://ai.meta.com/blog/llama-4-multimodal-intelligence/
- Unsloth Llama 4 guide: https://unsloth.ai/blog/llama4
- llama.cpp support / GGUF: https://huggingface.co/unsloth/Llama-4-Scout-17B-16E-Instruct-GGUF

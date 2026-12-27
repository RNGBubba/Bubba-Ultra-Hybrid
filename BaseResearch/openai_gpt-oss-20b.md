# openai/gpt-oss-20b

Batch 3 report (OpenAI gpt-oss family). Research date: December 17, 2026. Read-only study; no model was loaded or run on the target PC.

## 1. Identity and licence

| Item | Value |
|---|---|
| HF repo id | `openai/gpt-oss-20b` |
| Author | OpenAI |
| Release date | August 5, 2025 |
| Params | 20.91B total, **3.61B active** (MoE) |
| Licence | **Apache 2.0** |
| Gated repo | No |

**Rename / redistribute:** Yes, freely. Apache 2.0 allows commercial use, modification, redistribution and private use; keep copyright, licence and NOTICE files, state changes, and respect the patent grant. No naming rule, no MAU limit. Bubba may rename and redistribute.

## 2. Architecture

- Layers: 24. Hidden size 2880. 
- Attention: GQA, 64 query heads, 8 KV heads, head_dim 64. **Alternating attention**: 12 layers sliding-window attention (window 128) and 12 layers full attention.
- **MoE:** 32 experts, **4 active per token**.
- MTP: no. Hybrid Mamba/GDN: no. MLA: no.
- Context: **131,072 (128K)**. Vocab: 201,088. Tokenizer: **o200k_harmony** (tiktoken BPE with harmony chat format).
- Native **MXFP4** checkpoint (12.8 GiB ≈ 13.7 GB).
- Reasoning effort levels: low / medium / high. Built-in tool use (browser/search, python). No vision.

## 3. Benchmarks (model card, oai_gpt-oss_model_card.pdf)

| Area | Benchmark | High | Medium | Tools (high) |
|---|---|---|---|---|
| Reasoning | AIME 24 | 92.1 | — | 96.0 |
| Reasoning | AIME 25 | 91.7 | — | 98.7 |
| Reasoning | GPQA Diamond | 71.5 | 66.0 | 74.2 |
| Reasoning | HLE | 10.9 | — | 17.3 |
| General | MMLU | 85.3 | 84.0 | — |
| Coding | SWE-bench Verified | 60.7 | 53.2 | — |
| Coding | Aider Polyglot | 34.2 | — | — |
| Tool calling | Tau-Bench Retail | 54.8 | — | — |
| Tool calling | Tau-Bench Airline | 38.0 | — | — |
| Multilingual | MMMLU | 75.7 | — | — |

Links: https://huggingface.co/openai/gpt-oss-20b ; https://cdn.openai.com/pdf/419b6906-9da6-406c-a19d-1bb078ac7637/oai_gpt-oss_model_card.pdf

## 4. Download size

| Format | Size |
|---|---|
| Native MXFP4 checkpoint | 12.8 GiB (~13.7 GB) |
| Q4_K_M GGUF (unsloth) | 11.62 GB |
| UD-Q4_K_XL GGUF | 11.87 GB |
| Q8_0 GGUF | 12.11 GB (higher quants do not compress much because base is MXFP4) |

## 5. KV cache and total VRAM

Formula (fp16 KV): full-attention layers only grow: `KV bytes/token = 2 × full_layers × KV heads × head_dim × 2` = 2 × 12 × 8 × 64 × 2 = **24,576 B/token**, plus sliding-window layers capped at window 128 → fixed `SWA = 2 × 12 × 8 × 64 × 2 × 128 ≈ 3.1 MB`. If all 24 layers were full: 49,152 B/token.
Total = Q4 weights + KV + ~0.7 GB.

| Context | KV fp16 GB (incl. 3.1 MB fixed) | Total Q4 + KV + 0.7 GB |
|---|---|---|
| 4k | 0.104 | **12.42 GB** (Q4_K_M 11.62) — slightly over 12 GB |
| 32k | 0.808 | **13.13 GB** |
| 128k | 3.224 | 15.54 GB |
| 256k | 6.446 | 18.77 GB (past native 128K) |

The weights (11.62 GB) plus KV and desktop VRAM slightly exceed 12 GB at 4k, so expect **~0.5–1.5 GB of RAM offload** (or close other GPU apps; use Q3/IQ3 if you need a pure-VRAM fit). At 32k, KV is **0.81 GB** (table): 11.62 + 0.81 + 0.7 = 13.13 GB, so about **1.1 GB** is over 12 GB (plus desktop VRAM).

## 6. Speed estimates (RTX 3060 12 GB, i5-6600K, 32 GB RAM)

**Formula (decode):** `tok/s ≈ BW_eff / bytes_read_per_token`; BW_eff = 360 GB/s × 0.65–0.80 = **234–288 GB/s** in VRAM, ~20–30 GB/s from RAM. Active params 3.61B / 20.91B → active Q4 weights ≈ 11.62 × 3.61/20.91 ≈ **2.0 GB** per token. With ~0.6–1.5 GB offloaded to RAM, the RAM slice of active weights is small.
Pure bandwidth ceiling (formula): 2.0 GB / 234–288 GB/s = 6.9–8.5 ms → **117–144 tok/s**. The **20–45 tok/s** range in the table is a **practical estimate below that ceiling** (allowing for partial RAM offload, llama.cpp MoE/kernel overhead and sampling); it is not measured and no factor is derived from the formula.
**Formula (prompt):** `tok/s ≈ F_eff / (2 × 3.61B)`; F_eff 8–15 TFLOPS → theoretically 1,100–2,000 tok/s; CPU-bound offload part lowers it.

**Estimates only** (not measured on a 3060):

| Context | Output tok/s (estimate) | Prompt read tok/s (estimate) |
|---|---|---|
| 4k | **20–45** (practical estimate; if it fits ~11 GB VRAM: up to ~55–60) | **150–500** (practical estimate; formula ceiling 1,100–2,000 with F_eff 8–15 TFLOPS) |
| 32k | **15–35** (practical estimate) | ~100–400 (estimate; same ceiling) |

Note: Q4 at 4k (12.42 GB) is just over the 12 GB card. If background apps are closed and llama.cpp uses the full card with small context (2k–4k) and a slightly smaller quant, 40–60 tok/s is plausible; with ~1 GB offload expect 20–40 tok/s. **Meets 50 tok/s only at the favourable end.** Using the native MXFP4 GGUF (13.7 GB) is bigger than Q4_K_M.

## 7. What you can edit

| Change | Easy? | Notes |
|---|---|---|
| Rename / redistribute | **Easy** | Apache 2.0 — keep notices, state changes |
| Weights / finetune | **Easy** | Unsloth QLoRA 14 GB VRAM (close to 12 GB limit; see §10) |
| Experts | Medium | 32 experts; router training possible but not documented by Unsloth |
| Layers | Medium | 24 layers; can try pruning, needs eval |
| Attention (SWA/full pattern) | Hard | Config `layer_types`; changing needs retraining |
| KV quantize | Easy | Sliding-window already saves KV; q8/q4 further cuts |
| Tokenizer / embeddings | Medium | 201,088 vocab; harmony format must be preserved |
| Context extension | Hard | 128K trained; beyond needs RoPE scaling + finetune |
| Remove reasoning mode | Easy | Set reasoning effort low |
| Full retrain | Very hard | 20.9B MoE bf16 AdamW ~125 GB+; cloud |
| Remove MXFP4 quantisation | Hard | Dequantise to bf16 then re-train/quantise |

## 8. What it already has

| Feature | Present? |
|---|---|
| MoE | Yes (32 experts, 4 active) |
| Hybrid attention | **Yes: alternating sliding-window (128) and full attention** |
| MTP | No |
| Reasoning mode | **Yes: low / medium / high reasoning effort** |
| Tool calling | **Yes: built-in browser/search and python tools, harmony tool format** |
| Vision / audio | No |
| Long context | 128K |
| Chat template | **Yes: harmony format** (strict; use the official template) |
| Licence | Apache 2.0 |
| Tokenizer | o200k_harmony |

## 9. Limits / what cannot be added

- **VRAM:** 11.62 GB Q4 + KV + overhead > 12 GB at 4k. Fits only with partial offload or smaller quant. 32k KV 0.81 GB adds to the squeeze.
- **No vision, no audio.**
- **Context:** 128K training limit; 256k requires extension training.
- **Harmony format:** prompts/tool calls must follow the harmony template exactly; llama.cpp will produce wrong behaviour if you use a generic chat template.
- **MXFP4 base:** further quantisation gains little; Q8 is almost the same size as Q4.
- **Fine-tune on 3060:** Unsloth QLoRA 14 GB VRAM > 12 GB → needs smaller settings, gradient offload, or cloud (see §10).
- **Unsloth note:** router/experts finetuning is not the focus; Unsloth docs mainly cover LoRA on attention/MLP.
- **Licence:** Apache 2.0 has no naming or MAU limits.
- **Tooling:** llama.cpp (ggml-org GGUF), transformers and Unsloth all support. No major gaps.

## 10. Fine-tune support on RTX 3060 12 GB

- Unsloth gpt-oss guide: **gpt-oss-20b QLoRA ≈ 14 GB VRAM**, BF16 LoRA ≈ 44 GB. https://unsloth.ai/docs/models/gpt-oss-how-to-run-and-fine-tune
- On a 12 GB card, 14 GB is slightly over: reduce batch size to 1, sequence length to 1–2k, use gradient checkpointing and CPU offload of optimizer; or finetune in the cloud. Inference/GGUF conversion works locally.
- MXFP4 QLoRA training requires recent kernels (Triton/transformers); verify with the current Unsloth version before a long run.

## 11. Fit with Bubba

| Bubba need | Fit | Why |
|---|---|---|
| Memory | Medium | Fast 128K reader/summarizer; no native memory |
| Coding | **Good** | SWE-bench Verified 60.7 (high), LiveCodeBench not scored but Aider 34.2 |
| Agentic workflow | **Good** | Tau-Bench Retail 54.8 / Airline 38.0; built-in tools |
| Sub-agents | **Good** | 3.61B active, 20–45 tok/s; small RAM footprint (~13 GB total) |
| Reasoning | **Good** | AIME 92.1, GPQA 71.5, HLE 10.9 — adjustable effort |
| Tool usage | **Good** | Harmony tool format; built-in browser/python tool support |

**Sidecar fit:** memory system — good summariser and 128K reader; J-Space — adjustable reasoning effort is useful; graph RAG — good tool calling; **256k** — not native (128K), KV at 256k 6.4 GB would fit with 3+ GB offload, extension needed. **Best all-round open-licence model in this batch that fits his machine's memory with a small offload.**

**Verdict:** strong candidate for the local agentic/reasoning core (Apache 2.0, adjustable reasoning, tools, hybrid SWA, 3.6B active). Speed 20–45 tok/s at 4k falls short of 50 tok/s unless the model fits fully in VRAM; long context is 128K native, not 256K. Fine-tune on the card is tight (14 GB vs 12 GB).

## 12. Sources

- HF model card: https://huggingface.co/openai/gpt-oss-20b
- Config: https://huggingface.co/openai/gpt-oss-20b/raw/main/config.json
- Licence: https://huggingface.co/openai/gpt-oss-20b/raw/main/LICENSE
- Model card PDF: https://cdn.openai.com/pdf/419b6906-9da6-406c-a19d-1bb078ac7637/oai_gpt-oss_model_card.pdf
- OpenAI announcement: https://openai.com/index/introducing-gpt-oss/
- Unsloth guide: https://unsloth.ai/docs/models/gpt-oss-how-to-run-and-fine-tune
- llama.cpp GGUF: https://huggingface.co/ggml-org/gpt-oss-20b-GGUF ; https://huggingface.co/unsloth/gpt-oss-20b-GGUF

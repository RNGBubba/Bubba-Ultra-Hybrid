# zai-org/GLM-4.7-Flash

Batch 3 report (GLM family, newest small/air model). Research date: December 17, 2026. Read-only study; no model was loaded or run on the target PC.

## 1. Identity and licence

| Item | Value |
|---|---|
| HF repo id | `zai-org/GLM-4.7-Flash` |
| Author | Z.ai (Zhipu AI) |
| Release date | January 19, 2026 |
| Params | 31.2B total, **~3.6B active** (often called 30B-A3B) |
| Licence | **MIT** |
| Gated repo | No |

**Rename / redistribute:** Yes. MIT — commercial use, modification, redistribution and private use with copyright and permission notice. Bubba may rename and redistribute. No naming or MAU clause.

## 2. Architecture

- Layers: 47 (dense lead layer + MoE layers).
- Hidden size 2048. Attention: **MLA** (Multi-head Latent Attention): 20 query heads, q_lora_rank 768, kv_lora_rank 512, qk_nope 192, qk_rope 64, v_head_dim 256. Partial rotary 0.5.
- **MoE:** 64 routed experts + 1 shared expert, **4 active per token**.
- **MTP:** 1 MTP layer.
- Context: **202,752 tokens (200K)**.
- Vocab: 154,880. Tokenizer: GLM-4 BPE.
- Reasoning: thinking mode plus **Preserved Thinking** (keeps prior thinking across turns). Tool calling: `glm47` parser.
- Newer GLM-5.3-Flash (320B-A18B, 1M context, MIT) exists but is far too large for this card.

## 3. Benchmarks (HF model card / Z.ai)

| Area | Benchmark | Score |
|---|---|---|
| Reasoning | AIME 25 | 91.6 |
| Reasoning | GPQA | 75.2 |
| Reasoning | HLE | 14.4 |
| Coding | LiveCodeBench v6 | 64.0 |
| Coding | SWE-bench Verified | 59.2 |
| Agentic | τ²-Bench | 79.5 |
| Agentic | BrowseComp | 42.8 |

Links: https://huggingface.co/zai-org/GLM-4.7-Flash ; https://z.ai/blog/glm-4.7-flash

## 4. Download size

| Format | Size |
|---|---|
| bf16 safetensors | ~62.4 GB |
| Q4_K_M GGUF (unsloth) | 18.31 GB |
| Q8_0 GGUF | ~31.8 GB |
| UD-Q4_K_XL | slightly larger than Q4_K_M (~19 GB); use Q4_K_M for fit |

## 5. KV cache and total VRAM

Formula (**MLA**, fp16): `KV bytes/token = layers × (kv_lora_rank + qk_rope_head_dim) × 2 bytes` = 47 × (512 + 64) × 2 = **54,144 B/token (52.9 KiB)**. MLA stores a compressed latent cache, not full K/V per head.
Total VRAM = Q4 weights + KV + ~0.7 GB overhead.

| Context | KV fp16 GB | Total Q4 + KV + 0.7 GB |
|---|---|---|
| 4k | 0.22 | **19.23 GB** (12 GB VRAM + RAM offload) |
| 32k | 1.77 | **20.78 GB** |
| 128k | 7.10 | 26.11 GB |
| 200k (native 202,752) | 10.98 | 29.99 GB |
| 256k | 14.19 | 33.20 GB (beyond native 200K without extension) |

Check: 54,144 B × 202,752 = 10.98 GB; 18.31 + 10.98 + 0.7 = 29.99 GB. Q8 KV halves these (200k → 5.49 GB). Fits 12 GB VRAM + 32 GB RAM. **Q4 does not fit 12 GB VRAM alone**, but fits PC total memory; partial offload is needed.

## 6. Speed estimates (RTX 3060 12 GB, i5-6600K, 32 GB RAM)

**Formula (decode):** `tok/s ≈ BW_eff / bytes_read_per_token`. VRAM path BW_eff = 234–288 GB/s (360 GB/s × 0.65–0.80); RAM path ≈ 20–30 GB/s effective (DDR4 peak 34 GB/s). With Q4 18.3 GB: ~10 GB in VRAM (55 %) and ~8.3 GB in RAM (45 %). Active params 3.6B / 31.2B → only the active experts' slice of each part is read per token: ~2.1 GB active total, 1.15 GB VRAM + 0.95 GB RAM. Time per token ≈ 1.15/250 + 0.95/25 ≈ 4.6 + 38 ms ≈ 43 ms → ~23 tok/s at the middle of the range.
**Formula (prompt):** `tok/s ≈ F_eff / (2 × active_params)`; prompt processing is CPU/offload-bound, so **F_eff = 0.05–0.15 TFLOPS** → 0.05e12 / 7.2e9 to 0.15e12 / 7.2e9 = **6.9–20.8 tok/s** (shown as 7–21).

**Estimates only** (not measured). Unsloth states GLM-4.7-Flash runs at 4-bit in ~18 GB RAM and recommends a 24 GB GPU. https://unsloth.ai/docs/models/tutorials/glm-4.7-flash

| Context | Output tok/s (estimate) | Prompt read tok/s (estimate) |
|---|---|---|
| 4k | **18–27** | **7–21** |
| 32k | **16–24** | ~6–18 (estimate) |
| 128k (KV 7.1 GB) | ~10–15 (estimate) | ~4–12 (estimate) |

With Q3_K_M (~14–15 GB) more fits VRAM and speed rises, but quality drops. **Cannot reach 50 tok/s on this card.**

## 7. What you can edit

| Change | Easy? | Notes |
|---|---|---|
| Rename / redistribute | **Easy** | MIT |
| Weights / QLoRA finetune | Medium | Unsloth supports it; 16-bit LoRA needs ~60 GB VRAM (cloud). QLoRA Q4 training on 12 GB is not documented by Unsloth — test, likely needs cloud or partial |
| Router / experts | Hard | Router must stay frozen in Unsloth finetune; expert pruning needs tooling |
| Layers | Hard | 47 layers; MTP layer can be removed |
| Attention (MLA) | Hard | Custom MLA kernels; llama.cpp supports |
| KV cache layout | Easy | MLA cache; llama.cpp `-ctk q8_0` halves size |
| Tokenizer / embeddings | Medium | 154,880 vocab |
| Context extension | Hard | 200K native; 256k needs RoPE scaling + finetune |
| Full retrain | Cloud only | 31.2B MoE |
| Remove MTP layer | Medium | Faster/lighter inference, loses speculative boost |

## 8. What it already has

| Feature | Present? |
|---|---|
| MoE | Yes (64 routed + 1 shared, 4 active) |
| Hybrid attention | No (MLA in all layers) |
| MTP | Yes (1 layer) |
| Reasoning mode | Yes (thinking + Preserved Thinking) |
| Tool calling | Yes (`glm47` tool parser, τ²-Bench 79.5) |
| Vision / audio | No |
| Long context | 200K |
| Chat template | Yes (GLM-4.7 template with thinking and tools) |
| Licences | MIT — fully permissive |

## 9. Limits / what cannot be added

- **Hardware:** 18.3 GB Q4 does not fit 12 GB VRAM; partial offload gives ~18–27 tok/s at 4k — below 50 tok/s. Visible context on his card is limited by RAM.
- **Fine-tune:** Unsloth 16-bit LoRA needs ~60 GB VRAM. QLoRA on 12 GB not confirmed by Unsloth docs. Router frozen during finetune (MoE limitation).
- **Context:** 200K native; 256k needs scaling/finetune.
- **Tooling:** llama.cpp needs the Jan 21, 2026 fix for sigmoid scoring; Unsloth warns to disable repeat penalty and use temp 1.0 / top-p 0.95 for general chat and 0.7 / 1.0 for tools; Ollama is not recommended at that time.
- No vision/audio. No hybrid attention (KV grows with context, though MLA keeps it small).
- Licence: none. Training quality on very long agent runs untested beyond published scores.

## 10. Fine-tune support on RTX 3060 12 GB

- Unsloth GLM-4.7-Flash docs: finetune supported via Unsloth (transformers v5 required); **16-bit LoRA ≈ 60 GB VRAM** → cloud GPU; router frozen; recommends 75 % reasoning / 25 % non-reasoning data mix. https://unsloth.ai/docs/models/tutorials/glm-4.7-flash
- Unsloth requirements table: 32B row QLoRA 26 GB / LoRA 76 GB. https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
- **On the 12 GB card:** QLoRA is not documented for this MoE and may not fit; plan for cloud finetune or inference-only locally.

## 11. Fit with Bubba

| Bubba need | Fit | Why |
|---|---|---|
| Memory | **Good** | 200K context, 0.22–11 GB KV; Preserved Thinking helps keep memory plans across turns (but speed 10–27 tok/s) |
| Coding | **Strong** | SWE-bench Verified 59.2, LCB v6 64.0 — best on-card model in this batch |
| Agentic workflow | **Strong** | τ²-Bench 79.5, BrowseComp 42.8 |
| Sub-agents | Medium | 3.6B active helps; 18–27 tok/s is usable but not fast; RAM-heavy |
| Reasoning | **Strong** | AIME25 91.6, GPQA 75.2, HLE 14.4 |
| Tool usage | **Strong** | glm47 parser, τ²-Bench 79.5 |

**Sidecar fit:** memory system — good (200K context, small KV); J-Space — good reasoning quality, slower; graph RAG — good tool calling; **256k** — KV only 14.2 GB fp16 (7.1 GB Q8), fits total memory, but native context is 200K and extension needs work. **This is the best quality-per-GB model in batch 3 that actually runs on his PC (~18.3 GB Q4).**

**Verdict:** top candidate for the BubbaAI "brain" if 18–27 tok/s is acceptable; **fails the 50 tok/s minimum on this card**. Best used as a heavy reasoning/coding/agent model beside a fast small model. Licence MIT is ideal.

## 12. Sources

- HF model card: https://huggingface.co/zai-org/GLM-4.7-Flash
- Config: https://huggingface.co/zai-org/GLM-4.7-Flash/raw/main/config.json
- Licence: https://huggingface.co/zai-org/GLM-4.7-Flash/raw/main/LICENSE
- Z.ai blog: https://z.ai/blog/glm-4.7-flash
- Unsloth guide: https://unsloth.ai/docs/models/tutorials/glm-4.7-flash
- llama.cpp sigmoid scoring fix (Jan 21, 2026) — referenced via the Unsloth run guide above; PR number not re-verified here
- GGUF: https://huggingface.co/unsloth/GLM-4.7-Flash-GGUF
- Unsloth requirements: https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements

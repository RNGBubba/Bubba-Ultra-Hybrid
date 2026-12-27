# zai-org/GLM-4-9B-0414

Batch 3 report (GLM family). Research date: December 17, 2026. Read-only study; no model was loaded or run on the target PC.

## 1. Identity and licence

| Item | Value |
|---|---|
| HF repo id | `zai-org/GLM-4-9B-0414` |
| Author | Z.ai (Zhipu AI), org renamed from `THUDM` to `zai-org` |
| Release date | April 14, 2025 (GitHub release commit; some sources list April 7) |
| Params | 9.4B, **dense** |
| Licence | **MIT** |
| Gated repo | No |

**Rename / redistribute:** Yes. MIT allows commercial use, modification, distribution and private use, with the copyright notice and permission notice included. No "Built with" requirement, no MAU limit, no naming rule. Bubba may rename and redistribute.

## 2. Architecture

- Layers: 40. Hidden size 4096. Intermediate size 13,696.
- Attention: GQA, 32 query heads, 2 KV heads, head_dim 128. **Partial rotary** (rotary dim 64 of 128 → 0.5 factor). No MLA.
- MoE / MTP / hybrid / sliding window: none. Full attention.
- Context: **32K native** (32,768), extendable to 128K via YaRN (config rope_scaling).
- Vocab: 151,552. Tokenizer: GLM-4 BPE (tiktoken style).
- Chat template: ChatML-style GLM-4 template; system, user, assistant, observation roles; tool call support documented (`tools`, `tool_choice` in Jinja template).
- Trained for: general chat, batch translation, instruction following. Not a reasoning model (the `GLM-Z1-9B-0414` sibling is the reasoning variant).
- Languages: Chinese and English focus, 26 languages listed for the family.

## 3. Benchmarks

The HF card gives benchmark tables for the 32B model only; **no official 9B benchmark table was published on the card**. Third-party data:
- BFCL-v3 Overall **42.9** (ReLE leaderboard: https://github.com/theursgit/ReLE-llm-benchmark/blob/main/leaderboard/BFCL-V3.md). Another aggregator (sybil-solutions local-ai-registry, `bfcl.json`) lists **50.9** for BFCL-v3 Overall — third-party scores differ by harness, so treat as ~43–51.
- No reliable public agentic (SWE-bench), coding (HumanEval/LiveCodeBench) or reasoning (GPQA/AIME) numbers for the 9B were found. Do not assume 32B numbers apply to the 9B.

Links: https://huggingface.co/zai-org/GLM-4-9B-0414 ; https://github.com/zai-org/GLM-4

## 4. Download size

| Format | Size |
|---|---|
| bf16 safetensors | ~18.8 GB |
| Q4_K_M GGUF | 6.17 GB |
| Q8_0 GGUF | ~10.0 GB |

## 5. KV cache and total VRAM

Formula (fp16 KV): `KV bytes/token = 2 × layers × KV heads × head_dim × 2` = 2 × 40 × 2 × 128 × 2 = **40,960 B/token (40 KiB)**. Only 2 KV heads keeps the cache small.
Total VRAM = Q4 weights + KV + ~0.7 GB overhead.

| Context | KV fp16 GB | Total Q4 + KV + 0.7 GB |
|---|---|---|
| 4k | 0.17 | **7.04 GB** |
| 32k | 1.34 | **8.21 GB** |
| 128k | 5.37 | 12.24 GB (tight; Q8 KV → ~9.6 GB fits) |
| 256k | 10.74 | 17.61 GB (not on 12 GB card; Q8 KV → ~13 GB still over; needs extension training beyond 128K) |

## 6. Speed estimates (RTX 3060 12 GB, i5-6600K, 32 GB RAM)

**Formula (decode):** `tok/s ≈ BW_eff / bytes_read_per_token`, BW_eff = 360 GB/s × 0.65–0.80 = **234–288 GB/s** (VRAM). **Formula (prompt):** `tok/s ≈ F_eff / (2 × active_params)`, F_eff ≈ 8–15 TFLOPS.
Q4_K_M 6.17 GB fits VRAM. **Estimates only.**

| Context | Output tok/s (estimate) | Prompt read tok/s (estimate) |
|---|---|---|
| 4k | **37–45** | **426–798** |
| 32k | **31–38** | ~370–700 (estimate) |
| 128k (fp16 KV) | **20–25** (estimate) | ~200–400 (estimate) |

128k output uses fp16 KV: read = 6.17 GB weights + 5.37 GB KV = 11.54 GB per token → 234–288 ÷ 11.54 = **20–25 tok/s**. With **Q8 KV** at 128k (2.68 GB): read = 6.17 + 2.68 = 8.85 GB → **26–33 tok/s**; total VRAM = 6.17 + 2.68 + 0.7 = **9.55 GB** (fits the card).

Note: memory-bandwidth math gives 37–45 tok/s at 4k, **below the 50 tok/s minimum**. Real llama.cpp speed is usually a little below the ceiling. Only with shorter prompts/other quants would it get near 50.

## 7. What you can edit

| Change | Easy? | Notes |
|---|---|---|
| Rename / redistribute | **Easy** | MIT — keep copyright notice |
| Weights / finetune | Easy | 9B QLoRA ~6.5 GB VRAM fits card |
| Experts | N/A | Dense |
| Prune layers | Medium | 40 layers; quality loss |
| Attention changes | Hard | Retraining; partial rotary config |
| KV quantize / layout | Easy | llama.cpp `-ctk q8_0`; GQA 2 KV heads already cheap |
| Tokenizer / embeddings | Medium | 151K vocab; resize + finetune |
| Context extension | Medium | Native 32K; YaRN to 128K documented by vendor; beyond 128K needs long-context finetune |
| Architecture change (e.g. add MoE) | Very hard | Full retrain |
| Full retrain | Very hard | ~9.4B × 6 B ≈ 56 GB bf16 AdamW; cloud |

## 8. What it already has

| Feature | Present? |
|---|---|
| MoE | No |
| Hybrid attention | No |
| MTP | No |
| Reasoning mode | No (separate `GLM-Z1-9B-0414` is the reasoning model) |
| Tool calling | Yes, GLM-4 tool-call JSON format in chat template |
| Vision / audio | No. Vision siblings: `GLM-4.1V-9B-Thinking`, `GLM-4.5V` |
| Long context | 32K native, 128K via YaRN |
| Chat template | Yes (GLM-4 Jinja template with tools) |
| Speciality | Optimised for batch translation and general chat; strong Chinese |

## 9. Limits / what cannot be added

- **No official 9B benchmarks** on the card — must test locally before trusting it for Bubba roles.
- **Not a reasoning model**; the vendor's reasoning variant is GLM-Z1-9B-0414.
- **Context training limit 32K**; 128K via YaRN is extrapolation, not trained. 256k needs more.
- **Speed** 37–45 tok/s at 4k is under the 50 tok/s minimum on this card.
- Not agentic-tuned; tool calling BFCL-v3 ~42.9 (third-party).
- No vision, no audio, no MoE, no MTP.
- Tooling: llama.cpp / transformers / Unsloth all support it; no major gap.

## 10. Fine-tune support on RTX 3060 12 GB

- Unsloth general table: 9B model — **QLoRA ≈ 6.5 GB VRAM**, **16-bit LoRA ≈ 24 GB VRAM** (does not fit). https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
- QLoRA on the 3060 fits with room for 4k–8k sequence length. Full finetune does not fit.

## 11. Fit with Bubba

| Bubba need | Fit | Why |
|---|---|---|
| Memory | Okay | Fast enough for extraction/summaries; 32K context limits long memory logs |
| Coding | Unknown | No official 9B code score |
| Agentic workflow | Weak | Not agentic-tuned; BFCL-v3 42.9 (third-party) |
| Sub-agents | **Good** | 7 GB total at 4k, MIT licence, bilingual, fast prompt read |
| Reasoning | Weak | Not a reasoning model |
| Tool usage | Medium | Tool template works; BFCL low |

**Sidecar fit:** memory system — decent cheap summarizer/translator; J-Space — usable; graph RAG — okay for query drafting; **256k — not practical** (needs 10.7 GB KV fp16 + extension training); 32K native is reliable.

**Verdict:** good permissive (MIT) 9B utility model for translation, batch work and cheap sub-agents; **fails the 50 tok/s floor on this card and has no strong agentic/reasoning scores**. Keep the 8B Llama or 3B Llama ahead of it for speed; use GLM-4-9B-0414 if MIT terms or Chinese ability matter.

## 12. Sources

- HF model card: https://huggingface.co/zai-org/GLM-4-9B-0414
- Config: https://huggingface.co/zai-org/GLM-4-9B-0414/raw/main/config.json
- Licence: https://huggingface.co/zai-org/GLM-4-9B-0414/raw/main/LICENSE
- GitHub: https://github.com/zai-org/GLM-4
- Unsloth requirements: https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
- BFCL-v3 third-party score (42.9): https://github.com/theursgit/ReLE-llm-benchmark/blob/main/leaderboard/BFCL-V3.md ; alternate aggregator score (50.9): https://github.com/sybil-solutions/local-ai-registry/blob/main/data/registry/benchmark/bfcl.json
- GGUF sizes: https://huggingface.co/bartowski/GLM-4-9B-0414-GGUF

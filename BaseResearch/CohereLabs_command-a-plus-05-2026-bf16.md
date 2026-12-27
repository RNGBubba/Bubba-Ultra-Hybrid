# Cohere Command A+ (command-a-plus-05-2026-bf16) — Batch 5 research report

**Quick verdict for the RTX 3060 12 GB:** **Not for this card.** 218.75B total / 25B active Sparse MoE with vision. BF16 weights are 437.5 GB; Q4_K_M GGUF is 135.1 GB; even the smallest IQ2_XXS GGUF is 62.3 GB. Cohere's minimum is 1× B200 or 2× H100 at W4A4. Apache 2.0 (rename, redistribute and commercial use allowed). Use it as an architecture reference only; Bubba cannot run or fine-tune it locally on this PC.

## 1. Identity and licence
- **HF repo id:** `CohereLabs/command-a-plus-05-2026-bf16` (also `CohereLabs/command-a-plus-05-2026-fp8`, `CohereLabs/command-a-plus-05-2026-w4a4`).
- **Author / org:** Cohere and Cohere Labs.
- **Release date:** **20 May 2026** (Cohere docs: "Release Date: May 20, 2026"; blog dated May 20, 2026). HF repo created 11 May 2026, BF16 last modified 15 June 2026.
- **Licence:** **Apache 2.0** (card frontmatter, blog, and docs all say Apache 2.0).
- **Rename:** Allowed. Apache 2.0 lets Bubba rename modified versions if he keeps copyright/licence notices, states changes, and does not use Cohere trademarks ("Cohere", "Command") — section 6 gives no trademark rights.
- **Redistribute:** Allowed, original or modified or quantized, with Apache 2.0 notices.
- **Commercial use:** Allowed under Apache 2.0. The card adds no extra acceptable-use addendum to the open weights; Cohere's Usage Policy applies to Cohere-hosted deployments (docs).
- **Lineage:** Unifies the Command A family (Command A 111B, Command A Reasoning, Command A Vision, Command A Translate). Cohere's first MoE model and first multimodal reasoning model (blog). New tokenizer (20% fewer tokens Arabic, 16% Korean, 18% Japanese vs predecessor).
- **Quantizations:** Official BF16, FP8, W4A4. Third-party: `bartowski/command-a-plus-05-2026-GGUF`, `DevQuasar/...GGUF`, `coder543/...gguf`, `SixVolts/...GGUF`, `diablomike20/...GGUF`, `RedHatAI/command-a-plus-05-2026-w4a4` and `-fp8`.

## 2. Architecture
- **Params:** **218,750,277,872 total (218.75B)** from HF safetensors metadata; **25B active** (card, blog, docs). Sparse MoE, decoder-only Transformer with vision adaptor.
- **Architecture classes:** `Cohere2VisionForConditionalGeneration`; text tower `Cohere2MoeForCausalLM` (`cohere2_moe`).
- **Text layers:** 32; hidden size 4096; intermediate size 4096; 128 attention heads, 8 KV heads, head_dim 128.
- **Attention pattern:** 3:1 interleave of sliding-window attention (window **4,096**, RoPE) and global attention **without positional embeddings** (NoPE): `layer_types` = 24 sliding + 8 full layers (layers 4, 8, …, 32). RoPE theta 50,000; `rope_gptj`; parallel block.
- **MoE layout:** **128 routed experts, 8 active per token.** Card text says "a single shared expert is applied to all tokens"; the config says `num_shared_experts: 4`. **Conflict noted**; both values are reported as-is. `first_k_dense_replace: 0`; expert selection sigmoid; `norm_topk_prob: true`; token-choice router, dropless training, additive-bias load balancing (card).
- **MTP / hybrid SSM:** No MTP, no Mamba/GDN/linear attention. Hybrid is sliding/global attention only.
- **Vision:** SigLIP encoder, 27 layers, hidden 1152, image size 512, patch 16, intermediate 4304 (config `vision_config`).
- **Context:** Card and docs: **128K input context, 64K max generation**. Config `max_position_embeddings`: 200,000. Artificial Analysis lists context window 192k. Treat 128K as the official trained input limit; config/AA values noted.
- **Vocab:** **262,144** tokens; new Cohere tokenizer (`tokenizer.json`, 28.2 MB). Tied embeddings (`tie_word_embeddings: true`).
- **Languages:** 48 (blog/docs; card lists codes).
- **Chat template:** Command chat template (`chat_template.jinja`, 12.2 KB) with tools, documents, grounding citations (`<co>` / `</co>`), thinking tags `<|START_THINKING|>` / `<|END_THINKING|>`, action tags `<|START_ACTION|>`, `reasoning` toggle / `reasoning_effort`, JSON response format.

## 3. Benchmarks (with links)
**Vendor-reported** (Cohere blog, 20 May 2026; footnotes say standard settings; AIME 2025 pass@1 over 30 questions × 10 repeats = 300 samples; IFBench single-turn loose, 1470 samples; Terminal-Bench Hard with Terminus-2 harness like Artificial Analysis):

| Category | Benchmark | Command A+ | Comparison / note |
|---|---|---|---|
| Agentic | τ²-Bench Telecom | **85%** | Command A Reasoning 37% |
| Agentic coding | Terminal-Bench Hard | **25%** | Command A Reasoning 3% |
| Agentic memory | North Memory Usage Quality (internal) | **54%** | Command A Reasoning 39% |
| Agentic QA | North Agentic QA (internal) | +20% over Command A Reasoning | Absolute value not printed in text |
| Data analysis | North spreadsheet analysis (internal) | +32% over Command A Reasoning | Absolute value not printed in text |
| Multimodal | MMMU Pro | **63%** | |
| Multimodal | MMMU | **75.1%** | Command A Vision 65.3% |
| Multimodal math | MathVista | **80.6%** | Command A Vision 73.5% |
| Multimodal reasoning | CharXiv reasoning | **52.7%** | Command A Vision 46.9% |
| Reasoning / coding / IF | AIME 2025, IFBench, LiveCodeBench, SciCode | Plotted in blog chart "Image 3"; **numeric values are not in the page text** | Unverified / not transcribed |
| General | Artificial Analysis Intelligence Index | Vendor blog: **37** | Independent AA page (checked 17 Dec 2026): **6** on Intelligence Index v5.0.2, rank 36/36 in >150B open class; median 24. Conflicting numbers; both recorded |
| Tool use | BFCL / τ-bench general | **Not published on card** | Card describes conversational tool use, multi-turn tool results, citations/grounding |
| Coding (general) | SWE-bench / LiveCodeBench | Not found in text sources | Only Terminal-Bench Hard 25% (vendor) found |

- Artificial Analysis independent scores (Dec 2026): Intelligence Index 6 under v5.0.2; page lists context window 192k, 218B/25B active, Apache 2.0, reasoning = yes, text+image input, hosted output speed 183 tok/s (Cohere API). Per-benchmark values (Terminal-Bench 4.1, HLE-Diamond, etc.) are not in the page text.
- All Cohere numbers are self-reported. No independent reproduction of the blog table was found.

## 4. Download size
| Format | Size | Source |
|---|---|---|
| BF16 (9 safetensors) | **437.50 GB** (437,502,401,496 bytes; 407.46 GiB) | HF file listing |
| Official W4A4 (4-bit) | 25 shards, each about 5.36 GB → **~134 GB (Estimate from listed shards)** | `CohereLabs/command-a-plus-05-2026-w4a4` tree |
| Official FP8 | Repo exists; size not read | HF |
| GGUF Q4_K_M (bartowski) | **135.09 GB** (135,092,720,544 bytes across 4 shards) | `bartowski/command-a-plus-05-2026-GGUF` |
| GGUF IQ2_XXS (bartowski, smallest quant) | **62.25 GB** (62,254,961,344 bytes across 2 shards) | same |
| Other GGUFs | Q2_K, Q3_K_*, IQ4_XS, Q4_0, Q4_K_S, Q4_K_L, Q5_K_*, Q6_K, Q8_0, IQ1_S etc. directories exist; sizes not read | same |

- Cohere's minimum GPU table (card): BF16 → 4× B200 or 8× H100; FP8 → 2× B200 or 4× H100; **W4A4 → 1× B200 or 2× H100** (recommended).
- Even the smallest community quant (62.25 GB) is larger than this PC's 32 GB system RAM and 12 GB VRAM. It cannot be loaded here, even with CPU offload.

## 5. KV cache and VRAM math
**Formula (FP16 KV):**
- Full-attention layers = 8. Per layer per token = 2 × 8 KV heads × 128 head_dim × 2 bytes = 4,096 bytes. Total = **32,768 bytes = 32 KiB per token**.
- Sliding-window layers = 24, window 4,096. Fixed cap = 24 × 4,096 tokens × 4,096 bytes = 402,653,184 bytes = **0.403 GB (384 MiB)** once context ≥ 4k.

| Context | Global layers KV | Sliding layers KV | Total FP16 KV |
|---|---|---|---|
| 4k | 0.134 GB (128 MiB) | 0.403 GB | **0.537 GB (0.50 GiB)** |
| 32k | 1.074 GB (1.00 GiB) | 0.403 GB | **1.477 GB (1.38 GiB)** |
| 128k | 4.295 GB (4.00 GiB) | 0.403 GB | **4.698 GB (4.38 GiB)** |
| 256k | — | — | **N/A**: 128K input limit (config max_position 200,000; not trained to 256k) |

- **Total VRAM with Q4_K_M** (weights 135.09 GB + KV + ~1.0 GB overhead, assumption):
  - 4k: 135.09 + 0.54 + 1.0 ≈ **136.6 GB** → **Does not fit**.
  - 32k: 135.09 + 1.48 + 1.0 ≈ **137.6 GB** → Does not fit.
  - Smallest IQ2_XXS at 4k: 62.25 + 0.54 + 1.0 ≈ **63.8 GB** → still far above 11 GB usable VRAM.
- **Fit classification:** **Not for this card.** Needs multi-GPU (Cohere: 2× H100 or 1× B200 at W4A4) or a server with ~80–140 GB+ GPU memory.

## 6. Speed estimates on the RTX 3060 12 GB (**all Estimate / hypothetical**)
The model does not fit on the card, so these are arithmetic projections only, not runnable numbers.
- Active params = 25B. Assume expert bytes scale with active share: Q4_K_M 135.09 GB × (25 ÷ 218.75) ≈ **15.44 GB read per token** (approximation; router may touch more experts at large batch).
- Decode on a hypothetical 360 GB/s GPU: 234 ÷ 15.44 = **15.2 tok/s** (low) to 288 ÷ 15.44 = **18.7 tok/s** (high). On the RTX 3060 this is not reachable: weights exceed VRAM by more than 5× even at IQ2_XXS, and the smallest GGUF is 62 GB > 32 GB system RAM, so CPU offload cannot hold it either.
- Prompt read (hypothetical): per token 2 × 25e9 = 50e9 FLOPs. 10.2e12 ÷ 50e9 = 204 tok/s; 17.85e12 ÷ 50e9 = 357 tok/s (Estimate).
- Official W4A4 on 1× B200/2× H100 is the intended deployment; no RTX 3060 measurement exists.

## 7. What Bubba can edit (and how easy)
| Edit | Verdict | Ease | Reason |
|---|---|---|---|
| Weights | LoRA / merge / quantize | Very hard on this card; Medium on large GPUs | 218.75B weights; only tiny LoRA on selected layers/experts is realistic on big GPUs |
| Experts | Yes — 128 routed experts | Medium – Hard (research-level) | Expert pruning/merging/editing possible but needs evaluation; active set is 8 + shared |
| Layers | Prune / add | Hard | 32 MoE layers; pruning changes router balance |
| Attention | Change 3:1 sliding/global pattern | Hard | Retraining needed |
| KV cache layout | Quantize KV (Q8/FP8), custom layout | Easy on serving stacks (vLLM/llama.cpp) | 24 sliding layers cap at 4,096; 8 global layers grow |
| Tokenizer | Change 262k vocab | Hard | Brand-new tokenizer, tied embeddings |
| Embeddings | Resize / untie | Hard | Tied; 262k × 4096 table |
| Context extension | > 128k | Hard | Needs long-context training at massive scale; config max 200k |
| Architecture changes | New layer types / router changes | Very hard | Pretraining-scale work |
| Full / partial retraining | Full / LoRA | Very hard / not on card | QLoRA for 90B–405B needs 53–237 GB per Unsloth table ⇒ 218B far above 12 GB |
| Licence edits | Rename / redistribute / commercial | Easy (allowed) | Apache 2.0 |

## 8. What it already has
- **MoE:** **Yes** — 128 experts, 8 active per token, shared expert(s) (card: 1; config: 4).
- **Hybrid attention:** **Yes** — 3 sliding-window layers (4,096, RoPE) : 1 global NoPE layer.
- **MTP:** Not mentioned in card/config.
- **Reasoning mode:** **Yes** — thinking block `<|START_THINKING|>…<|END_THINKING|>`, `reasoning` flag and `reasoning_effort` (chat template); Cohere docs reasoning guide.
- **Tool calling:** **Yes** — JSON-schema tools via chat template, multi-turn tool results, grounding citations `<co>…</co>` to tool results; vLLM tool parser `cohere_command4`.
- **Vision / audio:** **Vision yes** (images; SigLIP); **audio no**.
- **Long context:** 128K input, 64K max output (card/docs).
- **Chat template:** Yes — Command template with thinking, tools, documents, citations, JSON response format.
- **Multilingual:** 48 languages.
- **Speculative decoding:** Used by Cohere for serving (blog; engineering, not an on-disk feature).

## 9. What cannot be added / limits
- **Hardware limit (main):** Cannot run on 12 GB VRAM. Cannot even load the smallest GGUF (62.25 GB) in 32 GB system RAM. Minimum official deployment: 1× B200 or 2× H100 at W4A4.
- **Context:** 128K input max (card/docs); 256k not trained/supported. Config max_position 200,000 and AA's 192k listing are noted but not the official limit.
- **Source conflicts:** shared experts (card: 1; config: 4); context (card: 128K; config max_position: 200,000; AA: 192k); AA Intelligence Index 6 vs vendor 37. Unreconciled.
- **Missing published scores:** exact AIME 2025, IFBench, LiveCodeBench, SciCode values only appear in blog chart images; not transcribed.
- **llama.cpp:** No official GGUF. Community GGUFs exist (bartowski, SixVolts tagged `cohere2_moe`, DevQuasar, coder543); full support quality/vision handling not verified on this card.
- **Transformers / vLLM:** Card says install Transformers from source; vLLM ≥ 0.21.0 required, plus `cohere_melody` ≥ 0.9.0 for accurate response parsing. Official supported frameworks: vLLM and Transformers.
- **Unsloth:** Full fine-tuning not feasible on 12 GB. No Unsloth Command A+ repo found; Unsloth table lists 90B QLoRA 53 GB and 405B QLoRA 237 GB minimums (218B would be roughly 100–120 GB, Estimate).
- **Licence:** Apache 2.0 permissive; keep notices, state changes, no Cohere trademark rights.

## 10. Fine-tune support on the card (Unsloth / QLoRA / LoRA)
- **Fit:** **No.** Weights alone at the smallest quant are 62.25 GB; QLoRA 4-bit needs roughly 109 GB+ for weights (218.75B × 0.5 bytes) plus optimizer/activations before adapter overhead (Estimate).
- **Unsloth published minimums:** 90B → QLoRA 53 GB, LoRA 16-bit 212 GB; 405B → QLoRA 237 GB, LoRA 950 GB. Interpolating for 218.75B: QLoRA ≈ 100–120 GB (Estimate, not a published figure). 12 GB card is out of range by ~10×.
- **Unsloth support:** Not confirmed for `cohere2_vision` / Command A+. No `unsloth` Command A+ repo was found in the HF search.
- **Full bf16 fine-tune:** Not feasible (437.5 GB weights + gradients/optimizer ≈ 2+ TB, Estimate).
- **Conclusion:** Fine-tuning only on multi-GPU servers (e.g. 8× H100 class or more).

## 11. Fit with Bubba (Ultra Hybrid target)
| Speciality | Verdict | Note |
|---|---|---|
| Memory | Yes on paper | North memory eval 54% vs 39% (vendor internal); cannot run locally |
| Coding | Partial | Terminal-Bench Hard 25% (vendor); code tasks improved per blog but exact scores not in text |
| Agentic workflow | Yes on paper | τ²-Bench Telecom 85% (vendor); enterprise agentic focus |
| Sub-agents | No for this PC | Cannot host locally; would need hosted API (not private local) |
| Reasoning | Mixed / Unverified | Vendor claims reasoning gains; AA index 6 (v5.0.2) contradicts vendor 37 |
| Tool usage | Yes on paper | Tool use, multi-turn tools, citations/grounding |

**Sidecar fit:**
- **Memory system:** No local fit (hardware).
- **J-Space:** No local fit.
- **Graph RAG:** No local fit.
- **256k context:** No (128K input limit; hardware also impossible).
- **Verdict:** **Not for this card** and not a private local fit. Useful only as a design reference: 3:1 sliding/global NoPE hybrid, 128-expert MoE with 8 active + shared experts, new 262k tokenizer, thinking + tool + citation chat template.

## 12. Sources
1. https://huggingface.co/CohereLabs/command-a-plus-05-2026-bf16 (card: params, licence, context, 48 languages, quantizations, hardware table, tool use, citations, thinking)
2. https://huggingface.co/CohereLabs/command-a-plus-05-2026-bf16/raw/main/config.json (architecture: 32 layers, 128 experts, 8 active, 4 shared, attention pattern, vocab, vision)
3. https://huggingface.co/api/models/CohereLabs/command-a-plus-05-2026-bf16 (metadata: 218,750,277,872 params, createdAt, Apache 2.0)
4. https://huggingface.co/api/models/CohereLabs/command-a-plus-05-2026-bf16/tree/main (BF16 shard sizes)
5. https://cohere.com/blog/command-a-plus (release blog, 20 May 2026: benchmarks, hardware minimum, tokenizer gains, efficiency claims)
6. https://docs.cohere.com/docs/command-a-plus.md (release date 20 May 2026, specs, Apache 2.0, hardware, training summary)
7. https://artificialanalysis.ai/models/command-a-plus (independent AA page: Intelligence Index 6 v5.0.2, context 192k, 218B/25B, Apache 2.0)
8. https://huggingface.co/api/models/CohereLabs/command-a-plus-05-2026-w4a4/tree/main (W4A4 shards)
9. https://huggingface.co/api/models/bartowski/command-a-plus-05-2026-GGUF/tree/main (GGUF quant list)
10. https://huggingface.co/api/models/bartowski/command-a-plus-05-2026-GGUF/tree/main/command-a-plus-05-2026-Q4_K_M (Q4_K_M 135.09 GB)
11. https://huggingface.co/api/models/bartowski/command-a-plus-05-2026-GGUF/tree/main/command-a-plus-05-2026-IQ2_XXS (IQ2_XXS 62.25 GB)
12. https://huggingface.co/api/models?search=command-a-plus&limit=30 (related repos: FP8, W4A4, RedHatAI, community GGUFs)
13. https://unsloth.ai/docs/get-started/fine-tuning-for-beginners/unsloth-requirements (QLoRA/LoRA VRAM minimums)

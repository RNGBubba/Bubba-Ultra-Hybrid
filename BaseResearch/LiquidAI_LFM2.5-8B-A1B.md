# LFM2.5-8B-A1B (LiquidAI) — Batch 5 research report

**Quick verdict for the RTX 3060 12 GB:** Fits fully at Q4_K_M (5.16 GB) at the full 128k context (~7.57 GB total at 128k; 6.01 GB at 4k, 6.36 GB at 32k). Hybrid 8.47B-total / ~1.5B-active MoE with 18 gated short-conv layers + 6 attention layers, built for on-device tool calling and agents. Fast: estimate 145–210 tok/s decode at 4k (low confidence, expert-routing math). Licence is **not** Apache: LFM Open License v1.0 allows commercial use only below **$10M annual revenue**, with rename/redistribution conditions. Reasoning-only (always thinks). No vision. Weak on heavy coding and parametric knowledge.

## 1. Identity and licence
- **HF repo id:** `LiquidAI/LFM2.5-8B-A1B` ([HF card](https://huggingface.co/LiquidAI/LFM2.5-8B-A1B))
- **Author / org:** Liquid AI, Inc.
- **Release date:** **28 May 2026** ([Liquid AI blog](https://www.liquid.ai/blog/lfm2-5-8b-a1b), dated MAY 28, 2026; HF repo created 28 May 2026 per [HF API](https://huggingface.co/api/models/LiquidAI/LFM2.5-8B-A1B)).
- **Licence:** **LFM Open License v1.0** (`license_name: lfm1.0`, `LICENSE` in repo, [licence text](https://huggingface.co/LiquidAI/LFM2.5-8B-A1B/raw/main/LICENSE)).
- **Rename allowed?** Yes in practice: the licence grants rights to reproduce, prepare derivative works, sublicense and distribute, provided you (a) give recipients a copy of the licence, (b) mark modified files with prominent change notices, (c) keep copyright/patent/trademark/attribution notices, and (d) include any NOTICE text. Section 7 does **not** grant rights to use Liquid AI's trade names, trademarks, or product names except for reasonable factual attribution.
- **Redistribute allowed?** Yes, with those attribution/notice conditions and subject to the commercial limitation. Modified files must be marked.
- **Commercial use allowed?** **Only while your legal entity's annual revenue is below $10,000,000** (Section 1 "Threshold" and Section 5). Above $10M, commercial use is **not licensed** under this agreement. Qualified non-profits are exempt from the threshold for non-commercial/research use. This is a revenue-capped licence, not OSI open source.
- **Base model / lineage:** fine-tuned from `LiquidAI/LFM2.5-8B-A1B-Base`. Related repos: `LiquidAI/LFM2.5-8B-A1B-GGUF`, `...-ONNX`, `...-MLX-8bit`, `LiquidAI/LFM2.5-8B-A1B-DSpark` (328M speculative drafter, ~2.5× faster decoding in SGLang per card). Note card front matter says `new_version: LiquidAI/LFM3-1.7B` (Liquid's newer small model).

## 2. Architecture
Values from `config.json` ([link](https://huggingface.co/LiquidAI/LFM2.5-8B-A1B/raw/main/config.json)), model card, and blog.

| Item | Value |
| --- | --- |
| Class | `Lfm2MoeForCausalLM` (`lfm2_moe`) |
| Params | **8.47B total** (HF safetensors: 8,467,856,128 BF16 + 704 F32), **1.5B active** per token (card says 8.3B total / 1.5B active) |
| Layers | 24: **18 double-gated short-conv layers + 6 GQA full-attention layers** (full attention at layer indices 2, 6, 10, 14, 18, 21) |
| Attention (6 layers) | 32 heads, **8 KV heads**, head_dim 64 (hidden 2048 / 32 = 64), RoPE theta 5,000,000 |
| Conv layers | 18 gated short-conv blocks, `conv_L_cache: 3` |
| MoE | **32 experts, 4 active per token**, `moe_intermediate_size` 1792, `num_dense_layers` 2, `routed_scaling_factor` 1.0, `norm_topk_prob` true, `use_expert_bias` true |
| Hidden / FFN | hidden 2048, intermediate 7168 |
| MTP | No MTP in config. A separate speculative drafter (`LFM2.5-8B-A1B-DSpark`, 328M) exists |
| Context | **128,000** (expanded from 32,768 in LFM2; blog says extended via RoPE base increase + 400B-token midtraining) |
| Vocab | 128,000 (doubled from 65,536; tokenizer `tokenizer.json`, 17.9 MB, BPE-style) |
| Embeddings | **Tied** (`tie_word_embeddings: true`) |
| Training | 38 trillion tokens; reasoning-only RL/post-training |
| Languages | English, Arabic, Chinese, French, German, Italian, Japanese, Korean, Portuguese, Spanish |

## 3. Benchmarks (with links)
All scores are **vendor self-reported by Liquid AI**, from the [HF card](https://huggingface.co/LiquidAI/LFM2.5-8B-A1B) and [Liquid AI blog](https://www.liquid.ai/blog/lfm2-5-8b-a1b) (28 May 2026). Note: two BFCL tables differ slightly (card table vs delta table); both values shown.

| Category | Benchmark | LFM2.5-8B-A1B | Source |
| --- | --- | ---: | --- |
| Instruction following | IFEval | 91.84 | Card / blog |
| Instruction following | IFBench | 56.47 | Card / blog |
| Instruction following | Multi-IF | 79.93 | Card / blog |
| Math | MATH500 | 88.76 | Card / blog |
| Math | AIME 2025 | 42.53 | Card / blog |
| Math | AIME 2026 | 50.00 | Card / blog |
| Tool calling | BFCL v3 | 64.79 (card table) / 64.36 (delta table & blog chart) | Card / blog |
| Tool calling | BFCL v4 | 49.73 (card table) / 48.50 (delta table & blog chart) | Card / blog |
| Agentic | Tau² Telecom | 88.07 | Card / blog |
| Agentic | Tau² Retail | 39.82 | Card / blog |
| Knowledge / hallucination | AA-Omniscience Index (accurate − 100) | −24.70 | Card / blog |
| Knowledge | AA-Omniscience Accuracy | 8.67 | Card / blog |
| Knowledge | AA-Omniscience Non-Hallucination Rate | 63.47 | Card / blog |

No coding benchmark (LiveCodeBench, HumanEval, SWE-bench) is published. The card says plainly: "It is not the best fit for heavy programming or knowledge-intensive question answering without retrieval." Vendor throughput on H100 SXM5 (BF16, SGLang): 18.5K output tokens/s at high concurrency, >1.6B tokens/day (blog). No RTX 3060 benchmark found.

## 4. Download size
| Format | Size | Source |
| --- | ---: | --- |
| BF16 safetensors | **16.94 GB** (single `model.safetensors`, 16,936,006,912 bytes) | [HF repo tree](https://huggingface.co/api/models/LiquidAI/LFM2.5-8B-A1B/tree/main) |
| BF16 / F16 GGUF | 16.95 GB | [LiquidAI/LFM2.5-8B-A1B-GGUF tree](https://huggingface.co/api/models/LiquidAI/LFM2.5-8B-A1B-GGUF/tree/main) |
| **Q4_K_M GGUF** | **5.16 GB** (5,155,564,768 bytes) | LiquidAI GGUF tree |
| Q4_0 GGUF | 4.84 GB | LiquidAI GGUF tree |
| Q5_K_M GGUF | 6.03 GB | LiquidAI GGUF tree |
| Q6_K GGUF | 6.96 GB | LiquidAI GGUF tree |
| Q8_0 GGUF | 9.01 GB | LiquidAI GGUF tree |

Official GGUFs are published by **Liquid AI** itself (`LiquidAI/LFM2.5-8B-A1B-GGUF`, llama.cpp); Unsloth also publishes a GGUF mirror (`unsloth/LFM2.5-8B-A1B-GGUF`).

## 5. KV cache and VRAM math
**Formulas and assumptions**
- FP16 KV, per token per full-attention layer = 2 × 8 KV heads × 64 head_dim × 2 bytes = **2048 B (2 KiB)**.
- Only **6** of 24 layers are full attention → 6 × 2 KiB = **12 KiB per token** (12,288 bytes).
- The 18 gated conv layers keep a fixed short-conv state per sequence (`conv_L_cache: 3`, hidden 2048 → ~12–24 KB per layer → ~0.2–0.4 MB total). Negligible (Estimate).
- Usable VRAM assumption: **11.0 GB**; overhead assumption: **0.8 GB**. FP8/Q8 KV roughly halves numbers (Estimate).

| Context | Full-attention KV (FP16) | Conv state (fixed) | Total KV |
| ---: | ---: | ---: | ---: |
| 4k | 48 MiB (0.05 GB) | <1 MiB | 0.05 GB |
| 32k | 384 MiB (0.40 GB) | <1 MiB | 0.40 GB |
| 128k | 1.50 GiB (1.61 GB) | <1 MiB | 1.61 GB |
| 256k | N/A — model max context is 128,000 | — | — |

| Context | Q4_K_M weights | KV (FP16) | Overhead | Total VRAM | Fit on 11 GB usable |
| ---: | ---: | ---: | ---: | ---: | --- |
| 4k | 5.16 GB | 0.05 GB | 0.8 GB | **6.01 GB** | **Fits fully** |
| 32k | 5.16 GB | 0.40 GB | 0.8 GB | **6.36 GB** | **Fits fully** |
| 128k | 5.16 GB | 1.61 GB | 0.8 GB | **7.57 GB** | **Fits fully** (full context) |

No vision projector; text-only model. Even Q8_0 weights (9.01 GB) + 128k KV (1.61 GB) + 0.8 GB = 11.42 GB is slightly over 11 GB usable (Estimate); Q6_K (6.96 + 1.61 + 0.8 = 9.37 GB) fits.

## 6. Speed estimates on the RTX 3060 12 GB (all **Estimate**, MoE = low confidence)
Inputs: RTX 3060 12 GB **360 GB/s** bandwidth, **~51 TFLOPS** FP16 tensor peak. For a MoE, decode reads only active-expert weights plus shared weights, attention and output head; expert gather lowers effective bandwidth efficiency. No measurement on this PC.

**Decode (output tok/s)** = `(360 GB/s × efficiency) ÷ bytes read per token`.
- Q4_K_M file = 5.16 GB for 8.47B total params → ≈0.61 GB per 1B params.
- Active weights ≈ 1.5B params → ~0.91 GB (5.16 × 1.5/8.47).
- Tied output head: 128,000 × 2048 ≈ 262M params read per token → ~0.16 GB at Q4 (Estimate).
- Total ≈ **1.07 GB read per token** at 4k (plus KV read; at 4k KV = 0.05 GB).
- Efficiency assumed **0.45–0.65** (lower than dense 0.65–0.80 because of expert routing and small-matrix inefficiency):
  - Low: 360 × 0.45 = 162 GB/s; 162 ÷ 1.12 = **145 tok/s**
  - High: 360 × 0.65 = 234 GB/s; 234 ÷ 1.12 = **209 tok/s**
- **Estimate: ~145–210 tok/s at 4k (low confidence).** This is far above the 50 tok/s floor and near the 200–300 aspirational band; real llama.cpp numbers must be measured.
- At 32k (KV read 0.40 GB): bytes 1.47 GB → **110–159 tok/s**.
- At 128k (KV read 1.61 GB): bytes 2.68 GB → **60–87 tok/s**.
- The DSpark 328M drafter claims ~2.5× faster decode in SGLang (card); llama.cpp support for DSpark was not verified.

**Prompt read (tok/s)** = `(effective TFLOPS × 1e12) ÷ (2 × active params)`.
Active 1.5B → 2 × 1.5e9 = 3.0 GFLOP per token. Effective compute 51 × (0.20–0.35) = 10.2–17.85 TFLOPS.
- Compute-bound ceiling: 10.2e12 ÷ 3.0e9 = **3,400 tok/s**; 17.85e12 ÷ 3.0e9 = **5,950 tok/s**.
- But prefill is also limited by reading experts: with a long batch most of the 32 experts get touched, so the full 5.16 GB can be read once per batch. For a 512-token prompt: memory time ≈ 5.16 GB ÷ 252 GB/s ≈ 20 ms; compute time ≈ 512 × 3.0e9 ÷ 10.2e12 ≈ 150 ms at low efficiency.
- **Estimate: ~1,500–4,000 tok/s prefill for short prompts (low confidence; strongly batch- and expert-routing-dependent).**

## 7. What Bubba can edit (and how easy)
| Target | Possible? | Ease | Reason |
| --- | --- | --- | --- |
| Weights (LoRA/QLoRA) | Yes | Easy–Medium | Liquid docs point to Unsloth LoRA/QLoRA/GRPO recipes; explicit target module names needed (`q_proj, k_proj, v_proj, out_proj, in_proj, w1, w2, w3`) |
| Experts | Prune/merge experts: Medium; change routing: Hard | Medium / Hard | 32 experts, 4 active, expert bias; changing expert count or top-k needs routing-aware retraining |
| Layers | Remove: Medium; add: Very hard | Medium / Very hard | 18 conv + 6 attention layout baked in; pruning needs healing |
| Attention | No, not practical | Very hard | Conv/attention layout and head dims fixed by pretraining |
| KV cache layout | Quantized KV (q8_0/q4_0) | Easy | llama.cpp flags; KV is already small |
| Tokenizer | Resize: Medium; replace: Hard | Medium–Hard | 128k vocab doubled in 2.5; tied embeddings so LM head changes too; Liquid paper on in-place tokenizer expansion exists (arXiv 2607.15232, cited on card) |
| Embeddings | Yes (tied) | Medium | Tied input/output embeddings |
| Context extension | 128k native; beyond needs RoPE change + data | Hard | 128k was reached by RoPE base increase + 400B-token midtraining (blog); no instructions for more |
| Architecture changes | No | Very hard | Hybrid conv/MoE/GQA; full retrain |
| Full retraining / continued pretraining | LoRA CPT with Unsloth: Hard; full: Very hard | Hard / Very hard | Full bf16 fine-tune of 8.47B needs ~50 GB+ (Estimate); QLoRA fits |

## 8. What it already has
- **MoE:** Yes — 32 experts, 4 active per token, ~1.5B active of 8.47B total.
- **Hybrid attention:** Yes — 18 double-gated short-conv layers + 6 GQA attention layers.
- **MTP:** Not in config; separate 328M DSpark speculative drafter exists (card).
- **Reasoning mode:** Yes — and it is **reasoning-only**: unlike LFM2, it always produces an explicit chain of thought before the final answer (blog). No non-thinking toggle documented.
- **Tool calling:** Yes — JSON tool definitions in system prompt or via `apply_chat_template(tools=...)`; emits Pythonic calls between `<|tool_call_start|>` and `<|tool_call_end|>` (JSON output can be requested).
- **Vision / audio:** No — text-only (card).
- **Long context:** 128,000 tokens.
- **Chat template:** ChatML-like (`<|startoftext|><|im_start|>system ... <|im_end|>`, `chat_template.jinja`), `preserve_thinking` option, tool roles.
- **Other:** 10 languages; day-one llama.cpp, MLX, vLLM, SGLang, ONNX support; Unicode/language focus (Arabic, CJK, Hindi-related scripts per blog).

## 9. What cannot be added / limits
- **Architecture limits:** 128k max context; no vision/audio; 1.5B active params caps parametric knowledge (AA-Omniscience accuracy 8.67, non-hallucination 63.47 — it abstains rather than hallucinating, but knows little; use RAG).
- **Context training limit:** 128,000; beyond that untested. Only 12 KiB/token KV means 128k is cheap; no 256k option.
- **Skills never trained:** heavy programming (card says not a good fit), no published coding score, knowledge-intensive QA without retrieval. Always-on thinking adds latency and output tokens.
- **Licence limits:** **Commercial use only below $10M annual revenue** for you/your entity; above that, you need a separate licence from Liquid AI. Rename allowed with notices; must mark modified files and keep attribution; no trademark rights. Not OSI-approved open source.
- **llama.cpp / transformers / Unsloth gaps:** llama.cpp support is day-one and official (LiquidAI GGUF). Needs `transformers>=5.0.0` (`Lfm2MoeForCausalLM`). DSpark speculative decoding and GRPO training VRAM in llama.cpp/Unsloth were not verified here. Unsloth warns LoRA target modules differ for LFM2.5 layers (docs give explicit list).
- **Card note:** front matter says `new_version: LiquidAI/LFM3-1.7B` — Liquid has a newer, smaller LFM3 line; LFM3 support in Unsloth is "not verified" per Liquid docs (use TRL path).

## 10. Fine-tune support on the card (Unsloth / QLoRA / LoRA)
- **Unsloth:** supported by Liquid AI's own docs: [docs.liquid.ai/lfm/fine-tuning/unsloth](https://docs.liquid.ai/lfm/fine-tuning/unsloth) gives QLoRA/LoRA SFT, CPT, GRPO recipes and Colab notebooks for LFM2.5, and links Unsloth's LFM2.5 tutorial (`https://unsloth.ai/docs/models/tutorials/lfm2.5`). "`load_in_4bit=True` loads the frozen model in 4-bit (QLoRA), which cuts memory about four times." The quickstart shown trains a LoRA on LFM2.5-1.2B; the 8B-A1B uses the same recipe with explicit `target_modules` (`q_proj, k_proj, v_proj, out_proj, in_proj, w1, w2, w3`).
- **Unsloth VRAM table** ([requirements](https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements)): 8B QLoRA (4-bit) **6 GB** minimum; LoRA (16-bit) **22 GB** minimum.
- **QLoRA estimate on this card:** 4-bit weights ≈ 5.2 GB + LoRA adapter/optimizer states (small) + activations + 0.5–1.0 GB overhead → **~6.5–8.5 GB at 2k–4k sequence length** (Estimate; fits 11 GB usable; batch 1–2). For 32k–128k sequence lengths, activations grow sharply; expect OOM on 12 GB without very small micro-batches/offload (Estimate).
- **bf16 LoRA:** ~22 GB minimum per Unsloth table → does **not** fit.
- **Full bf16 fine-tune:** 8.47B × (2 weights + 2 grads + ~8–12 Adam fp32 states) ≈ 50–68 GB (Estimate) → does not fit.
- **Note:** LoRA on a reasoning-only model tends to need chat-template-aware datasets that include the thinking format; Liquid's notebooks handle this.

## 11. Fit with Bubba (Ultra Hybrid target)
| Speciality | Score | Reason (grounded) |
| --- | --- | --- |
| Memory | Partial | 128k context and very small KV; low parametric knowledge (AA-Omniscience accuracy 8.67) so it needs RAG/external memory |
| Coding | No–Partial | Card: "not the best fit for heavy programming"; no coding benchmarks published |
| Agentic workflow | Yes | Tau² Telecom 88.07, instruction following 91.84 IFEval / 56.47 IFBench / 79.93 Multi-IF; built for chaining tool calls |
| Sub-agents | Yes | Very fast (est. 145–210 tok/s), cheap 1.5B active, tool-calling native — good worker/sub-agent model |
| Reasoning | Partial | MATH500 88.76, AIME25 42.53, AIME26 50.00; reasoning-only CoT; data somewhat weak (Tau² Retail 39.82) |
| Tool usage | Yes | BFCL v3 64.79, BFCL v4 49.73, Tau² Telecom 88.07 |

- **Sidecar fit:** memory system — weak as the memory brain (low knowledge), fine as a tool-calling front-end; J-Space — its built-in CoT can serve as scratch space; graph RAG — good retriever consumer and fast tool caller, 128k context; 256k context — **not supported** (max 128k).
- **Verdict:** strong **sub-agent / tool-caller / fast front-end** for Bubba on this card: it fits fully at 128k, is fast, and has good tool scores. Not the main "Ultra Hybrid brain" because of weak coding, weak knowledge, no vision, 128k cap, and revenue-capped licence. If BubbaAI revenue passes $10M, the licence must be renegotiated.

## 12. Sources
1. https://huggingface.co/LiquidAI/LFM2.5-8B-A1B
2. https://huggingface.co/LiquidAI/LFM2.5-8B-A1B/raw/main/README.md
3. https://huggingface.co/LiquidAI/LFM2.5-8B-A1B/raw/main/config.json
4. https://huggingface.co/LiquidAI/LFM2.5-8B-A1B/raw/main/LICENSE
5. https://huggingface.co/api/models/LiquidAI/LFM2.5-8B-A1B
6. https://huggingface.co/api/models/LiquidAI/LFM2.5-8B-A1B/tree/main
7. https://huggingface.co/api/models/LiquidAI/LFM2.5-8B-A1B-GGUF/tree/main
8. https://huggingface.co/api/models?search=LFM2.5-8B-A1B-GGUF&limit=10
9. https://www.liquid.ai/blog/lfm2-5-8b-a1b
10. https://docs.liquid.ai/lfm/fine-tuning/unsloth
11. https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements

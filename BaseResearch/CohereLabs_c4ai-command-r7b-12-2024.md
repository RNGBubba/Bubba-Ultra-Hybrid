# Cohere Labs Command R7B (c4ai-command-r7b-12-2024) — Batch 5 research report

**Quick verdict for the RTX 3060 12 GB:** Fits fully at Q4_K_M (5.06 GB GGUF) with 32k context (~7.3 GB) and barely at 128k (~10.6 GB). Strong RAG/tool-use/multilingual 8B model for its generation (Dec 2024). **Licence is CC-BY-NC 4.0 + Cohere Labs Acceptable Use Addendum: non-commercial only.** Bubba can use it privately but cannot sell or commercially ship it or its fine-tunes.

## 1. Identity and licence
- **HF repo id:** `CohereLabs/c4ai-command-r7b-12-2024`
- **Author / org:** Cohere and Cohere Labs (CohereLabs)
- **Release date:** December 2024 (HF repo created 11 Dec 2024; model name `12-2024`; docs changelog "Announcing Command R7b"). Gates: gated repo ("auto").
- **Licence:** **CC-BY-NC-4.0** plus **Cohere Labs Acceptable Use Addendum** (card: "License: CC-BY-NC, requires also adhering to Cohere Lab's Acceptable Use Policy"). The HF gate requires ticking "I agree to use this model for non-commercial use ONLY".
- **Rename:** Allowed **only for non-commercial purposes**, with attribution (creator, copyright notice, licence notice, link to material, indicate modifications), and without implying Cohere endorsement (licence "No endorsement" clause). Renaming to hide origin or to sell is not allowed.
- **Redistribute:** Non-commercial sharing of original or adapted material is allowed with attribution and the same licence; "No downstream restrictions" clause forbids adding terms that block recipients' licence rights. Commercial redistribution is not allowed.
- **Commercial use:** **Not allowed.** Licence defines NonCommercial as "not primarily intended for or directed towards commercial advantage or monetary compensation." No separate commercial licence is offered on the card; Cohere's hosted API is separate.
- **Tech report:** arXiv:2504.00698, "Command A: An Enterprise-Ready Large Language Model" (Cohere, Apr 2025) covers Command A and Command R7B.
- **Related repos / quantizations:** No official GGUF. Third-party GGUFs: `bartowski/c4ai-command-r7b-12-2024-GGUF`, `mradermacher/...`, `mmnga/...`. Ollama library tag `command-r7b` (5.1 GB, 8K default context in Ollama modelfile). Unsloth has 4-bit/16-bit repos for Command R (35B), Command R+, Command A — **not** for R7B.

## 2. Architecture
- **Params:** Card calls it a "7B billion parameter model"; HF page lists "8B params" (BF16). Config arithmetic gives **about 8.0B** (32 layers of attention + SwiGLU MLP ≈ 6.98B plus 256k × 4096 tied embedding ≈ 1.05B); the f32 GGUF is 32.12 GB ⇒ ~8.03B. **Dense** (active = total).
- **Architecture class:** `Cohere2ForCausalLM` (`model_type: cohere2`).
- **Layers:** 32; hidden size 4096; intermediate size 14336; 32 attention heads, 8 KV heads (GQA), head_dim 128; parallel-block residual; gated activation (SwiGLU); logit_scale 0.25.
- **Attention pattern:** Hybrid 3:1 per card — three layers of **sliding-window attention (window 4096, 4096 tokens)** with RoPE, then one layer of **global attention without positional embeddings** (NoPE). Config: `layer_switch: 4`, `sliding_window: 4096`, `sliding_window_pattern: 4`, `order_of_interleaved_layers: local_attn_first` ⇒ 24 sliding + 8 global layers.
  - Note: the raw config in the gated official repo returned HTTP 401. Values above come from a public third-party mirror of the config (`estrogen/c4ai-command-r7b-12-2024`). The mirror also lists `max_position_embeddings: 8192`, while the card, docs and Ollama describe 128K context. The official card/docs value (128K) is used below; the mirror config value is flagged as a discrepancy (likely an early/pretraining config).
- **MoE / MTP / hybrid SSM:** None.
- **Context:** **128,000 tokens** (card and Cohere docs).
- **Vocab:** 256,000 tokens; HF fast tokenizer (`tokenizer.json`, 20.1 MB). Tied embeddings (`use_embedding_sharing: true`). RoPE theta 50,000 (`rope_gptj`), full rotary.
- **Languages:** 23 (English, French, Spanish, Italian, German, Portuguese, Japanese, Korean, Arabic, Chinese, Russian, Polish, Turkish, Vietnamese, Dutch, Czech, Indonesian, Ukrainian, Romanian, Greek, Hindi, Hebrew, Persian).
- **Chat template:** Command template with `<|START_OF_TURN_TOKEN|>`, `<|SYSTEM_TOKEN|>`, `<|CHATBOT_TOKEN|>`, `<|START_THINKING|>`, `<|END_THINKING|>`, `<|START_ACTION|>`, `<|END_ACTION|>`, `<|START_TOOL_RESULT|>`, `<|END_TOOL_RESULT|>`, `<|END_OF_TURN_TOKEN|>`; supports `tools`, `documents`, conversational and instruct preambles. No default system prompt.

## 3. Benchmarks (with links)
Card benchmarks (Cohere-run, HF Open LLM Leaderboard prompts; competitor numbers from official leaderboard):

| Category | Benchmark | Command R7B | Comparison |
|---|---|---|---|
| General | MMLU (Command A tech report) | 65.2 | Llama 3.1 8B 71.1; Ministral 8B 71.1 |
| General | MMLU-Pro | 28.5 | Qwen 2.5 7B 36.52; Llama 3.1 8B 30.7 |
| General | Average (HF Leaderboard set) | **31.4** | Gemma 2 IT 9B 28.9; Llama 3.1 8B 28.2; Qwen 2.5 7B 26.87; Tulu 3 8B 26.03; Ministral 8B 22 |
| Math / reasoning | MATH hard | 26.4 | Llama 3.1 8B 19.3; Qwen 2.5 7B 0.0; Gemma 2 9B 0.2 |
| Math | MATH (tech report) | 59.1 | Llama 3.1 8B 51.9; Ministral 8B 54.5 |
| Reasoning | BBH | 36.1 | Gemma 2 9B 42.1 (best); Qwen 2.5 7B 34.89 |
| Reasoning | GPQA | 7.7 | Gemma 2 9B 14.8; Qwen 2.5 7B 5.48 |
| Reasoning | MUSR | 11.6 | Gemma 2 9B 9.74; Ministral 8B 10.7 |
| Instruction following | IFEval | 77.9 | Tulu 3 8B 82.67; Llama 3.1 8B 78.6 |
| Coding | HumanEval / SWE-bench / SQL numbers | **Not published on card** | Card says "meaningfully improved on code capabilities", enterprise SQL and code translation; no numeric scores found |
| Tool calling | BFCL / τ-bench | **Not published** | Card: trained for conversational tool use, multi-step and parallel tool calls; docs: "power fast and capable REACT agents"; explicitly trained to avoid unnecessary tool calls |
| Agentic | — | **Not published** | Qualitative claims only (card/docs) |
| Long context | RULER / needle | **Not published** | 128K context claimed |

All card numbers are vendor-computed with official leaderboard prompts. No independent third-party run was found in this check.

## 4. Download size
| Format | Size | Source |
|---|---|---|
| BF16 (4 safetensors) | **16.06 GB** (16,056,095,936 bytes; 14.95 GiB) | HF API file listing |
| GGUF Q4_K_M (bartowski) | **5.06 GB** (5,057,009,792 bytes) | `bartowski/c4ai-command-r7b-12-2024-GGUF` |
| GGUF Q4_K_S | 4.83 GB | same |
| GGUF Q5_K_M | 5.80 GB | same |
| GGUF Q6_K | 6.60 GB | same |
| GGUF Q8_0 | 8.54 GB (8,541,100,160 bytes) | same |
| GGUF IQ2_M | 3.08 GB | same |
| GGUF f32 | 32.12 GB | same |
| Ollama `command-r7b` | 5.1 GB (8K context tag) | ollama.com |

- Official org does **not** publish GGUF; all GGUFs are third-party (bartowski, mradermacher, mmnga, DevQuasar-6, grapevine-AI).

## 5. KV cache and VRAM math
**Formula (FP16 KV):**
- Global (full-attention) layers = 8. Per layer per token = 2 × 8 KV heads × 128 head_dim × 2 bytes = 4,096 bytes. Total = **32,768 bytes = 32 KiB per token**.
- Sliding-window layers = 24, window 4,096. Each layer cache caps at 4,096 tokens: 24 × 4,096 tokens × 4,096 bytes = 402,653,184 bytes = **0.403 GB (384 MiB) fixed** once context ≥ 4k.

| Context | Global layers KV | Sliding layers KV | Total FP16 KV |
|---|---|---|---|
| 4k | 0.134 GB (128 MiB) | 0.403 GB (at window cap) | **0.537 GB (0.50 GiB)** |
| 32k | 1.074 GB (1.00 GiB) | 0.403 GB | **1.477 GB (1.38 GiB)** |
| 128k | 4.295 GB (4.00 GiB) | 0.403 GB | **4.698 GB (4.38 GiB)** |
| 256k | — | — | **N/A** (model max 128K; if extended, global KV would be 8.59 + 0.40 = 8.99 GB) |

- **Total VRAM with Q4_K_M** (weights 5.06 GB + KV + ~0.8 GB CUDA/llama.cpp overhead, assumption):
  - 4k: 5.06 + 0.54 + 0.8 ≈ **6.4 GB** → **Fits fully**.
  - 32k: 5.06 + 1.48 + 0.8 ≈ **7.3 GB** → Fits fully.
  - 128k: 5.06 + 4.70 + 0.8 ≈ **10.6 GB** → Fits barely in ~11 GB usable (tight; Q4_K_S or Q8 KV cache gives more room).
- Q8 KV cache estimate at 128k: global 2.15 GB + sliding ~0.20 GB ≈ 2.35 GB → total ≈ 8.2 GB (Estimate; halves KV read traffic too).

## 6. Speed estimates on the RTX 3060 12 GB (**all Estimate**)
Inputs: 360 GB/s × 0.65–0.80 = 234–288 GB/s usable; ~8.03B dense; Q4_K_M 5.057 GB.

**Decode (output tok/s)** = usable bandwidth ÷ bytes read per token.
- 4k: 5.057 + 0.537 = 5.594 GB → 234 ÷ 5.594 = 41.8; 288 ÷ 5.594 = 51.5 → **~42–52 tok/s** (weights only: 46–57).
- 32k: 5.057 + 1.477 = 6.534 GB → 35.8–44.1 → **~36–44 tok/s**.
- 128k: 5.057 + 4.698 = 9.755 GB → 24.0–29.5 → **~24–30 tok/s**.
- With Q8 KV at 128k (KV ~2.35 GB): total 7.41 GB → ~32–39 tok/s (Estimate).

**Prompt read (prefill, tok/s)** = (effective TFLOPS × 1e12) ÷ (2 × active params). Active = ~8.03B; 2 × 8.03e9 = 16.06e9 FLOPs/token.
- Effective compute = 51 TFLOPS × 0.20–0.35 = 10.2–17.85 TFLOPS.
- 10.2e12 ÷ 16.06e9 = 635 tok/s; 17.85e12 ÷ 16.06e9 = 1,111 tok/s → **~640–1,100 tok/s** at short/4k prompts (Estimate).
- Very long prompts (32k–128k) add attention cost; no measured RTX 3060 figure found. Estimate only.
- No measured llama.cpp RTX 3060 numbers for Command R7B were found in this check.

## 7. What Bubba can edit (and how easy)
| Edit | Verdict | Ease | Reason |
|---|---|---|---|
| Weights | LoRA / merge / quantize | Easy | Standard cohere2; GGUF and 4-bit exist |
| Experts | None | N/A | Dense |
| Layers | Prune / add | Medium – Hard | 3:1 sliding/global pattern makes pruning risky; needs healing |
| Attention | Change window/ratio or add NoPE changes | Hard | Hybrid 3:1 pattern is baked into training |
| KV cache layout | Quantize KV (Q8/Q4), custom layout | Easy (quant) / Medium (layout) | llama.cpp flags; layout tied to 24 sliding + 8 global |
| Tokenizer | Change 256k vocab | Hard | Huge vocab tied to embeddings; resize + retrain needed |
| Embeddings | Resize / untie | Medium – Hard | Tied; 1.05B params in embedding table alone |
| Context extension | > 128k | Hard | Global layers are NoPE (helps extrapolation), but no long-context training beyond 128k is documented |
| Architecture changes | New layer types / MoE | Very hard | Pretraining-scale work |
| Full / partial retraining | Full / QLoRA | Very hard (full) / Easy – Medium (QLoRA) | BF16 weights 16 GB already exceed the card; QLoRA fits |
| Licence edits | Rename / commercial | Not allowed for commercial | CC-BY-NC 4.0 + AUP; attribution required for non-commercial sharing |

## 8. What it already has
- **MoE:** No.
- **Hybrid attention:** **Yes** — 3 sliding-window layers (window 4,096, RoPE) : 1 global NoPE layer.
- **MTP:** No.
- **Reasoning mode:** Partial. Not a thinking-toggle model, but the template has `<|START_THINKING|>` planning traces before tool actions (tool-plan). No separate thinking model in this repo.
- **Tool calling:** **Yes** — native via chat template with JSON-schema tools; multi-step and parallel tool calls; tool results as dictionaries; trained RAG and tool use.
- **RAG / citations:** **Yes** — `documents` parameter in chat template; direct document injection tool; 100–400 word chunks recommended.
- **Vision / audio:** No (text only).
- **Long context:** **Yes** — 128K.
- **Chat template:** Yes, Command template (see section 2); conversational and instruct modes via system preambles; default no system prompt.
- **Multilingual:** 23 languages.
- **Modes:** conversational (Markdown, follow-ups) and instruct (concise, no Markdown by default).

## 9. What cannot be added / limits
- **Licence:** Non-commercial only; cannot commercially redistribute or sell models or fine-tunes; attribution and AUP required. This blocks use as a commercial BubbaAI product component.
- **Capability ceiling:** Dec 2024 8B model. GPQA 7.7, MMLU-Pro 28.5, BBH 36.1 are well below 2026 small models. No thinking mode; no vision/audio.
- **Context:** 128K max; 256k not supported. 128k barely fits Q4_K_M on 12 GB (~10.6 GB total, estimate).
- **Tool calling format:** Custom Command template (`<|START_ACTION|>` JSON), not OpenAI-style; needs proper template/parser (llama.cpp `--jinja` or server template).
- **Config discrepancy:** public mirror config lists `max_position_embeddings: 8192`; official gated config could not be read. The 128K claim comes from card and Cohere docs. Unverified on this machine.
- **llama.cpp / Ollama:** Supported (`cohere2` architecture); bartowski GGUF and Ollama tag exist. Ollama tag shows 8K context in its default modelfile — raise context manually.
- **Transformers:** Card says install Transformers from source that includes `cohere2`; current Transformers releases include Cohere2.
- **Unsloth:** Not confirmed for R7B specifically. No `unsloth/...command-r7b...` repo was found; Unsloth has 4-bit/16-bit repos for Command R (35B), Command R-plus, and Command A (`cohere2`). Fine-tuning R7B would likely use generic TRL/peft + bitsandbytes.
- **Gated repo:** Must accept conditions on HF (non-commercial checkbox) to download official weights.

## 10. Fine-tune support on the card (Unsloth / QLoRA / LoRA)
- **Unsloth published minimums:** 8B model → **QLoRA (4-bit) 6 GB**, **LoRA (16-bit) 22 GB**; 7B class → 5 GB / 19 GB. Unsloth notes these are absolute minimums and some models need more; lower batch size to 1–3 on OOM.
- **Fit on 12 GB (usable ≈ 11 GB):**
  - QLoRA 4-bit: **fits**. Estimate 6–9 GB at 2k–4k sequence length (4-bit weights ≈ 4.0–4.3 GB + LoRA/optimizer <0.5 GB + activations + 1–2 GB overhead). Source floor: Unsloth 6 GB minimum.
  - bf16 16-bit LoRA: **does not fit** (Unsloth minimum 22 GB > 11 GB).
  - Full bf16 fine-tune: **does not fit** (weights alone 16 GB; with grads + Adam ≈ 96 GB+ estimate).
- **Practical note:** QLoRA works on a 12 GB card for short sequences; long-context (32k+) training will not fit. Licence restricts commercial fine-tunes.

## 11. Fit with Bubba (Ultra Hybrid target)
| Speciality | Verdict | Note |
|---|---|---|
| Memory | Partial | Strong RAG template and document grounding; no long-term memory training; 128K context |
| Coding | No – Partial | No published code benchmark; card claims enterprise SQL/code-translation gains only |
| Agentic workflow | Partial | Trained multi-step/parallel tool use and REACT-style agents; but weak reasoning scores (BBH 36.1) |
| Sub-agents | Partial | Could be a RAG/tool-calling sidecar for small tasks; too weak for complex sub-agents |
| Reasoning | No – Partial | GPQA 7.7, MMLU-Pro 28.5, BBH 36.1; MATH hard 26.4; no thinking mode |
| Tool usage | **Yes** | Native multi-step tool calling, parallel calls, RAG documents, citations-style grounding |

**Sidecar fit:**
- **Memory system:** Partial (RAG chunking and document injection supported by template).
- **J-Space (reasoning scratch space):** No (not a thinking model).
- **Graph RAG:** Partial (can consume retrieved document chunks through the RAG template).
- **256k context:** No (128K max; 128k fits only barely at ~10.6 GB total with Q4_K_M and FP16 KV).
- **Verdict:** Optional non-commercial RAG/tool sidecar. For private non-commercial Bubba use it fits the card; licence blocks commercial release. 2026 8B–9B models outperform it.

## 12. Sources
1. https://huggingface.co/CohereLabs/c4ai-command-r7b-12-2024 (card, licence, benchmarks, RAG/tool/code capabilities, gating, 128K context)
2. https://huggingface.co/api/models/CohereLabs/c4ai-command-r7b-12-2024 (metadata, createdAt, licence tag, gating)
3. https://huggingface.co/api/models/CohereLabs/c4ai-command-r7b-12-2024?blobs=true (safetensors file sizes)
4. https://huggingface.co/estrogen/c4ai-command-r7b-12-2024/raw/main/config.json (public mirror of config: 32 layers, 8 KV heads, vocab 256000, sliding 4096, layer_switch 4)
5. https://cohere.com/cohere-labs-cc-by-nc-license (CC-BY-NC 4.0 + Acceptable Use Addendum text)
6. https://docs.cohere.com/docs/command-r7b (use cases: RAG, tool use, agents)
7. https://cohere.com/research/papers/command-a-technical-report.pdf (Command A report with Command R7B benchmarks: MMLU 65.2, MATH 59.1, IFEval 77.9)
8. https://arxiv.org/abs/2504.00698 (Command A / Command R7B tech report)
9. https://huggingface.co/api/models/bartowski/c4ai-command-r7b-12-2024-GGUF/tree/main (GGUF sizes)
10. https://ollama.com/library/command-r7b (Ollama tag, 5.1 GB, 8K default context, tools)
11. https://huggingface.co/api/models?author=unsloth&search=command&limit=20 (Unsloth has Command R/R+/Command A repos, not R7B)
12. https://unsloth.ai/docs/get-started/fine-tuning-for-beginners/unsloth-requirements (QLoRA/LoRA minimum VRAM table)

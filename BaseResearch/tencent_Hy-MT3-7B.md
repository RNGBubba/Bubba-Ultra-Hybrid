# Tencent Hy-MT3-7B — Batch 5 research report

**Quick verdict for the RTX 3060 12 GB:** Fits easily at Q4_K_M (5.15 GB). Fast translation sidecar (about 41-51 tok/s at 4k, estimate). Apache 2.0 lets Bubba rename, redistribute and use it commercially. It is a **translation-only** model with an 8,192-token recommended context — not a general reasoning, coding or tool model. Not a main-model candidate for BubbaAI; a good optional translator tool.

## 1. Identity and licence
- **HF repo id:** `tencent/Hy-MT3-7B`
- **Author / org:** Tencent Hunyuan (Tencent)
- **Release date:** 24 November 2026 (model card News: "2026.11.24 We open-sourced Hy-MT3-1.8B/Hy-MT3-7B/Hy-MT3-30B-A3B"). HF repo created 17 Nov 2026, files last modified 27 Nov 2026.
- **Licence:** Apache 2.0 (`license: apache-2.0` on card; `LICENSE.txt` in repo). Technical report: arXiv:2611.27673, "Hy-MT3: More Accurate, Robust and Practical Multilingual Translation Models in the Wild".
- **Rename:** Allowed. Apache 2.0 lets Bubba make modified versions and publish them under another name, as long as he keeps the copyright and licence notices, states that he changed the files, and does not use Tencent's trademarks (Apache 2.0 section 6 gives no trademark rights).
- **Redistribute:** Allowed, original or modified or quantized, under Apache 2.0 terms (keep notices, include the licence, state changes).
- **Commercial use:** Allowed under Apache 2.0. The card adds no extra acceptable-use addendum. The card asks users to contact Tencent with feedback, but that is not a licence condition.
- **Lineage / related repos:** Third generation of Tencent's Hy translation family (Hunyuan-MT-7B Sep 2025, Hy-MT1.5 Dec 2025, Hy-MT2 May 2026). Same release: `tencent/Hy-MT3-1.8B`, `tencent/Hy-MT3-7B-FP8`, `tencent/Hy-MT3-7B-GGUF`, `tencent/Hy-MT3-30B-A3B`, `-FP8`, `-GGUF`.

## 2. Architecture
- **Params:** 7,504,568,320 total (7.50B), **dense** (HF safetensors metadata via API).
- **Architecture class:** `HunYuanDenseV1ForCausalLM` (`model_type: hunyuan_v1_dense`) — decoder-only Transformer.
- **Layers:** 32
- **Hidden size:** 4096; intermediate size 14336
- **Attention:** 32 attention heads, 8 KV heads (GQA), head_dim 128, QK norm on (`use_qk_norm: true`), no sliding window, no MLA.
- **MoE / MTP / hybrid:** None. No experts, no MTP layer, no Mamba or linear attention.
- **Context:** Config `max_position_embeddings` = 262,144. The model card and GGUF card say **`max_context: 8192`** and give recommended sampling for 4,096-token outputs. Treat 8,192 as the working context; 262k is config headroom only, not a trained/claimed limit.
- **Vocab:** 128,167 tokens. Tied embeddings (`tie_word_embeddings: true`). HF fast tokenizer (`tokenizer.json`, 16.4 MB); special tokens `<|startoftext|>`, `<|eos|>`, `<|pad|>` (HF API tokenizer config). RoPE theta 10,000 with dynamic rope_scaling; RMSNorm eps 1e-5; SiLU MLP.
- **Chat template:** Custom Hunyuan template in `chat_template.jinja` / HF tokenizer config: `<|startoftext|>`, `<|extra_0|>`, `<|extra_4|>`, `<|eos|>`. No default system prompt (card).
- **Languages:** 102 (38 from Hy-MT2 + 64 new low-resource languages). Card lists all 102 codes.

## 3. Benchmarks (with links)
All scores are **vendor self-reported** in the Hy-MT3 technical report (arXiv:2611.27673, Tables 2, 3, 8). Scored by TransRubric (LLM judge, mean of DeepSeek-V4.1-Flash and Qwen3.5-397B-A17B) and GEMBA. Hy-MT3 runs in non-thinking mode. No independent reproduction found.

| Category | Benchmark | Hy-MT3-7B BF16 | Hy-MT3-7B Q4_K_M |
|---|---|---|---|
| Translation (general) | FLORES-200 all 33 languages | 90.58 | 90.45 |
| Translation (low-resource) | FLORES-200 low-resource ⇔ ZH/EN | 89.36 | 89.21 |
| Translation | WMT26 | 81.74 | 81.53 |
| Translation | Mandarin ⇔ Minority | 82.79 | 82.45 |
| Translation (real-world) | WildMTBench-202611 | 89.09 | 88.87 |
| Translation (hard) | HardMTBench | 83.91 | 83.78 |
| Instruction following | IFMTBench | 83.66 | 83.34 |
| **Headline average** | General Translation avg (TransRubric / GEMBA) | **86.12 / 80.39** | not given |

- Same table: Hy-MT3-30B-A3B averages 88.50 / 81.87; Hy-MT3-1.8B 75.05 / 71.66; DeepSeek-V4.1-Flash is reported at 84.27 / 78.98; Index-Translate-35B-A3B 78.75 / 79.24; Qwen3.8-27B 68.47 / 70.04; Gemma4-E4B 59.95 / 61.63.
- **Coding:** Not published. This is a translation model with no code benchmark.
- **Tool calling:** Not published. No tool-use training claimed on the card.
- **Agentic:** Not published.
- **General reasoning (MMLU etc.):** Not published. Only translation-domain reasoning (context/OCR error correction) is claimed.
- Quantisation tolerance (Table 8): FP8, Q8_0 and Q4_K_M stay within 0.6 points of BF16 on every benchmark for 7B (Q4_K_M IFMTBench 83.34 vs 83.66 BF16). IQ2 drops at most 1.95 points.

## 4. Download size
| Format | Size | Source |
|---|---|---|
| BF16 (4 safetensors) | **15.01 GB** (15,009,178,048 bytes; 13.98 GiB) | HF file listing |
| GGUF IQ2 | 3.87 GB (3,868,365,664 bytes) | `tencent/Hy-MT3-7B-GGUF` |
| **GGUF Q4_K_M** | **5.15 GB** (5,145,531,232 bytes) | `tencent/Hy-MT3-7B-GGUF` |
| GGUF Q8_0 | 8.73 GB (8,725,748,608 bytes) | `tencent/Hy-MT3-7B-GGUF` |
| FP8 | Repo exists (`tencent/Hy-MT3-7B-FP8`); size not read | HF |

- Official org publishes GGUF (with imatrix) and FP8. Third-party GGUFs: `unslothai/Hy-MT3-7B-GGUF`, `mradermacher/Hy-MT3-7B-i1-GGUF`, `Xylolabs/Hy-MT3-7B-GGUF`.
- Ollama/Forge guides list Q4_K_M ≈ 5.1 GB, Q8_0 ≈ 8.7 GB, IQ2 ≈ 3.9 GB — matches the HF file listing.

## 5. KV cache and VRAM math
**Formula (FP16 KV, no sliding window, 32 full-attention layers):**
- bytes per token per layer = 2 (K and V) × 8 KV heads × 128 head_dim × 2 bytes = 4,096 bytes.
- bytes per token total = 32 layers × 4,096 = **131,072 bytes = 128 KiB per token**.
- GB = tokens × 131,072 ÷ 1e9 (decimal GB); GiB = ÷ 1,073,741,824.

| Context | KV cache FP16 | Note |
|---|---|---|
| 4k | 0.537 GB (0.50 GiB) | |
| 8k (card max_context) | 1.074 GB (1.00 GiB) | Recommended operating point |
| 32k | 4.295 GB (4.00 GiB) | Fits with Q4 weights, but beyond trained/recommended context |
| 128k | 17.18 GB (16.0 GiB) | Does not fit 12 GB |
| 256k | 34.36 GB (32.0 GiB) | N/A in practice: card max 8,192; config allows 262,144 positions only |

- Optional: Q8 KV cache in llama.cpp (`-ctk q8_0 -ctv q8_0`) halves these numbers (estimate, standard 8-bit KV behaviour).
- **Total VRAM with Q4_K_M** (weights 5.15 GB + KV + ~0.8 GB CUDA/llama.cpp overhead, assumption):
  - at 4k: 5.15 + 0.54 + 0.8 ≈ **6.5 GB** → **Fits fully** (usable ≈ 11 GB).
  - at 8k: 5.15 + 1.07 + 0.8 ≈ **7.0 GB** → Fits fully.
  - at 32k: 5.15 + 4.29 + 0.8 ≈ **10.2 GB** → Fits tightly; not recommended because the card caps context at 8k.

## 6. Speed estimates on the RTX 3060 12 GB (**all Estimate**)
Inputs: RTX 3060 12 GB memory bandwidth 360 GB/s (machine brief / NVIDIA spec); efficiency 65–80% → usable 234–288 GB/s. Dense 7.50B model, Q4_K_M file 5.1455 GB.

**Decode (output tok/s)** = usable bandwidth ÷ bytes read per token.
- 4k: bytes/token ≈ weights 5.1455 GB + KV 0.537 GB = 5.68 GB → 234 ÷ 5.68 = **41.2**; 288 ÷ 5.68 = **50.7** → **~41–51 tok/s**. (Weights only, ignoring KV read: 46–56 tok/s.)
- 8k: 5.1455 + 1.074 = 6.22 GB → 234 ÷ 6.22 = 37.6; 288 ÷ 6.22 = 46.3 → **~38–46 tok/s**.
- 32k: 5.1455 + 4.295 = 9.44 GB → 234 ÷ 9.44 = 24.8; 288 ÷ 9.44 = 30.5 → **~25–31 tok/s**.

**Prompt read (prefill, tok/s)** = (effective TFLOPS × 1e12) ÷ (2 × active params). Active params = 7.5B; FLOPs/token = 15e9.
- Effective compute: RTX 3060 FP16 tensor peak ~51 TFLOPS × 20–35% efficiency = 10.2–17.85 TFLOPS.
- 10.2e12 ÷ 15e9 = 680 tok/s; 17.85e12 ÷ 15e9 = 1,190 tok/s → **~700–1,200 tok/s** on short/4k prompts (Estimate).
- Long prompt (8k): attention grows with length; expect a lower number, but no measured RTX 3060 figure was found. Estimate only.
- No measured llama.cpp RTX 3060 numbers for Hy-MT3-7B were found. These are bandwidth/compute estimates, not measurements.

## 7. What Bubba can edit (and how easy)
| Edit | Verdict | Ease | Reason |
|---|---|---|---|
| Weights | Fine-tune / merge / quantize | Easy | Standard dense Transformer; official LoRA and full-FT pipeline exists (LLaMA-Factory / DeepSpeed) |
| Experts | None | N/A | No MoE |
| Layers | Prune / add | Medium – Hard | Plain 32-layer stack; pruning damages translation quality and needs healing |
| Attention | Swap pattern (e.g. add sliding window) | Hard | Would need retraining; GQA 32/8 already efficient |
| KV cache layout | Quantize KV (Q8/Q4), custom cache | Easy (quant) / Medium (layout) | llama.cpp flags; new layout needs llama.cpp work |
| Tokenizer | Change vocab / merge | Hard | 128,167-token vocab tied to embeddings; shrink or swap needs retraining |
| Embeddings | Resize / retie | Medium – Hard | Tied embeddings; resize needs new-token training |
| Context extension | 8k → 32k/256k | Hard | Config allows 262k positions, but trained/recommended context is 8,192; needs long-document translation CPT with large memory |
| Architecture changes | New hybrid/MoE/etc. | Very hard | Needs pretraining-scale compute |
| Full / partial retraining | Full / LoRA | Very hard (full) / Easy – Medium (LoRA/QLoRA) | Full 7.5B retrain not feasible on 12 GB; QLoRA fits |

Licence permits edits, renaming and redistribution under Apache 2.0 notices.

## 8. What it already has
- **MoE:** No (dense).
- **Hybrid attention:** No (GQA full attention only).
- **MTP:** No.
- **Reasoning mode:** No. Non-thinking translation model; no thinking tokens or toggle.
- **Tool calling:** No. No tool-call training or template.
- **Vision / audio:** No. Text-only. The card notes OCR-cascaded image translation (OCR is external, the model only translates text) and VISTA-Bench image-translation results for the 30B model.
- **Long context:** 8,192 recommended (`max_context: 8192`); config max_position_embeddings 262,144 is not a claimed working limit.
- **Chat template:** Yes — custom Hunyuan template (`chat_template.jinja`) with `<|startoftext|>`, `<|extra_0|>`, `<|extra_4|>`, `<|eos|>`; no default system prompt.
- **Instruction-style translation:** Yes — card shows prompts for terminology, style, personalisation, delimiter/HTML preservation, JSON/structured data translation, background info.
- **Game localisation and OCR-error tolerance:** Yes (trained/optimised per card).
- **Other:** 102 languages; official GGUF + FP8; TransRubric evaluation suite open-sourced.

## 9. What cannot be added / limits
- **Capability limit:** It is a translator. No published coding, reasoning, agentic or tool-calling ability. It cannot become a general agent by LoRA alone; that would need broad retraining.
- **Context limit:** 8,192 recommended; config headroom to 262,144 is not trained context. 256k is not practical on this card anyway (KV alone would be 34.4 GB FP16).
- **Licence limits:** None beyond Apache 2.0 (keep notices, state changes, no Tencent trademarks, no warranty). Rename, redistribute and commercial use are allowed.
- **llama.cpp:** Official GGUF repo with imatrix; Hunyuan dense architecture works in llama.cpp per official GGUF card. GGUF card example uses `-ngl 0`, so Bubba should pass `-ngl 99` for GPU offload (standard flag).
- **Transformers:** `transformers>=5.6.0` (card).
- **Unsloth:** Only a GGUF repo (`unslothai/Hy-MT3-7B-GGUF`) was found. Unsloth fine-tuning support for this architecture is **not confirmed**. Official repo provides LoRA and full fine-tuning with DeepSpeed and LLaMA-Factory.
- **Tied embeddings / 128k vocab:** Bigger embedding matrix than needed for English; tied so head edits also change embeddings.

## 10. Fine-tune support on the card (Unsloth / QLoRA / LoRA)
- **Unsloth specifics:** Not confirmed for `hunyuan_v1_dense` / Hy-MT3-7B. No Unsloth 4-bit fine-tune repo found for Hy-MT3. Official support is via the Tencent training repo (LoRA + full, DeepSpeed ZeRO, LLaMA-Factory).
- **Unsloth VRAM minimums (published table):** 7B model → **QLoRA (4-bit) 5 GB**, **LoRA (16-bit) 19 GB**; Unsloth warns these are absolute minimums and real runs can need more (batch size 1–3).
- **Fit on 12 GB (usable ≈ 11 GB):**
  - QLoRA 4-bit: **fits**. Estimate 5–7 GB at 2k–4k sequence length (4-bit weights ≈ 3.8 GB + adapters/optimizer <0.5 GB + activations + 1–2 GB CUDA overhead). Source floor: Unsloth 5 GB minimum.
  - bf16/16-bit LoRA: **does not fit** (Unsloth minimum 19 GB > 11 GB).
  - Full bf16 fine-tune: **does not fit**. Estimate: 7.5B × 2 bytes weights = 15 GB, plus gradients 15 GB, plus Adam fp32 states ~60 GB → ~90 GB+ before activations (standard mixed-precision estimate).
- **Practical use:** QLoRA on translation pairs at 1k–2k tokens is realistic on the card. Long-context (8k) QLoRA will need small batch/gradient checkpointing and may still be tight.

## 11. Fit with Bubba (Ultra Hybrid target)
| Speciality | Verdict | Note |
|---|---|---|
| Memory | No | Not trained for memory; can translate memory notes as a tool |
| Coding | No | No code training or benchmarks; translation prompts only |
| Agentic workflow | No | No agentic training |
| Sub-agents | **Partial** | Useful as a dedicated translation sub-agent/tool in Bubba (102 languages, terminology/style control) |
| Reasoning | No | Non-thinking translator; only translation-context reasoning |
| Tool usage | No | No tool calling |

**Sidecar fit:**
- **Memory system:** No.
- **J-Space (reasoning scratch space):** No.
- **Graph RAG:** No (not a retrieval/QA model; can translate retrieved text only).
- **256k context:** No. Card caps at 8,192; Q4 weights + 256k FP16 KV would be ~39.5 GB, far over 12 GB.
- **Best role:** Optional **translator sidecar/tool** (e.g. a `translate` tool or sub-agent). Not the main model. Speed estimate 41–51 tok/s at 4k clears the 50 tok/s target only at the top of the range; 8k is 38–46 tok/s (estimate).

## 12. Sources
1. https://huggingface.co/tencent/Hy-MT3-7B (model card, licence, release news, languages, max_context 8192, training pipeline)
2. https://huggingface.co/tencent/Hy-MT3-7B/raw/main/config.json (architecture)
3. https://huggingface.co/api/models/tencent/Hy-MT3-7B?blobs=true (params 7,504,568,320; file sizes; tokenizer/chat template)
4. https://huggingface.co/tencent/Hy-MT3-7B-GGUF (official GGUF card, llama.cpp instructions)
5. https://huggingface.co/api/models/tencent/Hy-MT3-7B-GGUF/tree/main (GGUF sizes)
6. https://arxiv.org/html/2611.27673 (Hy-MT3 technical report: Tables 2, 3, 8; benchmarks; quantisation)
7. https://github.com/Tencent-Hunyuan/Hy-MT3 (repo links, llama.cpp/model list)
8. https://huggingface.co/api/models?search=Hy-MT3&limit=20 (related repos: unslothai/mradermacher/Xylolabs GGUFs, FP8, 30B-A3B)
9. https://forgepc.co.uk/how-to/how-to-run-hy-mt3-translation-locally (third-party quant size confirmation, 4 Dec 2026)
10. https://unsloth.ai/docs/get-started/fine-tuning-for-beginners/unsloth-requirements (QLoRA/LoRA VRAM minimums)

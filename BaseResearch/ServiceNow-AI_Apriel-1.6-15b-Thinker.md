# Apriel-1.6-15b-Thinker (ServiceNow) — Batch 5 research report

**Quick verdict for the RTX 3060 12 GB:** Q4_K_M weights are 8.79 GB, so it fits only at short context: at 4k it totals ~10.4 GB text-only (tight on 11 GB usable) and adds 0.87 GB if the vision projector is loaded. At 32k the KV cache alone is 6 GiB FP16, so it does **not** fit 12 GB without Q4 KV and even then it is borderline. Estimate 24–30 tok/s decode at 4k, Q4_K_M, with KV read (below the 50 tok/s floor). MIT licence; strong reasoning, tool calling and vision scores; 15B dense; trained context ~49k (config max 262k is not backed by training data). Use as a short-context reasoning/vision sidecar, not the 256k main brain.

## 1. Identity and licence
- **HF repo id:** `ServiceNow-AI/Apriel-1.6-15b-Thinker` ([HF card](https://huggingface.co/ServiceNow-AI/Apriel-1.6-15b-Thinker))
- **Author / org:** ServiceNow (ServiceNow Language Models / SLAM lab).
- **Release date:** blog published **9 December 2025** ([HF blog](https://huggingface.co/blog/ServiceNow-AI/apriel-1p6-15b-thinker)); HF repo created 28 November 2025 ([HF API search](https://huggingface.co/api/models?search=Apriel-1.6-15B&limit=20)).
- **Licence:** **MIT** (`license: mit` on card front matter and License section of README).
- **Rename allowed?** Yes. MIT allows use, copy, modification, merge, publish, distribute, sublicense and sale, provided the copyright notice and permission notice are included in all copies or substantial portions. No trademark rights are granted by MIT — do not use ServiceNow branding to endorse BubbaAI.
- **Redistribute allowed?** Yes (original, modified, quantized, commercial) with the MIT notice.
- **Commercial use?** Yes, no revenue cap.
- **Base model / lineage:** built on `ServiceNow-AI/Apriel-1.5-15b-Thinker` (blog), which is a 15B model in the Apriel SLM series using a depth-upscaling mid-training phase. Related repos: `ServiceNow-AI/Apriel-1.6-15b-Thinker-GGUF` (official GGUF), third-party GGUFs by bartowski, mradermacher, Mungert, and AWQ/MLX quants.

## 2. Architecture
Values from `config.json` ([link](https://huggingface.co/ServiceNow-AI/Apriel-1.6-15b-Thinker/raw/main/config.json)) and the model card.

| Item | Value |
| --- | --- |
| Class | `LlavaForConditionalGeneration` (LLaVA-style vision projector + Mistral-style text model) |
| Params | **~15B dense** (card: 15B; BF16 shards total 29.73 GB ≈ 15B × 2 bytes; text backbone Mistral-style) |
| Text layers | 48 |
| Hidden / FFN | hidden 5120, intermediate 14336, SwiGLU |
| Attention | 32 Q heads, **8 KV heads** (GQA), head_dim 128, **no sliding window** (`sliding_window: null`), RoPE theta 1,000,000,000 |
| MoE | No — dense |
| MTP | No |
| Vision | Pixtral-style encoder: 24 layers, hidden 1024, 16 heads, head_dim 64, intermediate 4096, image size 1024, patch 16, LLaVA projector (`LlavaForConditionalGeneration`) |
| Context | `max_position_embeddings: 262400`. Training: SFT at **32K** sequence length, text CPT at extended **49K** (blog); vLLM example uses `--max-model-len 131072`; AA Long Context Reasoning card score is with DCA enabled (50) and 36 without |
| Vocab | 131,072 (`tokenizer.json`, Mistral-style SentencePiece/BPE); four special tokens added (`<tool_calls>`, `</tool_calls>`, `[BEGIN FINAL RESPONSE]`, `<|end|>`) |
| Embeddings | Untied (`tie_word_embeddings: false`) |
| Special tokens | Tool-call tags, `[BEGIN FINAL RESPONSE]`, `<|end|>` (card) |

## 3. Benchmarks (with links)
Scores are from the [HF card](https://huggingface.co/ServiceNow-AI/Apriel-1.6-15b-Thinker) and [HF blog](https://huggingface.co/blog/ServiceNow-AI/apriel-1p6-15b-thinker) (9 Dec 2025). Text benchmarks in the Artificial Analysis Index v3.0 use Artificial Analysis scores; **all other scores are internal (vendor-self-reported)**. Image benchmarks via VLMEvalKit.

| Category | Benchmark | Apriel-1.6-15B-Thinker |
| --- | --- | ---: |
| Tool calling | BFCL v3 only | 63.50 |
| Agentic | Tau2 bench Telecom | 69 |
| Agentic | Tau2 bench Retail | 66.67 |
| Agentic | Tau2 bench Airline | 58 |
| Tool calling | ComplexFuncBench | 33.2 |
| Instruction following | Agent IF | 57.2 |
| Instruction following | Multi IF | 83.34 |
| Instruction following | Multi-Challenge | 46.15 |
| Instruction following | IFBench | 69 |
| Reasoning / math | AIME 2025 | 88 |
| Reasoning / math | AIME 2026 | 88 |
| Science / reasoning | GPQA Diamond | 73 |
| Reasoning | HLE | 10 |
| Coding | Coding benchmark row is truncated in the card; "Struct…Bench" 59.73 and a "Coding" row 59.73 appear in the blog table | 59.73 (name not fully legible in extracted text) |
| Long context | AA LCR | 50 with DCA enabled / 36 without |
| Average | Average score (all benchmarks except BFCL v3 only and DeepResearchBench) | 53.62 (card) / 53.22 (blog text) |
| Independent | Artificial Analysis Intelligence Index | 57 (card: "on par with Qwen3 235B A22B", beats GPT-OSS 20b) |
| Vision | MMMU (val) | 72 |
| Vision | MMMU-Pro (10 choice) | 60.28 |
| Vision | MMMU-Pro (vision only) | 52.89 |
| Vision | LogicVista | 58.61 |
| Vision | MathVision | 60.85 |
| Vision | MathVista | 79.90 |
| Vision | MathVerse (vision dominant) | 66.75 |
| Vision | MathVerse (text dominant) | 79.06 |
| Vision | BLINK | 63.96 |

Vendor claim: improves or maintains scores vs Apriel-1.5 while reducing reasoning token usage by more than 30%. No independent RTX 3060 benchmark found.

## 4. Download size
| Format | Size | Source |
| --- | ---: | --- |
| BF16 safetensors | **29.73 GB** (7 shards: 4.99 + 4.96 + 4.91 + 4.91 + 4.91 + 3.71 + 1.34 GB) | [HF repo tree](https://huggingface.co/api/models/ServiceNow-AI/Apriel-1.6-15b-Thinker/tree/main) |
| **Q4_K_M GGUF** | **8.79 GB** (8,785,478,848 bytes) | [official GGUF tree](https://huggingface.co/api/models/ServiceNow-AI/Apriel-1.6-15b-Thinker-GGUF/tree/main) |
| Vision projector `mmproj-...-f16.gguf` | 0.87 GB (870,070,272 bytes) | official GGUF tree |
| Other quants (Q3_K_S, Q5, Q6, Q8, imatrix) | Third-party repos only (bartowski, mradermacher, Mungert, DevQuasar); sizes not read here | [HF API search](https://huggingface.co/api/models?search=Apriel-1.6-15B&limit=20) |

The official GGUF repo (`ServiceNow-AI/Apriel-1.6-15b-Thinker-GGUF`) publishes only Q4_K_M plus the F16 mmproj.

## 5. KV cache and VRAM math
**Formulas and assumptions**
- FP16 KV, per token per layer = 2 (K and V) × 8 KV heads × 128 head_dim × 2 bytes = **4096 B (4 KiB)**.
- 48 full-attention layers (no sliding window, no linear layers) → 48 × 4 KiB = **192 KiB per token** (196,608 bytes).
- FP8 KV halves; Q8 KV roughly half; Q4 KV roughly a quarter (Estimate).
- Usable VRAM assumption: **11.0 GB**; overhead assumption: **0.8 GB**.

| Context | KV cache (FP16) | Q8 KV (est.) | Q4 KV (est.) |
| ---: | ---: | ---: | ---: |
| 4k | 768 MiB (0.81 GB) | 0.40 GB | 0.20 GB |
| 32k | 6.00 GiB (6.44 GB) | 3.22 GB | 1.61 GB |
| 128k | 24.0 GiB (25.77 GB) | 12.88 GB | 6.44 GB |
| 256k | 48.0 GiB (51.54 GB) | 25.77 GB | 12.88 GB |

| Context | Q4_K_M weights | KV (FP16) | Overhead | Total VRAM | Fit on 11 GB usable |
| ---: | ---: | ---: | ---: | ---: | --- |
| 4k | 8.79 GB | 0.81 GB | 0.8 GB | **10.40 GB** | Fits tight (text only) |
| 4k + vision mmproj | 8.79 GB | 0.81 GB | 0.8 + 0.87 GB | **11.27 GB** | **Does not fit** (slightly over) |
| 32k | 8.79 GB | 6.44 GB | 0.8 GB | **16.03 GB** | **Does not fit** |
| 32k with Q8 KV | 8.79 GB | 3.22 GB | 0.8 GB | **12.81 GB** | **Does not fit** |
| 32k with Q4 KV | 8.79 GB | 1.61 GB | 0.8 GB | **11.20 GB** | Borderline over (Estimate) |
| 128k | 8.79 GB | 25.77 GB | 0.8 GB | 35.36 GB | Does not fit |
| 256k | 8.79 GB | 51.54 GB | 0.8 GB | 61.13 GB | Does not fit |

Text-only, the model fits on the card only at roughly 4k–8k context with FP16 KV. With the vision projector loaded, total exceeds 11 GB at 4k.

## 6. Speed estimates on the RTX 3060 12 GB (all **Estimate**)
Inputs: RTX 3060 12 GB **360 GB/s** bandwidth, **~51 TFLOPS** FP16 tensor peak. Dense decode efficiency 0.65–0.80 of bandwidth; prompt compute 20–35% of peak. No measurement on this PC.

**Decode (output tok/s)** = `(360 GB/s × efficiency) ÷ bytes read per token`.
At 4k, bytes/token ≈ 8.79 GB weights + 0.81 GB KV read = 9.60 GB.
- Low: 234 GB/s ÷ 9.60 = **24.4 tok/s**; High: 288 GB/s ÷ 9.60 = **30.0 tok/s**
- **Estimate: ~24–30 tok/s at 4k**, Q4_K_M. (Ignoring KV read: 26.6–32.8 tok/s.)
- At 32k (F16 KV read 6.44 GB): bytes 15.23 GB → **15–19 tok/s**. With Q8 KV (3.22 GB read): 12.0 GB → **19.5–24.0 tok/s**.
- Well below the 50 tok/s target. Thinking mode adds many output tokens (vendor says it cut token use by 30% vs 1.5, but AA index runs still use lots of tokens).

**Prompt read (tok/s)** = `(effective TFLOPS × 1e12) ÷ (2 × active params)`.
Dense 15B → 2 × 15e9 = 30 GFLOP/token. Effective compute 51 × (0.20–0.35) = 10.2–17.85 TFLOPS.
- Low: 10.2e12 ÷ 30e9 = **340 tok/s**; High: 17.85e12 ÷ 30e9 = **595 tok/s**
- **Estimate: ~340–600 tok/s prefill at short context.** Long prompts are worse because all 48 layers keep full attention; expect a clear drop beyond 16k–32k (not measured).

## 7. What Bubba can edit (and how easy)
| Target | Possible? | Ease | Reason |
| --- | --- | --- | --- |
| Weights (LoRA/QLoRA) | Yes | Medium | Dense Mistral-style backbone is LoRA-friendly (PEFT/TRL); official Unsloth support not found |
| Experts | N/A | — | Dense model |
| Layers | Remove: Medium; add: Very hard | Medium / Very hard | Depth from a depth-upscaling recipe; pruning needs healing |
| Attention | No, not practical | Very hard | 48 full-attention GQA layers; any windowing/linear conversion needs retraining |
| KV cache layout | Quantized KV (q8_0/q4_0) | Easy | llama.cpp flags; helps but 48 layers still make 32k costly |
| Tokenizer | Resize: Medium; replace: Hard | Medium–Hard | 131k vocab with 4 added special tokens; new tokens need embedding + head training |
| Embeddings | Yes | Easy–Medium | Untied embeddings and LM head |
| Context extension | Beyond ~49k trained context: Hard | Hard | Config allows 262,400 but training reached 49K (CPT) / 32K (SFT); AA LCR uses DCA; extra context needs long-context CPT |
| Architecture changes | No | Very hard | LLaVA + Pixtral + Mistral stack; full retrain |
| Full retraining / continued pretraining | LoRA CPT: Hard; full: Very hard | Hard / Very hard | Full bf16 fine-tune needs ~120 GB+ (Estimate: 30 GB weights + 30 GB grads + 60 GB Adam); not on 12 GB |

## 8. What it already has
- **MoE:** No (dense 15B).
- **Hybrid attention:** No — 48 standard full-attention layers (no sliding window, no linear/Mamba layers).
- **MTP:** No.
- **Reasoning mode:** Yes — always-on thinking style: template starts assistant turn with "Here are my reasoning steps:\n" and final answer after `[BEGIN FINAL RESPONSE]`. No documented non-thinking toggle. Recommended temperature 0.6.
- **Tool calling:** Yes — four special tokens (`<tool_calls>`, `</tool_calls>`, `[BEGIN FINAL RESPONSE]`, `<|end|>`) added for easier parsing; tool examples via `apply_chat_template(tools=...)`; vLLM uses `--tool-call-parser apriel --reasoning-parser apriel` (custom Docker image at release because upstream PR was not merged, per card).
- **Vision / audio:** Vision yes (Pixtral encoder + mmproj); audio no.
- **Long context:** Config max 262,400; trained to 49K (CPT) and SFT at 32K; vLLM example uses 131,072; AA LCR 50 only with DCA (36 without). Treat ~32k–49k as the reliable trained range.
- **Chat template:** Custom ServiceNow template using `<|begin_system|>`, `<|begin_user|>`, `<|begin_assistant|>`, `[BEGIN FINAL RESPONSE]`, `<|end|>`; default system prompt included; intermediate turns should not contain reasoning.
- **Other:** Text, image input; English strongest (card limitation).

## 9. What cannot be added / limits
- **Architecture limits:** 48 full-attention layers → huge KV cache (192 KiB/token). No sliding window, no linear attention, so long context is expensive on a 12 GB card.
- **Context training limit:** SFT at 32K, CPT to 49K; config's 262,400 is a config ceiling, not a trained context. 256k is not realistic on this card (KV alone 51.5 GB FP16).
- **Skills never trained:** audio; no published SWE-bench Verified score; HLE no tools is 10; card says not for safety-critical use or guaranteed factual accuracy; strongest in English.
- **Licence limits:** MIT — permissive, commercial OK, rename/redistribute OK with notice. No trademark rights.
- **llama.cpp / transformers / Unsloth gaps:** Official GGUF exists (Q4_K_M + mmproj) so llama.cpp can run it, but at release users complained in the blog comments that the chat template was not working in llama.cpp and vLLM. Tool/reasoning parsers needed a custom vLLM Docker image per card (`docker.io/amant555/vllm_apriel:latest`). Unsloth: no `unsloth/*Apriel*` repo found on HF and it is not in Unsloth's model catalog — generic PEFT/TRL LoRA is the likely path, unverified. Vision in llama.cpp requires the mmproj and adds 0.87 GB.

## 10. Fine-tune support on the card (Unsloth / QLoRA / LoRA)
- **Unsloth:** **not confirmed.** HF API search for `Apriel-1.6-15b-Thinker` under `author=unsloth` returned an empty list, and Apriel is not in the Unsloth model catalog read here. Unsloth docs say "any model that works in transformers works in Unsloth", but there is no Apriel-specific guide or repo found.
- **Generic Unsloth VRAM table** ([requirements](https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements)): 14B QLoRA (4-bit) **8.5 GB** minimum; 16-bit LoRA **33 GB** minimum.
- **QLoRA estimate on this card:** 4-bit weights ≈ 8–8.5 GB + LoRA/optimizer + activations + 0.5–1.0 GB overhead → **~10–11.5 GB at 2k sequence length** (Estimate). Very tight on 11 GB usable; text-only backbone LoRA (skip/park the vision tower) has the best chance. Full model with vision tower will likely OOM at 12 GB (Estimate, unverified).
- **bf16 LoRA:** ~33 GB minimum per Unsloth table → does **not** fit.
- **Full bf16 fine-tune:** ~120 GB (Estimate: 29.7 GB weights + 29.7 GB grads + ~60 GB Adam fp32) → does **not** fit.

## 11. Fit with Bubba (Ultra Hybrid target)
| Speciality | Score | Reason (grounded) |
| --- | --- | --- |
| Memory | Partial | AA LCR 50 with DCA / 36 without; trained context ~49k; KV huge, so not a 256k memory brain |
| Coding | Partial | No clear SWE-bench; "Struct…Bench" 59.73 / coding row 59.73; intended use includes code assistance |
| Agentic workflow | Yes | Tau2 Telecom 69, Retail 66.67, Airline 58; Agent IF 57.2 |
| Sub-agents | Yes | Tool calling (BFCL v3 63.50), reasoning efficiency (+30% fewer reasoning tokens), vision — good short-context worker |
| Reasoning | Yes | AIME 25/26 88, GPQA Diamond 73, HLE 10, AA Index 57 (vendor-linked to Artificial Analysis) |
| Tool usage | Yes | BFCL v3 63.50, ComplexFuncBench 33.2, IFBench 69 |

- **Sidecar fit:** memory system — limited (short trained context, huge KV); J-Space — good reasoning sidecar but always-on thinking; graph RAG — can read retrieved chunks at ~4k–8k but cannot hold long contexts on this card; 256k context — **not supported** (trained ~49k; KV 51.5 GB at 256k).
- **Verdict:** **short-context reasoning + vision + tool sidecar** on this card, not the main model. Speed (est. 24–30 tok/s), KV cost, 4k fit ceiling and 49k trained context rule it out as the Ultra Hybrid main brain. MIT licence is the friendliest in this batch for renaming and redistribution.

## 12. Sources
1. https://huggingface.co/ServiceNow-AI/Apriel-1.6-15b-Thinker
2. https://huggingface.co/ServiceNow-AI/Apriel-1.6-15b-Thinker/raw/main/README.md
3. https://huggingface.co/ServiceNow-AI/Apriel-1.6-15b-Thinker/raw/main/config.json
4. https://huggingface.co/api/models/ServiceNow-AI/Apriel-1.6-15b-Thinker/tree/main
5. https://huggingface.co/api/models/ServiceNow-AI/Apriel-1.6-15b-Thinker-GGUF/tree/main
6. https://huggingface.co/api/models/ServiceNow-AI/Apriel-1.6-15b-Thinker-GGUF
7. https://huggingface.co/blog/ServiceNow-AI/apriel-1p6-15b-thinker
8. https://huggingface.co/api/models?search=Apriel-1.6-15B&limit=20
9. https://huggingface.co/api/models?search=Apriel-1.6-15b-Thinker&author=unsloth&limit=10
10. https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements

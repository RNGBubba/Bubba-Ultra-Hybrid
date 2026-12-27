# NVIDIA-Nemotron-Nano-9B-v2 — Batch 5 research report

**Quick verdict for the RTX 3060 12 GB:** **Fits fully**, even at 128k context with Q4_K_M (est. 7.2–7.8 GB at 4k, 9.3–9.8 GB at 128k). Good reasoning + tool-calling sidecar with a thinking toggle and thinking budget. Speed at Q4_K_M is **est. 35–43 tok/s** (below the 50 tok/s target); IQ4_XS is est. 43–53 tok/s, and one community RTX 3060 test measured 48 tok/s. Licence allows commercial use, rename and redistribution with a Notice file and licence copy.

## 1. Identity and licence
- **Exact HF repo id:** `nvidia/NVIDIA-Nemotron-Nano-9B-v2`
- **Author:** NVIDIA Corporation
- **Release date:** 18 August 2025 (model card: "Release Date: 08/18/2025"; HF and API Catalog same day) [1][15]
- **Licence:** NVIDIA Open Model License (`nvidia-open-model-license`), last modified 24 October 2025 [1][6]
- **Licence link:** https://www.nvidia.com/en-us/agreements/enterprise-software/nvidia-open-model-license/
- **Rename allowed?** Yes, as a Derivative Model. The licence lets you "create and distribute Derivative Models" and "add Your own copyright statement to Your modifications and may provide additional or different license terms and conditions ... for any such Derivative Models as a whole", if you comply with the licence [6]. You may **not** use NVIDIA trade names or trademarks except for reasonable use describing the origin and reproducing the Notice [6].
- **Redistribute allowed?** Yes, original, modified and quantized copies, if you: (a) give recipients a copy of the agreement, and (b) include a "Notice" text file with: "Licensed by NVIDIA Corporation under the NVIDIA Open Model License" [6].
- **Commercial use allowed?** Yes. "Models are commercially usable"; NVIDIA claims no ownership of outputs [6].
- **Other limits to know:** The licence is "revocable (as stated in Section 2.1)". Rights terminate automatically if you bypass or disable a safety guardrail without a substantially similar guardrail, or if you sue NVIDIA over copyright/patent infringement. NVIDIA may update the agreement for legal/regulatory reasons; you must comply or stop using/distributing [6]. Use must follow NVIDIA's Trustworthy AI terms [1][6].
- **Lineage:** Pretrained as a 12B model (`nvidia/NVIDIA-Nemotron-Nano-12B-v2-Base`) on 20T tokens, aligned, then compressed and distilled to 9B with the Minitron strategy [7][15].
- **Related repos:** `nvidia/NVIDIA-Nemotron-Nano-9B-v2-Base`, `nvidia/NVIDIA-Nemotron-Nano-12B-v2-Base`, `unsloth/NVIDIA-Nemotron-Nano-9B-v2` (Unsloth copy with chat-template fixes) [1][9]. NVIDIA later derived `nvidia/NVIDIA-Nemotron-3-Nano-4B-BF16` from this model [4].

## 2. Architecture
| Item | Value | Source |
|---|---|---|
| Params total / active | **~8.89B total, dense** (17.78 GB BF16 safetensors ÷ 2 bytes; card says "9B params") | [1][5] |
| Architecture | Nemotron-H hybrid: Mamba-2 + Transformer | [1][2] |
| Layers | **56**: 27 Mamba-2, 4 attention, 25 MLP-only (pattern `M-M-M-MM-M-M-M*-M-M-M*-M-M-M-M*-M-M-M-M*-M-MM-M-M-M-M-M-`, where `M`=Mamba, `*`=attention, `-`=MLP) | [2][4] |
| Hidden / intermediate | 4480 / 15680; MLP activation `relu2` | [2] |
| Attention | GQA: 40 query heads, **8 KV heads**, head_dim 128; no sliding window; no RoPE fields in `config.json` | [2] |
| Mamba-2 | 128 heads, head_dim 80, state dim 128, 8 groups, conv kernel 4, chunk 128 | [2] |
| MoE / MTP | None / None | [2] |
| Context | **131,072 tokens (128k)** config max; card says context up to 128K | [1][2] |
| Vocab / tokenizer | 131,072; HF `tokenizer.json` (17 MB), `PreTrainedTokenizer`, `model_max_length` 131072; BOS `<s>`, EOS `<SPECIAL_12>` (id 12) | [2][3][4] |
| Embeddings | Untied (`tie_word_embeddings: false`) | [2] |
| Training data | ~20T tokens; cutoff September 2024; card overview lists 6 languages (EN, DE, ES, FR, IT, JA); Input section lists 10 | [1][7] |

## 3. Benchmarks (with links)
All scores are **vendor self-reported** with NeMo-Skills, reasoning-on mode except RULER (reasoning-off) [1].

| Category | Benchmark | Score | Source |
|---|---|---|---|
| Reasoning | AIME25 | 72.1% (Qwen3-8B: 69.3%) | [1] |
| Reasoning / math | MATH500 | 97.8% | [1] |
| Reasoning / science | GPQA | 64.0% | [1] |
| Coding | LiveCodeBench (LCB) | 71.1% | [1] |
| Tool calling | BFCL v3 | 66.9% | [1] |
| Instruction following | IFEval (Instruction Strict) | 90.3% | [1] |
| Hard reasoning | HLE | 6.5% | [1] |
| Long context | RULER (128K) | 78.9% | [1] |
| Agentic (SWE-bench, Tau-bench) | — | Not published on card | [1] |
| General knowledge (MMLU-Pro) | — | Not published on card | [1] |

## 4. Download size
- **BF16:** **17.78 GB** (4 safetensors shards: 4.925 + 4.938 + 4.872 + 3.043 GB) [5].
- **Q4_K_M GGUF:** **6.53 GB** (6,525,629,280 bytes), `bartowski/nvidia_NVIDIA-Nemotron-Nano-9B-v2-GGUF` [8].
- **Other quants (same repo):** IQ4_XS 5.27 GB; Q3_K_M 5.38 GB; Q4_K_S 6.21 GB; Q5_K_M 7.07 GB; Q6_K 9.14 GB; Q8_0 9.46 GB; BF16 GGUF 17.79 GB [8].
- **Who publishes GGUF:** No official NVIDIA GGUF repo was found (HF search `author=nvidia` for `Nemotron-Nano-9B-v2-GGUF` returned empty). Third parties publish GGUFs: bartowski, QuantFactory, second-state, DevQuasar, MaziyarPanahi and others [8]. Unsloth hosts a safetensors copy with chat-template fixes [9].

## 5. KV cache and VRAM math
**Formula (FP16 KV, full attention):** bytes per token per layer = 2 (K and V) × n_kv_heads × head_dim × 2 bytes = 4 × 8 × 128 = 4,096 bytes. With **4 attention layers**: 4 × 4,096 = **16,384 bytes/token = 16 KiB/token**.

**Mamba-2 state (fixed per sequence, does not grow with context):** per layer = 128 heads × 80 head_dim × 128 state = 1,310,720 elements. FP16 = 2.62 MB/layer; FP32 = 5.24 MB/layer. × 27 Mamba layers = **70.8 MB FP16 / 141.6 MB FP32 per sequence**. Conv state adds ~2.2 MB FP16 (~4.4 MB FP32). NVIDIA's vLLM instructions require `--mamba_ssm_cache_dtype float32` for accuracy [1], so this report uses **~146 MB FP32 state per sequence** as the conservative case. (llama.cpp state dtype was not verified here.)

| Context | KV cache (FP16, 4 attn layers) | Mamba state (FP32) | Q4_K_M weights | Total VRAM incl. 0.5–1.0 GB overhead |
|---|---|---|---|---|
| 4k | 64 MiB = 0.067 GB | 0.146 GB | 6.53 GB | **7.24–7.74 GB → fits** |
| 32k | 512 MiB = 0.537 GB | 0.146 GB | 6.53 GB | **7.71–8.21 GB → fits** |
| 128k | 2 GiB = 2.147 GB | 0.146 GB | 6.53 GB | **9.32–9.82 GB → fits (tight)** |
| 256k | N/A (max 128k; would be 4 GiB) | 0.146 GB | 6.53 GB | Not native; would be ~11.97 GB → over 11 GB usable |

Usable VRAM assumed **11.0 GB** (12 GB card minus ~1 GB for Windows/display). At 128k, KV quantization (Q8/FP8) would roughly halve the KV part and add headroom.

## 6. Speed estimates on the RTX 3060 12 GB (all **Estimate** unless marked measured)
Inputs: RTX 3060 12 GB = 360 GB/s memory bandwidth, ~51 TFLOPS FP16 tensor peak (brief). Effective bandwidth = 360 × 0.65–0.80 = **234–288 GB/s**. Effective compute = 51 × 0.20–0.35 = **10.2–17.85 TFLOPS**.

**Decode formula:** `tok/s ≈ (360 GB/s × 0.65–0.80) ÷ bytes read per token`.
Bytes read per token = Q4_K_M weights 6.53 GB + FP32 Mamba state 0.146 GB + KV cache at that context.

| Context | Bytes read/token | Decode estimate (Q4_K_M) |
|---|---|---|
| 4k | 6.53 + 0.146 + 0.067 = 6.74 GB | 234/6.74 = 34.7 → 288/6.74 = 42.7 → **35–43 tok/s** |
| 32k | 6.53 + 0.146 + 0.537 = 7.21 GB | **32–40 tok/s** |
| 128k | 6.53 + 0.146 + 2.147 = 8.82 GB | **27–33 tok/s** |

- With **IQ4_XS (5.27 GB)** at 4k: bytes/token = 5.48 GB → **43–53 tok/s**.
- **Measured community data point:** a Reddit r/LocalLLM RTX 3060 12 GB llama.cpp test (Nov 2026) reports **Nemotron Nano 9B at 48 tok/s** with 256K context loaded (quant not stated; approximate) [12]. Estimator sites give ~38–39 tok/s at Q4_K_M [13][14]. Treat 48 tok/s as one community measurement, not a lab result.

**Prompt read formula:** `tok/s ≈ (effective TFLOPS × 1e12) ÷ (2 × active_params)`. Active params = 8.89B → 2 × 8.89e9 = 17.78 GFLOPs/token.
- Short context: 10.2e12 / 17.78e9 = 574 → 17.85e12 / 17.78e9 = 1,004 → **est. 575–1,000 tok/s**.
- 32k prompt: linear 582 TFLOPs + attention 4 layers × 4 × n² × d_model ≈ 77 TFLOPs → 20.1 GFLOPs/token → **est. 510–890 tok/s**.
- 128k prompt: linear 2,330 TFLOPs + attention ≈ 1,232 TFLOPs → 27.2 GFLOPs/token → **est. 375–655 tok/s**.

All speed numbers are estimates from bandwidth/compute math, not measurements on this PC.

## 7. What Bubba can edit (and how easy)
| Edit | Possible? | Ease | Reason |
|---|---|---|---|
| Weights (fine-tune, merge, quantize) | Yes | **Easy** | LoRA/QLoRA, merge and GGUF quant are standard; Unsloth hosts the model [9] |
| Experts | N/A | — | Dense model, no MoE experts; pruning MLP neurons is Hard and needs healing |
| Layers | Possible with distillation | **Hard** | Depth pruning needs retraining/distillation; NVIDIA's own 9B→4B compression used a router plus 213B tokens of distillation [4] |
| Attention | Not practical | **Hard** | Only 4 attention layers; the Mamba/attention pattern is baked into weights |
| KV cache layout | Yes | **Easy–Medium** | 8 KV heads; quantize KV (Q8/FP8) or change cache dtype in llama.cpp; changing head count needs retraining |
| Tokenizer | Add tokens possible | **Medium–Hard** | Vocab 131,072; adding tokens needs embedding resize + fine-tune; replacing tokenizer needs full retrain |
| Embeddings | Yes | **Medium** | Untied embeddings; resize/swap and fine-tune |
| Context extension | Possible | **Easy–Medium** | Config has no RoPE fields; extending past 128k needs long-context fine-tuning and is unverified for this model |
| Architecture changes | Not practical | **Very hard** | Hybrid Mamba-2/attention layout needs kernel and retraining work |
| Full retraining | No on this card | **Very hard** | BF16 weights alone are 17.78 GB > 12 GB; full training needs far more VRAM |
| Partial retraining (LoRA/QLoRA) | Yes | **Medium** | QLoRA fits 12 GB (see section 10) |

## 8. What it already has
- **MoE:** No — dense.
- **Hybrid attention:** **Yes** — Mamba-2 layers + 4 GQA attention layers (Nemotron-H) [1][2].
- **MTP:** No (no MTP fields in config).
- **Reasoning mode:** **Yes** — `/think` and `/no_think` in system or user messages; defaults to reasoning on; runtime thinking-budget control (vLLM example `max_thinking_budget`) [1].
- **Tool calling:** **Yes** — BFCL v3 66.9; template uses `<AVAILABLE_TOOLS>`, `<TOOLCALL>[...]</TOOLCALL>`, `<TOOL_RESPONSE>`; vLLM parser `nemotron_json` [1].
- **Vision / audio:** No — text only [1].
- **Long context:** **Yes** — 128k (RULER 128K 78.9) [1].
- **Chat template:** **Yes** — custom Jinja template with `<SPECIAL_10>System`, `<SPECIAL_11>Assistant`, `<SPECIAL_12>` EOS and `<think>` tags [1][3]. Unsloth notes `--jinja` for llama.cpp [9].
- **Base model:** Yes — `nvidia/NVIDIA-Nemotron-Nano-9B-v2-Base` [15].

## 9. What cannot be added / limits
- **Architecture limits:** Only 4 attention layers; most sequence mixing is Mamba-2. Mamba state cache should be FP32 for accuracy in vLLM [1]. llama.cpp supports the `nemotron_h` architecture (GGUF repos exist; Unsloth gives llama.cpp commands for the family) [8][10], but this was not run here.
- **Context training limit:** 128k (config max 131,072). 256k is not native [1][2].
- **Skills never trained:** no vision or audio; no native MTP; no published SWE-bench/Tau-bench agentic scores; supported languages are limited (card overview lists 6; input section lists 10) [1].
- **Licence limits:** Notice file + licence copy required; no NVIDIA trademark use; guardrail clause; revocable clause [6].
- **Tooling gaps:** No official NVIDIA GGUF for this model; third-party GGUFs only [8]. Unsloth has a model page and says it supports fine-tuning all Nemotron models, but a dedicated 9B v2 fine-tune guide was not found [9][10]. llama.cpp behavior with long context and Mamba state dtype is unverified without running.

## 10. Fine-tune support on the card (Unsloth / QLoRA / LoRA)
- **Unsloth:** Hosts `unsloth/NVIDIA-Nemotron-Nano-9B-v2` with chat-template fixes [9]. Unsloth's Nemotron 3 guide says "Unsloth now supports fine-tuning of all Nemotron models, including Nemotron 3 Super and Nano" [10]. A dedicated 9B v2 fine-tune guide was not found.
- **Unsloth VRAM table (minimums):** 9B QLoRA (4-bit) **6.5 GB**; 9B LoRA (16-bit) **24 GB** [11].
- **QLoRA estimate on this card:** 4-bit weights ≈ 6.5 GB + LoRA adapter/optimizer ≈ 0.1–0.5 GB + activations ≈ 1–2 GB at 2k–4k sequence length, batch 1–2 + CUDA overhead ≈ 0.5–1 GB → **est. 8.1–10.0 GB**. Fits 11 GB usable, tight at longer sequences. **Estimate**, based on the Unsloth 6.5 GB minimum plus overhead.
- **16-bit LoRA:** Unsloth minimum **24 GB** → does **not** fit 12 GB [11].
- **Full BF16 fine-tune:** weights 17.78 GB + gradients 17.78 GB + Adam states ~35.6 GB → **>70 GB** → not feasible on this card (**Estimate** from param count).

## 11. Fit with Bubba (Ultra Hybrid target)
| Speciality | Score | Why |
|---|---|---|
| Memory | **Partial** | 128k context and RAG-friendly; no memory-specific benchmark published |
| Coding | **Partial** | LiveCodeBench 71.1 (vendor); no SWE-bench or agentic coding scores published |
| Agentic workflow | **Partial** | Tool calling BFCL v3 66.9; no Tau-bench/SWE-bench on card |
| Sub-agents | **Partial** | Small footprint (6.5 GB) and decent speed; good worker model, not top-tier reasoning |
| Reasoning | **Yes** | AIME25 72.1, MATH500 97.8, GPQA 64.0; thinking toggle + budget control |
| Tool usage | **Yes** | BFCL v3 66.9; native tool template and parser |

**Sidecar fit:**
- **Memory system:** Can host 128k context; not 256k natively.
- **J-Space (scratch/reasoning space):** Good fit — `/think`, `/no_think` and a runtime thinking budget map directly to a scratch space.
- **Graph RAG:** Good — 128k context, 6.5 GB weights leave room for KV and other tools.
- **256k context:** Not native (max 128k). Even if extended, Q4_K_M 6.53 + 4 GiB KV 4.29 + state 0.15 + 1.0 overhead ≈ 11.97 GB > 11 GB usable → would not fit at Q4_K_M; IQ4_XS would be ~10.7 GB (very tight).
- **Role:** **Main model or reasoning/tool sidecar** at 128k. Speed at Q4_K_M (est. 35–43 tok/s) misses the 50 tok/s minimum; IQ4_XS (est. 43–53) or a community-measured 48 tok/s is borderline.

## 12. Sources
1. https://huggingface.co/nvidia/NVIDIA-Nemotron-Nano-9B-v2
2. https://huggingface.co/nvidia/NVIDIA-Nemotron-Nano-9B-v2/raw/main/config.json
3. https://huggingface.co/nvidia/NVIDIA-Nemotron-Nano-9B-v2/raw/main/tokenizer_config.json
4. https://huggingface.co/nvidia/NVIDIA-Nemotron-Nano-9B-v2/raw/main/special_tokens_map.json
5. https://huggingface.co/api/models/nvidia/NVIDIA-Nemotron-Nano-9B-v2/tree/main
6. https://www.nvidia.com/en-us/agreements/enterprise-software/nvidia-open-model-license/
7. https://arxiv.org/abs/2508.14444
8. https://huggingface.co/api/models/bartowski/nvidia_NVIDIA-Nemotron-Nano-9B-v2-GGUF/tree/main
9. https://huggingface.co/unsloth/NVIDIA-Nemotron-Nano-9B-v2
10. https://unsloth.ai/docs/models/nemotron-3.md
11. https://unsloth.ai/docs/get-started/fine-tuning-for-beginners/unsloth-requirements.md
12. https://www.reddit.com/r/LocalLLM/comments/1xohj0g/rtx_3060_12gb_testing
13. https://willitrunai.com/can-run/nemotron-nano-9b-v2-on-rtx-3060-12gb
14. https://localmodel.run/can-i-run/nemotron-nano-9b/nvidia-rtx-3060-12gb
15. https://research.nvidia.com/labs/adlr/NVIDIA-Nemotron-Nano-2/
16. https://huggingface.co/nvidia/NVIDIA-Nemotron-Nano-9B-v2-Base (linked from card; not read)

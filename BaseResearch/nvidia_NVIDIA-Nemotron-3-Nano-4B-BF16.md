# NVIDIA-Nemotron-3-Nano-4B-BF16 — Batch 5 research report

**Quick verdict for the RTX 3060 12 GB:** **Fits fully and is the best fit of the Nemotron batch.** Q4_K_M is 2.84 GB; total VRAM is est. 3.5–4.0 GB at 4k and 7.7–8.2 GB at 256k. Speed is **est. 78–96 tok/s** at 4k Q4_K_M (well above the 50 tok/s minimum). Strong instruction following and tool use for 4B, with a reasoning toggle. Licence allows commercial use, rename and redistribution with a Notice file and licence copy.

## 1. Identity and licence
- **Exact HF repo id:** `nvidia/NVIDIA-Nemotron-3-Nano-4B-BF16`
- **Author:** NVIDIA Corporation
- **Release date:** 16 March 2026 on the model card ("Release Date: 3/16/2026"); NVIDIA blog published 17 March 2026 [1][4]
- **Licence:** NVIDIA Nemotron Open Model License (`nvidia-nemotron-open-model-license`), last modified 15 December 2025 [1][8]
- **Licence link:** https://www.nvidia.com/en-us/agreements/enterprise-software/nvidia-nemotron-open-model-license/
- **Rename allowed?** Yes, as a Derivative Work. The licence grants rights to "reproduce, prepare Derivative Works of, publicly display, publicly perform, sublicense, and distribute the Work and such Derivative Works" and lets you add your own copyright statement and additional/different licence terms for your modifications or Derivative Works as a whole [8]. NVIDIA trade names/trademarks are not licensed except for reasonable use describing origin and reproducing the NOTICE file [8].
- **Redistribute allowed?** Yes, original, modified and quantized, if you: (a) give recipients a copy of the licence; (b) keep copyright, patent, trademark and attribution notices in source form; (c) if the Work includes a NOTICE file, include a readable copy with: "Licensed by NVIDIA Corporation under the NVIDIA Nemotron Model License." [8]
- **Commercial use allowed?** Yes. "Works are commercially usable"; NVIDIA claims no ownership of outputs [8].
- **Other limits to know:** The grant is "perpetual, worldwide, non-exclusive, no-charge, royalty-free, **irrevocable**" [8]. The licence text read does **not** contain the guardrail-termination clause found in the older NVIDIA Open Model License. Use must still follow NVIDIA's Trustworthy AI terms [1].
- **Lineage:** Compressed from `nvidia/NVIDIA-Nemotron-Nano-9B-v2` using the Nemotron Elastic framework (router-guided structured pruning + two-stage distillation) [1][4]. HF model tree lists `nvidia/NVIDIA-Nemotron-Nano-12B-v2-Base` as base [1].
- **Related repos:** `nvidia/NVIDIA-Nemotron-3-Nano-4B-FP8`, `nvidia/NVIDIA-Nemotron-3-Nano-4B-GGUF` (official Q4_K_M), `unsloth/NVIDIA-Nemotron-3-Nano-4B-GGUF` [4][5][10].

## 2. Architecture
| Item | Value | Source |
|---|---|---|
| Params total / active | **3.97B total, dense** (card: 3.97 × 10^9; BF16 file 7.947 GB ÷ 2 = 3.97B) | [1][3] |
| Architecture | Nemotron-H hybrid: Mamba-2 + Transformer | [1][2] |
| Layers | **42**: 21 Mamba-2, 4 attention, 17 MLP-only (blog table; pattern `M-M-M-MM-M-M*-M-M*-M-M-M*-M-M-MM*-MMM-M-M-`, `M`=Mamba, `*`=attention, `-`=MLP) | [2][4] |
| Hidden / intermediate | 3136 / 12544; MLP activation `relu2` | [2] |
| Attention | GQA: 40 query heads, **8 KV heads**, head_dim 128; no sliding window; no RoPE fields in `config.json` | [2] |
| Mamba-2 | 96 heads, head_dim 80, state dim 128, 8 groups, conv kernel 4, chunk 256 | [2] |
| MoE / MTP | None / None (config has no expert or MTP fields) | [2] |
| Context | **262,144 tokens (262K)** config max and card limit | [1][2] |
| Vocab / tokenizer | 131,072; `PreTrainedTokenizerFast`, `model_max_length` 262144; BOS `<s>`, EOS `<|im_end|>` (id 2) | [2][3] |
| Embeddings | Untied (`tie_word_embeddings: false`) | [2] |
| Positional encoding | NoPE — Unsloth: "the model was trained with NoPE ... doesn't use explicit positional embeddings, so YaRN isn't needed" | [10] |
| Training | Pruned from 9B v2; stage 1: 8K context, 63B tokens; stage 2: 49K context, 150B tokens; then SFT and 3-stage RL (instruction following, tool calling); data cutoff September 2024; card says supported language: English | [1][4] |

Note: Unsloth's guide calls the 4B a "hybrid MoE model" [10], but the config has no expert fields and NVIDIA's blog lists 42 layers (21 Mamba, 4 attention, 17 MLP) [2][4]. This report treats it as **dense**.

## 3. Benchmarks (with links)
All scores are **vendor self-reported** with NeMo-Skills and Orak [1]. Reasoning-off and reasoning-on are separate modes.

| Category | Benchmark | Reasoning-off | Reasoning-on | Source |
|---|---|---|---|---|
| Tool calling | BFCL v3 | 61.1 | 61.1 | [1] |
| Agentic (tool use) | Tau2-Airline | 28.0 | 33.3 | [1] |
| Agentic (tool use) | Tau2-Retail | 34.8 | 39.8 | [1] |
| Agentic (tool use) | Tau2-Telecom | 24.9 | 33.0 | [1] |
| Agentic (games) | Orak | 22.9 | — | [1] |
| Instruction following | IFBench-Prompt | 43.2 | — | [1] |
| Instruction following | IFBench-Instruction | 44.2 | — | [1] |
| Instruction following | IFEval-Prompt | 82.8 | 87.9 | [1] |
| Instruction following | IFEval-Instruction | 88.0 | 92.0 | [1] |
| Hallucination | HaluEval | 62.2 | — | [1] |
| Long context | RULER (128k) | 91.1 | — | [1] |
| Chat quality | EQ-Bench3 | 63.2 | — | [1] |
| Reasoning / math | AIME25 | — | 78.5 | [1] |
| Reasoning / math | MATH500 | — | 95.4 | [1] |
| Reasoning / science | GPQA | — | 53.2 | [1] |
| Coding | LiveCodeBench (LCB) | — | 51.8 | [1] |
| Coding (SWE-bench) | — | — | Not published | [1] |

**Q4_K_M GGUF card (reasoning-off):** IFBench-Prompt 46.9; IFBench-Instruction 49.6; Orak 19.8; IFEval-Prompt 81.5; IFEval-Instruction 83.9; HaluEval 62.4; RULER (128k) 91.2 [5]. NVIDIA says Q4_K_M achieved "100% median accuracy recovery" vs BF16 across target benchmarks [4][5].

## 4. Download size
- **BF16:** **7.95 GB** (single `model.safetensors`, 7,947,142,640 bytes) [3].
- **Q4_K_M GGUF:** **2.84 GB** (2,837,072,864 bytes), official `nvidia/NVIDIA-Nemotron-3-Nano-4B-GGUF` [5][6].
- **Other formats:** official `nvidia/NVIDIA-Nemotron-3-Nano-4B-FP8` exists [4]; Unsloth GGUF repo `unsloth/NVIDIA-Nemotron-3-Nano-4B-GGUF` offers Q8_0 and other quants (Unsloth: 4-bit needs ~3 GB RAM, 8-bit needs ~5 GB) [10].
- **Who publishes GGUF:** NVIDIA publishes the official Q4_K_M GGUF; Unsloth also publishes GGUFs [4][5][10].

## 5. KV cache and VRAM math
**Formula (FP16 KV, full attention):** bytes per token per layer = 2 × n_kv_heads × head_dim × 2 bytes = 4 × 8 × 128 = 4,096 bytes. With **4 attention layers**: 4 × 4,096 = **16,384 bytes/token = 16 KiB/token**.

**Mamba-2 state (fixed per sequence):** per layer = 96 heads × 80 head_dim × 128 state = 983,040 elements. FP16 = 1.97 MB/layer; FP32 = 3.93 MB/layer. × 21 Mamba layers = **41.3 MB FP16 / 82.6 MB FP32 per sequence**. Conv state adds ~1.3 MB FP16 (~2.6 MB FP32). This report uses **~85 MB FP32 state per sequence** (NVIDIA's vLLM command uses `--mamba_ssm_cache_dtype float32` [1]). llama.cpp state dtype was not verified here.

| Context | KV cache (FP16, 4 attn layers) | Mamba state (FP32) | Q4_K_M weights | Total VRAM incl. 0.5–1.0 GB overhead |
|---|---|---|---|---|
| 4k | 64 MiB = 0.067 GB | 0.085 GB | 2.84 GB | **3.49–3.99 GB → fits** |
| 32k | 512 MiB = 0.537 GB | 0.085 GB | 2.84 GB | **3.96–4.46 GB → fits** |
| 128k | 2 GiB = 2.147 GB | 0.085 GB | 2.84 GB | **5.57–6.07 GB → fits** |
| 256k | 4 GiB = 4.295 GB | 0.085 GB | 2.84 GB | **7.72–8.22 GB → fits** |

Usable VRAM assumed **11.0 GB** (12 GB card minus ~1 GB for Windows/display). **256k context fits on the card at Q4_K_M** with FP16 KV. With Q8_0 weights (~5 GB per Unsloth [10]) plus 4.3 GB KV at 256k plus overhead, total is ~10.3–10.8 GB — very tight.

## 6. Speed estimates on the RTX 3060 12 GB (all **Estimate** unless marked measured)
Inputs: RTX 3060 12 GB = 360 GB/s memory bandwidth, ~51 TFLOPS FP16 tensor peak (brief). Effective bandwidth = 360 × 0.65–0.80 = **234–288 GB/s**. Effective compute = 51 × 0.20–0.35 = **10.2–17.85 TFLOPS**.

**Decode formula:** `tok/s ≈ (360 GB/s × 0.65–0.80) ÷ bytes read per token`.
Bytes read per token = Q4_K_M weights 2.84 GB + FP32 Mamba state 0.085 GB + KV cache at that context.

| Context | Bytes read/token | Decode estimate (Q4_K_M) |
|---|---|---|
| 4k | 2.84 + 0.085 + 0.067 = 2.99 GB | 234/2.99 = 78.3 → 288/2.99 = 96.3 → **78–96 tok/s** |
| 32k | 2.84 + 0.085 + 0.537 = 3.46 GB | **68–83 tok/s** |
| 128k | 2.84 + 0.085 + 2.147 = 5.07 GB | **46–57 tok/s** |
| 256k | 2.84 + 0.085 + 4.295 = 7.22 GB | **32–40 tok/s** |

- Cross-checks: localmodel.run estimates ~89 tok/s at 4k Q4_K_M on RTX 3060 12 GB [12]; aipc-navi estimates ~67 tok/s at Q8_0 [13]. These are estimator sites, not lab measurements.
- NVIDIA's own edge data point: on Jetson Orin Nano 8 GB, Q4_K_M with llama.cpp delivers 18 tok/s (up to 2× Nemotron Nano 9B v2) [4]. Not an RTX 3060 number.

**Prompt read formula:** `tok/s ≈ (effective TFLOPS × 1e12) ÷ (2 × active_params)`. Active params = 3.97B → 2 × 3.97e9 = 7.94 GFLOPs/token.
- Short context: 10.2e12 / 7.94e9 = 1,285 → 17.85e12 / 7.94e9 = 2,248 → **est. 1,285–2,250 tok/s** (small-model launch overhead may cap this lower).
- 32k prompt: linear 260 TFLOPs + attention 4 layers × 4 × n² × d_model ≈ 54 TFLOPs → 9.59 GFLOPs/token → **est. 1,060–1,860 tok/s**.
- 128k prompt: linear 1,042 TFLOPs + attention ≈ 862 TFLOPs → 14.5 GFLOPs/token → **est. 700–1,230 tok/s**.
- 256k prompt: linear 2,083 TFLOPs + attention ≈ 3,448 TFLOPs → 21.1 GFLOPs/token → **est. 485–845 tok/s**.

All speed numbers are estimates from bandwidth/compute math, not measurements on this PC.

## 7. What Bubba can edit (and how easy)
| Edit | Possible? | Ease | Reason |
|---|---|---|---|
| Weights (fine-tune, merge, quantize) | Yes | **Easy** | QLoRA/LoRA, merge and GGUF quant are standard; Unsloth supports it [10] |
| Experts | N/A | — | Dense model, no MoE experts; pruning MLP neurons is Hard and needs healing |
| Layers | Possible with distillation | **Hard** | Depth pruning needs retraining; NVIDIA's 9B→4B compression used a router plus 213B tokens of distillation [4] |
| Attention | Not practical | **Hard** | Only 4 attention layers; pattern is baked into weights |
| KV cache layout | Yes | **Easy–Medium** | 8 KV heads; quantize KV (Q8/FP8) or change cache dtype; changing head count needs retraining |
| Tokenizer | Add tokens possible | **Medium–Hard** | Vocab 131,072; adding tokens needs embedding resize + fine-tune; replacing tokenizer needs full retrain |
| Embeddings | Yes | **Medium** | Untied embeddings; resize/swap and fine-tune |
| Context extension | Yes | **Easy–Medium** | NoPE: Unsloth says only change `max_position_embeddings`; card supports 262K; 1M is claimed by Unsloth but unverified on this card [10] |
| Architecture changes | Not practical | **Very hard** | Hybrid Mamba-2/attention layout needs kernel and retraining work |
| Full retraining | No on this card | **Very hard** | BF16 weights 7.95 GB + gradients + optimizer > 24 GB |
| Partial retraining (LoRA/QLoRA) | Yes | **Easy–Medium** | QLoRA fits comfortably; Unsloth says the 4B fits a free Colab GPU [10] |

## 8. What it already has
- **MoE:** No — dense (despite Unsloth's "hybrid MoE" wording; config has no expert fields) [2][10].
- **Hybrid attention:** **Yes** — Mamba-2 layers + 4 GQA attention layers [1][2].
- **MTP:** No.
- **Reasoning mode:** **Yes** — `enable_thinking` flag in `apply_chat_template` (default True); `<think>` token ID 12, `</think>` token ID 13; reasoning-off mode is supported [1][10].
- **Tool calling:** **Yes** — BFCL v3 61.1, Tau2 scores, RL trained for multi-turn tool calling; vLLM tool parser `qwen3_coder`; template includes tools section [1].
- **Vision / audio:** No — text only [1].
- **Long context:** **Yes** — 262K per card; RULER 128k 91.1 (reasoning-off) [1]. Unsloth says context can be raised to 1M by changing `max_position_embeddings`, but warns 1M may OOM [10].
- **Chat template:** **Yes** — ChatML-style `<|im_start|>role ... <|im_end|>` with `<think>` tags; Unsloth notes `--jinja` for llama.cpp [1][3][10].
- **Base model:** No separate Base repo found in the card links; BF16, FP8 and GGUF repos exist [4][5].

## 9. What cannot be added / limits
- **Architecture limits:** Only 4 attention layers; Mamba state cache should be FP32 in vLLM [1]. llama.cpp supports `nemotron_h` (official GGUF + Unsloth llama.cpp commands) [5][10], but this was not run here.
- **Context training limit:** Card says up to 262K; blog says long-context distillation stage used 49K sequences [1][4]. The 1M claim comes from Unsloth, not NVIDIA's card [10]; treat 262K as the verified limit.
- **Skills never trained:** no vision or audio; English only per card; no MTP; no SWE-bench or agentic coding scores published [1].
- **Licence limits:** licence copy + notices + Notice file required; no NVIDIA trademark use; irrevocable grant [8].
- **Tooling gaps:** Unsloth's page calls it "hybrid MoE" and gives a general warning that 4-bit QLoRA for MoE models is not recommended (BitsandBytes limitation) [10][11]. The 4B config is dense, so that warning should not apply, but Unsloth does not publish a peak VRAM figure for 4B fine-tuning [11]. llama.cpp long-context behavior is unverified without running.

## 10. Fine-tune support on the card (Unsloth / QLoRA / LoRA)
- **Unsloth:** Day-zero support; Unsloth's Nemotron 3 guide covers running and fine-tuning the 4B and 30B-A3B, and says "Unsloth now supports fine-tuning of all Nemotron models" [10]. Unsloth says "The 4B model fits on a free Colab GPU" [10].
- **Unsloth VRAM table (minimums):** 3B QLoRA 3.5 GB; 3B 16-bit LoRA 8 GB; 7B QLoRA 5 GB; 7B 16-bit LoRA 19 GB [11]. 4B is not listed; use the 3B row as a lower bound.
- **QLoRA estimate on this card:** 4-bit weights ≈ 2.84 GB + LoRA adapter/optimizer ≈ 0.1–0.3 GB + activations ≈ 1–2 GB at 2k–4k sequence length, batch 1–2 + CUDA overhead ≈ 0.5–1 GB → **est. 4.4–6.1 GB**. Fits 11 GB comfortably. **Estimate**, not a measured number.
- **16-bit LoRA estimate:** BF16 weights 7.95 GB + activations/overhead ≈ 2–4 GB → **est. 10–12 GB**, tight on a 12 GB card; Unsloth's 3B 16-bit LoRA minimum is 8 GB [11]. Not confirmed for 4B.
- **Full BF16 fine-tune:** weights 7.95 GB + gradients 7.95 GB + Adam states ~15.9 GB → **~32 GB+** → not feasible on this card (**Estimate** from param count).
- **Unsloth MoE note:** for MoE models Unsloth disables router fine-tuning by default and suggests 75% reasoning / 25% non-reasoning data to keep reasoning ability [10]. This model is dense, so router advice does not apply.

## 11. Fit with Bubba (Ultra Hybrid target)
| Speciality | Score | Why |
|---|---|---|
| Memory | **Partial** | 262K context and RULER 128k 91.1; no memory-specific benchmark |
| Coding | **Partial** | LiveCodeBench 51.8 (reasoning-on); no SWE-bench published |
| Agentic workflow | **Partial** | Tau2 33–40 (reasoning-on), Orak 22.9; small model |
| Sub-agents | **Yes** | Very fast (est. 78–96 tok/s at 4k Q4_K_M), tiny footprint (2.84 GB), leaves ~7 GB VRAM free |
| Reasoning | **Yes** | AIME25 78.5, MATH500 95.4, GPQA 53.2 (reasoning-on) for a 4B model |
| Tool usage | **Yes** | BFCL v3 61.1, Tau2 scores, RL-trained multi-turn tool calling |

**Sidecar fit:**
- **Memory system:** Good — 262K context fits on the card.
- **J-Space (scratch/reasoning space):** Good — `enable_thinking` toggle and `<think>` tokens; reasoning-off mode for fast turns.
- **Graph RAG:** Excellent — 262K context and only ~4–8 GB total VRAM leaves room for other tools.
- **256k context:** Native max is 262K, and Q4_K_M + 256k KV + state + overhead is est. 7.7–8.2 GB → **fits on the 12 GB card**.
- **Role:** **Best main-model candidate of the Nemotron batch for this card** and an excellent fast sub-agent/router/sidecar. Speed is well above 50 tok/s; quality is below larger models on hard reasoning and coding.

## 12. Sources
1. https://huggingface.co/nvidia/NVIDIA-Nemotron-3-Nano-4B-BF16
2. https://huggingface.co/nvidia/NVIDIA-Nemotron-3-Nano-4B-BF16/raw/main/config.json
3. https://huggingface.co/nvidia/NVIDIA-Nemotron-3-Nano-4B-BF16/raw/main/tokenizer_config.json
4. https://huggingface.co/blog/nvidia/nemotron-3-nano-4b
5. https://huggingface.co/nvidia/NVIDIA-Nemotron-3-Nano-4B-GGUF
6. https://huggingface.co/api/models/nvidia/NVIDIA-Nemotron-3-Nano-4B-GGUF/tree/main
7. https://huggingface.co/api/models/nvidia/NVIDIA-Nemotron-3-Nano-4B-BF16/tree/main
8. https://www.nvidia.com/en-us/agreements/enterprise-software/nvidia-nemotron-open-model-license/
9. https://arxiv.org/abs/2511.16664 (Nemotron Elastic; referenced in card/blog, not read)
10. https://unsloth.ai/docs/models/nemotron-3.md
11. https://unsloth.ai/docs/get-started/fine-tuning-for-beginners/unsloth-requirements.md
12. https://localmodel.run/can-i-run/nemotron-3-nano-4b/nvidia-rtx-3060-12gb
13. https://aipc-navi.com/gpu/rtx-3060-12gb
14. https://unsloth.ai/docs/models/nemotron-3.md?ask=What%20VRAM%20does%20QLoRA%20or%20LoRA%20fine-tuning%20of%20Nemotron%203%20Nano%204B%20and%2030B-A3B%20use%3F%20Does%20the%204B%20fit%20a%2012GB%20GPU%3F&goal=Write%20a%20research%20report%20for%20a%2012GB%20RTX%203060
15. https://huggingface.co/unsloth/NVIDIA-Nemotron-3-Nano-4B-GGUF (linked from Unsloth guide; not read directly)

# NVIDIA-Nemotron-3-Nano-30B-A3B-BF16 — Batch 5 research report

**Quick verdict for the RTX 3060 12 GB:** **Not for this card.** Q4_K_M GGUF is 24.57 GB; even the smallest quant (Q2_K_L) is 18.10 GB, all above 12 GB. It would need a 24–32 GB GPU for usable Q3/Q4, or heavy CPU offload (slow, not measured). Strong agentic/reasoning model with 1M context and MoE efficiency — worth revisiting if the GPU is upgraded. Licence allows commercial use, rename and redistribution with a Notice file and licence copy.

## 1. Identity and licence
- **Exact HF repo id:** `nvidia/NVIDIA-Nemotron-3-Nano-30B-A3B-BF16`
- **Author:** NVIDIA Corporation
- **Release date:** 15 December 2025 (model card: "Release Date: December 15, 2025") [1]
- **Licence:** NVIDIA Nemotron Open Model License (`nvidia-nemotron-open-model-license`), last modified 15 December 2025 [1][5]
- **Licence link:** https://www.nvidia.com/en-us/agreements/enterprise-software/nvidia-nemotron-open-model-license/
- **Rename allowed?** Yes, as a Derivative Work. The licence grants rights to "reproduce, prepare Derivative Works of, publicly display, publicly perform, sublicense, and distribute the Work and such Derivative Works" and lets you add your own copyright statement and additional/different licence terms for your modifications or Derivative Works as a whole [5]. NVIDIA trade names/trademarks are not licensed except for reasonable use describing origin and reproducing the NOTICE file [5].
- **Redistribute allowed?** Yes, original, modified and quantized, if you: (a) give recipients a copy of the licence; (b) keep copyright, patent, trademark and attribution notices in source form; (c) if the Work includes a NOTICE file, include a readable copy with: "Licensed by NVIDIA Corporation under the NVIDIA Nemotron Model License." [5]
- **Commercial use allowed?** Yes. "Works are commercially usable"; NVIDIA claims no ownership of outputs [5].
- **Other limits to know:** The grant is "perpetual, worldwide, non-exclusive, no-charge, royalty-free, **irrevocable**" [5]. The licence text read has no guardrail-termination clause. Use must follow NVIDIA's Trustworthy AI terms [1].
- **Lineage:** Trained from scratch by NVIDIA (Nemotron 3 family); not a derivative of 9B v2 [1].
- **Related repos:** `nvidia/NVIDIA-Nemotron-3-Nano-30B-A3B-Base-BF16`, `nvidia/NVIDIA-Nemotron-3-Nano-30B-A3B-FP8`, `nvidia/NVIDIA-Nemotron-3-Nano-30B-A3B-NVFP4` [11]. A separate multimodal model `nvidia/Nemotron-3-Nano-Omni-30B-A3B-Reasoning-BF16` exists (April 2026) [11]. Third-party GGUFs: `unsloth/Nemotron-3-Nano-30B-A3B-GGUF`, `ggml-org/NVIDIA-Nemotron-3-Nano-30B-A3B-GGUF`, `bartowski/nvidia_Nemotron-3-Nano-30B-A3B-GGUF`, `lmstudio-community/...` [10].

## 2. Architecture
| Item | Value | Source |
|---|---|---|
| Params total / active | **~31.6B total / ~3.5B active** (BF16 shards 63.16 GB ÷ 2 = 31.58B; card says "3.5B active parameters and 30B parameters in total"; Nemotron 3 page says 3.2B active, 3.6B with embeddings, 31.6B total) | [1][3][6] |
| Architecture | Hybrid Mamba-2 + Transformer **MoE** (Nemotron-H) | [1][2] |
| Layers | **52**: 23 Mamba-2, 23 MoE, 6 attention (pattern `MEMEM*EMEMEM*EMEMEM*EMEMEM*EMEMEM*EMEMEMEM*EMEMEMEME`, `M`=Mamba, `E`=MoE, `*`=attention) | [1][2] |
| Hidden / MoE size | hidden 2688; `moe_intermediate_size` 1856; shared expert intermediate 3712 | [2] |
| MoE layout | **128 routed experts + 1 shared expert; 6 experts active per token**; `routed_scaling_factor` 2.5; `norm_topk_prob` true; `n_group` 1, `topk_group` 1 | [1][2] |
| Attention | GQA: 32 query heads, **2 KV heads**, head_dim 128; no sliding window; `rope_theta` 10000, `partial_rotary_factor` 1.0 | [2] |
| Mamba-2 | 64 heads, head_dim 64, state dim 128, 8 groups, conv kernel 4, chunk 128; `mamba_ssm_cache_dtype` float32 | [2] |
| MTP | None (no MTP fields in config) | [2] |
| Context | Config max 262,144; **card supports up to 1M tokens** (default config 256k "due to higher VRAM requirements"; vLLM needs `VLLM_ALLOW_LONG_MAX_MODEL_LEN=1` for 1M) | [1][2] |
| Vocab / tokenizer | 131,072; `PreTrainedTokenizerFast`, `model_max_length` 262144; BOS `<s>`, EOS `<|im_end|>`; ChatML-style `<|im_start|>` template with `enable_thinking` flag | [1][3][13] |
| Embeddings | Untied (`tie_word_embeddings: false`) | [2] |
| Training | 25T tokens; pretraining cutoff 25 June 2025; post-training cutoff 28 November 2025; post-training primary languages EN, DE, ES, FR, IT, JA; 19 other languages and 43 programming languages in pretraining | [1] |

## 3. Benchmarks (with links)
All scores are **vendor self-reported** with NeMo Evaluator SDK / NeMo Skills [1].

| Category | Benchmark | Score | Source |
|---|---|---|---|
| General knowledge | MMLU-Pro | 78.3 | [1] |
| Reasoning / math | AIME25 (no tools) | 89.1 | [1] |
| Reasoning / math | AIME25 (with tools) | 99.2 | [1] |
| Reasoning / science | GPQA (no tools) | 73.0 | [1] |
| Reasoning / science | GPQA (with tools) | 75.0 | [1] |
| Coding | LiveCodeBench v6 (2025-08–2025-05) | 68.3 | [1] |
| Coding / science | SciCode (subtask) | 33.3 | [1] |
| Hard reasoning | HLE (no tools) | 10.6 | [1] |
| Hard reasoning | HLE (with tools) | 15.5 | [1] |
| Math proof | MiniF2F pass@1 / pass@32 | 50.0 / 79.9 | [1] |
| Agentic coding | Terminal Bench (hard subset) | 8.5 | [1] |
| Agentic coding | SWE-Bench (OpenHands) | 38.8 | [1] |
| Agentic tool use | TauBench V2 Airline / Retail / Telecom / Average | 48.0 / 56.9 / 42.2 / **49.0** | [1] |
| Tool calling | BFCL v4 | 53.8 | [1] |
| Instruction following | IFBench (prompt) | 71.5 | [1] |
| Instruction following | Scale AI Multi Challenge | 38.5 | [1] |
| Chat | Arena-Hard-V2 Average | 67.7 | [1] |
| Long context | AA-LCR | 35.9 | [1] |
| Long context | RULER-100 @256k / @512k / @1M | 92.9 / 91.3 / **86.3** | [1] |
| Multilingual | MMLU-ProX (avg) / WMT24++ (en→xx) | 59.5 / 86.2 | [1] |

Comparators on the card: Qwen3-30B-A3B-Thinking-2507 and GPT-OSS-20B [1].

## 4. Download size
- **BF16:** **63.16 GB** (13 safetensors shards: 12 × ~4.99 GB + 3.24 GB) [3].
- **Q4_K_M GGUF:** **24.57 GB** (24,574,373,664 bytes), `unsloth/Nemotron-3-Nano-30B-A3B-GGUF` [4].
- **Other quants (Unsloth repo):** UD-Q4_K_XL 22.83 GB; Q3_K_M 20.01 GB; Q2_K_L 18.10 GB; UD-IQ2_XXS 18.11 GB; Q5_K_M 26.15 GB; Q6_K 33.51 GB; Q8_0 33.59 GB [4].
- **Who publishes GGUF:** No official NVIDIA GGUF repo was found in the HF searches checked; Unsloth, ggml-org, bartowski, lmstudio-community and others publish GGUFs [10]. NVIDIA publishes FP8 and NVFP4 repos [11].

## 5. KV cache and VRAM math
**Formula (FP16 KV, full attention):** bytes per token per layer = 2 × n_kv_heads × head_dim × 2 bytes = 4 × 2 × 128 = 1,024 bytes. With **6 attention layers**: 6 × 1,024 = **6,144 bytes/token = 6 KiB/token**.

**Mamba-2 state (fixed per sequence):** per layer = 64 heads × 64 head_dim × 128 state = 524,288 elements. FP16 = 1.05 MB/layer; FP32 = 2.10 MB/layer. × 23 Mamba layers = **24.1 MB FP16 / 48.2 MB FP32 per sequence**. Conv state adds ~0.75 MB FP16 (~1.5 MB FP32). Config sets `mamba_ssm_cache_dtype: float32` [2], so use **~50 MB FP32 state per sequence**.

| Context | KV cache (FP16, 6 attn layers) | Mamba state (FP32) | Q4_K_M weights | Total VRAM incl. 0.5–1.0 GB overhead |
|---|---|---|---|---|
| 4k | 24 MiB = 0.025 GB | 0.050 GB | 24.57 GB | **25.15–25.65 GB → does not fit 12 GB** |
| 32k | 192 MiB = 0.201 GB | 0.050 GB | 24.57 GB | **25.33–25.83 GB → does not fit 12 GB** |
| 128k | 0.75 GiB = 0.805 GB | 0.050 GB | 24.57 GB | **25.93–26.43 GB → does not fit 12 GB** |
| 256k | 1.5 GiB = 1.611 GB | 0.050 GB | 24.57 GB | **26.74–27.24 GB → needs a 32 GB card** |
| 1M | 6 GiB = 6.442 GB | 0.050 GB | 24.57 GB | **31.57–32.07 GB → needs >32 GB** |

- **What would fit:** at 256k with **Q3_K_M (20.01 GB)**: 20.01 + 1.611 + 0.050 + 0.5–1.0 = **22.2–22.7 GB** → fits a 24 GB card. With **Q2_K_L (18.10 GB)** at 256k: **20.3–20.8 GB** → fits a 24 GB card. At 32k, Q4_K_M needs ~25.3–25.8 GB → a 32 GB card (e.g., RTX 5090) or a 24 GB card with Q3/Q2.
- **On the RTX 3060 12 GB:** partial offload only. With 32 GB system RAM, llama.cpp could keep ~10 GB of weights on the GPU and spill ~15 GB to RAM, but speed would be limited by CPU/RAM and is **not measured here**. Even the smallest quant (18.10 GB) exceeds 12 GB.

## 6. Speed estimates (all **Estimate**; on a larger card that holds the model)
Inputs: RTX 3060 12 GB = 360 GB/s memory bandwidth, ~51 TFLOPS FP16 tensor peak (brief). Effective bandwidth = 360 × 0.65–0.80 = **234–288 GB/s**. Effective compute = 51 × 0.20–0.35 = **10.2–17.85 TFLOPS**.

**Decode formula (MoE approximation):** `tok/s ≈ (360 GB/s × 0.65–0.80) ÷ active weight bytes per token`.
Active weight bytes ≈ Q4_K_M file 24.57 GB × (3.5B active / 31.6B total) = **2.72 GB per token** (approximation; the shared expert, attention, Mamba and embeddings are always active, so real bytes/token is somewhat higher).

| Context | Bytes read/token (approx.) | Decode estimate if fully on GPU (Q4_K_M) |
|---|---|---|
| 4k | 2.72 + 0.050 + 0.025 = 2.80 GB | 234/2.80 = 83.6 → 288/2.80 = 102.9 → **84–103 tok/s** |
| 32k | 2.72 + 0.050 + 0.201 = 2.97 GB | **79–97 tok/s** |
| 256k | 2.72 + 0.050 + 1.611 = 4.38 GB | **53–66 tok/s** |
| 1M | 2.72 + 0.050 + 6.442 = 9.21 GB | **25–31 tok/s** |

- **On the RTX 3060 12 GB with partial offload:** not estimated. It will be far slower than the numbers above because most weights sit in system RAM. Do not expect 50 tok/s.

**Prompt read formula:** `tok/s ≈ (effective TFLOPS × 1e12) ÷ (2 × active_params)`. Active params = 3.5B → 2 × 3.5e9 = 7.0 GFLOPs/token.
- Short context: 10.2e12 / 7.0e9 = 1,457 → 17.85e12 / 7.0e9 = 2,550 → **est. 1,460–2,550 tok/s** (optimistic; prompt batches activate more experts, so real prefill is lower).
- Long context: attention cost is small (6 layers, 2 KV heads), but prefill still scales with prompt length; not estimated separately.

All speed numbers are estimates from bandwidth/compute math, not measurements on this PC.

## 7. What Bubba can edit (and how easy)
| Edit | Possible? | Ease | Reason |
|---|---|---|---|
| Weights (fine-tune, merge, quantize) | Yes, on a bigger GPU | **Medium** | LoRA/QLoRA supported by Unsloth, but 30B does not fit 12 GB [9] |
| Experts | Possible | **Medium–Hard** | 128 routed experts + 1 shared; expert pruning/merging needs routing-aware calibration; Unsloth disables router fine-tuning by default [9] |
| Layers | Possible with distillation | **Hard** | Depth pruning needs retraining/distillation |
| Attention | Not practical | **Hard** | Only 6 attention layers; pattern is baked into weights |
| KV cache layout | Yes | **Easy–Medium** | Only 2 KV heads (6 KiB/token); quantize KV; changing head count needs retraining |
| Tokenizer | Add tokens possible | **Medium–Hard** | Vocab 131,072; adding tokens needs embedding resize + fine-tune; replacing tokenizer needs full retrain |
| Embeddings | Yes | **Medium** | Untied embeddings; resize/swap and fine-tune |
| Context extension | Yes | **Easy–Medium** | Card supports 1M; config default 256k; vLLM env var for 1M; on 12 GB not relevant [1] |
| Architecture changes | Not practical | **Very hard** | Hybrid Mamba-2/MoE/attention layout needs kernel and retraining work |
| Full retraining | No on this card | **Very hard** | BF16 weights 63.16 GB; full training needs hundreds of GB |
| Partial retraining (LoRA/QLoRA) | Not on this card | **Hard** | Unsloth: 30B does not fit free Colab; 16-bit LoRA uses ~60 GB VRAM; QLoRA for MoE not recommended [9][14] |

## 8. What it already has
- **MoE:** **Yes** — 128 routed experts + 1 shared, 6 active per token [1][2].
- **Hybrid attention:** **Yes** — Mamba-2 layers + 6 GQA attention layers [1][2].
- **MTP:** No.
- **Reasoning mode:** **Yes** — `enable_thinking` flag (default True); thinking budget control; reasoning on/off [1].
- **Tool calling:** **Yes** — BFCL v4 53.8, TauBench V2 average 49.0, SWE-bench 38.8; vLLM tool parser `qwen3_coder`, reasoning parser `nano_v3` [1].
- **Vision / audio:** No for this text model; a separate Omni model exists [11].
- **Long context:** **Yes** — up to 1M (RULER-100 @1M 86.3); default config 256k [1][2].
- **Chat template:** **Yes** — ChatML-style `<|im_start|>` with `<think>` tokens 12/13 and `enable_thinking` flag [1][9].
- **Base model:** Yes — `nvidia/NVIDIA-Nemotron-3-Nano-30B-A3B-Base-BF16` [11].

## 9. What cannot be added / limits
- **Fit limit:** Q4_K_M 24.57 GB; smallest quant 18.10 GB; does not fit 12 GB. Needs 24 GB (Q3/Q2) or 32 GB (Q4_K_M) for full GPU inference [4].
- **Architecture limits:** 6 attention layers; Mamba state cache FP32 in config [2]. llama.cpp supports `nemotron_h` (Unsloth gives llama.cpp commands) [9], but this was not run here.
- **Context training limit:** card says up to 1M; default config 256k; on 12 GB not usable [1].
- **Skills never trained:** no vision/audio in this repo; post-training primary languages are 6; agentic coding scores are moderate (SWE-bench 38.8, Terminal Bench hard 8.5) [1].
- **Licence limits:** licence copy + notices + Notice file required; no NVIDIA trademark use; irrevocable grant [5].
- **Tooling gaps:** no official NVIDIA GGUF found; Unsloth says 30B does not fit free Colab and 16-bit LoRA uses ~60 GB VRAM; QLoRA for MoE is not recommended because BitsandBytes does not support it [9][14].

## 10. Fine-tune support on the card (Unsloth / QLoRA / LoRA)
- **Unsloth:** Supports running and fine-tuning Nemotron 3 Nano 30B-A3B; provides an 80 GB A100 notebook; says "the 30B model does not fit" a free Colab GPU and "16-bit LoRA fine-tuning of Nemotron 3 Nano will use around **60GB VRAM**" [9].
- **Unsloth VRAM table (minimums):** 32B QLoRA 26 GB; 32B 16-bit LoRA 76 GB [11].
- **QLoRA on this card:** 4-bit weights ≈ 24.6 GB (Q4) > 12 GB → **does not fit**. Unsloth also warns that 4-bit QLoRA for MoE models is currently not recommended because BitsandBytes does not support it [14].
- **16-bit LoRA:** ~60 GB VRAM per Unsloth [9] → does not fit.
- **Full BF16 fine-tune:** weights 63.16 GB + gradients + optimizer → **>250 GB** → not feasible on this card (**Estimate** from param count).
- **Conclusion:** fine-tuning this model is **not feasible on the RTX 3060 12 GB**.

## 11. Fit with Bubba (Ultra Hybrid target)
| Speciality | Score | Why |
|---|---|---|
| Memory | **Yes** (on a bigger GPU) | 1M context, RULER-100 @1M 86.3; not runnable on 12 GB |
| Coding | **Partial–Yes** | LiveCodeBench 68.3, SWE-bench 38.8, Terminal Bench hard 8.5 |
| Agentic workflow | **Yes** | TauBench V2 average 49.0, SWE-bench 38.8, tool-use RL |
| Sub-agents | **Partial** | Strong agentic model, but not runnable on this card |
| Reasoning | **Yes** | AIME25 89.1 (99.2 with tools), GPQA 73.0, HLE 10.6 |
| Tool usage | **Yes** | BFCL v4 53.8, TauBench V2, tool parser and reasoning parser |

**Sidecar fit:**
- **Memory system:** Strong on a 32 GB+ GPU (1M context); not on this card.
- **J-Space (scratch/reasoning space):** Good on a bigger GPU — thinking toggle and budget control.
- **Graph RAG:** Good on a bigger GPU — 1M context and small KV (6 KiB/token).
- **256k context:** Native (card supports 1M); at 256k needs ~26.7–27.2 GB VRAM at Q4_K_M → 32 GB card; Q3_K_M fits a 24 GB card.
- **Role:** **Not for this card.** Revisit if Bubba moves to a 24–32 GB GPU; then it is a strong main/agentic model.

## 12. Sources
1. https://huggingface.co/nvidia/NVIDIA-Nemotron-3-Nano-30B-A3B-BF16
2. https://huggingface.co/nvidia/NVIDIA-Nemotron-3-Nano-30B-A3B-BF16/raw/main/config.json
3. https://huggingface.co/api/models/nvidia/NVIDIA-Nemotron-3-Nano-30B-A3B-BF16/tree/main
4. https://huggingface.co/api/models/unsloth/Nemotron-3-Nano-30B-A3B-GGUF/tree/main
5. https://www.nvidia.com/en-us/agreements/enterprise-software/nvidia-nemotron-open-model-license/
6. https://research.nvidia.com/labs/nemotron/Nemotron-3/
7. https://arxiv.org/abs/2512.20848 (Nemotron 3 Nano technical report; referenced in card, not read)
8. https://arxiv.org/abs/2512.20856 (Nemotron 3 white paper; referenced in card, not read)
9. https://unsloth.ai/docs/models/nemotron-3.md
10. https://huggingface.co/api/models?search=Nemotron-3-Nano-30B-A3B-GGUF&limit=10
11. https://huggingface.co/api/models?author=nvidia&search=Nano-30B&limit=20
12. https://unsloth.ai/docs/get-started/fine-tuning-for-beginners/unsloth-requirements.md
13. https://huggingface.co/nvidia/NVIDIA-Nemotron-3-Nano-30B-A3B-BF16/raw/main/tokenizer_config.json
14. https://unsloth.ai/docs/models/nemotron-3.md?ask=What%20VRAM%20does%20QLoRA%20or%20LoRA%20fine-tuning%20of%20Nemotron%203%20Nano%204B%20and%2030B-A3B%20use%3F%20Does%20the%204B%20fit%20a%2012GB%20GPU%3F&goal=Write%20a%20research%20report%20for%20a%2012GB%20RTX%203060

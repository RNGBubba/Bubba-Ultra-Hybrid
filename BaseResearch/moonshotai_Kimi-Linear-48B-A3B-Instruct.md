# moonshotai/Kimi-Linear-48B-A3B-Instruct

Batch 3 report (Kimi family). Research date: December 17, 2026. Read-only study; no model was loaded or run on the target PC.

## 1. Identity and licence

| Item | Value |
|---|---|
| HF repo id | `moonshotai/Kimi-Linear-48B-A3B-Instruct` |
| Author | Moonshot AI |
| Release date | October 30, 2025 |
| Params | 48B total, **3B active** (MoE) |
| Licence | **MIT** |
| Gated repo | No |

**Rename / redistribute:** Yes. MIT — commercial use, modification, redistribution, private use; keep copyright and permission notice. Bubba may rename.

## 2. Architecture

- Layers: **27 total: 20 KDA (Kimi Delta Attention — linear/recurrent attention) + 7 full-attention layers** (1-based layer numbers: 4, 8, 12, 16, 20, 24, 27). Hybrid linear/full attention at 3:1.
- Hidden size 2304. Full layers use MLA.
- **MoE:** 256 routed experts + 1 shared, **8 active per token**.
- MTP: no. Context: **1M tokens** (1,048,576), trained length.
- Vocab: 163,840. Tokenizer: Kimi tiktoken BPE.
- Not a reasoning model (Instruct = direct answers). Paper: https://arxiv.org/abs/2510.26692
- Special point: KDA keeps a fixed-size recurrent state, so KV cache growth per token is tiny (only the 7 MLA layers grow).

## 3. Benchmarks

| Area | Benchmark | Score | Source |
|---|---|---|---|
| General | MMLU-Pro (instruct) | 67.4 | paper |
| General | MMLU | 77.0 | paper |
| Reasoning | BBH | 69.4 | paper |
| Long context | RULER 128k | 84.3 | paper |
| Reasoning | GPQA | 41.2 | Artificial Analysis |
| Reasoning | AIME 25 | 36.3 | Artificial Analysis |
| Coding | LiveCodeBench | 37.8 | Artificial Analysis |
| Long context | AA-LCR | 28.0 | Artificial Analysis |
| Agentic | Terminal-Bench Hard | 11.4 | Artificial Analysis |
| Tool calling | τ²-Bench Telecom | 0.0 | Artificial Analysis |
| Reasoning | HLE | 2.5 | Artificial Analysis |
| Instruction | IFBench | 28.1 | Artificial Analysis |

**Tool calling is not documented on the card and τ²-Bench score was 0.0.** Do not assume native tool-call reliability.

Links: https://huggingface.co/moonshotai/Kimi-Linear-48B-A3B-Instruct ; https://artificialanalysis.ai/models/kimi-linear-48b-a3b-instruct

## 4. Download size

| Format | Size |
|---|---|
| bf16 safetensors | ~96 GB |
| Q4_K_M GGUF (bartowski) | 30.06 GB |
| Q4_K_S GGUF | 28.98 GB |
| Q8_0 GGUF | ~52.3 GB |

## 5. KV cache and total VRAM

Formula for hybrid KDA+MLA (fp16):
`KV bytes/token = MLA layers × (kv_lora_rank + qk_rope_head_dim) × 2 bytes` = 7 × (512 + 64) × 2 = **8,064 B/token (7.9 KiB)**.
**Fixed KDA recurrent state (formula, fp16):** `KDA layers × heads × head_dim × head_dim × 2 bytes` = 20 × 32 × 128 × 128 × 2 = 20,971,520 B ≈ **21 MB** (20 MiB), independent of context. Config values: `linear_attn_config.num_heads = 32`, `head_dim = 128`. This takes key and value dims as equal (estimate; if the state is kept in fp32 it doubles to ~42 MB, which is still small).
`KV GB = bytes/token × tokens / 10^9`. Total = Q4 weights + KV + fixed state + ~0.7 GB overhead.

| Context | KV fp16 GB (incl. ~0.021 fixed) | Total Q4 + KV + 0.7 GB |
|---|---|---|
| 4k | 0.054 | **30.81 GB** (Q4_K_M 30.06) |
| 32k | 0.285 | **31.04 GB** |
| 128k | 1.078 | 31.84 GB |
| 256k | 2.135 | 32.90 GB |

This is the **smallest KV cache in the batch by far** (~2.1 GB at 256k). The model still needs 30 GB of weights at Q4, which fits 32 GB RAM + 12 GB VRAM (~36 GB usable) only tightly; Q3_K_M (~22–23 GB) is safer.

## 6. Speed estimates (RTX 3060 12 GB, i5-6600K, 32 GB RAM)

**Formula (decode):** `tok/s ≈ BW_eff / bytes_read_per_token`; BW_eff = 360 GB/s × 0.65–0.80 = **234–288 GB/s** in VRAM, ~20–30 GB/s effective from RAM. Active params 3B / 48B → active Q4 weights ≈ 30.06 × 3/48 ≈ 1.88 GB per token. With 30.06 GB total, ~10 GB sits in VRAM and ~20 GB in RAM: ~1/3 of active bytes from VRAM, ~2/3 from RAM → time ≈ 0.63/250 + 1.25/25 ≈ 2.5 + 50 ms ≈ 52 ms → ~19 tok/s mid-range. (Q4_K_S 28.98 GB: ~17–22 tok/s.)
**Formula (prompt):** `tok/s ≈ F_eff / (2 × active_params)`; F_eff drops with RAM offload.

**Estimates only.** Unsloth/llama.cpp do not publish a 3060 12 GB number.

| Context | Output tok/s (estimate) | Prompt read tok/s (estimate) |
|---|---|---|
| 4k | **15–23** | **8–25** |
| 32k | **15–23** | ~8–25 (estimate) |
| 128k | **15–22** | ~8–25 (estimate) |
| 256k | **14–22** | ~8–25 (estimate) |

All output rows: active 1.88 GB per token split ~1/3 VRAM (234–288 GB/s) and ~2/3 RAM (20–30 GB/s) → 44–65 ms per token → **15–23 tok/s**. Prompt rows: `F_eff / (2 × 3B)` with CPU/offload-bound F_eff = 0.05–0.15 TFLOPS → 0.05e12 / 6e9 to 0.15e12 / 6e9 = **8.3–25 tok/s**. Speed barely drops with context (KDA cache is tiny), but **15–23 tok/s is far below 50 tok/s**. A 24 GB GPU would hold most of the model and reach much higher speed.

## 7. What you can edit

| Change | Easy? | Notes |
|---|---|---|
| Rename / redistribute | **Easy** | MIT |
| Weights / QLoRA | Hard | Axolotl LoRA ~98.7 GiB VRAM; not MoE-compatible per Axolotl docs; Unsloth not documented |
| Experts | Hard | 256+1 experts; no tooling docs |
| Layers | Hard | Hybrid KDA/MLA ratio is part of the design; changing breaks kernels |
| Attention | Very hard | Custom KDA recurrent kernel + MLA layers |
| KV cache layout | Easy | Already tiny; llama.cpp supports hybrid KDA/MLA cache |
| Tokenizer / embeddings | Medium | 163,840 vocab |
| Context extension | Hard | Already 1M trained |
| Full retrain | Cloud only | 48B MoE |

## 8. What it already has

| Feature | Present? |
|---|---|
| MoE | Yes (256 routed + 1 shared, 8 active) |
| Hybrid attention | **Yes: 20 KDA linear-attention layers + 7 MLA full layers (3:1)** |
| MTP | No |
| Reasoning mode | No (Instruct only; separate reasoning variant not in this repo) |
| Tool calling | Not documented; τ²-Bench Telecom 0.0 |
| Vision / audio | No |
| Long context | 1M trained; RULER 128k 84.3 (strong) |
| Chat template | Yes (Kimi chat template) |

## 9. Limits / what cannot be added

- **Agentic and tool use are weak:** Terminal-Bench Hard 11.4, τ²-Bench Telecom 0.0, IFBench 28.1. It is a long-context/general model, not an agent model.
- **Not a reasoning model:** AIME25 36.3, GPQA 41.2, HLE 2.5.
- **Fine-tuning:** Axolotl says LoRA ~98.7 GiB VRAM on 8×H100 class, and warns it is experimental/not MoE-compatible. Unsloth has no documented Kimi-Linear finetune. Local finetune on 12 GB is not possible.
- **Hardware:** 30 GB Q4 cannot fit 12 GB VRAM; 15–22 tok/s with RAM offload.
- **Tooling:** llama.cpp support merged Feb 6, 2026 (PR #18755) with KDA + MLA KV cache. Newer than most models — use a recent build. Transformers support fine.
- Context beyond 1M untested. No vision/audio/MTP.
- Licence: MIT — no limits.

## 10. Fine-tune support on RTX 3060 12 GB

- Axolotl Kimi-Linear page: LoRA VRAM ~98.7 GiB; experimental; not compatible with MoE training in Axolotl. https://docs.axolotl.ai/docs/models/kimi-linear.html
- NeMo AutoModel: multi-GPU recipes (8 GPUs): https://github.com/NVIDIA-NeMo/AutoModel
- Unsloth: no Kimi-Linear finetune page found as of research date.
- **On the 12 GB card: not possible.** Inference only.

## 11. Fit with Bubba

| Bubba need | Fit | Why |
|---|---|---|
| Memory | **Good** | 1M context, KV only 2.1 GB at 256k — excellent for long memory logs |
| Coding | Weak–Medium | LCB 37.8, no SWE-bench score |
| Agentic workflow | Weak | Terminal-Bench Hard 11.4 |
| Sub-agents | Weak–Medium | 3B active is cheap, but 14–23 tok/s overall |
| Reasoning | Weak | AIME 36.3, GPQA 41.2; non-thinking |
| Tool usage | **Poor** | τ²-Bench Telecom 0.0, no tool docs |

**Sidecar fit:** memory system — strong candidate as a long-context reader/summarizer if 15–22 tok/s is okay; J-Space — weak tool use; graph RAG — can read long context but tool calling unreliable; **256k** — best KV fit of the batch (2.1 GB), but total 30 GB Q4 is tight on 32 GB RAM.

**Verdict:** interesting for **long-context memory reading** because of KDA. **Fails 50 tok/s, tool calling, reasoning and local finetuning.** Not a base for the Ultra Hybrid core; possible memory-reading sidecar if speed is not critical.

## 12. Sources

- HF model card: https://huggingface.co/moonshotai/Kimi-Linear-48B-A3B-Instruct
- Config: https://huggingface.co/moonshotai/Kimi-Linear-48B-A3B-Instruct/raw/main/config.json
- Licence: https://huggingface.co/moonshotai/Kimi-Linear-48B-A3B-Instruct/raw/main/LICENSE
- Paper: https://arxiv.org/abs/2510.26692
- Artificial Analysis: https://artificialanalysis.ai/models/kimi-linear-48b-a3b-instruct
- Axolotl: https://docs.axolotl.ai/docs/models/kimi-linear.html
- llama.cpp PR: https://github.com/ggml-org/llama.cpp/pull/18755
- GGUF: https://huggingface.co/bartowski/moonshotai_Kimi-Linear-48B-A3B-Instruct-GGUF

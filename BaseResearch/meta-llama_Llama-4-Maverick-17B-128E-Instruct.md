# meta-llama/Llama-4-Maverick-17B-128E-Instruct

Batch 3 report (Llama family). Research date: December 17, 2026. Read-only study; no model was loaded or run on the target PC.

## 1. Identity and licence

| Item | Value |
|---|---|
| HF repo id | `meta-llama/Llama-4-Maverick-17B-128E-Instruct` |
| Author | Meta |
| Release date | April 5, 2025 |
| Params | 402B total (model card says ~400B), **17B active** (MoE, 128 experts, 1 active per token) |
| Licence | Llama 4 Community License Agreement (effective April 5, 2025) |
| Gated repo | Yes |

**Rename / redistribute:** Same as Scout. Agreement copy, "Built with Llama" display, keep `Notice`, derivative model name must begin with "Llama", AUP, separate licence above 700M MAU. Multimodal grant in section 1(a) excludes persons domiciled in the EU and companies whose principal place of business is in the EU (end users exempt). Private local use is not distribution.

## 2. Architecture

- 48 layers. Hidden size 5120. Intermediate size 8192.
- Attention: GQA, 40 query heads, 8 KV heads, head_dim 128. **iRoPE** (interleaved RoPE/NoPE), chunked attention with chunk size 8192.
- **MoE**: 128 routed experts + shared expert, 1 active per token. Activated params ~17B.
- MTP / Mamba / GDN / MLA: no.
- Vision: early-fusion multimodal encoder (34 layers, hidden 1408, patch 14), image input.
- Context: **1M tokens** (config `max_position_embeddings` = 1,048,576).
- Vocab: 202,048. Tokenizer: Llama 4 tiktoken BPE.
- Languages: 12. Knowledge cutoff: August 2024.

## 3. Benchmarks (HF model card)

| Area | Benchmark | Score |
|---|---|---|
| General | MMLU-Pro | 80.5 |
| Reasoning | GPQA Diamond | 69.8 |
| Coding | LiveCodeBench | 43.4 |
| Vision | MMMU | 73.4 |
| Vision | MMMU-Pro | 59.6 |
| Vision | MathVista | 73.7 |
| Vision | ChartQA | 90.0 |
| Vision | DocVQA | 94.4 |
| Multilingual | MGSM | 92.3 |
| Translation | MTOB (half) | 54.0 / 46.4 |

No BFCL / SWE-bench score on the card.

Links: https://huggingface.co/meta-llama/Llama-4-Maverick-17B-128E-Instruct

## 4. Download size

| Format | Size |
|---|---|
| bf16 safetensors | ~804 GB |
| Q4_K_M GGUF (unsloth) | 242.8 GB |
| UD-Q4_K_XL GGUF | 232.1 GB |

Sizes are sums of the GGUF shard files in the HF repo tree (December 17, 2026). Unsloth docs quote ~243 GB for the Q4 option; that matches **Q4_K_M = 242.8 GB**. The KV/VRAM and speed tables below use **UD-Q4_K_XL = 232.1 GB**. Q4_K_M adds ~10.7 GB to every total.

## 5. KV cache and total VRAM

Formula (fp16 KV): `KV bytes/token = 2 × layers × KV heads × head_dim × 2` = 2 × 48 × 8 × 128 × 2 = **196,608 B/token (192 KiB)**.
Total VRAM = Q4 weights + KV + ~0.7 GB overhead. **Weight base: UD-Q4_K_XL = 232.1 GB.**

| Context | KV fp16 GB | Total Q4 (UD-Q4_K_XL 232.1 GB) + KV + 0.7 GB |
|---|---|---|
| 4k | 0.81 | **233.6 GB** (UD-Q4_K_XL 232.1 → 233.6) |
| 32k | 6.44 | **239.2 GB** |
| 128k | 25.77 | 258.6 GB |
| 256k | 51.54 | 284.3 GB |
| 1M | 206.2 | 439.0 GB |

**Does not fit 12 GB VRAM + 32 GB RAM (~36 GB usable).** Q4 is 232–243 GB; bf16 ~804 GB. Even 1-bit is >100 GB. Not runnable on this PC.

## 6. Speed estimates (RTX 3060 12 GB + 32 GB RAM)

**Formula (decode):** `tok/s ≈ BW_eff / bytes_read_per_token`. Weight base **UD-Q4_K_XL = 232.1 GB** (same as §5). Active bytes per token ≈ 232.1 × 17 / 402 = **9.82 GB**. With ~10 GB VRAM, about 10 / 232.1 = 4 % of the weights sit in VRAM: ~0.42 GB VRAM + ~9.39 GB RAM read per token. Time per token ≈ 0.42 / 234–288 + 9.39 / 20–30 = 1.5–1.8 ms + 313–470 ms ≈ 0.32–0.47 s → **2.1–3.2 tok/s**. SSD spill lowers this.
**Formula (prompt):** `tok/s ≈ F_eff / (2 × 17B)`. Prompt processing is CPU/offload-bound, so **F_eff = 0.05–0.15 TFLOPS** → **1.5–4.4 tok/s**.

Estimates only:

| Context | Output tok/s (estimate) | Prompt read tok/s (estimate) |
|---|---|---|
| 4k | **2.1–3.2** | **1.5–4.4** (F_eff 0.05–0.15 TFLOPS) |
| 32k | **2.1–3.2** (estimate; KV 6.44 GB adds RAM reads) | ~1.5–4.4 (estimate; same F_eff) |

**Not viable. Needs a server-class machine (≥256 GB RAM/VRAM).**

## 7. What you can edit

| Change | Easy? | Notes |
|---|---|---|
| Rename | Easy (private) | Name prefix "Llama" when distributed |
| Weights / finetune | Impossible locally | QLoRA needs ~248–277 GB VRAM, bf16 LoRA ~798–901 GB (estimates); cloud multi-node only |
| Experts | Hard | 128 experts; pruning possible in research, needs re-eval |
| Layers / attention | Hard | iRoPE + chunked attention code |
| KV quantization | Easy, not enough | Still >230 GB weights |
| Tokenizer / embeddings | Medium on cloud | 202K vocab |
| Context extension | Very hard | 1M trained |
| Full retrain | Impossible locally | 402B |

## 8. What it already has

| Feature | Present? |
|---|---|
| MoE | Yes (128 experts + shared, 1 active) |
| Hybrid attention | Yes: iRoPE + chunked attention |
| MTP | No |
| Reasoning mode | No explicit thinking toggle |
| Tool calling | Yes via Llama 4 chat template |
| Vision | Yes |
| Audio | No |
| Long context | 1M |
| Chat template | Yes (Llama 4) |
| Languages | 12 |

## 9. Limits / what cannot be added

- **Hardware:** 402B total (232–243 GB Q4) cannot fit 12 GB VRAM + 32 GB RAM. Fine-tuning impossible locally.
- **Context:** 1M trained; 256k KV 51.5 GB fp16, plus 233 GB weights.
- No official tool-calling or agentic benchmarks on card.
- Licence: EU multimodal restriction, name prefix, notice, 700M MAU, AUP.
- No audio. No explicit reasoning mode.

## 10. Fine-tune support on RTX 3060 12 GB

- Unsloth's Llama 4 blog gives the **Scout** figures (QLoRA ~71 GB on an H100 80 GB, bf16 LoRA ~222.6 GB); it does not publish a single-GPU Maverick figure. **222.6 GB is Scout's LoRA number, not Maverick's.** https://unsloth.ai/blog/llama4
- Published third-party estimates for **Maverick (402B, 2k sequence, batch 1)**: QLoRA ≈ **248 GB** (id8.co.in, Unsloth-based calculator) and **276.9 GB** (cloudgpu.app); bf16 LoRA ≈ **798 GB** (id8.co.in) and **901 GB** (cloudgpu.app). Spheron's 2026 guide says Maverick QLoRA needs at least 4×H100 80 GB and bf16 LoRA a full 8×H100 node. https://id8.co.in/tools/run/llama-4-maverick ; https://cloudgpu.app/vram/llama-4-maverick ; https://www.spheron.network/blog/fine-tune-llama-4-rented-gpus-guide/
- Unsloth requirements table: largest row 405B → QLoRA 237 GB / LoRA 950 GB. https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
- **On the 12 GB card: not possible.**

## 11. Fit with Bubba

| Bubba need | Fit | Why |
|---|---|---|
| Memory | No | Not runnable |
| Coding | Strong scores, not runnable | LiveCodeBench 43.4 |
| Agentic workflow | Untested, not runnable | No card score |
| Sub-agents | No | ~2–3 tok/s |
| Reasoning | Strong scores, not runnable | GPQA-D 69.8, MMLU-Pro 80.5 |
| Tool usage | Untested, not runnable | — |

**Sidecar fit:** none. **256k:** no.

**Verdict:** top-tier open-weight multimodal MoE for data-center use. **Not a fit for this machine.** Included for the Llama family overview only.

## 12. Sources

- HF model card: https://huggingface.co/meta-llama/Llama-4-Maverick-17B-128E-Instruct
- Config: https://huggingface.co/meta-llama/Llama-4-Maverick-17B-128E-Instruct/raw/main/config.json
- Licence: https://huggingface.co/meta-llama/Llama-4-Maverick-17B-128E-Instruct/raw/main/LICENSE
- Unsloth Llama 4 guide: https://unsloth.ai/blog/llama4
- GGUF sizes: https://huggingface.co/unsloth/Llama-4-Maverick-17B-128E-Instruct-GGUF

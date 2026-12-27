# meta-llama/Llama-3.3-70B-Instruct

Batch 3 report (Llama family, extra strong model). Research date: December 17, 2026. Read-only study; no model was loaded or run on the target PC.

## 1. Identity and licence

| Item | Value |
|---|---|
| HF repo id | `meta-llama/Llama-3.3-70B-Instruct` |
| Author | Meta |
| Release date | December 6, 2024 |
| Params | 70.6B, **dense** |
| Licence | Llama 3.3 Community License Agreement |
| Gated repo | Yes |

**Rename / redistribute:** Same terms as Llama 3.1. Commercial and research use allowed. Distribution requires the agreement copy, "Built with Llama" display, retention of `Notice`, derivative model name beginning with "Llama", compliance with AUP, and a separate Meta licence above 700M MAU. Local private use can be renamed freely.

## 2. Architecture

- Layers: 80. Hidden size: 8192. Intermediate size: 28,672.
- Attention: GQA, 64 query heads, 8 KV heads, head_dim 128. RoPE theta 500,000.
- MoE / MTP / hybrid / sliding window: none; full attention on all 80 layers.
- Context: 128K (131,072).
- Vocab: 128,256. Tokenizer: Llama 3 tiktoken BPE.
- Trained on 15T+ tokens; 8 languages; knowledge cutoff December 2023.

## 3. Benchmarks (HF model card)

| Area | Benchmark | Score |
|---|---|---|
| General | MMLU (CoT) | 86.0 |
| General | MMLU-Pro | 68.9 |
| Instruction | IFEval | 92.1 |
| General | GPQA Diamond | 50.5 |
| Coding | HumanEval | 88.4 |
| Coding | MBPP | 87.6 |
| Reasoning | MATH | 77.0 |
| Tool calling | BFCL v2 | 77.3 |
| Multilingual | MGSM | 91.1 |

Links: https://huggingface.co/meta-llama/Llama-3.3-70B-Instruct

## 4. Download size

| Format | Size |
|---|---|
| bf16 safetensors | ~141 GB |
| Q4_K_M GGUF | 42.52 GB |
| Q8_0 GGUF | ~75 GB |

## 5. KV cache and total VRAM

Formula (fp16 KV): `KV bytes/token = 2 × layers × KV heads × head_dim × 2` = 2 × 80 × 8 × 128 × 2 = **327,680 B/token (320 KiB)**.
Total VRAM = Q4 weights + KV + ~0.7 GB overhead.

| Context | KV fp16 GB | Total Q4 + KV + 0.7 GB |
|---|---|---|
| 4k | 1.34 | **44.56 GB** |
| 32k | 10.74 | **53.96 GB** |
| 128k | 42.95 | 86.17 GB |
| 256k | 85.90 | 129.12 GB |

The card has 12 GB VRAM; the PC has 32 GB RAM (~24 GB usable). Total fast memory is ~36 GB. Even Q4 weights alone (42.52 GB) exceed it, and even Q2_K (~25–27 GB) leaves too little room for KV at 32k. **This model does not fit this machine.** It would run only by streaming weights from SSD (mmap), very slowly.

## 6. Speed estimates (RTX 3060 12 GB + 32 GB RAM, Q4)

**Formula (decode):** `tok/s ≈ BW_eff / bytes_read_per_token`. VRAM path BW_eff = 234–288 GB/s. RAM path ≈ 20–30 GB/s. Dense 70B reads all 42.5 GB for every token.
**Formula (prompt):** `tok/s ≈ F_eff / (2 × 70.6B)`, F_eff ≈ 8–15 TFLOPS on GPU, ~0.05–0.15 TFLOPS CPU-limited.

Estimates only. With 42.5 GB > 36 GB fast memory, part must come from SSD (~2–5 GB/s) or pagefile:

| Context | Output tok/s (estimate) | Prompt read tok/s (estimate) |
|---|---|---|
| 4k | **0.6–0.9** | **0.4–1.1** |
| 32k | **0.5–0.7** | ~0.4–1.0 (estimate) |

Even in an ideal all-RAM case (no SSD spill), dense 70B Q4 at 25 GB/s would be ~0.6 tok/s. **Not viable for 50 tok/s. Not viable at all on this card.**

## 7. What you can edit

| Change | Easy? | Notes |
|---|---|---|
| Rename | Easy | Same licence as Llama 3.1 |
| Weights / finetune | Hard on this PC | QLoRA needs ~41 GB VRAM (Unsloth table) → cloud |
| Experts | N/A | Dense |
| Prune layers | Hard | Quality loss large; still >30 GB |
| Attention change | Very hard | Retraining |
| KV quantization | Easy but not enough | Q8 KV at 32k = 5.4 GB; total still > 48 GB |
| Tokenizer / embeddings | Medium | Needs GPU memory |
| Context extension | Hard | 128K trained; YaRN + finetune |
| Full retrain | Very hard | Cloud only |

## 8. What it already has

| Feature | Present? |
|---|---|
| MoE | No |
| Hybrid attention | No |
| MTP | No |
| Reasoning mode | No |
| Tool calling | Yes (Llama 3.1 format) |
| Vision / audio | No |
| Long context | 128K |
| Chat template | Yes |
| Languages | 8; cutoff Dec 2023 |

## 9. Limits / what cannot be added

- Dense 70B: 42.5 GB at Q4 > 12 GB VRAM + 32 GB RAM. No MoE to reduce active bytes per token.
- 256k KV fp16 = 86 GB; context extension past 128K needs training.
- Knowledge cutoff Dec 2023; no native reasoning mode; no vision.
- Licence: name prefix "Llama" on derivatives, notice, 700M MAU, AUP.
- Tooling: llama.cpp / transformers / Unsloth supported, but hardware is the limit.

## 10. Fine-tune support on RTX 3060 12 GB

- Unsloth table: 70B — **QLoRA ≈ 41 GB VRAM**, **16-bit LoRA ≈ 164 GB VRAM**. Neither fits 12 GB. https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
- Unsloth Llama 3.3 guide: https://unsloth.ai/blog/llama3-3 (recommends 4-bit QLoRA on ≥24–48 GB GPUs).
- Could you QLoRA a 70B on 12 GB? No practical path (weights alone 42.5 GB at 4-bit). Cloud rental or CPU offload training (extremely slow) only.

## 11. Fit with Bubba

| Bubba need | Fit | Why |
|---|---|---|
| Memory | Not runnable | Too big |
| Coding | Strong scores, not runnable | HumanEval 88.4 |
| Agentic workflow | Not runnable | BFCL 77.3 |
| Sub-agents | No | 0.6–0.9 tok/s |
| Reasoning | Good scores, not runnable | MMLU 86.0, MATH 77.0 |
| Tool usage | Good scores, not runnable | BFCL 77.3 |

**Sidecar fit:** none on this PC at usable speed. **256k:** no.

**Verdict:** strong open-weight dense model for cloud/server, **not a fit for the 12 GB card or 32 GB RAM**. Included for completeness of the Llama family. A 70B QLoRA adapter could be trained in the cloud and run only on bigger hardware.

## 12. Sources

- HF model card: https://huggingface.co/meta-llama/Llama-3.3-70B-Instruct
- Config: https://huggingface.co/meta-llama/Llama-3.3-70B-Instruct/raw/main/config.json
- Licence: https://huggingface.co/meta-llama/Llama-3.3-70B-Instruct/raw/main/LICENSE
- Llama 3.3 announcement: https://ai.meta.com/blog/llama-3-3/
- Unsloth requirements: https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
- GGUF sizes: https://huggingface.co/bartowski/Llama-3.3-70B-Instruct-GGUF

# meta-llama/Llama-3.1-8B-Instruct

Batch 3 report (Llama family). Research date: December 17, 2026. Read-only study; no model was loaded or run on the target PC.

## 1. Identity and licence

| Item | Value |
|---|---|
| HF repo id | `meta-llama/Llama-3.1-8B-Instruct` |
| Author | Meta |
| Release date | July 23, 2024 |
| Params | 8.03B, **dense** |
| Licence | Llama 3.1 Community License Agreement |
| Gated repo | Yes |

**Rename / redistribute:** Allowed with conditions. Include a copy of the agreement; prominently display "Built with Llama"; keep the `Notice` file; any distributed derivative model name must begin with "Llama"; the AUP applies; more than 700M MAU at release date needs a separate Meta licence. Private, non-distributed local use can use the name BubbaAI freely. Shared or sold weights/derivatives must carry a name starting with "Llama".

## 2. Architecture

- Layers: 32. Hidden size: 4096. Intermediate size: 14,336. 
- Attention: GQA, 32 query heads, 8 KV heads, head_dim 128. RoPE theta 500,000.
- MoE / MTP / hybrid / sliding window: none. Full attention on all 32 layers.
- Context: 128K (131,072 tokens).
- Vocab: 128,256. Tokenizer: Llama 3 tiktoken BPE.
- Tied embeddings: no (separate input and output embeddings).
- Trained on 15T+ tokens, 8 languages.

## 3. Benchmarks (HF model card)

| Area | Benchmark | Score |
|---|---|---|
| General | MMLU | 69.4 |
| General | MMLU-Pro (CoT) | 48.3 |
| General | ARC-C | 83.4 |
| General | GPQA | 30.4 |
| Instruction | IFEval | 80.4 |
| Coding | HumanEval | 72.6 |
| Coding | MBPP | 72.8 |
| Reasoning | GSM8K | 84.5 |
| Reasoning | MATH | 51.9 |
| Tool calling | API-Bank | 82.6 |
| Tool calling | BFCL | 76.1 |
| Agentic | Nexus | 38.5 |
| Multilingual | MGSM | 68.9 |

Links: https://huggingface.co/meta-llama/Llama-3.1-8B-Instruct

## 4. Download size

| Format | Size |
|---|---|
| bf16 safetensors | ~16.1 GB |
| Q4_K_M GGUF | 4.92 GB |
| Q8_0 GGUF | ~8.54 GB |

## 5. KV cache and total VRAM

Formula (fp16 KV = 2 bytes):
`KV bytes/token = 2 × layers × KV heads × head_dim × 2` = 2 × 32 × 8 × 128 × 2 = **131,072 B/token (128 KiB)**.
`KV GB = bytes/token × tokens / 10^9`. Total VRAM = Q4 weights + KV + ~0.7 GB overhead.

| Context | KV fp16 GB | Total VRAM Q4 + KV + 0.7 GB |
|---|---|---|
| 4k | 0.54 | **6.16 GB** (fits) |
| 32k | 4.30 | **9.91 GB** (fits, tight after OS VRAM use) |
| 128k | 17.18 | 22.80 GB (does not fit fp16; Q8 KV ≈ 8.6 GB → ~14.2 GB, still over 12 GB; Q4 KV ≈ 4.3 GB → ~9.9 GB, fits) |
| 256k | 34.36 | 39.98 GB (does not fit fp16; Q8 KV ≈ 17.2 GB still over; Q4 KV ≈ 8.6 GB → ~14.2 GB, over 12 GB unless weights partly in RAM) |

Note: Windows desktop uses some VRAM (0.3–1 GB). At 32k fp16 (9.91 GB + desktop) the card is near full; 16k is safer.

## 6. Speed estimates (RTX 3060 12 GB, i5-6600K, 32 GB RAM)

**Formula (decode):** `tok/s ≈ BW_eff / bytes_read_per_token`; `B_eff = 360 GB/s × 0.65–0.80 = 234–288 GB/s` (VRAM). CPU/RAM path: 20–30 GB/s effective (DDR4 peak ~34 GB/s).
**Formula (prompt):** `tok/s ≈ F_eff / (2 × active_params)`; F_eff ≈ 8–15 TFLOPS Q4 when VRAM-resident.

These are **estimates only**, not measured. Q4_K_M 4.92 GB fits VRAM.

| Context | Output tok/s (estimate) | Prompt read tok/s (estimate) |
|---|---|---|
| 4k | **43–53** | **498–934** |
| 32k | **25–31** | ~400–750 (estimate) |
| 128k (Q4 KV) | **25–31** (estimate) | ~300–600 (estimate) |

128k with Q4 KV: read = 4.92 GB weights + 4.30 GB Q4 KV = **9.22 GB** per token → 234–288 ÷ 9.22 = **25–31 tok/s**. With fp16 KV at 128k (17.18 GB), weights + KV do not fit the 12 GB card. The ~0.7 GB runtime overhead is extra memory, not bytes read per token.

At 4k the high end is just over the 50 tok/s minimum. If 50 tok/s at 4k is a hard floor, overclock/close background apps, or use 3B-class models for the fast path.

## 7. What you can edit

| Change | Easy? | Notes |
|---|---|---|
| Rename | Easy | Private use free; distributed derivative name must start with "Llama" |
| Weights / finetune | Easy–Medium | QLoRA fits 12 GB comfortably (≈6 GB VRAM) |
| Experts | N/A | Dense |
| Prune / drop layers | Medium | 32 layers; pruning harms math/code |
| Attention changes | Hard | Retraining needed (GQA, RoPE) |
| KV cache layout / quantize | Easy | `-ctk q8_0 -ctv q4_0` etc., no retraining |
| Tokenizer / embeddings | Medium | Untied embeddings; add tokens, resize, finetune |
| Context extension | Medium–Hard | Trained at 128K; beyond 128K needs YaRN + long-context finetune |
| Partial retrain (LoRA) | Easy | Supported by Unsloth |
| Full retrain | Very hard | bf16 AdamW ~48–65 GB+ VRAM; cloud only |

## 8. What it already has

| Feature | Present? |
|---|---|
| MoE | No |
| Hybrid attention | No |
| MTP | No |
| Reasoning mode | No |
| Tool calling | Yes (Llama 3.1 JSON format, built-in tools) |
| Vision / audio | No |
| Long context | 128K trained |
| Chat template | Yes, Llama 3.1 template with tools and `ipython` role |
| Languages | 8 |

## 9. Limits / what cannot be added

- No MoE, no MTP, full attention → speed falls linearly with context because KV cache is 4.3 GB at 32k.
- 128K is the training limit; 256k needs RoPE scaling plus finetune and KV quantization.
- Untrained skills: deep agentic loops, repo-scale coding, thinking-mode reasoning. BFCL 76.1 is decent for an 8B but Nexus 38.5 is low.
- Licence conditions (name prefix "Llama", notice, 700M MAU, AUP).
- Support gap: none in llama.cpp / transformers / Unsloth.

## 10. Fine-tune support on RTX 3060 12 GB

- Unsloth general table: 8B model — **QLoRA ≈ 6 GB VRAM**, **16-bit LoRA ≈ 22 GB VRAM** (does not fit the card). https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
- Unsloth blog "Finetune Llama 3.1 on 8 GB VRAM": QLoRA on an 8B fits an 8 GB card. https://unsloth.ai/blog/llama3-1
- Practical on the 3060: QLoRA with `max_seq_len` 2048–4096 and gradient checkpointing; long-sequence QLoRA (8k+) grows activation memory and may need smaller batch/sequence.

## 11. Fit with Bubba

| Bubba need | Fit | Why |
|---|---|---|
| Memory | Okay as helper | Good at instruction following (IFEval 80.4) for memory summarization/extraction; no native memory |
| Coding | Medium | HumanEval 72.6 / MBPP 72.8 — usable for small functions, not repo-scale |
| Agentic workflow | Weak–Medium | Nexus 38.5; single-tool loops only |
| Sub-agents | **Good** | 43–53 tok/s at 4k, 25–31 at 32k, 4.9 GB Q4 — can run beside a larger model |
| Reasoning | Weak–Medium | Not a thinking model; GSM8K 84.5, MATH 51.9 |
| Tool usage | Good for its size | BFCL 76.1, API-Bank 82.6; reliable JSON tool calls |

**Sidecar fit:** memory system — good extractor/summarizer; J-Space — usable; graph RAG — can write Cypher/JSON queries but weak reasoning over long context; **256k — not practical on 12 GB** (needs Q4 KV and RAM offload); 128k with Q4 KV works but degrades.

**Verdict:** solid, well-supported 8B baseline and fast sub-agent/router on this card. Meets 50 tok/s only at the top of the 4k range; below 50 at 32k. Not the Ultra Hybrid core.

## 12. Sources

- HF model card: https://huggingface.co/meta-llama/Llama-3.1-8B-Instruct
- Config: https://huggingface.co/meta-llama/Llama-3.1-8B-Instruct/raw/main/config.json
- Licence: https://huggingface.co/meta-llama/Llama-3.1-8B-Instruct/raw/main/LICENSE
- Llama 3.1 announcement: https://ai.meta.com/blog/meta-llama-3-1/
- Unsloth requirements: https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
- Unsloth Llama 3.1 guide: https://docs.unsloth.ai/models/llama-3.1
- GGUF sizes: https://huggingface.co/bartowski/Meta-Llama-3.1-8B-Instruct-GGUF

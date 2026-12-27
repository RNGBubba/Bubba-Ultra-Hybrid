# meta-llama/Llama-3.2-3B-Instruct

Batch 3 report (Llama family). Research date: December 17, 2026. Read-only study; no model was loaded or run on the target PC.

## 1. Identity and licence

| Item | Value |
|---|---|
| HF repo id | `meta-llama/Llama-3.2-3B-Instruct` |
| Author | Meta |
| Release date | September 25, 2024 |
| Params | 3.21B, **dense** |
| Licence | Llama 3.2 Community License Agreement |
| Gated repo | Yes (Meta licence must be accepted on the HF page) |

**Rename / redistribute:** Allowed, with conditions. The licence permits commercial and research use. If you distribute the model or a derivative: (1) include a copy of the agreement, (2) prominently display "Built with Llama" on the product UI or documentation, (3) keep the `Notice` file, (4) the derived model's name must begin with "Llama", (5) the Acceptable Use Policy applies. If a product has more than 700 million monthly active users on the release date of the model, Meta must grant a separate licence. **Private use (not distributed) is not distribution**, so Bubba can use it locally under any internal name (e.g. BubbaAI). If the weights or a derived model are shared or sold, the model name must start with "Llama".

## 2. Architecture

- Layers: 28. Hidden size: 3072. Intermediate size: 8192. 
- Attention: Grouped-Query Attention (GQA), 24 query heads, 8 KV heads, head_dim 128. RoPE theta 500,000.
- MoE: none. MTP: none. Hybrid / Mamba / GDN / MLA: none. Sliding window: none (full attention on all layers).
- Context length: 128K (131,072 tokens).
- Vocab: 128,256. Tokenizer: Llama 3 tiktoken-style BPE (with special tokens).
- Embeddings: tied input/output embeddings.

## 3. Benchmarks (as listed on the HF model card)

| Area | Benchmark | Score |
|---|---|---|
| General | MMLU | 63.4 |
| General | ARC-C | 78.6 |
| General | Hellaswag | 69.8 |
| General | GPQA | 32.8 |
| Instruction | IFEval | 77.4 |
| Reasoning | GSM8K | 77.7 |
| Reasoning | MATH | 48.0 |
| Multilingual | MGSM | 58.2 |
| Tool calling | BFCL V2 | 67.0 |
| Agentic | Nexus | 34.3 |
| Long context | InfiniteBench En.QA | 19.8 |
| Long context | InfiniteBench En.MC | 63.3 |
| Long context | NIH multi-needle | 84.7 |

No HumanEval / MBPP coding score is published on the card. Long-context scores are weak: 128K training context does not mean good retrieval across 128K.

Links: https://huggingface.co/meta-llama/Llama-3.2-3B-Instruct

## 4. Download size

| Format | Size |
|---|---|
| bf16 (original safetensors, 3.21B × 2 B + files) | ~6.4 GB |
| Q4_K_M GGUF (bartowski / unsloth) | 2.02 GB |
| Q8_0 GGUF | 3.42 GB |

## 5. KV cache and total VRAM

Formula (fp16 KV, 2 bytes per value):
`KV bytes/token = 2 (K and V) × layers × KV heads × head_dim × 2 bytes`
= 2 × 28 × 8 × 128 × 2 = **114,688 B/token (112 KiB)**.
`KV GB = bytes/token × tokens / 10^9`. Total VRAM = Q4 weights + KV + ~0.7 GB runtime overhead.

| Context | KV fp16 GB | Total VRAM Q4 + KV + 0.7 GB |
|---|---|---|
| 4k (4,096) | 0.47 | **3.19 GB** |
| 32k (32,768) | 3.76 | **6.48 GB** |
| 128k (131,072) | 15.03 | 17.75 GB (does not fit 12 GB card) |
| 256k (262,144) | 30.07 | 32.79 GB (does not fit) |

KV dtype note: llama.cpp can use Q8_0 or Q4_0 KV cache. Q8 KV halves the numbers (128k ≈ 7.5 GB, which fits on the 12 GB card with weights; 256k Q8 ≈ 15 GB does not). Q4 KV quarters them (256k ≈ 7.5 GB, fits, but quality drops — test needle tests before trusting it). The table above uses fp16, the default.

## 6. Speed estimates on the RTX 3060 12 GB + i5-6600K + 32 GB RAM

**Formula (decode):** `tok/s ≈ BW_eff / bytes_read_per_token`, where `bytes_read_per_token ≈ weights read + KV read at context`. RTX 3060 peak 360 GB/s; at 65–80 % real efficiency BW_eff = **234–288 GB/s**. CPU/RAM path used for models that do not fit VRAM: about 20–30 GB/s effective (i5-6600K dual-channel DDR4 peak is ~34 GB/s).
**Formula (prompt read):** `tok/s ≈ F_eff / (2 × active_params)`. For a fully VRAM-resident Q4 model F_eff ≈ 8–15 TFLOPS on an RTX 3060. With CPU/offload it drops to ~0.05–0.15 TFLOPS.

These are **estimates only** (not measured). The whole model (2.02 GB Q4) fits in VRAM.

| Context | Output tok/s (estimate) | Prompt read tok/s (estimate) | Main cost |
|---|---|---|---|
| 4k | **94–116** | **1,246–2,336** | 2.02 GB weights + 0.47 GB KV per token |
| 32k | **40–50** | ~1,000–1,900 (estimate) | 2.02 GB weights + 3.76 GB KV per token |
| 128k (Q8 KV only) | **25–30** (estimate) | ~600–1,200 (estimate) | Read = 2.02 GB weights + 7.52 GB Q8 KV = 9.54 GB → 234–288 ÷ 9.54 = 25–30 tok/s |
| 256k (Q4 KV only) | **25–30** (estimate) | ~500–1,000 (estimate) | Read = 2.02 GB weights + 7.52 GB Q4 KV = 9.54 GB → 234–288 ÷ 9.54 = 25–30 tok/s |

All output rows use the same formula (BW_eff 234–288 GB/s ÷ bytes read per token). Real llama.cpp numbers on a 3060 are usually a little below the bandwidth ceiling due to kernel overhead and sampling; expect the lower half of each range.

## 7. What you can edit

| Change | Easy? | Notes |
|---|---|---|
| Rename model | Easy | Private use free; distributed derivative name must start with "Llama" |
| Edit weights (merge, abliterate, finetune) | Medium | LoRA/QLoRA fits on the card (see §10) |
| Edit experts | N/A | Dense model, no experts |
| Remove / prune layers | Medium | 28 layers; pruning a 3B dense model usually hurts reasoning a lot |
| Change attention (e.g. add sliding window, change KV heads) | Hard | Needs attention code changes and retraining; GQA 24/8 is standard, well supported |
| KV cache layout / quantize KV | Easy | llama.cpp `-ctk q8_0 -ctv q8_0` or q4_0; no retraining |
| Edit tokenizer / add tokens | Medium | 128,256 vocab; add tokens then resize embeddings and brief finetune |
| Edit embeddings | Medium | Tied embeddings; must resize and train |
| Extend context | Medium–Hard | Already trained to 128K. Going past 128K needs RoPE scaling (YaRN) and a long-context finetune; quality at >128K untested |
| Full retrain | Very hard | 3.21B × 6 bytes ≈ 19 GB optimizer+weights in bf16 AdamW; needs cloud GPUs |
| Partial retrain | Medium | LoRA on attention/MLP fits the card |

## 8. What it already has

| Feature | Present? |
|---|---|
| MoE | No |
| Hybrid attention | No |
| MTP (multi-token prediction) | No |
| Reasoning mode | No explicit thinking toggle (Llama 3.2 3B is not a reasoning model) |
| Tool calling | Yes, Llama 3.1/3.2 JSON tool-call format (`ipython` role supported) |
| Vision / audio | No. The vision variant is `Llama-3.2-11B-Vision-Instruct` (different model) |
| Long context | 128K training context (but weak retrieval scores, see §3) |
| Chat template | Yes, Llama 3 chat template with `tools` support |
| Languages | 8 supported languages (English, German, French, Italian, Portuguese, Hindi, Spanish, Thai) |

## 9. Limits / what cannot be added

- **Architecture:** dense 28-layer transformer; no MoE, so no cheap way to get a 10× active-parameter trick. Small size caps reasoning and coding quality.
- **Context:** hard ceiling 128K with current RoPE. 256k KV in fp16 (30 GB) cannot fit the card; only with 4-bit KV cache and reduced quality. Training data for long context is 128K max.
- **Skills it never trained for:** strong agentic workflows, multi-step tool use, long-horizon coding. BFCL V2 67.0 and Nexus 34.3 are far below bigger models. Not a reasoning model (no thinking mode). No vision.
- **Licence:** derivative model name must begin with "Llama" when distributed; "Built with Llama" notice required; 700M MAU clause; AUP.
- **Tooling gaps:** full support in llama.cpp, transformers and Unsloth. No gaps found.

## 10. Fine-tune support on the RTX 3060 12 GB

Unsloth general requirements (https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements):
- 3B model: **QLoRA ≈ 3.5 GB VRAM**, **16-bit LoRA ≈ 8 GB VRAM**. Both fit on the 12 GB card with room for the OS display.
- Unsloth Llama 3.1/3.2 guide: https://docs.unsloth.ai/models/llama-3.1 — `load_in_4bit=True` QLoRA is the recommended path on 12 GB.
- Full bf16 finetune does not fit (weights 6.4 GB + gradients + AdamW states ≈ 32–45 GB).

## 11. Fit with Bubba

| Bubba need | Fit | Why |
|---|---|---|
| Memory | Weak | No dedicated memory; small model forgets. Use it as a fast sidecar, not the memory store |
| Coding | Weak | No official HumanEval; 3B class is below 8B for code |
| Agentic workflow | Weak | Nexus 34.3; short-horizon only |
| Sub-agents | **Good** | Fast (94–116 tok/s at 4k, estimate), 2 GB Q4; can run as a cheap router/classifier/utility sub-agent beside a bigger model |
| Reasoning | Weak | Not a reasoning model; GSM8K 77.7 / MATH 48.0 |
| Tool usage | Okay | BFCL V2 67.0, JSON tool format works; simple 1–2 step calls only |

**Sidecar fit:** memory system — poor as main memory model; J-Space — usable as a fast classifier/embedding-side helper; graph RAG — good as a cheap query-rewriter/summarizer, but low long-context fidelity; **256k context — only with 4-bit KV cache, not recommended**; 128k fits with Q8 KV.

**Verdict:** good lightweight utility sub-agent / draft model (for speculative decoding of an 8B) on this card, not a base for the Ultra Hybrid core. Meets the 50 tok/s minimum at 4k, fails at 32k on the low end.

## 12. Sources

- HF model card: https://huggingface.co/meta-llama/Llama-3.2-3B-Instruct
- Config: https://huggingface.co/meta-llama/Llama-3.2-3B-Instruct/raw/main/config.json
- Licence: https://huggingface.co/meta-llama/Llama-3.2-3B-Instruct/raw/main/LICENSE
- Llama 3.2 model card / announcement: https://ai.meta.com/blog/llama-3-2-connect-2024-vision-edge-mobile-devices/
- Unsloth requirements: https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
- GGUF sizes: https://huggingface.co/bartowski/Llama-3.2-3B-Instruct-GGUF

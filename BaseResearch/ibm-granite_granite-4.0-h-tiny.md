# ibm-granite/granite-4.0-h-tiny

Batch 4 report. Machine target: Windows 10, RTX 3060 12 GB (360 GB/s), i5-6600K, 32 GB RAM, CUDA 13.5, llama.cpp/GGUF, QLoRA/bf16 LoRA. Speed numbers are **estimates** unless marked measured. GB = 10^9 bytes.

## 1. Identity and licence

| Field | Value |
|---|---|
| HF repo id | `ibm-granite/granite-4.0-h-tiny` |
| Base model | `Granite-4.0-H-Tiny-Base` (per card) |
| Author | Granite Team, IBM |
| Release date | October 2, 2025 (card) |
| Licence (exact) | Apache 2.0 |
| Rename allowed | Yes (Apache 2.0; keep licence, state changes, no IBM trademark endorsement). |
| Redistribute allowed | Yes, commercial and non-commercial. |
| Open data note | Instruction data: open permissive datasets + internal synthetic sets. Base pretraining data not fully listed as one open corpus. Weights + code open. |

## 2. Architecture (config.json, transformers 4.56.0; card architecture table)

- Params: **7B total, 1B active** (MoE). Card table: H Tiny MoE = 7B total / 1B active.
- `GraniteMoeHybridForCausalLM`. Decoder-only **hybrid**: 40 layers total = **36 Mamba2 layers + 4 attention layers** (attention at config indices 5, 15, 25, 35). Mamba/attention pattern is effectively 9:1 (IBM blog: Mamba-2 and transformer blocks in a 9:1 ratio).
- Hidden size 1536. Attention: 12 heads, 4 KV heads (GQA, head_dim 128), **NoPE** on attention layers (no RoPE).
- Mamba2 per layer: 48 heads, head dim 64, state size 128, expand 2, conv width 4, chunk 256.
- MoE: **64 experts per layer, top-6 active**, expert hidden 512, plus a **shared expert** (shared intermediate 1024). SwiGLU, RMSNorm, shared input/output embeddings (tied).
- Embedding multiplier 12, residual multiplier 0.22, logits scaling 6, attention multiplier 0.0078125.
- No sliding window (attention layers are full attention on 128K), no MTP.
- Context length: 131072 (128K).
- Vocab: 100352. Tokenizer: Granite byte-level BPE; chat format `<|start_of_role|>user<|end_of_role|>...<|end_of_text|>`, tools in `<tools>` / `<tool_call>`, default system prompt "You are a helpful assistant. Please ensure responses are professional, accurate, and safe." (added 2025-10-07).
- Recommended sampling: temperature 0.0, top_p 1.0, top_k 0 (Unsloth docs quoting IBM); max context window 131,072.

## 3. Benchmarks (from the HF card table; **H Tiny MoE** column)

| Skill | Benchmark | Granite-4.0-H-Tiny |
|---|---|---|
| General | MMLU (5-shot) | 68.65 |
| General | MMLU-Pro (5-shot CoT) | 44.94 |
| Reasoning | BBH (3-shot CoT) | 66.34 |
| Reasoning | AGI Eval | 62.15 |
| Science QA | GPQA | 32.59 |
| Chat | AlpacaEval 2.0 | 30.61 |
| IF | IFEval average | 81.44 |
| Chat | ArenaHard | 35.75 |
| Math | GSM8K | 84.69 |
| Math | Minerva Math | 69.64 |
| Math | DeepMind Math | 49.92 |
| Coding | HumanEval | 83 |
| Coding | HumanEval+ | 76 |
| Coding | MBPP | 80 |
| Coding | MBPP+ | 69 |
| Coding | CRUXEval-O | 39.63 |
| Coding | BigCodeBench | 41.06 |
| Tool calling | BFCL v3 | 57.65 |
| Multilingual | MMMLU | 61.87 |
| Safety | SALAD-Bench | 97.77 |
| Safety | AttaQ | 86.61 |

## 4. Download size

| Format | Size | Source |
|---|---|---|
| BF16 | 13.9 GB | `ibm-granite/granite-4.0-h-tiny-GGUF` BF16 row |
| GGUF Q4_K_M | 4.23 GB | official IBM GGUF repo |
| GGUF Q4_K_S | 4.0 GB | official IBM GGUF repo |
| GGUF Q8_0 | 7.39 GB | official IBM GGUF repo |
| GGUF Q2_K | 2.59 GB | official IBM GGUF repo |

Intro: "Granite-4.0-H-Tiny is a 7B parameter long-context instruct model". llama.cpp support confirmed: IBM blog says llama.cpp, vLLM, MLX and NexaML support Granite 4 Hybrid; official GGUF built with llama.cpp tag b11798, arch `granitehybrid`.

## 5. KV cache and VRAM (hybrid: small KV + fixed Mamba state)

Because only 4 of 40 layers are attention, the per-token KV cache is tiny.

Formula for attention layers (bf16):
`KV GB = tokens × attn_layers(4) × kv_heads(4) × head_dim(128) × 4 / 10^9`
Per token = 4 × 4 × 4 × 128 = 8,192 bytes = **8 KiB/token**.

Mamba2 recurrent state (fixed per sequence, does NOT grow with context):
`per Mamba layer = nheads(48) × head_dim(64) × d_state(128) × 2 bytes = 786,432 bytes = 0.75 MiB`
`36 layers × 0.75 MiB ≈ 27 MiB ≈ 0.028 GB` plus small conv state (~1 MiB) → **≈ 0.03 GB fixed per sequence**.

| Context | Attention KV bf16 | Fixed Mamba state | Total cache |
|---|---|---|---|
| 4k | 0.0335 GB (32 MiB) | 0.03 GB | 0.064 GB |
| 32k | 0.268 GB (256 MiB) | 0.03 GB | 0.30 GB |
| 128k | 1.074 GB (1 GiB) | 0.03 GB | 1.10 GB |
| 256k | 2.15 GB (2 GiB) | 0.03 GB | 2.18 GB |

Total VRAM, Q4_K_M 4.23 GB + cache + ~0.7 GB runtime (estimate):
- 4k: ~5.0 GB → fits 12 GB with ~7 GB spare.
- 32k: ~5.2 GB → fits easily.
- 128k: ~6.0 GB → fits easily. (256k is outside the 128K max_position_embeddings; cache would still be only ~7.1 GB total if extended.)

This is the **best cache-to-context ratio in batch 4**: 128K long context fits on the card with room for sidecars.

## 6. Speed estimate (Q4_K_M, llama.cpp CUDA)

MoE decode reads only the active path: 1B of 7B active ≈ 14% of params, plus always-read embeddings (tied, ~100352 × 1536) and routers/shared experts. Estimate active bytes read ≈ 0.75–0.95 GB per token from the 4.23 GB Q4 file (use 0.85 GB centre).

`tok/s ≈ (360 × eff) / (active_bytes_GB + cache_GB)`, eff 65–80% → 234–288 GB/s.

| Case | Bytes read/token (estimate) | Raw bandwidth tok/s | Practical estimate |
|---|---|---|---|
| 4k | 0.85 + 0.06 = 0.91 GB | 257–316 | **~150–280 tok/s** |
| 32k | 0.85 + 0.30 = 1.15 GB | 203–250 | **~120–220 tok/s** |
| 128k | 0.85 + 1.10 = 1.95 GB | 120–148 | **~80–130 tok/s** |

Practical range is lowered for MoE kernel overhead and Mamba scan cost. Label: estimate only.

Prefill: compute-bound by the active parameters (1B active of 7B total, see §2), same method as the sibling `ibm-granite_granite-4.0-h-small.md` file: `tok/s ≈ F_eff / (2 × active_params)`. h-small's 700–1,600 tok/s at 9B active implies F_eff = 700 × 2 × 9B to 1,600 × 2 × 9B = **12.6–28.8 TFLOPS**. At 1B active: 12.6e12 / (2 × 1e9) ≈ 6,300 to 28.8e12 / (2 × 1e9) ≈ 14,400 → estimate **~6,300–14,400 tok/s at short prompt** (basis: 1B active params; MoE routing and Mamba scan cost pull this down). Counted on all 7B total params it would be 12.6e12 / (2 × 7e9) ≈ 900 to 28.8e12 / (2 × 7e9) ≈ 2,100 tok/s. At 128k, prefill is dominated by the 4 attention layers over long context plus Mamba scans — estimate **~500–1,500 tok/s** (estimate).

Verdict: **meets 50 tok/s everywhere including 128k** (estimate). Aspirational 200–300 tok/s: only the top of range at short context.

## 7. What can be edited

| Part | Ease | Notes |
|---|---|---|
| Weights | Medium–Hard | 7B total MoE; QLoRA fits on 12 GB (Unsloth supports Granite 4.0) |
| Experts | Medium | 64 experts, top-6, shared expert; config + code open; edit needs retraining |
| Layers | Hard | Mamba2/attention mix is set in config (`layer_types`) |
| Attention | Hard | only 4 attention layers, NoPE; changing needs retraining and Mamba-aware tooling |
| KV cache layout | Easy | tiny KV already; only 4 layers to quantize/manage; Mamba state is fixed-size |
| Tokenizer | Medium | vocab 100352, tokenizer files open |
| Embeddings | Medium | tied input/output embeddings (resizing needs care) |
| Context extension | Medium | 128K native; beyond 128K needs attention NoPE/Mamba extrapolation testing; 256k cache is only 2.18 GB but quality untested |
| Architecture changes | Hard | custom hybrid MoE (Mamba2 + attention + MoE); not a plain transformer |
| Full retrain | Very hard on this PC | not feasible; partial SFT/LoRA is the practical path |

## 8. What it already has

- MoE: yes (64 experts, top-6 + shared expert, 7B/1B active).
- Hybrid attention: yes — Mamba2 + attention 9:1, NoPE attention.
- MTP: no.
- Reasoning mode: no built-in thinking tags (Granite 4.0 is non-reasoning; Granite 4.2 added thinking).
- Tool calling: yes, trained (BFCL v3 57.65), `<tools>`/`<tool_call>` template.
- Vision/audio: no.
- Long context: 128K native.
- Chat template: yes, with default system prompt and tool schema.
- Multilingual: 12 supported languages.

## 9. What cannot be added / limits

- 256k is beyond the 128K trained window; cache size would fit (~2.2 GB) but quality at 256k is untested (no long-context training data evidence beyond 128K).
- No native reasoning mode (use Granite 4.2-8b or fine-tune thinking in).
- No vision/audio.
- Mamba2 hybrid edits are harder than plain transformers; custom architecture changes are research-level.
- Tool-calling template differs from OpenAI JSON style (XML `<tool_call>`); llama.cpp `--jinja` handles the chat template.
- Base pretraining data not published as a full open corpus; instruction data partly internal synthetic.
- Unsloth note: Granite 4.0 H-Micro dense is offered "when Mamba2 isn't fully supported" — implies some tools lag on Mamba2 hybrid kernels. Unsloth states it supports all Granite 4.0 models for fine-tuning, and micro/tiny fit comfortably in a 15 GB T4.

## 10. Fine-tune support on the RTX 3060 12 GB

| Method | Minimum VRAM | Source | Fits 12 GB? |
|---|---|---|---|
| QLoRA 4-bit (7B row; all experts loaded) | 5 GB | Unsloth requirements table | Yes (Unsloth: tiny fits comfortably in 15 GB T4) |
| LoRA 16-bit (7B row) | 19 GB | Unsloth requirements table | No |
| Unsloth support | "Unsloth now supports all Granite 4.0 models including nano, micro, tiny and small for fine-tuning." | Unsloth Granite 4.0 docs | Yes |

Fine-tuning a Mamba2-hybrid MoE at 2k–4k seq on 12 GB should fit (QLoRA 4-bit + small batch); verify with `max_seq_length=2048` first.

## 11. Fit with BubbaAI

- Memory: very good. 128K native with tiny KV (1.1 GB at 128k) and no offload. 128K is the closest fit to the 256k goal among models that fit the card.
- Coding: good (HumanEval 83, BigCodeBench 41.06, MBPP+ 69).
- Agentic workflow: medium-good; fast enough for multi-step loops; BFCL v3 57.65.
- Sub-agents: excellent; 150–280 tok/s at 4k estimate makes it the best sub-agent runner in batch 4.
- Reasoning: medium-low (BBH 66.34, GPQA 32.59, no thinking mode).
- Tool usage: good (BFCL v3 57.65, trained with tool template).

Sidecar fit: best fit. At Q4 + 128k context ~6 GB VRAM leaves ~6 GB for memory sidecar / J-Space / graph RAG embeddings, or those on the 32 GB RAM. 256k would need testing beyond trained 128K.

Overall: **top recommendation from batch 4 for a fast local hybrid on this card** (speed + 128K + MoE + tools), with the gap being reasoning mode (fill with Granite 4.2-8b or a reasoning sub-agent) and 256k (not trained).

## 12. Sources

- HF card: https://huggingface.co/ibm-granite/granite-4.0-h-tiny
- config.json: https://huggingface.co/ibm-granite/granite-4.0-h-tiny/raw/main/config.json
- Official GGUF (llama.cpp b11798): https://huggingface.co/ibm-granite/granite-4.0-h-tiny-GGUF
- IBM Granite 4.0 announcement (llama.cpp support, 9:1 hybrid): https://www.ibm.com/new/announcements/ibm-granite-4-0-hyper-efficient-high-performance-hybrid-models
- Unsloth Granite 4.0 docs: https://docs.unsloth.ai/models/tutorials/ibm-granite-4.0
- Unsloth requirements: https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
- RTX 3060 specs: https://www.techpowerup.com/gpu-specs/geforce-rtx-3060-12-gb.c3682

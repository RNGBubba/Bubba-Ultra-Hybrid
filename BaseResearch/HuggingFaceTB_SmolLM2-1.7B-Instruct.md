# HuggingFaceTB/SmolLM2-1.7B-Instruct

Batch 4 report. Machine target: Windows 10, RTX 3060 12 GB (360 GB/s), i5-6600K, 32 GB RAM, CUDA 13.5, llama.cpp/GGUF, QLoRA/bf16 LoRA. Speed numbers are **estimates** unless marked measured. GB = 10^9 bytes.

## 1. Identity and licence

| Field | Value |
|---|---|
| HF repo id | `HuggingFaceTB/SmolLM2-1.7B-Instruct` |
| Base checkpoint | `HuggingFaceTB/SmolLM2-1.7B` |
| Author | Hugging Face Smol Models Research (HuggingFaceTB) |
| Release date | November 2024; paper arXiv:2502.02737 published Feb 4, 2025 |
| Licence (exact) | Apache 2.0 |
| Rename allowed | Yes (Apache 2.0; keep licence, state changes, no Hugging Face endorsement). |
| Redistribute allowed | Yes. |
| Open data note | Weights open; SFT dataset `HuggingFaceTB/smoltalk` public; training code (nanotron, alignment-handbook) open; training configs open. Full pretraining corpus is a mix (FineWeb-Edu, DCLM, The Stack + curated math/code sets) that HF curates/releases in parts; not a full OLMo-style log release. |

## 2. Architecture (config.json, transformers 4.42.3; `LlamaForCausalLM`)

- Params: 1.71B total, **dense** (HF page shows 2B).
- Layers: 24. Hidden 2048. MLP 8192. Heads 32, **KV heads 32 (full MHA, head_dim 64)**.
- RoPE theta 130000, no rope scaling. Tied input/output embeddings. RMSNorm, SwiGLU.
- No sliding window, no MoE, no hybrid/Mamba, no MTP.
- Context: **8192 (8K) only** (`max_position_embeddings: 8192`).
- Vocab: 49152. Tokenizer: GPT-2-style byte-level BPE (`tokenizer.json`; llama.cpp has a dedicated `smollm` pre-tokenizer type; special tokens `<|im_start|>`, `<|im_end|>`).
- Chat template: ChatML-style `<|im_start|>role`.
- Training: 11T tokens (pretraining), 256 H100, SFT (smoltalk) + DPO (UltraFeedback). English primarily. Function calling supported via prompt template (`<tool_call>` JSON) — card documents it; BFCL 27%.

## 3. Benchmarks (from the HF model card)

| Skill | Benchmark | SmolLM2-1.7B-Instruct |
|---|---|---|
| IF | IFEval (prompt/inst avg) | 56.7 |
| Chat | MT-Bench | 6.13 |
| Writing | OpenRewrite-Eval | 44.9 |
| General | MMLU-Pro (MCF) | 19.3 |
| Reasoning | BBH (3-shot) | 32.2 |
| Reasoning | ARC average | 51.7 |
| Reasoning | HellaSwag | 66.1 |
| Math | GSM8K (5-shot) | 48.2 |
| Tool calling | BFCL Leaderboard | 27% |

Base model (card): HellaSwag 68.7, MMLU-Pro 19.4, GSM8K (5-shot) 31.0. Card comparison: Qwen2.5-1.5B-Instruct MMLU-Pro 24.2, BBH 35.3, GSM8K 42.8 (MT-Bench 6.52).

No HumanEval/LiveCodeBench, no GPQA, no long-context scores on card.

## 4. Download size

| Format | Size | Source |
|---|---|---|
| BF16 | 3.42 GB (F16 GGUF) | `bartowski/SmolLM2-1.7B-Instruct-GGUF` F16 3.42 GB |
| GGUF Q4_K_M | 1.06 GB | bartowski |
| GGUF Q4_K_L | 1.08 GB | bartowski |
| GGUF Q8_0 | 1.82 GB | bartowski |

llama.cpp: arch `llama`, supported (llama.cpp has `smollm` tokenizer pre-type). transformers: standard Llama class. Unsloth: `unsloth/SmolLM2-1.7B-Instruct` and 4-bit build exist.

## 5. KV cache and VRAM

Formula (bf16): `KV GB = tokens × layers × kv_heads × head_dim × 4 / 10^9`.
Per token = 4 × 24 × 32 × 64 = 196,608 bytes = **192 KiB/token** (full MHA, 32 KV heads).

| Context | KV bf16 | KV q8_0 (half) |
|---|---|---|
| 4k | 0.805 GB | 0.403 GB |
| 8k (max trained) | 1.61 GB | 0.805 GB |
| 32k (untrained) | 6.44 GB | 3.22 GB |
| 128k (untrained) | 25.77 GB | 12.88 GB |
| 256k (untrained) | 51.54 GB | 25.77 GB |

Total VRAM, Q4_K_M 1.06 GB + KV bf16 + ~0.5 GB runtime (estimate):
- 4k: ~2.4 GB → fits 12 GB with ~9.5 GB spare.
- 8k (max trained): ~3.2 GB → fits easily.
- 32k: ~8.0 GB → fits, but untrained context.
- 256k: ~53 GB → does not fit and is 32× trained context.

## 6. Speed estimate (Q4_K_M, llama.cpp CUDA)

Decode: `tok/s ≈ (360 × eff) / (weights_GB + KV_read_GB)`, eff 65–80% → 234–288 GB/s.

| Case | Bytes read/token | Output tok/s estimate |
|---|---|---|
| 4k | 1.06 + 0.81 = 1.87 GB | **125–154 tok/s** |
| 8k | 1.06 + 1.61 = 2.67 GB | **88–108 tok/s** |
| 32k (untrained) | 1.06 + 6.44 = 7.50 GB | **31–38 tok/s** |

Prefill: estimate **~4,000–8,000 tok/s at short prompt** (scaled from RTX 3060 anchors: measured 2,111–2,137 tok/s pp512 for 7B Q4_0, llama.cpp #15013; community 1–3B models on RTX 3060 reach ~184–212 tok/s decode on Llama 1B/3B Q4, tyolab/specpicks); **~1,000–2,500 tok/s at 8k** (estimate).

Verdict: **meets 50 tok/s easily at 4k and 8k** (estimate 125–154 / 88–108). Aspirational 200–300: not reached by this estimate (top 154 tok/s at 4k); only possible with a smaller quant or faster build. Super fast helper model.

## 7. What can be edited

| Part | Ease | Notes |
|---|---|---|
| Weights | Easy | 1.7B full FT might fit 12 GB at short seq with small batch; QLoRA and bf16 LoRA very easy |
| Experts | n/a (dense) | — |
| Layers / width | Hard | code/config open; retrain needed |
| Attention | Medium–Hard | MHA → GQA conversion would cut KV 4× but needs merge + SFT |
| KV cache layout | Easy | KV quant; flash attention |
| Tokenizer | Medium | 49152 vocab BPE |
| Embeddings | Medium | tied embeddings |
| Context extension | Medium–Hard | 8K trained, no rope scaling; needs RoPE/YaRN + long SFT |
| Architecture changes | Hard | nanotron public but small-model retrain is more feasible than big ones (still costly) |
| Full retrain | Hard but less impossible than 7B+ | 1.7B pretrain from scratch still far beyond one 12 GB card |

## 8. What it already has

- MoE: no. Hybrid attention: no. MTP: no.
- Reasoning mode: no built-in thinking.
- Tool calling: basic — prompt-based `<tool_call>` JSON (BFCL 27%), no dedicated tool training beyond that.
- Vision/audio: no.
- Long context: **8K only**.
- Chat template: yes (ChatML style).
- Multilingual: English primarily.

## 9. What cannot be added / limits

- 8K context is the hard limit; 256k goal impossible (KV alone 51.5 GB at 256k, and untrained).
- Weak reasoning, knowledge and tool calling (BBH 32.2, MMLU-Pro 19.3, BFCL 27%).
- MHA with 32 KV heads gives 192 KiB/token — worse cache efficiency than models 2× its size (SmolLM3-3B is 72 KiB/token).
- No HumanEval/coding score published; card notes factual errors and bias.
- Tied embeddings.
- Unsloth supports it; llama.cpp supports it natively.

## 10. Fine-tune support on the RTX 3060 12 GB

| Method | Minimum VRAM | Source | Fits 12 GB? |
|---|---|---|---|
| QLoRA 4-bit (≤3B row) | 3.5 GB | Unsloth requirements (3B is the smallest row) | Yes, very comfortable (could train long sequences) |
| LoRA 16-bit | ~8 GB (3B row) | Unsloth requirements | Yes at short context |
| Full FT (1.7B bf16 + optimizer states ~20+ GB) | not listed for 1.7B | — | No on 12 GB (estimate) |

Unsloth: `unsloth/SmolLM2-1.7B-Instruct-unsloth-bnb-4bit` exists; QLoRA fits with ~8 GB headroom.

## 11. Fit with BubbaAI

- Memory: low (8K max; rely on sidecar retrieval for memory).
- Coding: low (no published coding score).
- Agentic workflow: low (BFCL 27%, 8K context).
- Sub-agents: very good as a tiny fast utility model (125–154 tok/s at 4k estimate, 2.4 GB VRAM): classification, extraction, routing, summarization of short chunks.
- Reasoning: low (BBH 32.2).
- Tool usage: low (BFCL 27%).

Sidecar fit: excellent memory headroom (~9.5 GB free at 4k Q4) for memory system/J-Space/graph RAG, but the model can only consume short retrieved chunks (8K). 256k impossible. Good as background helper, not as main brain.

## 12. Sources

- HF card: https://huggingface.co/HuggingFaceTB/SmolLM2-1.7B-Instruct
- config.json: https://huggingface.co/HuggingFaceTB/SmolLM2-1.7B-Instruct/raw/main/config.json
- Paper: https://huggingface.co/papers/2502.02737
- bartowski GGUF: https://huggingface.co/bartowski/SmolLM2-1.7B-Instruct-GGUF
- SmolTalk dataset: https://huggingface.co/datasets/HuggingFaceTB/smoltalk
- Unsloth requirements: https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
- RTX 3060 specs: https://www.techpowerup.com/gpu-specs/geforce-rtx-3060-12-gb.c3682
- RTX 3060 community runs: https://www.tyolab.com/blog/2026/05/11-64gb-ram-12gb-vram-the-honest-local-llm-benchmark , https://specpicks.com/reviews/llama-cpp-vs-ollama-vs-lm-studio-rtx-3060-2026

# microsoft/Phi-4-mini-instruct

Batch 4 report. Machine target: Windows 10, RTX 3060 12 GB (360 GB/s), i5-6600K, 32 GB RAM, CUDA 13.5, llama.cpp/GGUF, QLoRA/bf16 LoRA. Speed numbers are **estimates** unless marked measured. GB = 10^9 bytes.

## 1. Identity and licence

| Field | Value |
|---|---|
| HF repo id | `microsoft/Phi-4-mini-instruct` |
| Author | Microsoft Research |
| Release date | February 2025 (card "Release date: February 2025"; paper arXiv:2503.01743 published Mar 3, 2025) |
| Licence (exact) | MIT (`LICENSE` file in repo) |
| Rename allowed | Yes. MIT allows modify, rename, redistribute, commercial use; keep copyright + permission notice. Card: "Nothing contained in this Model Card should be interpreted as or deemed a restriction or modification to the license." Do not use Microsoft trademarks/logos in a way that implies sponsorship. |
| Redistribute allowed | Yes (MIT). |
| Open data note | Weights + training description open; training data is synthetic + filtered public web + 5T tokens, not released as an open corpus; no training code/logs. Not "fully open" like OLMo. |

## 2. Architecture (config.json, transformers 4.49.0; `Phi3ForCausalLM`)

- Params: 3.8B total, **dense** (HF page shows 4B).
- Layers: 32. Hidden 3072. MLP 8192. Heads 24, KV heads 8 (GQA, head_dim 128).
- Shared input/output embedding (`tie_word_embeddings: true`). Partial rotary factor 0.75.
- Position: RoPE theta 10000, LongRoPE scaling (`type: longrope`, original_max_position_embeddings 4096, max_position_embeddings 131072 with long/short factor lists).
- `sliding_window: 262144` in config (larger than context → effectively full attention on all 32 layers).
- No MoE, no Mamba/hybrid, no MTP.
- Context: 131072 (128K).
- Vocab: 200064 (card: "up to 200064 tokens"). Tokenizer: tiktoken-based BPE (o200k/gpt-4o lineage; config `auto_map` points AutoTokenizer to `Xenova/gpt-4o`), placeholder tokens for fine-tuning available.
- Tied embeddings: yes.
- Chat template: Phi-4 chat format (`<|system|>...<|end|><|user|>...<|assistant|>`). Card says "dedicated function-calling format"; release notes mention improved function calling.
- Training: 512 A100-80G, 21 days, 5T tokens, trained Nov–Dec 2024, cutoff June 2024. 23 supported languages.

## 3. Benchmarks (from the HF model card)

| Skill | Benchmark | Phi-4-mini-instruct |
|---|---|---|
| General | MMLU (5-shot) | 67.3 |
| General | MMLU-Pro (0-shot CoT) | 52.8 |
| Reasoning | BigBenchHard (0-shot CoT) | 70.4 |
| Reasoning | ARC Challenge | 83.7 |
| Reasoning | GPQA (0-shot CoT) | 25.2 |
| Chat | Arena Hard | 32.8 |
| Math | GSM8K (8-shot CoT) | 88.6 |
| Math | MATH (0-shot CoT) | 64.0 |
| Multilingual | Multilingual MMLU | 49.3 |
| Multilingual | MGSM | 63.9 |
| QA | TruthfulQA (MC2) | 66.4 |
| QA | BoolQ | 81.2 |
| Coding | HumanEval (0-shot) † | 74.4 |
| Coding | MBPP (3-shot) † | 65.3 |
| Tool calling | BFCL † | 70.3 |

† Not in the HF card tables. Microsoft's own Function Calling and Code Generation tables publish these scores for Phi-4-mini-instruct: BFCL 70.3, HumanEval (0-shot) 74.4, MBPP (3-shot) 65.3. Source: NVIDIA build.nvidia.com page for `microsoft/phi-4-mini-instruct` (reproduces Microsoft's tables; https://build.nvidia.com/microsoft/phi-4-mini-instruct) and the Phi-4-mini tech report (https://arxiv.org/html/2503.01743v2). Card comparison: Phi-3.5-mini overall 60.5, Phi-4-mini 63.5, Qwen2.5-7B-Instruct 67.9.

## 4. Download size

| Format | Size | Source |
|---|---|---|
| BF16 | ~7.6 GB (3.8B × 2 bytes) | computed; HF shows 4B params |
| GGUF Q4_K_M | 2.49 GB | `bartowski/microsoft_Phi-4-mini-instruct-GGUF` (also `unsloth/Phi-4-mini-instruct-GGUF`) |
| GGUF Q4_K_S | 2.34 GB | bartowski |
| GGUF Q8_0 | 4.08 GB | bartowski |

llama.cpp: arch `phi3`, supported (230+ quantized repos linked from card). Unsloth: has bug-fixed `unsloth/Phi-4-mini-instruct` and 4-bit build; listed in Unsloth model mapper.

## 5. KV cache and VRAM

Formula (bf16): `KV GB = tokens × layers × kv_heads × head_dim × 4 / 10^9`.
Per token = 4 × 32 × 8 × 128 = 131,072 bytes = 128 KiB/token.

| Context | KV bf16 | KV q8_0 (half) |
|---|---|---|
| 4k | 0.537 GB | 0.268 GB |
| 32k | 4.29 GB | 2.15 GB |
| 128k | 17.18 GB | 8.59 GB |
| 256k | 34.36 GB | 17.18 GB |

Total VRAM, Q4_K_M 2.49 GB + KV bf16 + ~0.7 GB runtime (estimate):
- 4k: ~3.7 GB → fits 12 GB with ~8 GB spare.
- 32k: ~7.5 GB → fits 12 GB.
- 64k: ~11.9 GB → borderline; with q8_0 KV 2.49 + 4.29 + 0.7 = ~7.5 GB → fits.
- 128k: ~20.4 GB → does not fit (q8_0 KV ~11.8 GB → borderline tight).
- 256k: KV alone is 17.2–34.4 GB → does not fit.

## 6. Speed estimate (Q4_K_M, llama.cpp CUDA)

Decode: `tok/s ≈ (360 × eff) / (weights_GB + KV_read_GB)`, eff 65–80% → 234–288 GB/s.

| Case | Bytes read/token | Output tok/s estimate |
|---|---|---|
| 4k | 2.49 + 0.54 = 3.03 GB | **77–95 tok/s** |
| 32k | 2.49 + 4.29 = 6.78 GB | **35–42 tok/s** |
| 64k | 2.49 + 8.59 = 11.08 GB | **21–26 tok/s** |
| 128k | 2.49 + 17.18 = 19.67 GB | **12–15 tok/s** |

Prefill: estimate **~1,800–3,800 tok/s at short prompt** (direct scaling from measured ~2,100 tok/s for 7B Q4_0 on RTX 3060, llama.cpp #15013; a measured community run gives Phi-3.5-mini Q8_0 pp512 ~1,400 tok/s, tg128 ~72 tok/s); **~500–1,200 tok/s at 32k** (estimate).

Verdict: **meets 50 tok/s up to roughly 16k–32k context** (estimate); at 32k range is 35–42 (below floor). Aspirational 200–300: no. Fastest dense 3.8B option for short-context work.

## 7. What can be edited

| Part | Ease | Notes |
|---|---|---|
| Weights | Medium | 3.8B full FT not on 12 GB; QLoRA/bf16 LoRA easy (fits 12 GB) |
| Experts | n/a (dense) | — |
| Layers / width | Hard | Phi-3 code open (MIT); retrain needed |
| Attention | Medium | LongRoPE + partial rotary; retrain for changes |
| KV cache layout | Easy | GQA 8 KV heads; KV quant |
| Tokenizer | Medium | tokenizer files open; 200064 vocab; placeholder tokens |
| Embeddings | Medium | tied embeddings: editing input embedding also edits output layer |
| Context extension | Medium | 128K via LongRoPE; 128k→256k needs LongRoPE retuning + long-context SFT |
| Architecture changes | Hard | MIT code, but no open pretraining data |
| Full retrain | Very hard on this PC | no open pretraining corpus |

## 8. What it already has

- MoE: no. Hybrid attention: no (plain GQA). MTP: no.
- Reasoning mode: no built-in thinking (the sibling `Phi-4-mini-reasoning` is the thinking model).
- Tool calling: function-calling support in chat template; release notes mention improved function calling; BFCL 70.3 published by Microsoft (not in the HF card tables; source in §3).
- Vision/audio: no (Phi-4-multimodal is separate).
- Long context: 128K (LongRoPE).
- Chat template: yes.
- Multilingual: 23 languages.

## 9. What cannot be added / limits

- 256k not native; KV memory on 12 GB blocks it anyway.
- No reasoning mode; no vision/audio; no MoE.
- Card: capacity-limited factual knowledge, recommends RAG; long chats can drift/repeat.
- Limited Python-centric code training (mostly Python packages); verify other languages.
- Tied embeddings limit embedding-only edits.
- Training data and training code not open (MIT weights only).
- llama.cpp `phi3` arch supported; Unsloth has known quirk history for Phi-4-mini fine-tuning (GitHub issue #3088, workaround `UNSLOTH_COMPILE_DISABLE=1`); Unsloth now ships a bug-fixed 4-bit build.

## 10. Fine-tune support on the RTX 3060 12 GB

| Method | Minimum VRAM | Source | Fits 12 GB? |
|---|---|---|---|
| QLoRA 4-bit (3B row) | 3.5 GB | Unsloth requirements | Yes, comfortably (up to ~8k–16k seq) |
| LoRA 16-bit (3B row) | 8 GB | Unsloth requirements | Yes at short context (1k–4k) |
| Full FT | — | — | No on 12 GB |

Unsloth: `unsloth/Phi-4-mini-instruct` (bug-fixed) and `unsloth/Phi-4-mini-instruct-unsloth-bnb-4bit` exist; mapper lists them.

## 11. Fit with BubbaAI

- Memory: good (128K native, fast at 4k–32k; 128k context doesn't fit card).
- Coding: medium (HumanEval 74.4, MBPP 65.3 from Microsoft's tables, not in HF card; card says strong reasoning in code/math/logic).
- Agentic workflow: medium (fast small model; function calling present).
- Sub-agents: excellent — 77–95 tok/s at 4k (estimate), 3.7 GB VRAM leaves ~8 GB for other sub-agents/sidecar.
- Reasoning: good for size (BBH 70.4, MATH 64.0, GSM8K 88.6) without thinking mode.
- Tool usage: medium (function-call format; BFCL 70.3 published by Microsoft, not in HF card).

Sidecar fit: excellent. At Q4 + 4k ~3.7 GB leaves ~8 GB VRAM; at 32k ~7.5 GB leaves ~4.5 GB. 256k not viable (KV 34 GB). Good fast worker/sub-agent model, paired with Granite 4.0-h-tiny or Granite 4.2-8b for long context and agentic.

## 12. Sources

- HF card: https://huggingface.co/microsoft/Phi-4-mini-instruct
- config.json: https://huggingface.co/microsoft/Phi-4-mini-instruct/raw/main/config.json
- Tech report: https://huggingface.co/papers/2503.01743 (HTML: https://arxiv.org/html/2503.01743v2)
- NVIDIA build page (Microsoft Function Calling and Code Generation tables): https://build.nvidia.com/microsoft/phi-4-mini-instruct
- bartowski GGUF: https://huggingface.co/bartowski/microsoft_Phi-4-mini-instruct-GGUF
- Unsloth bug-fixed model: https://huggingface.co/unsloth/Phi-4-mini-instruct
- Unsloth issue #3088: https://github.com/unslothai/unsloth/issues/3088
- Unsloth mapper: https://github.com/unslothai/unsloth/blob/main/unsloth/models/mapper.py
- Unsloth requirements: https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
- RTX 3060 specs: https://www.techpowerup.com/gpu-specs/geforce-rtx-3060-12-gb.c3682

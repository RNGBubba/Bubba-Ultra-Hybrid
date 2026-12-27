# HuggingFaceTB/SmolLM3-3B

Batch 4 report. Machine target: Windows 10, RTX 3060 12 GB (360 GB/s), i5-6600K, 32 GB RAM, CUDA 13.5, llama.cpp/GGUF, QLoRA/bf16 LoRA. Speed numbers are **estimates** unless marked measured. GB = 10^9 bytes.

## 1. Identity and licence

| Field | Value |
|---|---|
| HF repo id | `HuggingFaceTB/SmolLM3-3B` |
| Base checkpoint | `HuggingFaceTB/SmolLM3-3B-Base` |
| Author | Hugging Face Smol Models Research (HuggingFaceTB) |
| Release date | July 2025 (blog post dated 2025-07-08; GGUF repo updated Jul 8, 2025) |
| Licence (exact) | Apache 2.0 |
| Rename allowed | Yes (Apache 2.0; keep licence, state changes, no Hugging Face endorsement). |
| Redistribute allowed | Yes. |
| "Fully open" claim check | Card: "Fully open model: open weights + full training details including public data mixture and training configs" + "EU Summary of Public Content". This is open weights + data recipe/configs (not full OLMo-style logs of every step). Training code: nanotron, datatrove, TRL, lighteval (all open repos). |

## 2. Architecture (config.json, transformers ≥ 4.53; `SmolLM3ForCausalLM`)

- Params: 3.08B total (3,075,098,624 counted from GGUF tensors), **dense**.
- Layers: 36. Hidden 2048. MLP 11008. Heads 16, KV heads 4 (GQA, head_dim 128).
- **NoPE** on every 4th layer (`no_rope_layer_interval: 4`, `no_rope_layers` zeros at indices 3,7,...,35 → 9 NoPE layers, 27 RoPE layers). Trained context 65536 (64K). RoPE theta 5,000,000.
- Tied input/output embeddings. No sliding window (full attention, 36 of 36 layers). RMSNorm, SwiGLU.
- No MoE, no Mamba/hybrid, no MTP.
- Context: `max_position_embeddings` 65536 (64K trained). Card: supports up to **128k with YaRN** (`rope_scaling: {factor: 2.0, original_max_position_embeddings: 65536, type: yarn}` → 131072); card also mentions 256k with YaRN (factor 4) as configuration option, not trained.
- Vocab: 128256. Tokenizer: **Llama 3.2 tokenizer** used as-is with `bos_token` removed (byte-level BPE, tiktoken base + multilingual tokens; confirmed by HF author comment on blog).
- Reasoning: dual mode — extended thinking **on by default**; disable with system prompt `/no_think` or `enable_thinking=False` in `apply_chat_template`.
- Tool calling: XML tool calling via chat template `xml_tools=tools`; BFCL scores published.
- Recommended sampling: temperature 0.6, top_p 0.95.
- Languages: 6 native (English, French, Spanish, German, Italian, Portuguese) + some Arabic/Chinese/Russian data. Pretrained on 11.2T tokens; midtraining 140B reasoning tokens; APO alignment.

## 3. Benchmarks (from the HF model card)

No extended thinking:

| Skill | Benchmark | SmolLM3-3B |
|---|---|---|
| Math | AIME 2025 | 9.3 |
| Math | GSM-Plus | 72.8 |
| Coding | LiveCodeBench v4 | 15.2 |
| Reasoning/science | GPQA Diamond | 35.7 |
| IF | IFEval | 76.7 |
| Chat | MixEval Hard | 26.9 |
| Tool calling | BFCL | 92.3 |
| Multilingual | Global MMLU | 53.5 |

Extended thinking:

| Skill | Benchmark | SmolLM3-3B (thinking) |
|---|---|---|
| Math | AIME 2025 | 36.7 |
| Math | GSM-Plus | 83.4 |
| Coding | LiveCodeBench v4 | 30.0 |
| Reasoning/science | GPQA Diamond | 41.7 |
| IF | IFEval | 71.2 |
| Chat | MixEval Hard | 30.8 |
| Tool calling | BFCL | 88.8 |
| Multilingual | Global MMLU | 64.1 |

Base model long context (card): Ruler 32k 76.35, Ruler 64k 67.85, Ruler 128k 61.03 (with YaRN). Card comparison: Qwen3-4B AIME 2025 58.8, LCB v4 52.9 (think); SmolLM3 is strong for 3B especially in tool calling (BFCL 92.3).

## 4. Download size

| Format | Size | Source |
|---|---|---|
| BF16 | 6.16 GB (F16 GGUF) | `ggml-org/SmolLM3-3B-GGUF` (F16 6.16 GB) |
| GGUF Q4_K_M | 1.92 GB (4.98 bits/weight) | ggml-org GGUF page (via zxo.com snapshot of HF header) |
| GGUF Q8_0 | ~3.3 GB | ggml-org/mini-gguf repo ladder |

llama.cpp: supported — PR #14581 "model : add SmolLM3" merged 2025-07-10; `llama-cli -hf ggml-org/SmolLM3-3B-GGUF --jinja`. transformers ≥ 4.53.0. Unsloth: supports running + training SmolLM3-3B (`unsloth/SmolLM3-3B`, `unsloth/SmolLM3-3B-GGUF`; Unsloth discussion #3117).

## 5. KV cache and VRAM

Formula (bf16): `KV GB = tokens × layers × kv_heads × head_dim × 4 / 10^9`.
Per token = 4 × 36 × 4 × 128 = 73,728 bytes = **72 KiB/token**.

| Context | KV bf16 | KV q8_0 (half) |
|---|---|---|
| 4k | 0.302 GB | 0.151 GB |
| 32k | 2.416 GB | 1.208 GB |
| 128k | 9.664 GB | 4.832 GB |
| 256k | 19.33 GB | 9.664 GB |

Total VRAM, Q4_K_M 1.92 GB + KV bf16 + ~0.6 GB runtime (estimate):
- 4k: ~2.8 GB → fits 12 GB with ~9 GB spare.
- 32k: ~4.9 GB → fits 12 GB with ~7 GB spare.
- 64k: ~7.4 GB (1.92 + 4.83 + 0.6 = 7.35 GB) → fits 12 GB.
- 128k: ~12.2 GB → borderline OOM with bf16 KV; with q8_0 KV ~7.4 GB → fits.
- 256k: ~21.9 GB bf16 / ~12.2 GB q8_0 → beyond trained window and does not fit comfortably.

## 6. Speed estimate (Q4_K_M, llama.cpp CUDA)

Decode: `tok/s ≈ (360 × eff) / (weights_GB + KV_read_GB)`, eff 65–80% → 234–288 GB/s.

| Case | Bytes read/token | Output tok/s estimate |
|---|---|---|
| 4k | 1.92 + 0.30 = 2.22 GB | **105–130 tok/s** |
| 32k | 1.92 + 2.42 = 4.34 GB | **54–66 tok/s** |
| 64k | 1.92 + 4.83 = 6.75 GB | **35–43 tok/s** |
| 128k | 1.92 + 9.66 = 11.58 GB | **20–25 tok/s** |

Prefill: estimate **~2,200–4,500 tok/s at short prompt** (direct scaling from RTX 3060 anchors: measured ~2,100 tok/s pp512 for 7B Q4_0, llama.cpp #15013; community 3B Q4_K_M decode ~128 tok/s on RTX 3060, tyolab); **~600–1,400 tok/s at 32k** (estimate).

Verdict: **meets 50 tok/s up to ~32k context** (estimate range 54–66 at 32k); at 64k drops below floor (~35–43). Aspirational 200–300: no. **Best speed+context combination among dense 3B models in batch 4.**

## 7. What can be edited

| Part | Ease | Notes |
|---|---|---|
| Weights | Medium | 3.08B full FT not on 12 GB; QLoRA/bf16 LoRA easy (fits with headroom) |
| Experts | n/a (dense) | — |
| Layers / width | Hard | nanotron configs public; retrain needed |
| Attention (GQA/NoPE pattern) | Medium | `no_rope_layers` is a config list; changing needs retrain |
| KV cache layout | Easy | GQA 4 KV heads already small; KV quant + flash attention |
| Tokenizer | Medium | Llama 3.2 tokenizer (128256 vocab), tokenizer files open |
| Embeddings | Medium | tied embeddings |
| Context extension | 64k → 128k: **Easy–Medium** (YaRN factor 2 in config, card documents it; Ruler 128k 61.03 reported) | 256k: factor 4, untrained, medium–hard |
| Architecture changes | Hard | training stack public (nanotron), but 11T-token pretrain not reproducible locally |
| Full retrain | Very hard on this PC | Partial retrain (continue pretrain with LoRA) feasible on small data |

## 8. What it already has

- MoE: no. Hybrid attention: no (but NoPE 3:1 layer pattern). MTP: no.
- Reasoning mode: yes — dual mode, extended thinking on by default, switch off with `/no_think` or `enable_thinking=False`.
- Tool calling: yes — XML tools via chat template, BFCL 92.3 no-think / 88.8 think (very strong for 3B).
- Vision/audio: no.
- Long context: 64K trained, 128K via YaRN (documented).
- Chat template: yes, with thinking toggle and XML tool calling.
- Multilingual: 6 native languages.

## 9. What cannot be added / limits

- 128K needs YaRN config change (documented and benchmarked at 61.03 Ruler 128k); 256k is not trained and would be poor.
- Coding is the weak spot for agentic work: LiveCodeBench v4 15.2 (no-think) / 30.0 (think) is low.
- Knowledge is limited (MMLU not published for instruct; base MMLU-CF average 44.13); 3B capacity.
- No vision/audio, no MoE, no MTP.
- Thinking-on default can produce long outputs; switch off per request.
- Unsloth support: confirmed in Unsloth discussion #3117 (run + train) and `unsloth/SmolLM3-3B` upload; notebooks may need `enable_thinking=False` handling for chat template.
- llama.cpp: supported via PR #14581; `--jinja` needed for chat template/tools.

## 10. Fine-tune support on the RTX 3060 12 GB

| Method | Minimum VRAM | Source | Fits 12 GB? |
|---|---|---|---|
| QLoRA 4-bit (3B row) | 3.5 GB | Unsloth requirements | Yes, comfortable (up to ~8k–16k seq) |
| LoRA 16-bit (3B row) | 8 GB | Unsloth requirements | Yes at short context (1k–4k) |
| Full FT | — | — | No |

Unsloth: supports running + training SmolLM3-3B. QLoRA fits easily; 12 GB can also do bf16 LoRA at short sequence length.

## 11. Fit with BubbaAI

- Memory: good — 64K trained, 128K YaRN, Ruler 128k 61.03, KV only 2.4 GB at 32k bf16 / 4.8 GB q8_0 at 128k.
- Coding: low (LCB v4 15.2–30.0).
- Agentic workflow: medium-good (fast, 32k–64k feasible on card, tool calling strong).
- Sub-agents: excellent — 105–130 tok/s at 4k, 54–66 at 32k (estimate), 2.8–4.9 GB VRAM, thinking can be switched off.
- Reasoning: good for 3B (AIME 2025 36.7, GPQA-D 41.7 with thinking).
- Tool usage: very strong for 3B (BFCL 92.3 no-think, 88.8 think) — best tool-calling-per-GB here.

Sidecar fit: excellent. At Q4 4k 2.8 GB leaves ~9 GB; at 32k 4.9 GB leaves ~7 GB; 128k with q8_0 KV 7.4 GB leaves ~4.5 GB. 256k not trained and does not fit. **Top recommendation from batch 4 as the fast tool-calling sub-agent / sidecar partner**, paired with Granite 4.0-h-tiny (long context + MoE) or Granite 4.2-8b (coding + agentic).

## 12. Sources

- HF card: https://huggingface.co/HuggingFaceTB/SmolLM3-3B
- config.json: https://huggingface.co/HuggingFaceTB/SmolLM3-3B/raw/main/config.json
- SmolLM3 blog: https://huggingface.co/blog/smollm3
- ggml-org GGUF: https://huggingface.co/ggml-org/SmolLM3-3B-GGUF ; file sizes snapshot: https://www.zxo.com/gguf/ggml-org/smollm3-3b-gguf/
- llama.cpp PR #14581: https://github.com/ggml-org/llama.cpp/pull/14581
- Unsloth model: https://huggingface.co/unsloth/SmolLM3-3B
- Unsloth support note: https://github.com/unslothai/unsloth/discussions/3117
- Unsloth requirements: https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
- RTX 3060 specs: https://www.techpowerup.com/gpu-specs/geforce-rtx-3060-12-gb.c3682
- RTX 3060 community runs: https://www.tyolab.com/blog/2026/05/11-64gb-ram-12gb-vram-the-honest-local-llm-benchmark

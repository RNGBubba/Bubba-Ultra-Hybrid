# mistralai/Magistral-Small-2509 — Magistral Small 1.2 (24B reasoning)

Batch 2 report. Read-only research. Speed numbers are ESTIMATES unless marked "measured". KV cache numbers are calculated from `config.json` with the formula shown.

## 1. Identity and licence

| Field | Value |
| --- | --- |
| Exact HF repo id | `mistralai/Magistral-Small-2509` (GGUF: `mistralai/Magistral-Small-2509-GGUF`) |
| Author | Mistral AI |
| Release date | September 2025 (model id 2509; Magistral Small 1.2, adds vision and `[THINK]`/`[/THINK]` tokens). The Magistral line launched 10 June 2025 with Magistral Small 1.0 (2506); 1.1 was 2507 |
| Licence (exact) | Apache 2.0 (`license: apache-2.0`). HF repo is gated: you accept Mistral's privacy terms to download. |
| Rename allowed | Yes. Keep notices, state changes (Apache 2.0 §4). No trademark rights to "Mistral" (Apache 2.0 §6). |
| Redistribute allowed | Yes, commercial and non-commercial. |
| Limits to know | Apache 2.0 notices. Base model is `mistralai/Mistral-Small-3.2-24B-Instruct-2506` (itself from `Mistral-Small-3.1-24B-Base-2503`) |

## 2. Size and architecture

| Field | Value | Source |
| --- | --- | --- |
| Params total | 24B (23.6B by GGUF/tensor count) | model card; thinkfacility.com |
| Params active | Dense (no MoE) | config.json |
| Layers | 40 | config.json |
| Attention | Full attention on all 40 layers (no sliding window). GQA: 32 query heads, 8 KV heads, head_dim 128. RoPE theta 1e9 | config.json |
| MoE / MTP / hybrid | No MoE. No MTP. No hybrid attention | config.json |
| Context length | 131,072 tokens (128K). Model card warns: performance "might" degrade past 40k; keep max length at 128k and lower it if performance drops | config.json, model card |
| Vocab size / tokenizer | 131,072; Tekken tokenizer (mistral-common ≥ 1.8.5) | config.json |
| Modalities | Text and image (Pixtral vision encoder: 24 layers, hidden 1024, patch 14, image size 1540). No audio | config.json |
| Reasoning | Yes. `[THINK]` ... `[/THINK]` chunks; reasoning prompt in the system prompt (`SYSTEM_PROMPT.txt`) | model card |

## 3. Benchmarks (with links)

From the Magistral Small 2509 model card.

| Area | Benchmark | Score | Link |
| --- | --- | --- | --- |
| Reasoning / math | AIME 2024 pass@1 | 86.14% | https://huggingface.co/mistralai/Magistral-Small-2509 |
| Reasoning / math | AIME 2025 pass@1 | 77.34% | same |
| Reasoning | GPQA Diamond | 70.07% | same |
| Coding | LiveCodeBench v5 | 70.88% | same |
| Comparison | Magistral Small 1.1 AIME24 / AIME25 / GPQA / LCB | 70.52 / 62.03 / 65.78 / 59.17 | same |
| Tool / agentic | No tau-bench / SWE-bench numbers published | — | — |

## 4. Download size

| Format | Size | Source |
| --- | --- | --- |
| BF16 | 47.2 GB | mistralai/Magistral-Small-2509-GGUF |
| Q4_K_M | 14.3 GB | same |
| Q5_K_M | 16.8 GB | same |
| Q8_0 | 25.1 GB | same |

## 5. KV cache and VRAM

Formula (bf16 KV, 2 bytes per value):
`KV bytes = layers × tokens × 2 (K and V) × n_kv_heads × head_dim × 2 bytes`
All 40 layers are full attention.

- Per layer: 2 × 8 KV heads × 128 dim × 2 bytes = 4 KiB per token.
- 40 layers → 160 KiB per token. thinkfacility.com lists 160 KB per token and 21.5 GB for 128K, matching this.

| Context | KV cache bf16 | Calculation |
| --- | --- | --- |
| 4k | 0.67 GB | 160 KiB × 4096 = 640 MiB |
| 32k | 5.37 GB | 160 KiB × 32768 = 5120 MiB (5 GiB) |
| 128k | 21.47 GB | 160 KiB × 131072 = 20 GiB |
| 256k | 42.90 GB (extrapolated, beyond native 128K) | 160 KiB × 262144 = 40 GiB |

VRAM estimate = Q4 weights + KV cache + ~0.5 GB runtime/compute buffer (assumption).

| Context | Total VRAM (Q4_K_M 14.3 GB, bf16 KV) | Fits RTX 3060 12 GB? |
| --- | --- | --- |
| 4k | 14.3 + 0.67 + 0.5 = 15.5 GB | No. Needs about 3.5-4 GB in system RAM |
| 32k | 14.3 + 5.37 + 0.5 = 20.2 GB | No |
| 128k | 14.3 + 21.47 + 0.5 = 36.3 GB | No |

With a smaller quant (unsloth UD-Q2_K_XL, 9.3 GB per thinkfacility's quant table): 4k = 9.3 + 0.67 + 0.5 = 10.5 GB (tight fit); 32k = 9.3 + 5.37 + 0.5 = 15.2 GB (no).

## 6. Speed estimate on RTX 3060 12 GB (ESTIMATES)

Formula: `output tok/s ≈ (360 GB/s × efficiency) / bytes read per token`, efficiency 65-80% → 234-288 GB/s.

Case A: hypothetical full GPU (not this card). 4k: 14.3 + 0.67 = 14.97 GB read → 16-19 tok/s. 32k: 14.3 + 5.37 = 19.67 GB → 12-15 tok/s. Prompt read: 550-850 tok/s at 4k.

Case B: on the RTX 3060 12 GB. About 4 GB of weights sit in system RAM and are read over PCIe each token. Estimate: 4-9 tok/s at 4k (estimate). Prompt read: 150-350 tok/s. So this model is an "occasional heavy reasoning" model on this card, not a main worker.

## 7. What can be edited

| Edit | Difficulty | Notes |
| --- | --- | --- |
| Weights (fine-tune) | Hard on this card | Unsloth table 27B QLoRA 22 GB / LoRA 64 GB; 24B interpolates to roughly 18-20 GB QLoRA. Does not fit 12 GB |
| Experts | N/A | Dense model |
| Layers (add/drop) | Medium-Hard | Needs healing training |
| Attention (window, pattern, type) | Medium | All full attention; adding windows needs retraining |
| KV cache layout | Easy | Quantise KV in llama.cpp |
| Tokenizer | Medium-Hard | 131K Tekken vocab |
| Embeddings | Medium | Untied embeddings |
| Context extension | Hard | 128K trained, degrades past 40k; 256K needs long-context training |
| Architecture changes | Hard | Open code and weights; runtimes must follow |
| Full retraining | Not on this card | Far above 12 GB |

## 8. What it already has

- MoE: No (dense).
- Hybrid attention: No. Full attention on every layer.
- MTP: No.
- Reasoning mode: Yes (`[THINK]` ... `[/THINK]`, reasoning system prompt).
- Tool calling: Yes; vLLM card shows `--tool-call-parser mistral --enable-auto-tool-choice`.
- Vision / audio: Vision yes; audio no.
- Long context: 128K (card warns about degradation past 40k).
- Chat template: Yes (mistral-common; `--tokenizer_mode mistral --reasoning-parser mistral`).

## 9. What cannot be added / limits

- 24B Q4_K_M (14.3 GB) does not fit 12 GB VRAM; partial CPU offload drops speed to a few tok/s.
- Context is 128K and the card itself warns of degradation past 40k.
- Full attention: KV cache is 160 KiB/token (21.47 GB at 128k in bf16).
- Apache 2.0 notice/trademark rules only.
- Support: official GGUF exists; llama.cpp runs it (`llama serve -hf mistralai/Magistral-Small-2509-GGUF:Q4_K_M` shown in the card); transformers needs mistral-common ≥ 1.8.5; vLLM recommended by Mistral.

## 10. Fine-tune support on RTX 3060 12 GB

- Unsloth publishes a 4-bit bnb build: `unsloth/Magistral-Small-2509-unsloth-bnb-4bit` (with finetunes listed).
- Unsloth minimum table: 14B QLoRA 8.5 GB / LoRA 33 GB; 27B QLoRA 22 GB / LoRA 64 GB. A 24B model sits between: roughly 18-20 GB QLoRA (estimate). Does not fit 12 GB. Source: https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
- No Magistral-specific Unsloth fine-tune guide page was found in this session.

## 11. Fit with BubbaAI

- Memory: 128K native, degrades past 40k; 22 GB KV at 128k. Not a 256K brain and not runnable on 12 GB at Q4.
- Coding: strong (LiveCodeBench v5 70.88).
- Agentic workflow: tool calling supported; no tau-bench / SWE-bench numbers.
- Sub-agents: too slow on this card at Q4 (4-9 tok/s estimate with offload).
- Reasoning: strong (AIME24 86.14, AIME25 77.34, GPQA 70.07).
- Tool usage: yes (Mistral tool-call parser).
- Sidecar fit: could be a heavy reasoning sub-agent run with a smaller quant or after a GPU upgrade; not the main brain on 12 GB.
- Speed vs 50+ tok/s goal: misses on this card.

## 12. Sources

- Model card: https://huggingface.co/mistralai/Magistral-Small-2509
- Config: https://huggingface.co/mistralai/Magistral-Small-2509/raw/main/config.json
- GGUF sizes: https://huggingface.co/mistralai/Magistral-Small-2509-GGUF
- Magistral launch blog (10 June 2025): https://mistral.ai/news/magistral
- Magistral paper: https://huggingface.co/papers/2506.10910
- KV/token and quant sizes: https://www.thinkfacility.com/run-locally/mistral
- Unsloth 4-bit build: https://huggingface.co/unsloth/Magistral-Small-2509-unsloth-bnb-4bit
- Unsloth VRAM table: https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
- RTX 3060 calibration: https://github.com/ggml-org/llama.cpp/discussions/15013 ; https://specpicks.com/reviews/llama-cpp-rtx-3060-llama-bench-2026

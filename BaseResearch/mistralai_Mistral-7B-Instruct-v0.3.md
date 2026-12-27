# mistralai/Mistral-7B-Instruct-v0.3 — Mistral 7B Instruct v0.3

Batch 2 report. Read-only research. Speed numbers are ESTIMATES unless marked "measured". KV cache numbers are calculated from `config.json` with the formula shown.

## 1. Identity and licence

| Field | Value |
| --- | --- |
| Exact HF repo id | `mistralai/Mistral-7B-Instruct-v0.3` (base twin: `mistralai/Mistral-7B-v0.3`) |
| Author | Mistral AI |
| Release date | May 2024 (v0.3 update to Mistral 7B v0.2) |
| Licence (exact) | Apache 2.0 (`license: apache-2.0`). HF repo is gated: you accept Mistral's privacy terms to download. |
| Rename allowed | Yes. Keep notices, state changes (Apache 2.0 §4). No trademark rights to "Mistral" (Apache 2.0 §6). |
| Redistribute allowed | Yes, commercial and non-commercial. |
| Limits to know | Apache 2.0 notices. Card says the Instruct model has no moderation mechanisms. |

## 2. Size and architecture

| Field | Value | Source |
| --- | --- | --- |
| Params total | 7B (about 7.25B) | config.json |
| Params active | Dense (no MoE) | config.json |
| Layers | 32 | config.json |
| Attention | Full attention on all 32 layers (config `sliding_window: null`). GQA: 32 query heads, 8 KV heads. head_dim 128 (= hidden 4096 / 32 heads). RoPE theta 1M | config.json |
| Other | Hidden 4096, intermediate 14,336, SwiGLU | config.json |
| MoE / MTP / hybrid | No MoE. No MTP. No hybrid attention | config.json |
| Context length | 32,768 tokens | config.json (`max_position_embeddings: 32768`) |
| Vocab size / tokenizer | 32,768; Mistral v3 tokenizer (`tokenizer.model.v3`) | config.json, model card |
| Modalities | Text only | model card |
| Changes vs v0.2 | Vocabulary extended to 32,768; supports v3 tokenizer; supports function calling | model card |

## 3. Benchmarks (with links)

The model card has **no benchmark table**. No official coding, tool-calling, agentic or reasoning scores are published for this model. It is a 2024-era 7B model; treat it as well below Gemma 3 4B and Ministral 3 8B on coding and agentic work (no number is claimed here because none is sourced).

| Area | Benchmark | Score | Link |
| --- | --- | --- | --- |
| All | Not published in model card | — | https://huggingface.co/mistralai/Mistral-7B-Instruct-v0.3 |

## 4. Download size

| Format | Size | Source |
| --- | --- | --- |
| BF16 | about 14.5 GB (calculated: 7.25B × 2 bytes) | config.json params |
| Q4_K_M | about 4.4 GB (estimate: 7.25B × ~4.9 bits / 8 = 4.44 GB). The bartowski GGUF page returned HTTP 401 in this session, so the exact file size was not read | estimate |
| Q8_0 | about 7.7 GB (estimate: 7.25B × 8.5 bits / 8) | estimate |

## 5. KV cache and VRAM

Formula (bf16 KV, 2 bytes per value):
`KV bytes = layers × tokens × 2 (K and V) × n_kv_heads × head_dim × 2 bytes`
All 32 layers are full attention.

- Per layer: 2 × 8 KV heads × 128 dim × 2 bytes = 4 KiB per token.
- 32 layers → 128 KiB per token.

| Context | KV cache bf16 | Calculation |
| --- | --- | --- |
| 4k | 0.54 GB | 128 KiB × 4096 = 512 MiB |
| 32k | 4.29 GB | 128 KiB × 32768 = 4096 MiB (4 GiB) |
| 128k | 17.18 GB (extrapolated, 4× beyond native 32K) | 128 KiB × 131072 = 16 GiB |
| 256k | 34.40 GB (extrapolated) | 128 KiB × 262144 = 32 GiB |

VRAM estimate = Q4_K_M weights + KV cache + ~0.5 GB runtime/compute buffer (assumption).

| Context | Total VRAM (Q4_K_M ~4.4 GB, bf16 KV) | Fits RTX 3060 12 GB? |
| --- | --- | --- |
| 4k | 4.4 + 0.54 + 0.5 = 5.4 GB | Yes |
| 32k | 4.4 + 4.29 + 0.5 = 9.2 GB | Yes |
| 128k | 4.4 + 4.29 (Q4 KV) + 0.5 = 9.2 GB | Only with Q4 KV and context extension (not native) |
| 256k | 4.4 + 8.59 (Q4 KV) + 0.5 = 13.5 GB | No |

## 6. Speed estimate on RTX 3060 12 GB (ESTIMATES)

Formula: `output tok/s ≈ (360 GB/s × efficiency) / bytes read per token`, efficiency 65-80% → 234-288 GB/s. Bytes read per token = weights + KV cache read at that context.

| Context | Bytes read/token | Output tok/s (estimate) | Prompt read tok/s (estimate) |
| --- | --- | --- | --- |
| 4k | 4.4 + 0.54 = 4.94 GB | 47-58 | 1,800-2,200 |
| 32k | 4.4 + 4.29 = 8.69 GB | 27-33 | 800-1,300 |

Measured cross-check (llama.cpp CUDA community scoreboard, RTX 3060 12 GB): llama 7B Q4_0, 3.56 GiB, 6.74B params: pp512 2,111-2,408 tok/s, tg128 72.1-76.9 tok/s. Q4_K_M for Mistral 7B v0.3 is a larger file, so 47-58 at 4k is consistent.

## 7. What can be edited

| Edit | Difficulty | Notes |
| --- | --- | --- |
| Weights (fine-tune) | Easy | Unsloth table 7B: QLoRA 5 GB / LoRA 19 GB. QLoRA fits 12 GB easily |
| Experts | N/A | Dense model |
| Layers (add/drop) | Medium-Hard | Needs healing training |
| Attention (window, pattern, type) | Medium | All full attention; adding sliding windows needs retraining |
| KV cache layout | Easy | Quantise KV in llama.cpp |
| Tokenizer | Medium-Hard | 32K vocab; `tokenizer.model.v3` |
| Embeddings | Medium | Untied embeddings |
| Context extension | Hard | 32K trained; 128K+ needs RoPE scaling plus long-context training |
| Architecture changes | Hard | Open code and weights; runtimes must follow |
| Full retraining | Not on this card | Far above 12 GB |

## 8. What it already has

- MoE: No (dense).
- Hybrid attention: No. Full attention on every layer.
- MTP: No.
- Reasoning mode: No.
- Tool calling: Yes. v0.3 added function calling with the v3 tokenizer.
- Vision / audio: No. Text only.
- Long context: 32K only.
- Chat template: Yes (Mistral v3 instruct format).

## 9. What cannot be added / limits

- Context is only 32K. 256K is not realistic without long-context retraining.
- Text only: no vision or audio.
- No reasoning mode, no MTP.
- Apache 2.0 notice/trademark rules only.
- Support: llama.cpp supports it (many GGUFs, Ollama `mistral`); transformers supports it; Unsloth supports 7B-class fine-tuning.
- It is an old model (May 2024); agentic and coding skills are weak and unmeasured in the card.

## 10. Fine-tune support on RTX 3060 12 GB

- Unsloth minimum table: 7B QLoRA 5 GB / LoRA 19 GB. QLoRA fits 12 GB with lots of room; 16-bit LoRA does not. Source: https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
- No Mistral-7B-v0.3-specific Unsloth guide page was verified in this session.

## 11. Fit with BubbaAI

- Memory: 32K only. Cannot serve the 256K memory sidecar.
- Coding: unmeasured; 2024 7B model.
- Agentic workflow: function calling support only.
- Sub-agents: fast (47-58 tok/s at 4k estimate) for small workers.
- Reasoning: no thinking mode; old model.
- Tool usage: function calling added in v0.3.
- Sidecar fit: possible fast helper/classifier only; Gemma 4 E4B or Gemma 3 4B beat it on skills, speed and context.
- Speed vs 50+ tok/s goal: near 50 at 4k (47-58 estimate, 72-77 measured for a smaller 7B Q4_0); 27-33 at 32k.

## 12. Sources

- Model card: https://huggingface.co/mistralai/Mistral-7B-Instruct-v0.3
- Config: https://huggingface.co/mistralai/Mistral-7B-Instruct-v0.3/raw/main/config.json
- Measured RTX 3060 llama.cpp numbers: https://github.com/ggml-org/llama.cpp/discussions/15013 ; https://datarootlabs.com/benchmarks/hardware/nvidia-geforce-rtx-3060
- Unsloth VRAM table: https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements

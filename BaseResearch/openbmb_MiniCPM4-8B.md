# MiniCPM4-8B — Batch 5 research report

**Quick verdict for the RTX 3060 12 GB:** Fits fully at Q4_K_M (4.97 GB) with room for 32k context, and even 128k context with LongRoPE (Estimate ~10 GB total). It is a 2025 dense 8B end-side model with sparse-attention training (InfLLM v2). Decode is borderline for the 50 tok/s target (Estimate 46–58 tok/s at 4k, lower at long context). It has no thinking mode and no published agentic/tool benchmarks; the newer MiniCPM4.1-8B adds hybrid reasoning. Licence Apache-2.0: rename and redistribution allowed with notices.

## 1. Identity and licence

| Item | Value |
|---|---|
| Exact HF repo id | `openbmb/MiniCPM4-8B` |
| Author / org | OpenBMB (ModelBest / Tsinghua) |
| Release date | 6 Jun 2025 (card "What's New: [2025.06.06] MiniCPM4 series are released"; HF repo `createdAt` 2025-06-05; arXiv 2506.07900 submitted 9 Jun 2025) |
| Licence | Apache-2.0 (`license: apache-2.0`; card: "This repository and MiniCPM models are released under the Apache-2.0 License") |
| Licence link | https://github.com/OpenBMB/MiniCPM/blob/main/LICENSE |
| Base / lineage | MiniCPM4 series (8B flagship, trained on 8T tokens). Related: `MiniCPM4-0.5B`, `MiniCPM4.1-8B` (hybrid reasoning update, 5 Sep 2025), `MiniCPM4-8B-GGUF`, Eagle/FRSpec draft heads, `MiniCPM4-MCP` (tool-calling variant), `MiniCPM4-Survey`. |

**Rename and redistribute:**
- **Rename:** Allowed under Apache-2.0 with licence/attribution notices and a statement of changes. No trademark grant; do not imply OpenBMB endorsement.
- **Redistribute original, modified or quantized:** Allowed under Apache-2.0 with notices.
- **Commercial use:** Allowed under Apache-2.0.

## 2. Architecture

Source: config.json, model card, technical report.

| Property | Value |
|---|---|
| Params total / active | 8.19B total (safetensors: 8,185,253,888 params, BF16) / **dense** |
| Architecture class | `MiniCPMForCausalLM` (`minicpm`), custom code (`trust_remote_code`), Llama-like decoder |
| Layers | 32 |
| Hidden size | 4,096 |
| Attention | GQA: 32 Q heads / 2 KV heads, head_dim 128 (4,096 / 32). Full attention; optional **InfLLM v2** trainable sparse attention for long context (block selection, top-k blocks, local window) |
| FFN | SwiGLU, intermediate 16,384 |
| MoE | No |
| MTP | No inference MTP head in config. Card says Multi-token Prediction was used as a training strategy |
| Context length | 32,768 native (config `max_position_embeddings` 32768). Card: validated up to 131,072 tokens by changing the LongRoPE factor |
| Vocab size | 73,448 |
| Tokenizer | `LlamaTokenizer` (SentencePiece `tokenizer.model`), BOS `<s>`, EOS `<|im_end|>` |
| Embeddings | Untied (`tie_word_embeddings: false`) |
| RoPE | `rope_theta` 10,000; `rope_scaling` LongRoPE (`long_factor`/`short_factor`, original max 32,768) |
| Other | MuP-style scaling: `scale_emb` 12, `scale_depth` 1.4, `dim_model_base` 256; RMSNorm eps 1e-6 |

## 3. Benchmarks (with links)

Official scores from the MiniCPM4 technical report (Table 8, OpenCompass evaluation, vendor-run). MiniCPM4-8B is a non-reasoning chat model.

| Category | Benchmark | MiniCPM4-8B | Source |
|---|---|---:|---|
| General | MMLU | 75.83 | [arXiv 2506.07900 Table 8](https://arxiv.org/html/2506.07900v2) |
| General (Chinese) | CMMLU | 80.62 | [Table 8](https://arxiv.org/html/2506.07900v2) |
| General (Chinese) | CEval | 81.36 | [Table 8](https://arxiv.org/html/2506.07900v2) |
| Reasoning | BBH | 76.73 | [Table 8](https://arxiv.org/html/2506.07900v2) |
| Math | GSM8K | 91.51 | [Table 8](https://arxiv.org/html/2506.07900v2) |
| Math | MATH500 | 78.60 | [Table 8](https://arxiv.org/html/2506.07900v2) |
| Coding | HumanEval | 85.37 | [Table 8](https://arxiv.org/html/2506.07900v2) |
| Coding | MBPP | 78.99 | [Table 8](https://arxiv.org/html/2506.07900v2) |
| Average (8 tasks) | Average | 81.13 | [Table 8](https://arxiv.org/html/2506.07900v2) |
| Long context | RULER-NIAH at 128K (with YaRN/LongRoPE) | 100% accuracy claimed; ~6K attended tokens per token (5% sparsity) | [technical report §5.3](https://arxiv.org/pdf/2506.07900) |
| Tool calling | BFCL / tool-use benchmark | Not published for MiniCPM4-8B | — |
| Agentic | SWE-bench / Terminal-Bench / Claw | Not published | — |
| Instruction following | IFEval | Not published for MiniCPM4-8B (MiniCPM4.1-8B reports 84.66) | [Table 9](https://arxiv.org/pdf/2506.07900) |

Third-party evaluation table (Klear 1.0 report, vendor-run comparison) lists MiniCPM4-8B as: MMLU-Redux 77.63, MMLU-Pro 54.69, GPQA-Diamond 38.51, MATH500 79.8, AIME24 22.92, HumanEval 78.05, HumanEval+ 73.17, MBPP EvalPlus 83.3, LiveCodeBench v5 12.19 ([Klear1.0 GitHub](https://github.com/Kwai-Klear/Klear1.0)). These are third-party numbers, not OpenBMB's.

## 4. Download size

| Format | Size | Repo / file |
|---|---:|---|
| BF16 safetensors | 16.37 GB (15.25 GiB) | `openbmb/MiniCPM4-8B` (4 shards, sum 16,370,541,576 bytes) |
| **Q4_K_M GGUF** | **4.97 GB (4.62 GiB)** | `openbmb/MiniCPM4-8B-GGUF` / `MiniCPM4-8B-Q4_K_M.gguf` |
| Q8_0 / Q5 / Q6 GGUF | Not listed in official GGUF repo | Official repo has only Q4_K_M; third-party quants exist (e.g. bartowski, unsloth) |
| Eagle/FRSpec draft heads | Not measured here | `openbmb/MiniCPM4-8B-Eagle-FRSpec`, `-Eagle-vLLM` |

The official org publishes a Q4_K_M GGUF ([file tree](https://huggingface.co/api/models/openbmb/MiniCPM4-8B-GGUF/tree/main)).

## 5. KV cache and VRAM math

Formula (FP16 KV): bytes per token per layer = 4 × n_kv_heads × head_dim.
For MiniCPM4-8B: 4 × 2 × 128 = 1,024 bytes per layer per token. 32 full-attention layers.
**Per token = 32 × 1,024 = 32,768 bytes = 32 KiB.**

| Context | KV cache FP16 | KV cache Q8 (half) |
|---:|---:|---:|
| 4k | 0.134 GB (128 MiB) | 0.067 GB |
| 32k (native max) | 1.074 GB (1 GiB) | 0.537 GB |
| 128k (LongRoPE extension) | 4.295 GB (4 GiB) | 2.147 GB |
| 256k | N/A — not supported (max validated 128k) | N/A |

Total VRAM **Estimate** = Q4_K_M weights 4.97 GB + KV + 0.7 GB CUDA/llama.cpp overhead. Usable VRAM assumed 11.0 GB.

| Context | Total VRAM (FP16 KV) | Fits 11 GB? |
|---:|---:|---|
| 4k | 4.97 + 0.13 + 0.7 = **5.80 GB** | **Fits fully** |
| 32k | 4.97 + 1.07 + 0.7 = **6.74 GB** | **Fits fully** |
| 128k | 4.97 + 4.30 + 0.7 = **9.97 GB** | **Fits fully (tight)** |

**Fit label: Fits fully at 4k, 32k and 128k (128k needs LongRoPE config edit).**

## 6. Speed estimates on the RTX 3060 12 GB (all **Estimate**)

Inputs: RTX 3060 12 GB bandwidth 360 GB/s, FP16 tensor peak ~51 TFLOPS. Efficiency assumed 0.65–0.80 for decode and 20–35% of tensor peak for prompt processing.

**Decode (output tok/s).** Dense model, bytes read per token ≈ Q4_K_M file size 4.97 GB plus KV read.
- At 4k: 4.97 + 0.13 = 5.10 GB.
  - Low: 360 × 0.65 / 5.10 = **45.9 tok/s**
  - High: 360 × 0.80 / 5.10 = **56.5 tok/s**
  - Estimate: **~46–58 tok/s** (weights only: 47–58).
- At 32k: 4.97 + 1.07 = 6.04 GB → **38.7–47.7 tok/s**.
- At 128k: 4.97 + 4.30 = 9.27 GB → **25.2–31.1 tok/s**. With Q8 KV (2.15 GB): 7.12 GB → **32.9–40.4 tok/s**.

**Prompt read (tok/s).** FLOPs per token ≈ 2 × 8.185B = 16.37 GFLOP.
Effective compute = 51 × 0.20 = 10.2 TFLOPS to 51 × 0.35 = 17.85 TFLOPS.
- 10.2e12 / 16.37e9 = **623 tok/s**; 17.85e12 / 16.37e9 = **1,090 tok/s**.
- Estimate: **~620–1,100 tok/s** at short prompts. Long prompts are slower (attention grows with length).

No measured RTX 3060 numbers were found. Vendor reports about 7× decode speedup vs Qwen3-8B on Jetson AGX Orin with sparse attention (card) — not comparable hardware.

## 7. What Bubba can edit (and how easy)

| Target | Possible? | Ease | Reason |
|---|---|---|---|
| Weights (LoRA / merge / ablate) | Yes | Easy–Medium | Standard safetensors; custom `modeling_minicpm.py` needed for Transformers. |
| Experts | N/A | — | Dense model, no experts. |
| Layers (add / remove) | Not practical | Very hard | MuP scaling (`scale_emb`, `scale_depth`) and 32-layer depth are baked into training. |
| Attention (heads, KV heads, sparse InfLLM) | Partial | Hard | Changing GQA 32/2 needs retraining. Sparse attention is a config switch (`sparse_config`) but needs the `infllmv2_cuda_impl` library. |
| KV cache layout | Yes | Medium | llama.cpp KV quant flags; custom cache code allowed by Apache-2.0. |
| Tokenizer | Partial | Medium–Hard | 73,448-token SentencePiece. Adding special tokens and resizing embeddings is feasible; replacing the tokenizer needs retraining. |
| Embeddings | Yes | Medium | Untied embeddings; can fine-tune or resize. |
| Context extension | Yes | Easy–Medium | LongRoPE factors already in config; vendor validated 128k by editing `rope_scaling`. Needs quality check. |
| Architecture changes | Not practical | Very hard | Needs kernel support and retraining. |
| Full / partial retraining | Partial | Very hard | Full retraining not feasible on 12 GB. QLoRA/LoRA fits (see section 10). |

## 8. What it already has

- **MoE:** No. Dense 8.19B.
- **Hybrid attention:** No. Full attention in all 32 layers; optional InfLLM v2 sparse attention for long context (not a hybrid linear/Mamba design).
- **MTP:** No inference MTP head. Card lists Multi-token Prediction as a training engineering technique.
- **Reasoning mode:** No for MiniCPM4-8B. The separate **MiniCPM4.1-8B** (5 Sep 2025) adds hybrid thinking (`enable_thinking=True/False`, `/think`, `/no_think`) and 64k native context.
- **Tool calling:** Partial. Trained with tool-calling data (UltraChat v2) and has special tokens `<|tool_call|>`, `<|execute_start|>`, `<|execute_end|>`; a separate `MiniCPM4-MCP` model targets MCP tool calls. No official tool-call parser or BFCL score found for MiniCPM4-8B.
- **Vision / audio:** No. Text-only.
- **Long context:** 32,768 native; 131,072 validated with LongRoPE edit. Sparse InfLLM v2 gives 100% RULER-NIAH at 128k in vendor tests.
- **Chat template:** Yes, ChatML (`<|im_start|>` / `<|im_end|>`), simple template in tokenizer_config.

## 9. What cannot be added / limits

- **Architecture limits:** 32 full-attention layers; KV is 32 KiB/token FP16. No sliding window or linear layers.
- **Context training limit vs config max:** Native 32,768; 128k only with LongRoPE modification. 256k is not supported or validated.
- **Skills never trained:** No thinking/reasoning mode in 4-8B (use 4.1-8B). No published agentic coding (SWE-bench/Terminal-Bench) or tool-calling benchmark. General knowledge is 2025-level (MMLU-Pro 54.69 third-party; GPQA 38.51).
- **Licence limits:** Apache-2.0 — rename and redistribution allowed with notices; no trademark grant.
- **llama.cpp / runtime gaps:** Official GGUF is Q4_K_M only. InfLLM v2 sparse attention is supported only in Hugging Face Transformers and CPM.cu; vLLM and SGLang support dense attention only ([OpenBMB deploy docs](https://openbmb.cn/docs/en/guides/minicpm-text/minicpm4.1-and-minicpm4/deploy)). llama.cpp dense inference works; sparse InfLLM v2 in llama.cpp is not documented and unverified here. Long context in llama.cpp uses dense attention, so speed at 128k will be lower than CPM.cu sparse numbers.
- **Unsloth:** No Unsloth-published MiniCPM repos (HF API search returned empty). Unsloth docs claim any Transformers model works, but MiniCPM4-specific patching is not confirmed.

## 10. Fine-tune support on the card (Unsloth / QLoRA / LoRA)

- **Unsloth:** Not confirmed for MiniCPM4. Unsloth's HF org has no MiniCPM repos. The model uses custom `trust_remote_code` code. Generic Unsloth table ([Unsloth Requirements](https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements)): 8B class → **QLoRA (4-bit) 6 GB minimum**, **LoRA (16-bit) 22 GB minimum**.
- **QLoRA estimate on RTX 3060 12 GB:** 4-bit weights ≈ 4.5–5.0 GB + LoRA adapters/optimizer ≈ 0.3–0.6 GB + activations at 2k–4k ≈ 1.5–3 GB + CUDA overhead ≈ 1 GB → **~7–9 GB**. **Fits 12 GB** for 2k–4k sequences (Estimate; based on Unsloth's 8B minimum of 6 GB).
- **bf16 LoRA / full fine-tune:** 16-bit weights alone = 16.4 GB > 12 GB. **Does not fit** (Unsloth lists 22 GB minimum for 16-bit LoRA).
- **Alternatives:** TRL + PEFT, LLaMA-Factory, ms-swift, xtuner are documented by OpenBMB for MiniCPM models. No Unsloth-specific VRAM number found for MiniCPM4-8B.

## 11. Fit with Bubba (Ultra Hybrid target)

| Speciality | Score | Reason |
|---|---|---|
| Memory | Partial | 32k native, 128k with LongRoPE; 128k NIAH 100% claimed, but no LongBench/RAG scores published. |
| Coding | Partial | HumanEval 85.37, MBPP 78.99 (2025 vendor); no SWE-bench or agentic coding scores. |
| Agentic workflow | No / Partial | No agentic benchmark published; tool-call tokens exist but no agent harness support documented. |
| Sub-agents | Partial | Fast dense 8B (Estimate 46–58 tok/s at 4k), small footprint; good as a lightweight sidecar. |
| Reasoning | Partial | MATH500 78.60, GSM8K 91.51, BBH 76.73; no thinking mode in 4-8B. Use MiniCPM4.1-8B for reasoning. |
| Tool usage | Partial | Trained on tool-calling data and has tool tokens; no BFCL score; MiniCPM4-MCP variant exists. |

**Sidecar fit:**
- **Memory system:** Good small summariser/classifier at ≤32k; 128k possible with LongRoPE and fits 12 GB (Estimate ~10 GB).
- **J-Space:** Weak for reasoning (no thinking mode); use MiniCPM4.1-8B instead if reasoning is needed.
- **Graph RAG:** Partial; long-context retrieval works at 32k–128k but no RAG benchmark numbers.
- **256k context:** Not supported (max validated 128k).
- **Role:** **Sidecar / lightweight worker** for short-context tasks, or a fine-tune base (QLoRA fits 12 GB). Not the main Ultra Hybrid model in 2026 — MiniCPM5-15B-A2.5B is newer and stronger in the same family.

## 12. Sources

1. https://huggingface.co/openbmb/MiniCPM4-8B
2. https://huggingface.co/openbmb/MiniCPM4-8B/raw/main/config.json
3. https://huggingface.co/openbmb/MiniCPM4-8B/raw/main/tokenizer_config.json
4. https://huggingface.co/api/models/openbmb/MiniCPM4-8B
5. https://huggingface.co/api/models/openbmb/MiniCPM4-8B/tree/main
6. https://huggingface.co/openbmb/MiniCPM4-8B-GGUF
7. https://huggingface.co/api/models/openbmb/MiniCPM4-8B-GGUF/tree/main
8. https://arxiv.org/abs/2506.07900
9. https://arxiv.org/html/2506.07900v2
10. https://arxiv.org/pdf/2506.07900
11. https://huggingface.co/openbmb/MiniCPM4.1-8B
12. https://openbmb.cn/docs/en/guides/minicpm-text/minicpm4.1-and-minicpm4/deploy
13. https://github.com/OpenBMB/MiniCPM
14. https://github.com/Kwai-Klear/Klear1.0
15. https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
16. https://www.qbitai.com/2025/06/292581.html

# Gemma 4 12B Unified (google/gemma-4-12B-it) — merged report

Merged report (batch 6, 17 December 2026). Replaces batch 2's `google_gemma-4-12B.md` and batch 5's `google_gemma-4-12B-it.md`. The two files covered the same weights and are merged into this one file. Sourced facts and benchmarks from both are kept.

**Repo ids:** `google/gemma-4-12B` is the base pre-trained model. `google/gemma-4-12B-it` is the instruction-tuned twin (the released chat weights). Both share the same architecture. All benchmarks below are for the instruction-tuned model.

Read-only research. Speed numbers are ESTIMATES unless marked "measured". KV cache numbers are calculated from `config.json` with the formula shown. Reconciled assumptions, used in the tables below: **usable VRAM 11.0 GB** and **runtime overhead 0.8 GB** (the conservative values from batch 5's report; batch 2's 12.0 GB usable and 0.5 GB overhead give totals about 0.2-0.5 GB lower — both are estimates).

**Quick verdict for the RTX 3060 12 GB:** Fits fully at Q4_K_M (7.12 GB) up to 128k context. At 256k it fits tight with FP16 KV only when the global layers store K and V unified (~10.40 GB, estimate), and needs Q8 KV (~10.24 GB, estimate) if K and V are stored separately. Strong dense 11.95B model with a hybrid (40 sliding-window layers + 8 global layers) that keeps the KV cache small. Text, image, audio and video input, thinking mode, native tool calling, Apache 2.0. Estimate 31-38 tok/s decode at Q4_K_M — below the 50 tok/s floor; with the MTP drafter 43-84 tok/s (estimate). QLoRA at 4-bit is borderline on 12 GB (~11 GB per Google's official table). Role: multimodal sidecar / sub-agent; a main-brain candidate only with MTP (see §11).

## 1. Identity and licence

| Field | Value | Source |
| --- | --- | --- |
| Exact HF repo ids | `google/gemma-4-12B` (base); `google/gemma-4-12B-it` (instruct; released chat weights) | HF model cards |
| Author | Google DeepMind | model card |
| Release date | Gemma 4 family launched 2 April 2026. The 12B Unified checkpoint released 2-3 June 2026 (Unsloth: "Jun 2: Gemma 4 12B Unified is released"; DeepMind blog 3 June 2026; Raschka 2026-06-03; Google developer guide 3 June 2026; HF repo created 23 May 2026) | Unsloth, DeepMind blog, Raschka, HF API |
| Licence (exact) | Apache 2.0 (`license: apache-2.0`, licence link `https://ai.google.dev/gemma/docs/gemma_4_license`) | model card |
| Rename allowed | Yes. Keep the licence, copyright notices and mark changed files (Apache 2.0 §4). No trademark rights to "Gemma" (§6): do not imply Google/Gemma endorsement of BubbaAI. | Apache 2.0 text |
| Redistribute allowed | Yes: original, modified and quantised, commercial and non-commercial. No revenue cap. | Apache 2.0 text |
| Limits to know | Apache 2.0 notice and change-statement duties only. | licence |
| Related repos | `google/gemma-4-12B-it-qat-q4_0-gguf` (official QAT Q4_0 GGUF); `unsloth/gemma-4-12b-it-GGUF`; `unsloth/gemma-4-12B-it-qat-GGUF`; `unsloth/gemma-4-12b-it-NVFP4` | HF API |

## 2. Size and architecture

| Field | Value | Source |
| --- | --- | --- |
| Class | `Gemma4UnifiedForConditionalGeneration` ("Unified" = encoder-free multimodal) | config.json |
| Params total | 11.95B dense (card: 11.95B; HF safetensors: 11,959,730,224 BF16) | model card, HF repo |
| Params active | Dense (no MoE) | model card |
| Layers | 48; hidden 3840, intermediate 15360, GeLU tanh, logit softcapping 30 | config.json |
| Hybrid pattern | 40 sliding-window layers + 8 global layers (5:1). Global layer indices 5, 11, 17, 23, 29, 35, 41, 47 (every 6th layer; last layer global) | config.json |
| Sliding attention | 16 query heads, 8 KV heads, head_dim 256, window 1024 tokens, RoPE theta 10,000 | config.json |
| Global attention | 1 KV head, head_dim 512, K=V unified (`attention_k_eq_v: true`; card: "global layers feature unified Keys and Values"), p-RoPE (`partial_rotary_factor` 0.25, theta 1,000,000). QK-Norm | config.json, tech report, model card |
| KV sharing | No (`num_kv_shared_layers: 0`) | config.json |
| MoE | No (dense) | config.json |
| MTP | Separate 400M-parameter drafter head (Gemma 4 technical report). Unsloth ships `mtp-gemma-4-12b-it.gguf` (0.47 GB / 465 MB Q8_0) and lists "Gemma 4 MTP" (Jun 9). Base config has no `mtp_*` field: treat MTP as an optional draft head | tech report, Unsloth GGUF |
| Context length | 262,144 tokens (256K) | config.json |
| Vocab size / tokenizer | 262,144; Gemma tokenizer (`tokenizer.json`, BPE SentencePiece-style, 32.2 MB) | config.json |
| Embeddings | Tied (`tie_word_embeddings: true`) | config.json |
| Modalities | Text, image, audio, video frames. Encoder-free: raw 48×48 image patches and 40 ms audio chunks are projected straight into the decoder (35M vision matmul, 1B embedder). `vision_config`: patch 16, model_patch_size 48, 280 soft tokens, mm_embed_dim 3840; variable image budgets 70/140/280/560/1120 tokens. `audio_config`: hidden 640, 640 samples/token, max 30 s. Video max 60 s at 1 fps | model card, tech report, config.json |
| Training cutoff | January 2025 | model card |

## 3. Benchmarks (with links)

Instruction-tuned model. Vendor self-reported by Google on the [Gemma 4 model card](https://ai.google.dev/gemma/docs/core/model_card_4), the [HF model card](https://huggingface.co/google/gemma-4-12B-it), the [Gemma docs model card](https://gemma.ai/models/gemma-4/model-card) and the [technical report](https://arxiv.org/html/2607.02770).

| Area | Benchmark | Score | Source |
| --- | --- | --- | --- |
| General | MMLU Pro | 77.2% | model card |
| General | MMMLU | 83.4% | model card |
| Reasoning | GPQA Diamond | 78.8% | model card |
| Reasoning | AIME 2026 (no tools) | 77.5% | model card |
| Reasoning | HLE (no tools) | 5.2% | model card |
| Reasoning | BigBench Extra Hard | 53.0% | model card |
| Coding | LiveCodeBench v6 | 72.0% | model card |
| Coding | Codeforces ELO | 1659 | model card |
| Coding | SciCode | 38.0% | tech report |
| Agentic / tools | Tau2 (average over 3) | 69.0% | model card |
| Agentic | Terminal Bench Hard | 18.0% | tech report |
| Instruction | IFEval / IFBench | 97.2% / 74.0% | tech report |
| Long context | MRCR v2 8-needle 128k (average) | 43.4% | model card |
| Vision | MMMU Pro / MATH-Vision | 69.1% / 79.7% | model card |
| Audio | CoVoST (speech translation, excl. Chinese) / FLEURS (lower is better) | 38.5 / 0.069 | model card |

Note: no published SWE-bench Verified score on the card. Card says "Enhanced Coding & Agentic Capabilities" and "Native Function Calling". Third-party sites repeat the vendor 69.0% Tau2 figure. No independent RTX 3060 benchmark was found. Vendor numbers; long-context retrieval at 128k (MRCR 43.4%) is weaker than Qwen3.5-9B (63.0 AA-LCR).

## 4. Download size

| Format | Size | Source |
| --- | --- | --- |
| BF16 safetensors | 23.92 GB (single `model.safetensors`); other listings 23.8 GB (23.83 GB) | HF repo tree; unsloth GGUF tree; rohitghumare.com guide |
| Q4_K_M GGUF | 7.12 GB (7,121,861,440 bytes) | unsloth/gemma-4-12b-it-GGUF |
| Q4_0 GGUF | 6.74 GB | unsloth GGUF tree |
| UD-Q4_K_XL (dynamic 4-bit) | 7.37 GB | unsloth GGUF tree |
| IQ4_XS | 6.38 GB | unsloth GGUF tree |
| Q3_K_M | 5.69 GB | unsloth GGUF tree |
| Q5_K_M | 8.41 GB | unsloth GGUF tree |
| Q6_K | 9.79 GB | unsloth GGUF tree |
| Q8_0 | 12.67 GB (batch 2 listing: 12.7 GB) | unsloth GGUF tree |
| Google QAT q4_0 | 6.98 GB (+ mmproj 0.18 GB); repo `google/gemma-4-12B-it-qat-q4_0-gguf` exists, file size not read on the HF API | huiahub table; HF API |
| mmproj (vision/audio) | F16 0.18 GB | unsloth GGUF tree |
| MTP draft head | Q8_0 465 MB (0.47 GB), `mtp-gemma-4-12b-it.gguf` | unsloth GGUF tree |

GGUFs are published by Unsloth and bartowski (third party); Google publishes a QAT Q4_0 GGUF repo.

## 5. KV cache and VRAM

Formula (FP16 KV, 2 bytes per value):
`KV bytes = unique_layers × tokens × 2 (K and V) × n_kv_heads × head_dim × 2 bytes`
Sliding-window layers are capped at the window (1024 tokens). Global layers have 1 KV head; the card says they are unified (K=V), so one tensor instead of two.

- Sliding (40 layers): 8 KiB per token per layer → 320 KiB/token, capped at 1024 tokens → **320 MiB fixed** (0.335 GB) at any context ≥ 1024.
- Global (8 layers): 2 KiB per token per layer → 16 KiB/token if K and V are stored separately (upper bound); **8 KiB/token if unified** as the card says.
- Long-context total, unified: 320 + 8 = **328 KiB/token** (Raschka lists 330 KiB/token: match). Separate K/V upper bound: 336 KiB/token.

| Context | Global KV (FP16, upper bound, separate K/V) | Sliding KV (fixed) | Total KV (upper bound) | KV if global K/V unified |
| --- | --- | --- | --- | --- |
| 4k | 64 MiB | 320 MiB | 384 MiB (0.40 GB) | 352 MiB (0.37 GB) |
| 32k | 512 MiB | 320 MiB | 832 MiB (0.87 GB) | 576 MiB (0.60 GB) |
| 128k | 2.00 GiB (2.15 GB) | 320 MiB | 2.31 GiB (2.48 GB) | 1.31 GiB (1.41 GB) |
| 256k | 4.00 GiB (4.29 GB) | 320 MiB | 4.31 GiB (4.63 GB) | 2.31 GiB (2.48 GB) |

Cross-check: the tech report Table 3 lists 12B KV cache +0.28 GB at 32k with int8 KV caching. My unified FP16 figure at 32k is 0.60 GB; half (int8) is 0.30 GB — match.

**Reconciled 256k fit answer:** use the card's unified K=V as the main case. At 256k: 7.12 (Q4_K_M) + 2.48 (FP16 KV, unified) + 0.8 (overhead) = **10.40 GB → fits tight on 11.0 GB usable (estimate)**. With the batch-2 overhead and budget (0.5 GB, 12 GB usable) the same sum is 10.1 GB. If the runtime stores global K and V separately (upper bound 4.63 GB): 7.12 + 4.63 + 0.8 = **12.55 GB → does not fit at FP16**; then use Q8 KV (~2.32 GB, estimate): **10.24 GB → fits tight (estimate)**. So: 256k fits with FP16 KV when K=V is unified, else with Q8 KV. The overhead (0.5-0.8 GB) and the usable VRAM (11-12 GB) are estimates.

VRAM estimate = Q4_K_M weights + KV cache (FP16) + 0.8 GB runtime/compute buffer (assumption). Usable VRAM assumed 11.0 GB.

| Context | Q4_K_M weights | KV (FP16, upper bound) | KV if unified | Total VRAM (upper bound) | Fit on 11 GB usable |
| --- | --- | --- | --- | --- | --- |
| 4k | 7.12 GB | 0.40 GB | 0.37 GB | **8.32 GB** (8.0 GB with 0.5 GB overhead) | Fits fully |
| 32k | 7.12 GB | 0.87 GB | 0.60 GB | **8.79 GB** (8.2 GB with 0.5 GB overhead) | Fits fully |
| 128k | 7.12 GB | 2.48 GB | 1.41 GB | **10.40 GB** (9.0 GB with 0.5 GB overhead) | Fits tight (9.33 GB if unified K/V) |
| 256k | 7.12 GB | 4.63 GB | 2.48 GB | 12.55 GB separate → **does not fit**; **10.40 GB fits tight with unified K/V** | Fits only if unified |
| 256k, Q8 KV | 7.12 GB | ~2.32 GB (est.) | — | **10.24 GB** | Fits tight (estimate) |

Add ~0.18 GB if you load the mmproj for vision/audio. FP8 KV roughly halves KV; Q4 KV roughly quarters it (estimate).

## 6. Speed estimates on the RTX 3060 12 GB (all ESTIMATES unless marked measured)

Inputs: RTX 3060 12 GB **360 GB/s** bandwidth, 234-288 GB/s at 65-80% efficiency. Dense decode: `output tok/s ≈ (360 GB/s × 0.65-0.80) ÷ bytes read per token`, where bytes read = weights + KV read at that context.

**Decode table (reconciled).** Batch 2's rows (unified K/V, the card's layout) are the main answer. Batch 5's upper-bound rows (global K and V stored separately) are shown in brackets. Both give 31-38 tok/s at 4k.

| Context | Bytes read/token (main: unified K/V) | Output tok/s (estimate) | If K and V are separate (upper bound) | Prompt read tok/s |
| --- | --- | --- | --- | --- |
| 4k | 7.12 + 0.37 = 7.49 GB | **31-38** | 7.52 GB → 31-38 | 1,000-1,400 |
| 32k | 7.12 + 0.60 = 7.72 GB | **30-37** | 7.99 GB → 29-36 | 500-800 |
| 128k | 7.12 + 1.41 = 8.53 GB | **27-34** | 9.60 GB → 24-30 | 200-350 |
| 256k | 7.12 + 2.48 = 9.60 GB | **24-30** | would not fit at FP16 (use Q8 KV) | 100-200 |

Check: 4k 234 ÷ 7.49 = 31.2; 288 ÷ 7.49 = 38.4. 32k 234 ÷ 7.72 = 30.3; 288 ÷ 7.72 = 37.3. 128k 234 ÷ 8.53 = 27.4; 288 ÷ 8.53 = 33.8. 256k 234 ÷ 9.60 = 24.4; 288 ÷ 9.60 = 30.0. IQ4_XS (6.38 + 0.40 = 6.78 GB): **34-42 tok/s** (34.5-42.5).

**Measured cross-check (third party, different CPU/RAM):** a community RTX 3060 12 GB run of Gemma 4 12B (7.4 GB file) reports **1,293 tok/s prompt read and 38.7 tok/s output** (rinrin.pages.dev, July 2026). The measured output (38.7) sits at the top of the 4k band (31-38).

**Prompt read (reconciled).** The bands in the table above are calibrated from the measured RTX 3060 run (1,293 tok/s at 4k). The pure compute formula is: `(effective TFLOPS × 1e12) ÷ (2 × active params)`; dense 11.96B → 2 × 11.96e9 = 23.9 GFLOP/token; RTX 3060 ~51 TFLOPS FP16 × 20-35% = 10.2-17.85 TFLOPS → **427-747 tok/s ≈ 430-750 tok/s at short context (estimate)**. The formula assumes 20-35% of peak and is the conservative lower bound; the measured run (1,293 tok/s) is the anchor for the bands. Long prompts: sliding layers cap attention cost, the 8 global layers grow O(n²), expect a moderate drop (not measured).

**MTP effect (estimate):** Unsloth reports MTP makes GGUF generation ~1.4× to 2.2× faster (dense models benefit most). 4k with MTP: 31-38 × 1.4-2.2 = **43-84 tok/s**. This is the path to the 50+ tok/s goal for this model. MTP behaviour on llama.cpp was not measured here.

## 7. What can be edited

| Edit | Difficulty | Notes |
| --- | --- | --- |
| Weights (LoRA/QLoRA) | Easy-Medium | Unsloth supports Gemma 4 text/vision/audio/RL training; QLoRA is tight on 12 GB (see §10); 16-bit LoRA does not fit |
| Experts | N/A | Dense model |
| Layers (add/drop) | Remove: Medium; add: Very hard | No KV sharing, so simpler than E4B; pruning needs healing training; adding layers breaks the 6-layer sliding/global pattern and the tied embeddings |
| Attention (window, pattern, type) | Very hard (not practical) | Sliding 1024 + global 1-KV-head pattern, unified K/V and p-RoPE are baked into the weights; needs retraining |
| KV cache layout | Easy | Quantise KV in llama.cpp (`--cache-type-k/v q8_0` or `q4_0`); halves/quarters KV and lets 256k fit with Q8 KV if K and V are separate (estimate); K=V global layout is code-level |
| Tokenizer | Medium-Hard | 262K vocab, tied embeddings; resize works, but new tokens need embedding and head training |
| Embeddings | Medium | Tied input/output embeddings; changing them also changes the output projection |
| Context extension | Hard | 256K native; beyond 256K needs RoPE scaling and long-context training data; MRCR at 128k is 43.4% |
| Architecture changes | Very hard | Encoder-free unified multimodal design; needs full retraining |
| Full retraining | Not on this card | Full fine-tune ~80 GB per Google's tuning table; partial (LoRA) continued training is hard |

## 8. What it already has

- MoE: No (dense 11.95B; the 26B-A4B is the MoE sibling).
- Hybrid attention: Yes (40 sliding-window layers with window 1024 + 8 global layers with unified K/V and p-RoPE).
- MTP: Yes, optional. Separate 400M-parameter drafter head; Unsloth ships `mtp-gemma-4-12b-it.gguf` (465 MB Q8_0); llama.cpp runs it with `--spec-type draft-mtp`. Base config has no MTP field — treat as optional.
- Reasoning mode: Yes. `<|think|>` at the start of the system prompt (`enable_thinking=True` in the HF processor); thinking block uses `<|channel>thought ... <channel|>`.
- Tool calling: Yes, native function calling with the canonical Gemma 4 chat template (`chat_template.jinja`, published 2026-07-09).
- Vision / audio: Yes, both, encoder-free (image patches and audio chunks projected straight into the decoder): image, video frames (≤60 s at 1 fps), audio (≤30 s), speech translation (CoVoST 38.5).
- Long context: 256K.
- Chat template: Yes. Native `system` / `user` / `assistant` roles, tool declarations, `enable_thinking` switch; use `--jinja` in llama.cpp.
- Other: 35+ languages out of the box (pre-trained on 140+); variable image token budgets (70/140/280/560/1120).

## 9. What cannot be added / limits

- Architecture: encoder-free unified design; attention pattern and tied embeddings are fixed. Audio max 30 s; video max 60 s at 1 fps.
- Context: 262,144 native. More needs RoPE scaling and retraining. MRCR v2 8-needle at 128k is only 43.4% (vendor): long-context retrieval is weaker than Qwen3.5-9B (63.0 AA-LCR).
- Skills not trained: no published SWE-bench Verified score; HLE no tools is low (5.2%). Not a dedicated coding-agent model.
- Licence: Apache 2.0 only — keep notices/licence, state changes; no trademark rights (do not imply Google endorsement).
- Runtimes: needs recent transformers (`Gemma4UnifiedForConditionalGeneration`, `AutoModelForMultimodalLM`, v5.10.0.dev0 in config) and recent llama.cpp (Unsloth guide works; mmproj-F16 for vision/audio). Unsloth warns `llama-cli` may not reliably disable thinking — use `llama-server`. QAT, MTP and NVFP4 are separate repos; their behaviour on RTX 3060 (Ampere, no FP4 hardware) is unverified — NVFP4 is for Blackwell-class GPUs and not useful here. Unsloth notes an IndexError bug on 31B and 26B-A4B in some transformers versions (not listed for 12B).
- Memory on card: 256k fits tight with FP16 KV only if global K/V are stored unified (10.40 GB total, estimate); with separate K/V it needs Q8 KV (10.24 GB); otherwise stay at ≤128k.

## 10. Fine-tune support on RTX 3060 12 GB (Unsloth / QLoRA / LoRA)

- Unsloth supports Gemma 4 fine-tuning: dedicated guide for text, vision, audio and RL (`https://unsloth.ai/docs/models/gemma-4/train`): "Unsloth trains Gemma 4 ~1.5x faster with ~60% less VRAM than FA2 setups"; "Gemma 4 E2B trains on 8GB VRAM. E4B requires 10GB VRAM"; "31B QLoRA works with 22GB", RL on 9 GB VRAM; Gemma 4 12B LoRA needs more than 12 GB (general family requirements).
- Google's official tuning table (`https://gemma.ai/tuning`, peak VRAM at sequence length 2,048): **Gemma 4 12B QLoRA ~11 GB; full fine-tuning ~80 GB.**
- Unsloth general minimum table (`https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements`): 11B QLoRA 7.5 GB / LoRA 29 GB; 14B QLoRA 8.5 GB / LoRA 33 GB. A 12B model sits between: about 8 GB minimum QLoRA, 16-bit LoRA far above 12 GB.
- Third-party estimates for Gemma 3 12B (same size class): QLoRA about 11.8-14 GB at 2,048-token sequences, batch 1, rank 16 (llmanatomy.com; kojen.ai).
- **QLoRA verdict (reconciled):** ~11 GB peak per Google's official table at 2k sequence length vs 11.0 GB usable (12 GB card) → **borderline / tight edge (estimate)**. Use batch 1, 2k sequence length, gradient checkpointing, small rank, and close other GPU apps. Unsloth's ~60% VRAM reduction may help; no Gemma-4-12B-specific 12 GB figure was found.
- 16-bit LoRA: does not fit 12 GB for a 12B model (≈29-33 GB from the Unsloth table).
- Full bf16 fine-tune: ~80 GB per Google → does not fit.

## 11. Fit with BubbaAI

| Speciality | Score | Reason |
| --- | --- | --- |
| Memory | Partial | 256k native, but MRCR 128k 43.4%; good for multimodal memory (images/audio) with external memory |
| Coding | Partial-Yes | LiveCodeBench v6 72.0%, Codeforces 1659, SciCode 38.0; no SWE-bench published; Ornith-1.5-9B scores much higher on agentic coding |
| Agentic workflow | Yes | Tau2 69.0%, native function calling, native system role |
| Sub-agents | Yes | Multimodal worker (vision/audio/OCR/ASR) with tool calling and thinking |
| Reasoning | Yes | MMLU Pro 77.2%, GPQA 78.8%, AIME 2026 77.5%, BBEH 53.0 |
| Tool usage | Yes | Native function calling, Tau2 69.0% |

- Memory: 256K native and it fits the card at 256K (10.40 GB with FP16 KV if unified K/V, estimate). Best Gemma 4 for a 256K memory sidecar, graph RAG context and J-Space state.
- Sub-agents: 31-38 tok/s at 4k without MTP; several concurrent sub-agents share the same 360 GB/s, so each gets slower. With MTP, 43-84 tok/s (estimate).
- Sidecar fit: memory system (multimodal memory worker for image/audio/document/OCR input); J-Space (reasoning with configurable thinking); graph RAG (256k context and multimodal retrieval, but long-context retrieval is only moderate); 256k context — native, fits tight with unified K/V at FP16 or with Q8 KV if separate.
- Speed vs 50+ tok/s goal: base speed 31-38 at 4k is below 50. With MTP (1.4-2.2x) it reaches 43-84 at 4k (estimate). 200-300 aspirational is not reachable on 360 GB/s.
- **Role verdict (reconciled):** batch 2 called it a strong main-brain candidate; batch 5 called it a multimodal sidecar / sub-agent. Merged answer: **primary role = multimodal sidecar / sub-agent** (vision, audio, OCR, speech translation). It is a **main-brain candidate only with MTP** (43-84 tok/s, estimate) or a smaller quant (IQ4_XS 34-42 tok/s); plain Q4_K_M at 31-38 tok/s misses the 50 tok/s floor. 256K context, fits 12 GB at Q4 up to 128k and tight at 256k, Apache 2.0 (easy rename to BubbaAI).

## 12. Sources

- Base model card: https://huggingface.co/google/gemma-4-12B
- Instruct model card: https://huggingface.co/google/gemma-4-12B-it
- HF api (model info, repo creation date): https://huggingface.co/api/models/google/gemma-4-12B-it
- Config: https://huggingface.co/google/gemma-4-12B/raw/main/config.json ; https://huggingface.co/google/gemma-4-12B-it/raw/main/config.json
- Gemma 4 model card docs: https://ai.google.dev/gemma/docs/core/model_card_4
- Gemma docs model card: https://gemma.ai/models/gemma-4/model-card
- Gemma 4 technical report: https://arxiv.org/html/2607.02770
- Google developer guide (12B, 3 June 2026): https://developers.googleblog.com/gemma-4-12b-the-developer-guide
- DeepMind blog: https://deepmind.google/blog/introducing-gemma-4-12b-a-unified-encoder-free-multimodal-model
- HF blog (Gemma 4 family): https://huggingface.co/blog/gemma4
- Raschka fact sheet (330 KiB/token, release date): https://sebastianraschka.com/llm-architecture-gallery/models/gemma-4-12b/
- Unsloth GGUF sizes: https://huggingface.co/unsloth/gemma-4-12b-it-GGUF ; tree: https://huggingface.co/api/models/unsloth/gemma-4-12b-it-GGUF/tree/main ; HF API search: https://huggingface.co/api/models?search=gemma-4-12B-it-GGUF&limit=10 ; https://huggingface.co/api/models?author=unsloth&search=gemma-4-12b&limit=10
- Unsloth run guide: https://unsloth.ai/docs/models/gemma-4
- Unsloth fine-tune guide: https://unsloth.ai/docs/models/gemma-4/train
- Unsloth MTP guide: https://unsloth.ai/docs/models/mtp.md
- Unsloth VRAM table: https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
- Google tuning table: https://gemma.ai/tuning
- Third-party fine-tune memory: https://llmanatomy.com/model/gemma-3-12b ; https://kojen.ai/vram/gemma-3-12b
- GGUF sizes and QAT: https://rohitghumare.com/guides/gemma-4 ; https://huiahub.com/blog/run-gemma-4-locally
- Measured RTX 3060 speed: https://rinrin.pages.dev/blog/articles/20260701
- RTX 3060 calibration: https://github.com/ggml-org/llama.cpp/discussions/15013 ; https://specpicks.com/reviews/llama-cpp-rtx-3060-llama-bench-2026

## 13. Pass 117 addendum (2026-12-27): measured RTX 3060 QAT rows

Source: https://github.com/Ajay9o9/runs-on-a-3060/blob/main/RESULTS.md (read 2026-12-27). Machine: RTX 3060 12 GB, Ryzen 9 9900X, 64 GB RAM, Ubuntu. Quant QAT, KV q8_0.

| Depth | Mode | Prefill pp4096 tok/s | Output tg256 tok/s |
| --- | --- | --- | --- |
| 32k | QAT, no MTP | ~1,000 | ~39 |
| 32k | QAT + MTP n-max 4 | ~1,011 | ~40.5 |
| 64k | QAT, no MTP | ~810 | ~39 |
| 64k | QAT + MTP n-max 4 | ~808 | ~35 |

These are third-party measurements on a 64 GB RAM host, not on the owner's PC. They confirm the earlier 30-40 tok/s band and show MTP gives little gain at 32k-64k on this setup (and costs output speed at 64k). Rows past 64k and on the owner's exact 32 GB PC are still unmeasured.


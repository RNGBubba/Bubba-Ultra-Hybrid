# Falcon-H1R-7B (tiiuae/Falcon-H1R-7B) — Batch 5 research report

**Quick verdict for the RTX 3060 12 GB:** Best small reasoning model in this batch for the card. Fits fully at Q4_K_M (4.28 GiB) with up to ~128k context in FP16 KV; 256k does not fit. Strong math/coding reasoning (AIME-24 88.1, LiveCodeBench 68.6) with a ` thinking` mode, but weak agentic/tool scores. Licence is the TII Falcon-LLM License (Apache-2.0-based with conditions).

## 1. Identity and licence
- **Exact HF repo id:** `tiiuae/Falcon-H1R-7B`
- **Author:** Technology Innovation Institute (TII), Abu Dhabi.
- **Release date:** 5 January 2026 (arXiv:2601.02346 submitted 5 Jan 2026; blog published 5 Jan 2026; TII press release 5 Jan 2026). HF repo created 29 Oct 2025; last modified 21 Jan 2026.
- **Licence:** Falcon-LLM License (HF tag `license: other`, `license_name: falcon-llm-license`), text at https://falconllm.tii.ae/falcon-terms-and-conditions.html. The Falcon-H1 blog describes the family licence as "permissive ... based on Apache 2.0".
- **Rename allowed?** The licence text read is based in part on Apache 2.0 and permits modified versions. No clause in the text read forbids renaming. Conditions: modified files must carry prominent notices that you changed them; keep copyright, patent, trademark and attribution notices; include any NOTICE text; pass on Acceptable Use Policy restrictions in your distribution terms. No trademark licence was seen, so do not use the Falcon name/marks as your own brand. (Summary of the page read on 17 Dec 2026; the page lists several TII licences — confirm the exact Falcon-LLM License version that applies. Not legal advice.)
- **Redistribute allowed?** Yes — copies and Derivative Works, with or without modifications, in Source or Object form, subject to the conditions above. Royalty-free patent licence.
- **Commercial use allowed?** The licence text read does not bar commercial use, but the Acceptable Use Policy applies and must be passed on.
- **Lineage / related repos:** Built on `tiiuae/Falcon-H1-7B-Base` (not on the instruct model). Official GGUF: `tiiuae/Falcon-H1R-7B-GGUF`. Unsloth: `unsloth/Falcon-H1R-7B`, `unsloth/Falcon-H1R-7B-GGUF`. Family collection: `tiiuae/falcon-h1r` (5 items).

## 2. Architecture
- **Params:** 7,585,648,736 total (**7.59B, dense**; HF safetensors metadata).
- **Architecture class:** `FalconH1ForCausalLM` (`model_type: falcon_h1`), causal decoder-only, **parallel hybrid Transformer + Mamba-2** (same backbone as Falcon-H1-7B).
- **Hybrid layout:** every one of the **44 layers** runs attention and a Mamba-2 SSM in parallel on the same input; outputs are concatenated before the block output projection (Falcon-H1 technical report §2).
- **Attention:** GQA, 12 query heads, 2 KV heads, head_dim 128. RoPE theta = 1e11. No sliding window.
- **Mamba-2 SSM:** 24 heads, head_dim 128, d_state 256, expand 2, groups 1, conv kernel 4, chunk size 128 (config; H1-Instruct uses 256).
- **MLP:** hidden size 3072, intermediate size 12,288, SiLU, RMSNorm.
- **MTP:** No MTP layer in config.
- **Context length:** config `max_position_embeddings` = 262,144. Card/blog: 256K context; vLLM default `--max-model-len` is 262,144. Training: cold-start SFT with reasoning traces up to 48k tokens, then GRPO RL.
- **Vocab size:** 130,048. Tokenizer: HF tokenizer (`tokenizer.json`; `tokenizer_class: PreTrainedTokenizer`).
- **Embeddings:** untied (`tie_word_embeddings: false`).
- **Reasoning format:** generates thinking inside `<think>...</think>` followed by the final answer. Recommended sampling: temperature 0.6, top_p 0.95, max new tokens up to 65,536.

## 3. Benchmarks (with links)
Vendor self-reported (TII) unless marked independent.

| Category | Benchmark | Falcon-H1R-7B | Source |
|---|---|---|---|
| Math | AIME24 | **88.1** | Card / blog |
| Math | AIME25 | **83.1** | Card / blog |
| Math | HMMT25 | **64.9** | Card / blog |
| Math | AMO-Bench | **36.3** | Card / blog |
| Math | MATH500 | **97.4** | Card / blog |
| Code | LiveCodeBench v5–v6 | **68.6** | Card / blog |
| Code | SciCode (sub / main) | 28.3 / 3.9 | Card |
| General | GPQA-Diamond | 61.3 | Card / blog |
| General | MMLU-Pro | 72.1 | Card / blog |
| General | HLE | 11.1 | Card / blog |
| Instruction following | IFBench | 53.4 | Card / blog |
| Agentic workflows | τ²-Bench Telecom | 25.4 | Card |
| Agentic workflows | Terminal-Bench Hard | 4.9 | Card / blog |
| Test-time scaling (DeepConf) | AIME24 / AIME25 | **96.7 / 96.7** | Card |
| Test-time scaling (DeepConf) | GPQA-D / AMO-Bench | 70.2 / 35.9 | Card |
| Independent | Artificial Analysis Intelligence Index v4.0 | **16** | Blog (AA evaluation) |

Blog notes: Artificial Analysis observed higher output token usage; the model was not explicitly optimised for agentic workflows and externalises reasoning more fully on agentic tasks. Tool-calling benchmark (BFCL etc.): not published.

## 4. Download size
- **BF16:** **15.17 GB (14.13 GiB)** = 7.586B × 2 bytes; 4 safetensors shards (HF usedStorage 15.18 GB).
- **Q4_K_M GGUF (official TII):** `tiiuae/Falcon-H1R-7B-GGUF` → `Falcon-H1R-7B-Q4_K_M.gguf`: **4.598 GB (4.28 GiB)**.
- **Other official TII quants (same repo):**

| Quant | Size |
|---|---|
| IQ4_XS | 4.190 GB |
| Q4_K_S | 4.404 GB |
| Q4_0 | 4.380 GB |
| Q3_K_M | 3.688 GB |
| Q2_K | 2.894 GB |
| Q5_K_M | 5.390 GB |
| Q6_K | 6.232 GB |
| Q8_0 | 8.069 GB |
| BF16 / F16 GGUF | 15.179 GB |
| F32 GGUF | 30.348 GB |

- **Unsloth Dynamic GGUF** (`unsloth/Falcon-H1R-7B-GGUF`): UD-Q4_K_XL 4.66 GB, Q4_K_M 4.6 GB, UD-Q5_K_XL 5.40 GB, UD-Q6_K_XL 6.68 GB, UD-Q8_K_XL 9.41 GB, UD-Q3_K_XL 3.81 GB, UD-Q2_K_XL 3.05 GB, UD-IQ2_M 2.73 GB, UD-IQ1_M 2.05 GB.
- Official org publishes GGUF (TII). Unsloth also publishes GGUF and a fine-tune repo.

## 5. KV cache and VRAM math
Assumptions: FP16 KV cache (2 bytes). Usable VRAM on RTX 3060 12 GB ≈ **11.0 GiB** (about 1 GiB left for Windows/display). 1 GiB = 1.0737 GB.

**Formula (attention in every layer, FP16 KV):**
`bytes per token per layer = 2 (K and V) × n_kv_heads × head_dim × 2 bytes = 4 × 2 × 128 = 1,024 bytes (1 KiB)`.
`44 layers × 1 KiB = 44 KiB per token` (45,056 bytes).

**Mamba-2 state (fixed per sequence, does not grow with context):**
`44 layers × 24 heads × 128 head_dim × 256 d_state = 34,603,008 elements`.
- At FP32: 138.4 MB = **132 MiB (0.129 GiB)** per sequence.
- At FP16: 66 MiB (0.065 GiB). (llama.cpp state dtype not verified; assume FP32 for the totals below.)
- Conv state ≈ 2.5 MB total.

| Context | Attention KV | Mamba state (FP32) | Total cache | In GB |
|---|---|---|---|---|
| 4k | 0.172 GiB | 0.129 GiB | **0.301 GiB** | 0.323 GB |
| 32k | 1.375 GiB | 0.129 GiB | **1.504 GiB** | 1.615 GB |
| 128k | 5.500 GiB | 0.129 GiB | **5.629 GiB** | 6.044 GB |
| 256k | 11.000 GiB | 0.129 GiB | **11.129 GiB** | 11.950 GB |

**Total VRAM with Q4_K_M (4.283 GiB) + 0.8 GiB CUDA/llama.cpp overhead (assumption):**
- 4k: 4.283 + 0.301 + 0.8 = **5.38 GiB → fits fully**.
- 32k: 4.283 + 1.504 + 0.8 = **6.59 GiB → fits fully**.
- 128k: 4.283 + 5.629 + 0.8 = **10.71 GiB → fits (tight, ~0.3 GiB margin)**.
- 256k: 4.283 + 11.129 + 0.8 = **16.21 GiB → does not fit** on 12 GB with FP16 KV.

With Q8_0 weights (7.52 GiB): 4k = 8.62 GiB (fits), 32k = 9.82 GiB (fits), 128k = 13.94 GiB (does not fit).
Note: halving KV with FP8/Q8 KV cache would make 256k about 10.65 GiB (marginal fit), but quality and llama.cpp support for FP8 KV on this architecture are **unverified**.

## 6. Speed estimates on the RTX 3060 12 GB (all **Estimate**)
Inputs: RTX 3060 12 GB bandwidth 360 GB/s; decode efficiency 0.65–0.80; FP16 tensor peak ~51 TFLOPS with 20–35% real efficiency for Q4 llama.cpp GEMM. No measured RTX 3060 numbers were found for this model.

**Decode formula:** `tok/s ≈ (360 GB/s × 0.65–0.80) ÷ bytes read per token`.
Bytes read per token ≈ Q4_K_M weight file (4.598 GB) + KV cache read at that context.

| Context | Bytes read/token | Estimate (tok/s) |
|---|---|---|
| Short (~0) | 4.598 GB | 234/4.598 = **51** to 288/4.598 = **63** |
| 4k | 4.598 + 0.185 = 4.783 GB | **49–60** |
| 32k | 4.598 + 1.476 = 6.074 GB | **39–47** |
| 128k | 4.598 + 5.906 = 10.504 GB | **22–27** |
| 256k (does not fit) | 4.598 + 11.811 = 16.409 GB | **14–18** |

**Prompt read formula:** `tok/s ≈ (effective TFLOPS × 1e12) ÷ (2 × params)`.
Effective TFLOPS = 51 × 0.20–0.35 = 10.2–17.85 TFLOPS. `2 × 7.586e9 = 15.17e9` FLOPs/token → **672–1,177 tok/s** at short context (Estimate).
Attention adds `4 × seq × 12 heads × 128 × 44 layers = 270,336 × seq` FLOPs per token:
- 4k: +1.11e9 FLOPs/token (+7%) → **~627–1,098 tok/s**.
- 32k: +8.86e9 FLOPs/token (+58%) → **~424–743 tok/s**.
- 128k: +35.4e9 FLOPs/token (+233%) → **~202–353 tok/s**.
(Estimate; ignores SSM scan overhead.)

**Reasoning note:** the model can generate very long thinking traces (up to 65,536 new tokens recommended). At ~50 tok/s, 10,000 thinking tokens take about 3.3 minutes. Test-time scaling (DeepConf, many parallel chains) multiplies compute.

## 7. What Bubba can edit (and how easy)
| Item | Possible? | Ease | Reason |
|---|---|---|---|
| Weights (LoRA/merge) | Yes | Medium | Standard LoRA on attention/MLP; Mamba layers need kernel support. |
| Experts | N/A | — | Dense model, no experts. |
| Layers | Yes, in principle | Very hard | Depth changes break the hybrid balance; needs retraining. |
| Attention | Yes, in principle | Hard | Attention/SSM head ratio is a trained design choice; changing it needs retraining. |
| KV cache layout | Partly | Medium | GQA + Mamba state; llama.cpp handles it; custom layouts need code changes. |
| Tokenizer | Yes | Hard | Vocab 130,048; resize + embedding training + fine-tune. |
| Embeddings | Yes | Medium | Untied embeddings; can be trained. |
| Context extension | Yes | Medium | Trained to 256K; config allows 262,144. Past 256K needs long-context data. |
| Architecture changes | Yes | Very hard | Needs full retraining. |
| Full / partial retraining | Partial only | Very hard | Full retrain of 7.6B is not feasible on one 12 GB card. |

## 8. What it already has
- **MoE:** No — dense 7.59B.
- **Hybrid attention:** Yes — parallel attention + Mamba-2 in all 44 layers.
- **MTP:** No.
- **Reasoning mode:** Yes — always reasons in `<think>...</think>` blocks (default system prompt asks for thinking). No non-thinking toggle documented.
- **Tool calling:** Chat template supports tools (`<tools>` XML, `<tool_call>` JSON). vLLM: `--enable-auto-tool-choice --tool-call-parser hermes`. Trained with some tool-calling data, but agentic scores are weak (τ²-Bench Telecom 25.4, Terminal-Bench Hard 4.9).
- **Vision/audio:** No — text only.
- **Long context:** Yes — 256K context.
- **Chat template:** ChatML-style (`<|im_start|>` / `<|im_end|>`) with `<think>` handling and tools branch. Unsloth notes chat-template fixes; use `--jinja` in llama.cpp.
- **Base model:** Yes — `tiiuae/Falcon-H1-7B-Base`.
- **Languages:** Card says English, Multilingual; HF tag lists English only.

## 9. What cannot be added / limits
- **Architecture limits:** hybrid parallel mixer fixed at 12 attention heads / 24 SSM heads per layer; changing the ratio needs retraining.
- **Context training limit:** 256K trained. 256K does not fit on 12 GB with FP16 KV.
- **Skills never trained:** weak agentic workflow and terminal use (Terminal-Bench Hard 4.9, τ²-Bench Telecom 25.4); no vision/audio; no published tool-calling benchmark; not a general long-context RAG specialist (no 7B HELMET numbers published).
- **Licence limits:** Falcon-LLM License (not plain Apache 2.0): keep notices, mark modified files, pass on Acceptable Use Policy, no trademark grant seen. Commercial use not barred in the text read, but check the Acceptable Use Policy.
- **llama.cpp support:** official GGUF repo gives llama.cpp serve instructions (`llama-server -m ... --temp 0.6 --top-p 0.95 -n 65536 --jinja`). Unsloth GGUF also available. Not tested here.
- **Unsloth support:** Unsloth publishes `unsloth/Falcon-H1R-7B` and GGUF repos, but the Unsloth docs do not specifically confirm Falcon-H1/H1R fine-tuning (docs query, 17 Dec 2026). Treat QLoRA support as **unconfirmed**.

## 10. Fine-tune support on the card (Unsloth / QLoRA / LoRA)
- **Unsloth docs:** do not specifically confirm Falcon-H1/H1R support. Published minimums: **7B QLoRA = 5 GB**, **8B QLoRA = 6 GB**; 7B LoRA (16-bit) = 19 GB, 8B LoRA = 22 GB (absolute minimums; some models need more).
- **QLoRA memory math (Estimate):** 4-bit weights ≈ 4.6 GB (Q4_K_M) + LoRA adapters/optimizer (~0.1–0.5 GB for rank 16–64) + activations (depends on sequence length and batch) + 1–2 GB overhead → roughly **6–8 GB at 2k–4k sequence length**, so it should fit 12 GB if kernels support the hybrid layers. Long reasoning traces (up to 48k tokens in training) would need much more memory; train on shorter samples. **Unverified without running.**
- **bf16 LoRA (16-bit):** Unsloth's 7B minimum is 19 GB → **does not fit 12 GB**.
- **Full bf16 fine-tune:** weights 15.17 GB + gradients 15.17 GB + Adam states ~60.7 GB → **does not fit**.

## 11. Fit with Bubba (Ultra Hybrid target)
| Speciality | Score | Reason |
|---|---|---|
| Memory | Partial | 256K context helps RAG; no dedicated memory training. |
| Coding | **Yes** | LiveCodeBench v5–v6 68.6, SciCode 28.3; strong reasoning-driven coding. |
| Agentic workflow | No | Terminal-Bench Hard 4.9, τ²-Bench Telecom 25.4; AA notes high token use and no agentic optimisation. |
| Sub-agents | **Yes** | Small, fast, strong math/code reasoning — good as a reasoner sub-agent or verifier. |
| Reasoning | **Yes** | AIME24 88.1, AIME25 83.1, GPQA-D 61.3; DeepConf test-time scaling reaches AIME 96.7. |
| Tool usage | Partial | Tool template exists, but agentic/tool scores are weak. |

**Sidecar fit:**
- **Memory system:** partial — long context is useful, but not a memory/RAG specialist.
- **J-Space (scratch/reasoning space):** **excellent** — explicit `<think>` traces, long output budget, strong reasoning per GB.
- **Graph RAG:** partial — long context helps, but no published RAG benchmarks for 7B.
- **256k context:** model supports 256K natively, but Q4 weights + 11.13 GiB cache = 16.2 GiB → **does not fit 12 GB** at FP16 KV. Up to ~128k fits.

**Verdict:** Strong **reasoning sidecar / sub-agent** on this card at Q4 (fits fully at 32k, tight at 128k). Not the main agentic/tool model.

## 12. Sources
1. https://huggingface.co/tiiuae/Falcon-H1R-7B
2. https://huggingface.co/tiiuae/Falcon-H1R-7B/raw/main/config.json
3. https://huggingface.co/tiiuae/Falcon-H1R-7B/raw/main/tokenizer_config.json
4. https://huggingface.co/tiiuae/Falcon-H1R-7B/raw/main/generation_config.json
5. https://huggingface.co/api/models/tiiuae/Falcon-H1R-7B
6. https://huggingface.co/blog/tiiuae/falcon-h1r-7b
7. https://falcon-lm.github.io/blog/falcon-h1r-7b
8. https://arxiv.org/abs/2601.02346
9. https://www.tii.ae/news/tii-launches-falcon-reasoning-best-7b-ai-model-globally-also-outperforms-larger-models
10. https://huggingface.co/tiiuae/Falcon-H1R-7B-GGUF/raw/main/README.md
11. https://huggingface.co/api/models/tiiuae/Falcon-H1R-7B-GGUF/tree/main
12. https://huggingface.co/unsloth/Falcon-H1R-7B
13. https://huggingface.co/unsloth/Falcon-H1R-7B-GGUF
14. https://falconllm.tii.ae/falcon-terms-and-conditions.html
15. https://arxiv.org/html/2507.22448v1
16. https://unsloth.ai/docs/get-started/fine-tuning-for-beginners/unsloth-requirements

# North Mini Code 1.0 (CohereLabs/North-Mini-Code-1.0) — Batch 5 research report

**Quick verdict for the RTX 3060 12 GB:** Strong 2026 agentic-coding MoE (30.48B total, 3B active), Apache 2.0, 256K context, tool use and interleaved thinking. It does **not** fit fully on the card at Q4: Q4_K_M is 17.5–17.9 GiB. Only a 2-bit build (UD-Q2_K_XL, 9.76 GiB) fits at about 4k context, or use partial CPU offload. Not a main-model fit for this card; a good target if the owner moves to a 24 GB+ card.

## 1. Identity and licence
- **Exact HF repo id:** `CohereLabs/North-Mini-Code-1.0`
- **Author:** Cohere and Cohere Labs.
- **Release date:** 9 June 2026 (blog "Introducing North Mini Code", published 9 June 2026). HF repo created 5 June 2026; last modified 15 June 2026.
- **Licence:** Apache 2.0 (HF tag `license:apache-2.0`; card says "License: Apache 2.0").
- **Rename allowed?** Yes. Apache 2.0 lets you modify and redistribute under a different name, if you keep copyright and licence notices, state that you changed files, and include a copy of the licence. Apache 2.0 does not grant trademark rights, so do not imply Cohere or North endorsement.
- **Redistribute allowed?** Yes, original, modified and quantized, for commercial and non-commercial use. Patent grant included.
- **Lineage / related repos:** New Cohere family ("North"), not a fine-tune of Command. Related: `CohereLabs/North-Mini-Code-1.0-fp8`, `CohereLabs/North-Mini-Code-1.0-w4a16`, `CohereLabs/North-Mini-Code-1.0-dspark` (speculative-decoding draft, Dec 2026), `CohereLabs/North-Mini-Code-1.0-eagle`; community: `unsloth/North-Mini-Code-1.0`, `unsloth/North-Mini-Code-1.0-GGUF`, `bartowski/North-Mini-Code-1.0-GGUF`, `mradermacher/North-Mini-Code-1.0-GGUF`, `mlx-community/North-Mini-Code-1.0-4bit`.

## 2. Architecture
- **Params:** 30,484,303,872 total (30.48B, HF safetensors metadata); **3B active** per token (card and blog). Sparse MoE.
- **Architecture class:** `Cohere2MoeForCausalLM` (`model_type: cohere2_moe`), decoder-only Transformer with sparse MoE.
- **Layers:** 49. Hidden size 2048. 32 attention heads, 4 KV heads (GQA), head_dim 128.
- **Attention:** interleaved sliding-window attention with RoPE and global full attention with **no positional embeddings (NoPE)**, in a 3:1 ratio (card, blog). Config `layer_types`: 13 `full_attention` layers (every 4th, starting at layer 1) and 36 `sliding_attention` layers. Sliding window = 4096 tokens.
- **MoE layout:** 128 experts per MoE layer, 8 active per token, 0 shared experts. SwiGLU expert FFN, `moe_intermediate_size` 768. Router applies sigmoid before top-k. One dense layer before the sparse layers (`first_k_dense_replace: 1`, prefix dense intermediate size 3072). Parallel block (`use_parallel_block: true`).
- **MTP:** No MTP layer in the config. A separate `-dspark` speculative-decoding repo exists (Dec 2026).
- **Context length:** card says **256K context and 64K max output**. Config `max_position_embeddings` = 500,000. Post-training used 64K then 128K context in SFT, and 128K rollouts in RL (blog).
- **Vocab size:** 262,144. Tokenizer: HF fast tokenizer (`tokenizer.json`, 28.2 MB; `tokenizer_class: TokenizersBackend`). Special tokens include `<|START_THINKING|>`, `<|END_THINKING|>`, `<|START_ACTION|>`, `<|END_ACTION|>`, `<|START_TOOL_RESULT|>`, `<|END_TOOL_RESULT|>`, FIM tokens.
- **Embeddings:** tied (`tie_word_embeddings: true`). RoPE theta 50,000. No vision or audio (text only).

## 3. Benchmarks (with links)
All scores below are vendor self-reported unless marked independent.

| Category | Benchmark | Score | Source |
|---|---|---|---|
| Agentic coding | SWE-bench Verified | **67.6** | HF eval-results on card page |
| Agentic coding | SWE-bench Pro | **40.2** | HF eval-results on card page |
| Agentic coding | Terminal-Bench 2.0 (v2) | **36** | HF eval-results on card page |
| Coding (index) | Artificial Analysis Coding Index | **33.4** | Cohere blog (cites AA index) |
| SFT checkpoint (pre-RL) | SWE-bench Verified pass@10 | 80.2 | Cohere blog |
| SFT checkpoint (pre-RL) | Terminal-Bench v2 pass@10 | 55.1 | Cohere blog |
| Agentic coding | mini-SWE-agent pass@1 | 61.0 | Cohere blog |
| Human eval | Code-editing win rate vs SFT | 66.1% | Cohere blog |
| Agentic coding | Terminal-Bench Hard, SciCode, LiveCodeBench v6 | Shown in card figure; numbers not in card text | Card (figure only) |
| General knowledge / reasoning | MMLU, GPQA, AIME, etc. | Not published | — |
| Tool calling (standalone BFCL) | — | Not published | — |

Method notes (card/blog): SWE-Agent harness v1.1.0 for SWE-Bench; single terminal tool ReAct harness for Terminal-Bench v2; Terminus-2 for Terminal-Bench Hard; 3 seeds, temperature 1.0, top_p 0.95. The blog says the model was trained across several agent harnesses (SWE-Agent, mini-SWE-agent, OpenCode, Terminus 2) for robustness.

## 4. Download size
- **BF16:** **60.97 GB (56.78 GiB)** = 30.484B params × 2 bytes. 49 safetensors shards (sum of shard sizes ≈ 60.97 GB).
- **Q4 GGUF (third party; Cohere does not publish GGUF):**
  - `unsloth/North-Mini-Code-1.0-GGUF` → `North-Mini-Code-1.0-UD-Q4_K_M.gguf`: **19.20 GB (17.88 GiB)**.
  - `bartowski/North-Mini-Code-1.0-GGUF` → `North-Mini-Code-1.0-Q4_K_M.gguf`: **18.74 GB (17.46 GiB)**.
- **Other quants (from the same HF file listings):**

| Quant | Repo | Size |
|---|---|---|
| UD-Q4_K_XL | unsloth | 19.25 GB (17.93 GiB) |
| UD-IQ4_XS | unsloth | 15.23 GB (14.18 GiB) |
| UD-Q3_K_M | unsloth | 14.21 GB (13.24 GiB) |
| UD-Q2_K_XL | unsloth | 10.48 GB (9.76 GiB) |
| UD-IQ2_M | unsloth | 9.86 GB (9.19 GiB) |
| Q8_0 | unsloth / bartowski | 32.44 GB (30.21 GiB) |
| MXFP4_MOE | unsloth | 18.66 GB (17.38 GiB) |
| Q6_K | bartowski | 26.40 GB (24.59 GiB) |
| Q5_K_M | bartowski | 21.85 GB (20.35 GiB) |
| Q3_K_M | bartowski | 14.21 GB (13.23 GiB) |
| Q2_K | bartowski | 11.09 GB (10.33 GiB) |
| IQ2_M | bartowski | 10.55 GB (9.82 GiB) |

- **Official Cohere quantized repos:** FP8 (`-fp8`) and W4A16 (`-w4a16`). No official GGUF.

## 5. KV cache and VRAM math
Assumptions: FP16 KV cache (2 bytes per element). Usable VRAM on the RTX 3060 12 GB ≈ **11.0 GiB** (about 1 GiB left for Windows/display). 1 GiB = 1.0737 GB.

**Formula (full-attention layer, FP16 KV):**
`bytes per token per layer = 2 (K and V) × n_kv_heads × head_dim × 2 bytes = 4 × 4 × 128 = 2,048 bytes (2 KiB)`.

- Full-attention layers: 13 → `13 × 2 KiB = 26 KiB per token` (26,624 bytes).
- Sliding-window layers: 36 layers, window 4096 → fixed cap `36 × 4096 × 2 KiB = 288 MiB (0.281 GiB)` per sequence.
- No Mamba/SSM state (pure attention model).

| Context | Full-attn KV | Sliding KV (fixed) | Total KV | In GB |
|---|---|---|---|---|
| 4k | 0.102 GiB | 0.281 GiB | **0.383 GiB** | 0.411 GB |
| 32k | 0.813 GiB | 0.281 GiB | **1.094 GiB** | 1.174 GB |
| 128k | 3.250 GiB | 0.281 GiB | **3.531 GiB** | 3.792 GB |
| 256k | 6.500 GiB | 0.281 GiB | **6.781 GiB** | 7.281 GB |

**Total VRAM with Q4_K_M (17.46 GiB bartowski) + 0.8 GiB CUDA/llama.cpp overhead (assumption):**
- 4k: 17.46 + 0.38 + 0.8 = **18.64 GiB → does not fit** (11 GiB usable).
- 32k: 17.46 + 1.09 + 0.8 = **19.35 GiB → does not fit**.

**Fit verdict:** **Does not fit at Q4.** Even the smallest 4-bit build (UD-IQ4_XS, 14.18 GiB) is over 11 GiB before KV. The only near-fit is `UD-Q2_K_XL` (9.76 GiB): 9.76 + 0.38 + 0.8 = **10.94 GiB at 4k** (marginal fit); at 32k it is 9.76 + 1.09 + 0.8 = **11.65 GiB → does not fit**. Q2 quality loss is large. Otherwise use **partial CPU offload** (32 GB RAM can hold the rest) or a bigger GPU.

## 6. Speed estimates on the RTX 3060 12 GB (all **Estimate**)
Inputs: RTX 3060 12 GB bandwidth 360 GB/s; decode efficiency 0.65–0.80; FP16 tensor peak ~51 TFLOPS with 20–35% real efficiency for Q4 llama.cpp GEMM. No measured RTX 3060 numbers were found for this model.

**Decode formula:** `tok/s ≈ (360 GB/s × 0.65–0.80) ÷ bytes read per token`.
For MoE, bytes per token ≈ Q4 file size × (active params ÷ total params) = 18.74 GB × (3 ÷ 30.48) ≈ **1.845 GB per token** (approximation; ignores shared/attention weights that are always active). Add the KV read from §5: the fixed sliding-window KV 0.281 GiB = **0.302 GB** at every context ≥4k, plus the full-attention KV (0.109 GB at 4k; 0.872 GB at 32k).

| Case | Bytes read/token | Estimate (tok/s) |
|---|---|---|
| Short context, Q4_K_M, if fully on GPU | 1.845 + 0.302 = 2.147 GB | 360×0.65/2.147 = **109** to 360×0.80/2.147 = **134** |
| 4k, Q4_K_M, if fully on GPU | 1.845 + 0.411 (0.109 full + 0.302 sliding) = 2.256 GB | **104–128** |
| 32k, Q4_K_M, if fully on GPU | 1.845 + 1.174 (0.872 full + 0.302 sliding) = 3.019 GB | **78–95** |
| 4k, UD-Q2_K_XL, if fully on GPU | 10.48×0.0984 = 1.031 + 0.411 = 1.442 GB | **162–200** |

**Important:** these numbers assume the whole model sits in VRAM. On the 12 GB card it will not. With partial offload (about 8–9 GiB of layers on GPU, the rest in system RAM), speed is limited by system RAM bandwidth and PCIe transfers; expect far lower than the table, and it is **unverified without running**.

**Prompt read formula:** `tok/s ≈ (effective TFLOPS × 1e12) ÷ (2 × active params)`.
Effective TFLOPS = 51 × 0.20–0.35 = 10.2–17.85 TFLOPS. `2 × 3e9 = 6e9` FLOPs/token → **1,700–2,975 tok/s** at short context (Estimate). MoE prefill touches more experts per batch, so real prefill will be lower. Long prompts slow further.

## 7. What Bubba can edit (and how easy)
| Item | Possible? | Ease | Reason |
|---|---|---|---|
| Weights (LoRA/merge) | Yes | Medium | Standard MoE LoRA; needs 24 GB+ for QLoRA, not 12 GB. |
| Experts | Yes, in principle | Hard | 128 experts; changing count or routing needs routing-aware retraining. Pruning experts is research-level. |
| Layers | Yes, in principle | Very hard | Depth changes break trained residual scales; needs retraining. |
| Attention | Yes, in principle | Hard | 3:1 sliding/NoPE pattern is baked into training; changing it needs retraining. |
| KV cache layout | Partly | Medium | llama.cpp handles GQA + sliding window; custom cache layouts need code changes. |
| Tokenizer | Yes | Hard | Vocab 262,144; resizing embeddings needs embedding training + fine-tune. |
| Embeddings | Yes | Medium | Tied embeddings; can train them with LoRA, but untie/resize is heavier. |
| Context extension | Yes | Medium | Trained to 256K; config allows 500k. Extending past 256K needs long-context data and testing. |
| Architecture changes | Yes | Very hard | Needs full retraining. |
| Full / partial retraining | Partial only | Very hard | Full retrain of 30B is not feasible on one 12 GB card. |

## 8. What it already has
- **MoE:** Yes — 128 experts, 8 active, 3B active of 30.48B.
- **Hybrid attention:** Yes — 3:1 sliding-window (RoPE) + global NoPE attention.
- **MTP:** No MTP layer in config. Separate `-dspark` speculative draft repo exists.
- **Reasoning mode:** Yes — interleaved thinking (`<|START_THINKING|>` / `<|END_THINKING|>`), card says it works best with thinking on.
- **Tool calling:** Yes — trained for agentic coding tool use; JSON-schema tools via chat template; vLLM parser `cohere_command4`.
- **Vision/audio:** No — text only.
- **Long context:** Yes — 256K context, 64K max output.
- **Chat template:** Cohere chat template (`chat_template.jinja`, 12.4 KB) with tool calls, reasoning field and tool results; default system prompt names the model "North Mini Code".
- **Base model:** No base checkpoint published; only the post-trained model (plus FP8/W4A16 quantizations).

## 9. What cannot be added / limits
- **Architecture limits:** 3B active params is small for deep reasoning and broad knowledge; it is specialised for coding/agentic work, not general chat or memory tasks.
- **Context training limit:** trained to 256K (SFT 64K→128K, RL 128K). Config max 500,000 is not proof of trained quality past 256K.
- **Skills never trained:** no vision/audio; no published general-knowledge or standalone tool-calling benchmark; not a translation or multilingual specialist (card is English-focused).
- **Licence limits:** Apache 2.0 is permissive (rename, redistribute, commercial OK) with notice/attribution duties and no trademark grant.
- **llama.cpp support:** `cohere2_moe` is supported by llama.cpp per the Unsloth GGUF repo and community GGUF repos tagged `llama.cpp`/`cohere2_moe`. Not tested here. The card's own instructions target transformers (from source) and vLLM main + `cohere_melody` for parsers; llama.cpp chat-template/tool parsing quality is **unverified**.
- **Unsloth support:** Unsloth publishes `unsloth/North-Mini-Code-1.0` and GGUF repos, but the Unsloth docs do not name North Mini Code in the supported-model list (docs query, 17 Dec 2026). Treat fine-tune support as unconfirmed.
- **Hardware limit:** 30.48B weights at Q4 need ~18–19 GiB; this card has 11 GiB usable.

## 10. Fine-tune support on the card (Unsloth / QLoRA / LoRA)
- **Unsloth docs:** do not confirm North Mini Code / Cohere2MoE fine-tuning. Unsloth's MoE guidance says 4-bit QLoRA is not recommended for MoE models because BitsAndBytes does not support it; it reports **17.5 GB VRAM** for QLoRA on a comparable 30B-A3B MoE (Qwen3-30B-A3B) at 2,048-token sequence length.
- **Memory math (Estimate):** 4-bit weights alone = 18.7–19.2 GB (Q4 GGUF) or ~15–16 GB with pure 4-bit; LoRA adapters + optimizer + activations + 1–2 GB overhead add more. Total is **well above 12 GB**.
- **bf16 LoRA (16-bit):** weights alone = 60.97 GB → **does not fit**.
- **Verdict:** QLoRA/LoRA fine-tuning of North Mini Code is **not possible on the RTX 3060 12 GB**. Needs a 24 GB+ card (32 GB safer) or cloud/multi-GPU.

## 11. Fit with Bubba (Ultra Hybrid target)
| Speciality | Score | Reason |
|---|---|---|
| Memory | No | Not trained for memory/RAG; no long-term memory features. |
| Coding | **Yes** | SWE-bench Verified 67.6, SWE-bench Pro 40.2, strong agentic coding focus. |
| Agentic workflow | **Yes** | Trained across harnesses (SWE-Agent, OpenCode, Terminus 2); Terminal-Bench v2 36. |
| Sub-agents | Partial | Good coding sub-agent if it can run; too big for this card at Q4. |
| Reasoning | Partial | Interleaved thinking supported; no published GPQA/AIME scores. |
| Tool usage | **Yes** | Trained tool use, JSON-schema tools, tool-result tokens, interleaved thinking. |

**Sidecar fit:**
- **Memory system:** weak fit (not trained for it).
- **J-Space (scratch/reasoning space):** good fit — interleaved thinking and 64K output; but needs a bigger GPU.
- **Graph RAG:** weak fit (no long-context RAG benchmarks published).
- **256k context:** model supports 256K natively. Q4 weights + 6.78 GiB KV at 256k = ~25 GiB → **does not fit 12 GB**; even Q2_K_XL + 6.78 GiB KV = ~17.3 GiB → no.

**Verdict:** Not a main model for this card. It is a strong **coding sub-agent** candidate only on a 24 GB+ GPU (or with slow CPU offload).

## 12. Sources
1. https://huggingface.co/CohereLabs/North-Mini-Code-1.0
2. https://huggingface.co/CohereLabs/North-Mini-Code-1.0/raw/main/config.json
3. https://huggingface.co/CohereLabs/North-Mini-Code-1.0/raw/main/tokenizer_config.json
4. https://huggingface.co/CohereLabs/North-Mini-Code-1.0/raw/main/generation_config.json
5. https://huggingface.co/api/models/CohereLabs/North-Mini-Code-1.0?blobs=true
6. https://huggingface.co/blog/CohereLabs/introducing-north-mini-code
7. https://huggingface.co/api/models?search=North-Mini-Code&limit=40
8. https://huggingface.co/api/models/unsloth/North-Mini-Code-1.0-GGUF/tree/main
9. https://huggingface.co/api/models/bartowski/North-Mini-Code-1.0-GGUF/tree/main
10. https://huggingface.co/unsloth/North-Mini-Code-1.0
11. https://unsloth.ai/docs/get-started/fine-tuning-for-beginners/unsloth-requirements
12. https://unsloth.ai/docs/basics/faster-moe
13. https://unsloth.ai/docs/models/tutorials/qwen3-how-to-run-and-fine-tune
14. https://huggingface.co/CohereLabs/North-Mini-Code-1.0-fp8
15. https://huggingface.co/CohereLabs/North-Mini-Code-1.0-w4a16
16. https://huggingface.co/CohereLabs/North-Mini-Code-1.0-dspark

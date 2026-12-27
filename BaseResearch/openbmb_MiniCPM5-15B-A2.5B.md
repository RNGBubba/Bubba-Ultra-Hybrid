# MiniCPM5-15B-A2.5B — Batch 5 research report

**Quick verdict for the RTX 3060 12 GB:** Fits fully at Q4_K_M (9.12 GB) up to about 32k context with FP16 KV. It is a 15B-total / 2.5B-active MoE built for on-device agents, with strong 2026 agent, coding and tool scores. It is fast at short context (Estimate ~143–176 tok/s decode with KV read). Limits: 256k context does not fit with FP16 KV on 12 GB, and OpenBMB's own Unsloth QLoRA recipe needs about 20 GiB, so fine-tuning does not fit this card. Licence is Apache-2.0: rename and redistribution are allowed with notices.

## 1. Identity and licence

| Item | Value |
|---|---|
| Exact HF repo id | `openbmb/MiniCPM5-15B-A2.5B` |
| Author / org | OpenBMB (ModelBest / Tsinghua) |
| Release date | 18 Nov 2026 (HF repo `createdAt` 2026-11-18; last modified 3 Dec 2026) |
| Licence | Apache-2.0 (`license: apache-2.0` on the card; card text: "This repository and MiniCPM model weights are released under the Apache-2.0 License") |
| Licence link | https://github.com/OpenBMB/MiniCPM/blob/main/LICENSE |
| Base / lineage | MiniCPM5 series, sparse MoE, trained from scratch (UltraData tiered data pipeline, RL + OPD post-training). Related: `-Base`, `-Midtrain`, `-SFT`, `-GGUF`, `-GPTQ`, `-MLX`, `-LiteRT`, `-DSpark` draft, `-Q3_gud-LCO-GGUF` / `-Q4_K_M-LCO-GGUF` for llama.cpp-omni. |

**Rename and redistribute:**
- **Rename:** Allowed. Apache-2.0 lets you modify and rebrand the weights. You must keep the Apache-2.0 licence text and notices, and state changes. Apache-2.0 does not grant trademark rights, so do not imply OpenBMB endorses "BubbaAI".
- **Redistribute original, modified or quantized:** Allowed under Apache-2.0, with the licence and attribution notices included. The card also asks users to use the model lawfully, configure their own safeguards and label AI-generated content; it prohibits deliberate jailbreaking and injection attacks. Those are card usage notes, not extra licence clauses.
- **Commercial use:** Allowed under Apache-2.0.

## 2. Architecture

Source: config.json, model card and OpenBMB docs.

| Property | Value |
|---|---|
| Params total / active | 15.0B total (safetensors: 15,002,556,640 params, BF16) / 2.5B active per token (card) |
| Architecture class | `MiniCPM5MoEForCausalLM` (`minicpm5_moe`), sparse MoE causal LM, text only |
| Layers | 28 |
| Hidden size | 2,048 |
| Attention | Gated attention, GQA: 32 Q heads / 2 KV heads, head_dim 128, full attention in all 28 layers (no sliding window, no hybrid layers in config) |
| MoE layout | Layer 0: dense MLP (intermediate 8,192). Layers 1–27: 160 routed experts, **16 routed + 1 shared expert** active per token, expert intermediate size 512, routed scaling factor 3.66 |
| MTP | No MTP head in config. Separate DSpark draft model is published for speculative decoding |
| Context length | 524,288 tokens (config `max_position_embeddings` 524288; card "Context Length: 524,288") |
| Vocab size | 130,560 |
| Tokenizer | `PreTrainedTokenizerFast`, byte-level BPE (tokenizer.json `model.type: BPE`), special tokens `<s>`, `</s>`, `<|im_start|>`, `<|im_end|>`, `<think>`, `</think>`, `<function ...>` tool XML |
| Embeddings | Untied (`tie_word_embeddings: false`) |
| RoPE | `rope_theta` 5,000,000, no rope_scaling in config |
| Other | `use_gated_attention: true`, RMSNorm eps 1e-6, SiLU |

## 3. Benchmarks (with links)

All scores below are **vendor self-reported by OpenBMB** in thinking mode, unless marked `*` (published Artificial Analysis score). Source: OpenBMB card and the full 36-benchmark table mirrored at [aiot.aidlux.com](https://aiot.aidlux.com/en/models/detail/397) and [agentspulse.github.io](https://agentspulse.github.io/tutorials/minicpm5-15b-a2-5b-benchmarks).

| Category | Benchmark | MiniCPM5-15B-A2.5B | Source |
|---|---|---:|---|
| Overall | 36-benchmark average | 64.4 (Qwen3.6-35B-A3B 59.9, Gemma-4-26B-A4B-it 55.1) | [card](https://huggingface.co/openbmb/MiniCPM5-15B-A2.5B) |
| General | MMLU-Pro | 83.5 | [table](https://aiot.aidlux.com/en/models/detail/397) |
| General | MMLU-Redux | 92.5 | [table](https://aiot.aidlux.com/en/models/detail/397) |
| General | GPQA-Diamond | 84.4 | [table](https://aiot.aidlux.com/en/models/detail/397) |
| General | AA-HLE-Diamond | 8.0* | [table](https://aiot.aidlux.com/en/models/detail/397) |
| Reasoning / math | AIME 2025 | 97.3 | [table](https://aiot.aidlux.com/en/models/detail/397) |
| Reasoning / math | AIME 2026 | 95.8 | [table](https://aiot.aidlux.com/en/models/detail/397) |
| Reasoning / math | HMMT Feb 2026 | 90.0 | [table](https://aiot.aidlux.com/en/models/detail/397) |
| Reasoning / math | IMO-ProofBench | 64.1 | [table](https://aiot.aidlux.com/en/models/detail/397) |
| Reasoning / math | IMO-AnswerBench | 88.2 | [table](https://aiot.aidlux.com/en/models/detail/397) |
| Coding | LiveCodeBench v6 | 82.1 | [table](https://aiot.aidlux.com/en/models/detail/397) |
| Coding | SWE-Bench Verified | 68.4 | [table](https://aiot.aidlux.com/en/models/detail/397) |
| Coding | SWE-Bench Pro Verified | 52.2 | [table](https://aiot.aidlux.com/en/models/detail/397) |
| Coding agent | Terminal-Bench v2.1 | 50.2 | [table](https://aiot.aidlux.com/en/models/detail/397) |
| Coding agent | NL2Repo | 27.3 | [table](https://aiot.aidlux.com/en/models/detail/397) |
| Tool use | BFCL v4 | 65.1 | [table](https://aiot.aidlux.com/en/models/detail/397) |
| Tool use | τ³-Bench Banking / Airline / Telecom / Retail | 27.6 / 86.0 / 96.9 / 81.6 | [table](https://aiot.aidlux.com/en/models/detail/397) |
| Tool use | AutomationBench v1.0.6 | 26.2 | [table](https://aiot.aidlux.com/en/models/detail/397) |
| Agentic | Claw-Gym | 73.2 | [table](https://aiot.aidlux.com/en/models/detail/397) |
| Agentic | GDPval-AA v2.1 | 36.7 | [table](https://aiot.aidlux.com/en/models/detail/397) |
| Agentic | QwenClaw | 52.0 | [table](https://aiot.aidlux.com/en/models/detail/397) |
| Instruction following | IFBench | 64.3 | [table](https://aiot.aidlux.com/en/models/detail/397) |
| Long context | LongBench v2 (128K) | 51.1 | [table](https://aiot.aidlux.com/en/models/detail/397) |
| Long context | AA-LCR v1.1 | 76.0 | [table](https://aiot.aidlux.com/en/models/detail/397) |
| Long context | GraphWalks 128K | 92.3 | [table](https://aiot.aidlux.com/en/models/detail/397) |

Other card claims:
- **AA-Index score 11**, ranked first among models under 20B (card).
- **CMO 2026:** official gold medal, 123/126 in the finals (card; OpenBMB ran the evaluation).
- **IMO 2026:** self-evaluated score 32 against a gold cutoff of 29 (card; self-evaluation, not official).
- Independent trackers list the same vendor numbers (e.g. [tinyanalysis](https://www.tinyanalysis.com/models/minicpm5-15b-a2.5b), [slm.expert](https://slm.expert/models/minicpm5-15b-a2-5b)). No independent lab reproduction was found in sources checked.

## 4. Download size

| Format | Size | Repo / file |
|---|---:|---|
| BF16 safetensors | 30.01 GB (27.95 GiB) | `openbmb/MiniCPM5-15B-A2.5B` (6 shards, sum 30,006,764,160 bytes) |
| BF16 GGUF | 30.03 GB (27.97 GiB) | `openbmb/MiniCPM5-15B-A2.5B-GGUF` / `MiniCPM5-15B-A2.5B-BF16.gguf` |
| **Q4_K_M GGUF** | **9.12 GB (8.49 GiB)** | `openbmb/MiniCPM5-15B-A2.5B-GGUF` / `MiniCPM5-15B-A2.5B-Q4_K_M.gguf` |
| Q8_0 GGUF | 15.97 GB (14.87 GiB) | same repo / `MiniCPM5-15B-A2.5B-Q8_0.gguf` |
| GPTQ 4-bit | Not measured here | `openbmb/MiniCPM5-15B-A2.5B-GPTQ` |
| MLX 4-bit / LiteRT | Not measured here | `openbmb/MiniCPM5-15B-A2.5B-MLX`, `-LiteRT` |
| DSpark draft GGUF | Not measured here | `openbmb/MiniCPM5-15B-A2.5B-DSpark-GGUF` |

The official org publishes GGUF. Sizes come from the HF file tree API and the llama.cpp guide ([file table](https://github.com/OpenBMB/MiniCPM/blob/main/docs/deployment/minicpm5-15b-a2.5b/llama_cpp.md)).

## 5. KV cache and VRAM math

Formula (FP16 KV): bytes per token per layer = 2 (K and V) × n_kv_heads × head_dim × 2 bytes = 4 × n_kv_heads × head_dim.
For MiniCPM5: 4 × 2 × 128 = 1,024 bytes per layer per token. All 28 layers are full attention.
**Per token = 28 × 1,024 = 28,672 bytes = 28 KiB.**

| Context | KV cache FP16 | KV cache Q8 (half) |
|---:|---:|---:|
| 4k | 0.117 GB (112 MiB) | 0.059 GB |
| 32k | 0.940 GB (896 MiB) | 0.470 GB |
| 128k | 3.758 GB (3.5 GiB) | 1.879 GB |
| 256k | 7.516 GB (7.0 GiB) | 3.758 GB |
| 512k (max) | 15.03 GB (14 GiB) | 7.516 GB |

Total VRAM **Estimate** = Q4_K_M weights 9.12 GB + KV + 0.7 GB CUDA/llama.cpp overhead (assumption). Usable VRAM assumed 11.0 GB.

| Context | Total VRAM (FP16 KV) | Fits 11 GB? |
|---:|---:|---|
| 4k | 9.12 + 0.12 + 0.7 = **9.94 GB** | **Fits fully** |
| 32k | 9.12 + 0.94 + 0.7 = **10.76 GB** | **Fits fully (tight)** |
| 128k | 9.12 + 3.76 + 0.7 = **13.58 GB** | No with FP16 KV. Q8 KV: 11.70 GB (still slightly over). Q4 KV (~0.94 GB): 10.76 GB (fits, tight) |
| 256k | 9.12 + 7.52 + 0.7 = **17.34 GB** | No. Q8 KV: 13.58 GB (no). Q4 KV (~1.88 GB): 11.70 GB (borderline over) |

**Fit label: Fits fully at 4k–32k. Fits with tight context at 128k only with quantized KV. 256k is not comfortable on 12 GB with Q4 weights.**

## 6. Speed estimates on the RTX 3060 12 GB (all **Estimate**)

Inputs: RTX 3060 12 GB bandwidth 360 GB/s, FP16 tensor peak ~51 TFLOPS. Efficiency assumed 0.65–0.80 for decode and 20–35% of tensor peak for prompt processing.

**Decode (output tok/s).** MoE model, so bytes read per token ≈ active-parameter weight bytes.
Q4_K_M bytes per parameter = 9.116 GB / 15.003B = 0.608 bytes/param.
Active weight bytes per token ≈ 2.5B × 0.608 = **1.52 GB**.
- At 4k (add 0.12 GB KV read): total ≈ 1.64 GB.
  - Low: 360 × 0.65 / 1.64 = **143 tok/s**
  - High: 360 × 0.80 / 1.64 = **176 tok/s**
  - Estimate: **~143–176 tok/s** with KV read (ignoring KV read: 154–190). MoE routing/scatter overhead may lower real numbers; this is an approximation.
- At 128k (FP16 KV 3.76 GB): total ≈ 5.28 GB → 360×0.65/5.28 = **44 tok/s** to 360×0.80/5.28 = **55 tok/s**. With Q8 KV (1.88 GB): total 3.40 GB → **69–85 tok/s**.
- At 256k (FP16 KV 7.52 GB): total ≈ 9.04 GB → **26–32 tok/s**. With Q8 KV: total 5.28 GB → **44–55 tok/s**.

**Prompt read (tok/s).** FLOPs per token ≈ 2 × active params = 5.0 GFLOP.
Effective compute = 51 TFLOPS × 0.20 = 10.2 TFLOPS to 51 × 0.35 = 17.85 TFLOPS.
- 10.2e12 / 5.0e9 = **2,040 tok/s**; 17.85e12 / 5.0e9 = **3,570 tok/s**.
- Estimate: **~2,000–3,500 tok/s** at short prompts. Long prompts touch more experts and become more bandwidth-bound, so prefill will be lower at long context. No RTX 3060 measurement found.

No measured RTX 3060 numbers were found. Vendor reports 52 tok/s decode on an iPhone 18 Pro Max with no memory limit, and 30 tok/s at about 3 GB memory (card) — not comparable hardware.

## 7. What Bubba can edit (and how easy)

| Target | Possible? | Ease | Reason |
|---|---|---|---|
| Weights (LoRA / merge / ablate) | Yes | Easy–Medium | Standard safetensors; LoRA on attention/MLP works in Unsloth/TRL per OpenBMB cookbooks. Full weight edits need care. |
| Experts (prune / merge / add) | Partial | Hard | 160 routed experts, 16 active + 1 shared. Pruning or merging experts is possible offline but needs routing-aware evaluation. Adding experts needs retraining. |
| Layers (add / remove) | Not practical | Very hard | Depth change breaks residual scaling and learned routing; needs retraining. |
| Attention (heads, KV heads, gated attention) | Not practical | Very hard | Changing GQA 32/2 or gated attention needs retraining. |
| KV cache layout | Yes | Medium | llama.cpp flags for KV quant (`-ctk`, `-ctv`), flash attention (`-fa on`); custom cache code is allowed by Apache-2.0. |
| Tokenizer | Partial | Medium–Hard | 130,560-token byte-level BPE. Adding special tokens and resizing embeddings is feasible; changing the tokenizer needs embedding resize plus retraining. Some unused token slots exist (`<unused_token_*>`). |
| Embeddings | Yes | Medium | Untied embeddings; can fine-tune or resize with new tokens. |
| Context extension | Partial | Medium | Native 524,288 max; RoPE theta 5M. YaRN/RoPE edits are possible but need long-context validation. |
| Architecture changes | Not practical | Very hard | New arch needs kernel support in llama.cpp/Transformers and retraining. |
| Full / partial retraining | Partial | Very hard | Full retraining is not feasible on one 12 GB card. LoRA/QLoRA only; see section 10 (QLoRA ~20 GiB per OpenBMB). |

## 8. What it already has

- **MoE:** Yes. 160 routed experts, 16 routed + 1 shared active per token, 27 MoE layers + 1 dense layer.
- **Hybrid attention:** No. All 28 layers are full GQA attention with gated attention. No sliding window, no Mamba/GDN.
- **MTP:** No MTP head in config. Separate DSpark draft model for speculative decoding (vLLM, SGLang, llama.cpp).
- **Reasoning mode:** Yes. Hybrid thinking on by default; disable with `enable_thinking=false` / `reasoning.effort=none` / `thinking.type=disabled`. `<think>` tags in chat template.
- **Tool calling:** Yes. Native single-turn parallel multi-tool calling and multi-turn agent workflows; XML `<function name="..."><param name="...">` format; `minicpm5` tool-call parser and `qwen3` reasoning parser in vLLM/SGLang. Agent harnesses listed: Codex, Claude Code, DeepSeek Harness, WorkBuddy.
- **Vision / audio:** No. Text-only causal LM (card and tags).
- **Long context:** Yes, 524,288 tokens native.
- **Chat template:** Yes, ChatML-style (`<|im_start|>` / `<|im_end|>`) with `<think>` blocks and XML tool definitions/responses (`chat_template.jinja`).

## 9. What cannot be added / limits

- **Architecture limits:** Full attention in all 28 layers means KV grows linearly with context (28 KiB/token FP16). No hybrid/linear layers to cut long-context KV.
- **Context training limit vs config max:** Card and config state 524,288. Long-context scores are moderate: LongBench v2 128K 51.1 (below Qwen3.6-35B-A3B 59.4 and Gemma-4-26B-A4B-it 58.5). AA-LCR 76.0 is strong.
- **Skills never trained:** No vision or audio. No MTP head. Languages listed: English and Chinese only.
- **Licence limits:** Apache-2.0 — rename and redistribution allowed with licence/attribution notices and change statements; no trademark grant; patent grant included. Card usage notes prohibit deliberate jailbreaking/injection attacks.
- **llama.cpp support:** Supported upstream from PR #32644 (merged 2026-11-29); use build b12847 or newer. Older builds fail with "Unknown architecture `minicpm5_moe`". The extended XML tool parser for llama.cpp lives in a fork branch (`tc-mb/llama.cpp`, `xcy/minicpm5-xml-tool-parser`); SGLang is the recommended tool-calling backend. `--min-p 0` is recommended to avoid repetition loops. Not tested on this machine.
- **Transformers support:** Native `minicpm5_moe` from Transformers 5.25.0; no `trust_remote_code` needed. Unsloth currently requires `transformers<=5.17.0`, so OpenBMB ships compatibility model code for Unsloth fine-tuning.
- **Fine-tune memory:** See section 10 — does not fit 12 GB with the official recipe.

## 10. Fine-tune support on the card (Unsloth / QLoRA / LoRA)

- **Unsloth:** OpenBMB publishes an official Unsloth fine-tune skill for this model ([SKILL.md](https://github.com/OpenBMB/MiniCPM/blob/main/skills/minicpm5-15b-a2p5b-finetune-unsloth/SKILL.md)). It requires `unsloth==2026.11.6`, `transformers==5.6.2`, plus OpenBMB compatibility model code copied into the checkpoint. Unsloth's own HF org has no MiniCPM5 repos (HF API search returned empty).
- **Official memory numbers (sourced):** At sequence length 4096, per-device batch size 1, SDPA:
  - BF16 LoRA: **~40 GiB** peak PyTorch allocated memory.
  - **QLoRA: ~20 GiB** (about half of BF16 LoRA).
  - Full SFT: 63 GiB per GPU on 8×80 GB (ZeRO-2) or 35 GiB per GPU (ZeRO-3).
- **Verdict for RTX 3060 12 GB:** **Does not fit** with the official recipe (~20 GiB QLoRA vs 11 GB usable). Shorter sequences (1k–2k) and smaller LoRA rank might reduce memory, but that is unverified and likely still above 12 GB. Use a 24 GB+ card, or CPU offload (very slow), or fine-tune a smaller sibling (MiniCPM5-2B/1B) instead.
- **Estimate check:** 4-bit weights alone ≈ 9.1 GB, leaving under 2 GB for activations, adapters and CUDA overhead at 4k sequence length — not enough for a 15B MoE with 16 active experts. Consistent with OpenBMB's ~20 GiB figure.

## 11. Fit with Bubba (Ultra Hybrid target)

| Speciality | Score | Reason |
|---|---|---|
| Memory | Partial | 512k native context and AA-LCR 76.0, but LongBench v2 128K 51.1 is mid-pack; 256k KV does not fit 12 GB with FP16 KV. |
| Coding | Yes | SWE-Bench Verified 68.4, SWE-Bench Pro 52.2, Terminal-Bench v2.1 50.2, LiveCodeBench v6 82.1 (vendor). |
| Agentic workflow | Yes | Claw-Gym 73.2, GDPval-AA 36.7, AutomationBench 26.2; built for Codex/Claude Code-style harnesses. |
| Sub-agents | Yes | 2.5B active params give high decode speed; parallel multi-tool calls; low memory footprint at ≤32k. |
| Reasoning | Yes | AIME 2025 97.3, GPQA-Diamond 84.4, IMO-ProofBench 64.1; hybrid thinking toggle. |
| Tool usage | Yes | BFCL v4 65.1, τ³-Bench Airline 86.0 / Telecom 96.9, native XML tool calls. |

**Sidecar fit:**
- **Memory system:** Good for summarising and routing at ≤32k context; not for holding 256k raw context on this card.
- **J-Space (scratch/reasoning):** Strong. Thinking mode is native and fast at short context (Estimate 143–176 tok/s decode with KV read).
- **Graph RAG:** Partial. AA-LCR 76.0 and GraphWalks 128K 92.3 are good, but 128k needs quantized KV on 12 GB.
- **256k context:** Model supports 512k natively, but Q4 weights + FP16 KV at 256k = ~17.3 GB (does not fit 12 GB). Q8 KV = ~13.6 GB (does not fit). Q4 KV ≈ 11.7 GB (borderline). Not a clean 256k model for this card.
- **Role:** Best as the **main fast agent brain** at 4k–32k (or 128k with Q4/Q8 KV), or as a **sub-agent / tool-caller** beside a longer-context model. Not the fine-tuning base on this card.

## 12. Sources

1. https://huggingface.co/openbmb/MiniCPM5-15B-A2.5B
2. https://huggingface.co/openbmb/MiniCPM5-15B-A2.5B/raw/main/config.json
3. https://huggingface.co/openbmb/MiniCPM5-15B-A2.5B/raw/main/tokenizer_config.json
4. https://huggingface.co/openbmb/MiniCPM5-15B-A2.5B/raw/main/tokenizer.json
5. https://huggingface.co/api/models/openbmb/MiniCPM5-15B-A2.5B
6. https://huggingface.co/api/models/openbmb/MiniCPM5-15B-A2.5B/tree/main
7. https://huggingface.co/openbmb/MiniCPM5-15B-A2.5B-GGUF
8. https://huggingface.co/api/models/openbmb/MiniCPM5-15B-A2.5B-GGUF/tree/main
9. https://openbmb.cn/docs/en/models/minicpm-text/minicpm5-15b-a2.5b
10. https://github.com/OpenBMB/MiniCPM/blob/main/docs/deployment/minicpm5-15b-a2.5b/llama_cpp.md
11. https://github.com/OpenBMB/MiniCPM/blob/main/skills/minicpm5-15b-a2p5b-finetune-unsloth/SKILL.md
12. https://github.com/OpenBMB/MiniCPM/blob/main/docs/finetune/unsloth.md
13. https://aiot.aidlux.com/en/models/detail/397
14. https://agentspulse.github.io/tutorials/minicpm5-15b-a2-5b-benchmarks
15. https://slm.expert/models/minicpm5-15b-a2-5b
16. https://www.openlux.ai/ai-news/477
17. https://www.tinyanalysis.com/models/minicpm5-15b-a2.5b
18. https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
19. https://github.com/ggml-org/llama.cpp/releases/tag/b12847
20. https://huggingface.co/openbmb/MiniCPM5-15B-A2.5B-DSpark

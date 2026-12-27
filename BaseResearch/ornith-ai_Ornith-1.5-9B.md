# Ornith-1.5-9B — Batch 5 research report

**Quick verdict for the RTX 3060 12 GB:** Fits fully at Q4_K_M (5.78 GB) up to 128k context with FP16 KV (Estimate ~10.8 GB; a measured RTX 4070 12 GB run used 10.7 GB at 131k). It is a 9.65B dense hybrid model (24 Gated DeltaNet linear-attention layers + 8 full-attention layers) with a trained MTP head, vision, thinking mode and XML tool calling. Top-tier 2026 coding/agent scores for its size (SWE-bench Verified 70.6, Terminal-Bench 2.1 46.2–47.0). Decode is borderline for 50 tok/s (Estimate 40–50; scaled real runs 45–53). 256k context needs quantized KV on 12 GB. Licence MIT: rename and redistribution allowed with attribution.

## 1. Identity and licence

| Item | Value |
|---|---|
| Exact HF repo id | `ornith-ai/Ornith-1.5-9B` |
| Author / org | Ornith (ornith-ai) |
| Release date | August 2026 (blog dated "Aug. 2026"; HF repo `createdAt` 2026-08-18; GGUF repo `createdAt` 2026-08-19) |
| Licence | MIT (`license: mit`; licence file `LICENSE` in repo) |
| Licence link | https://huggingface.co/ornith-ai/Ornith-1.5-9B/blob/main/LICENSE |
| Base / lineage | Ornith-1.5 extends Ornith-1.0, "developed on top of Qwen3.5 and Gemma 4 with additional continued pretraining (CPT), mid-training, and post-training" (card/blog). Architecture is `Qwen3_5ForConditionalGeneration` (`qwen3_5`). Family: 397B MoE, 35B MoE, 9B dense; also `Ornith-1.5-9B-Mobile`, `Ornith-1.5-9B-DFlash`, `Ornith-1.5-9B-GGUF`. |

**Rename and redistribute:**
- **Rename:** Allowed under MIT, provided the copyright notice and permission notice are included in all copies or substantial portions. No trademark grant.
- **Redistribute original, modified or quantized:** Allowed under MIT with the notice included.
- **Commercial use:** Allowed under MIT.
- Note: the card says the model was built on Qwen3.5 and Gemma 4. Ornith publishes the weights under MIT; any upstream licence obligations beyond that are not stated on the card and were not independently verified here.

## 2. Architecture

Source: config.json, model card, HF API.

| Property | Value |
|---|---|
| Params total / active | 9.65B total (safetensors: 9,653,104,368 params, BF16, includes vision tower) / **dense** |
| Architecture class | `Qwen3_5ForConditionalGeneration` (`qwen3_5`), multimodal (text + vision) |
| Layers | 32 text layers: **24 `linear_attention` + 8 `full_attention`** (every 4th layer is full attention: layers 4, 8, …, 32) |
| Hidden size | 4,096 |
| Full attention | 16 Q heads / 4 KV heads, head_dim 256, partial rotary factor 0.25, RoPE theta 10,000,000, mRoPE (interleaved, sections 11/11/10) |
| Linear attention | Gated DeltaNet: 16 key heads × 128, 32 value heads × 128, conv kernel 4, `mamba_ssm_dtype: float32` |
| FFN | SwiGLU, intermediate 12,288 |
| MoE | No |
| MTP | Yes: `mtp_num_hidden_layers: 1` (one MTP layer; llama.cpp exposes it via `--spec-type draft-mtp`) |
| Vision | Qwen3.5 vision tower: 27 layers, hidden 1,152, patch 16, spatial merge 2, temporal patch 2; image and video token IDs in config |
| Context length | 262,144 native (config `max_position_embeddings` 262144). Card: YaRN factor 4.0 extends to roughly 1M tokens |
| Vocab size | 248,320 |
| Tokenizer | Qwen3.5 BPE (`tokenizer.json`, `vocab.json`, `merges.txt`), EOS `<|im_end|>`, pad `<|endoftext|>` |
| Embeddings | Untied (`tie_word_embeddings: false`) |
| Other | `attn_output_gate: true`, RMSNorm eps 1e-6 |

## 3. Benchmarks (with links)

All scores are **vendor self-reported by Ornith**, averaged over five runs, thinking mode. Source: [model card](https://huggingface.co/ornith-ai/Ornith-1.5-9B) and [Ornith blog full table](https://ornith.ai/ornith_1_5.html).

| Category | Benchmark | Ornith-1.5-9B | Source |
|---|---|---:|---|
| Coding | Terminal-Bench 2.1 (Terminus-2) | 46.2 | [card](https://huggingface.co/ornith-ai/Ornith-1.5-9B) |
| Coding | Terminal-Bench 2.1 (Claude Code) | 47.0 | [card](https://huggingface.co/ornith-ai/Ornith-1.5-9B) |
| Coding | SWE-bench Verified | 70.6 | [card](https://huggingface.co/ornith-ai/Ornith-1.5-9B) |
| Coding | SWE-bench Pro | 47.5 | [card](https://huggingface.co/ornith-ai/Ornith-1.5-9B) |
| Coding | SWE-bench Multilingual | 54.4 | [card](https://huggingface.co/ornith-ai/Ornith-1.5-9B) |
| Coding | NL2Repo | 32.4 | [card](https://huggingface.co/ornith-ai/Ornith-1.5-9B) |
| Coding | SWE Atlas – QnA | 20.6 | [card](https://huggingface.co/ornith-ai/Ornith-1.5-9B) |
| Reasoning | HLE (no tools) | 20.2 | [card](https://huggingface.co/ornith-ai/Ornith-1.5-9B) |
| Reasoning | HLE (with tools) | 30.5 | [card](https://huggingface.co/ornith-ai/Ornith-1.5-9B) |
| Reasoning | GPQA Diamond | 86.4 | [card](https://huggingface.co/ornith-ai/Ornith-1.5-9B) |
| Agentic | MCP-Atlas | 54.2 | [card](https://huggingface.co/ornith-ai/Ornith-1.5-9B) |
| Agentic | Toolathlon-Verified | 41.2 | [card](https://huggingface.co/ornith-ai/Ornith-1.5-9B) |
| Agentic | WideSearch | 59.5 | [card](https://huggingface.co/ornith-ai/Ornith-1.5-9B) |
| Agentic | BrowseComp | 56.4 | [card](https://huggingface.co/ornith-ai/Ornith-1.5-9B) |
| Agentic | ClawEval | 66.5 | [card](https://huggingface.co/ornith-ai/Ornith-1.5-9B) |
| General knowledge | MMLU / MMLU-Pro / GPQA only | GPQA Diamond 86.4; MMLU not published on card | [card](https://huggingface.co/ornith-ai/Ornith-1.5-9B) |
| Tool calling | MCP-Atlas, Toolathlon-Verified (above) | 54.2 / 41.2 | [card](https://huggingface.co/ornith-ai/Ornith-1.5-9B) |

Comparison rows on the same card: Ornith-1.5-9B beats Qwen3.5-9B (SWE-bench Verified 53.2, Terminal-Bench 21.3) and Gemma-4-31B (SWE-bench Verified 52.0, Terminal-Bench 42.1) on coding, and is close to Qwen3.6-35B-A3B (SWE-bench Verified 73.4, Terminal-Bench 52.5). Evaluation harnesses: OpenHands at 256k context for SWE-bench, Claude Code 2.1.126 for Terminal-Bench, Claude 4.6 Opus as HLE judge, Claude 4.8 Opus as MCP-Atlas judge. No independent lab reproduction found in sources checked.

## 4. Download size

| Format | Size | Repo / file |
|---|---:|---|
| BF16 safetensors | ≈19.3 GB (card: "≈19 GB in bf16"; 9.653B × 2 bytes) | `ornith-ai/Ornith-1.5-9B` (4 shards) |
| BF16 GGUF | 18.41 GB (17.14 GiB) | `ornith-ai/Ornith-1.5-9B-GGUF` / `Ornith-1.5-9B-BF16.gguf` |
| **Q4_K_M GGUF** | **5.78 GB (5.38 GiB)** | same repo / `Ornith-1.5-9B-Q4_K_M.gguf` |
| Q5_K_M GGUF | 6.64 GB | same repo / `Ornith-1.5-9B-Q5_K_M.gguf` |
| Q6_K GGUF | 7.56 GB | same repo / `Ornith-1.5-9B-Q6_K.gguf` |
| Q8_0 GGUF | 9.79 GB | same repo / `Ornith-1.5-9B-Q8_0.gguf` |
| Vision projector | 0.92 GB | same repo / `mmproj-Ornith-1.5-9B-BF16.gguf` |

The official org publishes GGUF (including the vision projector). Sizes from the [HF file tree](https://huggingface.co/api/models/ornith-ai/Ornith-1.5-9B-GGUF/tree/main).

## 5. KV cache and VRAM math

Formula (FP16 KV): bytes per token per layer = 4 × n_kv_heads × head_dim.
Only the **8 full-attention layers** keep a growing KV cache: 4 × 4 × 256 = 4,096 bytes per layer per token.
**Per token = 8 × 4,096 = 32,768 bytes = 32 KiB.**
The 24 linear-attention (Gated DeltaNet) layers keep a fixed state per sequence: 32 value heads × 128 × 128 × 4 bytes (float32) = 2 MiB per layer × 24 = **48 MiB (0.05 GB)**, plus small conv state. It does not grow with context.

| Context | KV cache FP16 (8 full layers) | KV cache Q8 (half) |
|---:|---:|---:|
| 4k | 0.134 GB (128 MiB) | 0.067 GB |
| 32k | 1.074 GB (1 GiB) | 0.537 GB |
| 128k | 4.295 GB (4 GiB) | 2.147 GB |
| 256k | 8.590 GB (8 GiB) | 4.295 GB |
| 1M (YaRN ×4; 1,048,576 tokens) | 34.36 GB (32 GiB) | 17.18 GB |

Total VRAM **Estimate** = Q4_K_M weights 5.78 GB + KV + linear state 0.05 GB + 0.7 GB CUDA/llama.cpp overhead. Usable VRAM assumed 11.0 GB.

| Context | Total VRAM (FP16 KV) | Fits 11 GB? |
|---:|---:|---|
| 4k | 5.78 + 0.13 + 0.05 + 0.7 = **6.66 GB** | **Fits fully** |
| 32k | 5.78 + 1.07 + 0.05 + 0.7 = **7.60 GB** | **Fits fully** |
| 128k | 5.78 + 4.30 + 0.05 + 0.7 = **10.83 GB** | **Fits fully (tight)** — a measured RTX 4070 12 GB run used 10.7 GB at 131,072 context ([llm-bench.io](https://llm-bench.io/models/ornith-1-5-9b-gguf-q4-k-m)) |
| 256k | 5.78 + 8.59 + 0.05 + 0.7 = **15.12 GB** | No with FP16 KV. With Q8 KV (4.30 GB): **10.83 GB** (fits tight, Estimate, not tested here) |

**Fit label: Fits fully at 4k, 32k and 128k. 256k fits only with quantized KV (Q8_0), tight.**

## 6. Speed estimates on the RTX 3060 12 GB (all **Estimate**)

Inputs: RTX 3060 12 GB bandwidth 360 GB/s, FP16 tensor peak ~51 TFLOPS. Efficiency assumed 0.65–0.80 for decode and 20–35% of tensor peak for prompt processing.

**Decode (output tok/s).** Dense model, bytes read per token ≈ Q4_K_M file 5.78 GB plus KV read.
- At 4k: 5.78 + 0.13 = 5.91 GB.
  - Low: 360 × 0.65 / 5.91 = **39.6 tok/s**
  - High: 360 × 0.80 / 5.91 = **48.7 tok/s**
  - Estimate: **~40–50 tok/s**.
- At 128k: 5.78 + 4.30 = 10.08 GB → **23.2–28.6 tok/s** (FP16 KV). With Q8 KV (2.15 GB): 7.93 GB → **29.5–36.3 tok/s**.
- At 256k: 5.78 + 8.59 = 14.37 GB → **16.3–20.0 tok/s** (FP16 KV). With Q8 KV (4.30 GB): 10.08 GB → **23.2–28.6 tok/s**.
- **Scaled real measurements** (bandwidth scaling to 360 GB/s):
  - RTX 4070 12 GB, llama.cpp Q4_K_M: 74.7 tok/s at 504 GB/s → 74.7 × 360/504 = **53.4 tok/s** ([llm-bench.io](https://llm-bench.io/models/ornith-1-5-9b-gguf-q4-k-m)).
  - RTX 4080, Ollama Q4_K_M: 96.6 tok/s at ~717 GB/s → **48.5 tok/s**.
  - RTX 5080, llama.cpp: 130.1 tok/s at ~960 GB/s → **48.8 tok/s** ([llm-bench.io](https://llm-bench.io/models/ornith-1-5-9b)).
  - So real-world scaling suggests **~45–53 tok/s** at short context on the RTX 3060 — right at the 50 tok/s minimum.
- **MTP speculative decoding:** a developer log reports 41.2 → 61.6 tok/s (+49.5%) at 80k context with `--spec-type draft-mtp --spec-draft-n-max 2`, acceptance 0.624 ([local-model-autotuning](https://github.com/allanschramm/local-model-autotuning/blob/main/docs/models/ornith-1.5-9b.md)). Hardware for that run was not confirmed in the snippet; treat as a third-party measurement, not an RTX 3060 result. Another log reports 65.44 tok/s decode with MTP at 262K KV Q8 on a 24 GB card ([srmiles](https://github.com/srmiles/local-llm-benchmarks/blob/main/models/tested/ornith-1.5-9b-first-bench.md)).

**Prompt read (tok/s).** FLOPs per token ≈ 2 × 9.653B = 19.31 GFLOP.
Effective compute = 51 × 0.20 = 10.2 TFLOPS to 51 × 0.35 = 17.85 TFLOPS.
- 10.2e12 / 19.31e9 = **528 tok/s**; 17.85e12 / 19.31e9 = **924 tok/s**.
- Estimate: **~530–920 tok/s** at short prompts. Measured RTX 4070 PP 1,071 tok/s ([llm-bench.io](https://llm-bench.io/models/ornith-1-5-9b-gguf-q4-k-m)); RTX 4070 has roughly 2.3× the FP32 compute of the RTX 3060, so ~470–600 tok/s is a reasonable cross-check.

## 7. What Bubba can edit (and how easy)

| Target | Possible? | Ease | Reason |
|---|---|---|---|
| Weights (LoRA / merge / ablate) | Yes | Easy–Medium | Standard safetensors; LoRA on attention/MLP. Hybrid linear-attention modules need care. |
| Experts | N/A | — | Dense model, no experts. |
| Layers (add / remove) | Not practical | Very hard | 3:1 linear/full attention pattern and MTP layer are baked into training. |
| Attention (heads, KV heads, linear/full mix) | Not practical | Very hard | Changing 4 KV heads, head_dim 256 or the 3:1 pattern needs retraining. |
| KV cache layout | Yes | Medium | Only 8 layers have KV; quantize KV (`-ctk`, `-ctv`), flash attention; custom cache code allowed by MIT. Linear state is fixed. |
| Tokenizer | Partial | Medium–Hard | 248,320-token Qwen BPE. Adding special tokens + resizing embeddings is feasible; replacing the tokenizer needs retraining. |
| Embeddings | Yes | Medium | Untied embeddings; can fine-tune or resize. |
| Context extension | Yes | Easy–Medium | Vendor documents YaRN factor 2.0 → ~524k and factor 4.0 → ~1M via `rope_scaling` edit or launch flags. Static YaRN can slightly hurt short prompts. |
| Architecture changes | Not practical | Very hard | Needs kernel support and retraining. |
| Full / partial retraining | Partial | Very hard | Full retraining not feasible on 12 GB. QLoRA/LoRA fits (see section 10). |

## 8. What it already has

- **MoE:** No. Dense 9.65B.
- **Hybrid attention:** Yes. 24 Gated DeltaNet linear-attention layers + 8 full-attention layers (every 4th layer). Only 8 layers grow a KV cache.
- **MTP:** Yes. One MTP layer (`mtp_num_hidden_layers: 1`); llama.cpp supports `--spec-type draft-mtp` (not auto-enabled).
- **Reasoning mode:** Yes. Reasoning model: assistant turn opens with `<think> … </think>` by default; `enable_thinking=false` disables it. `reasoning_content` field via `qwen3` reasoning parser.
- **Tool calling:** Yes. XML `<tool_call><function=...><parameter=...>` format; `qwen3_xml` / `qwen3_coder` tool-call parsers in vLLM/SGLang. Works with OpenCode, Hermes Agent, OpenClaw, Claude Code-style CLIs.
- **Vision / audio:** Vision yes (Qwen3.5 vision tower; `mmproj-Ornith-1.5-9B-BF16.gguf` 0.92 GB for llama.cpp; `--image-min-tokens 1024` recommended). Video token IDs exist in config/processor; video runtime support unverified. No audio.
- **Long context:** Yes, 262,144 native; YaRN to ~1M documented.
- **Chat template:** Yes, Qwen3.5 ChatML (`<|im_start|>` / `<|im_end|>`) with vision tokens, `<think>` blocks and XML tool definitions (`chat_template.jinja`).

## 9. What cannot be added / limits

- **Architecture limits:** Only 8 layers hold KV, so long-context KV is cheap, but linear-attention state is fixed and not editable via cache tricks. Vision tower adds 0.92 GB projector plus image tokens.
- **Context training limit vs config max:** Native 262,144. 1M only via static YaRN scaling, which the card warns can slightly hurt ordinary-length quality.
- **Skills never trained:** No audio. General-knowledge benchmarks (MMLU etc.) are not published on the card; GPQA Diamond 86.4 is the only general/science score. Vendor benchmarks are self-reported; no independent replication found.
- **Licence limits:** MIT — rename and redistribution allowed with copyright/permission notice; no trademark grant. Lineage from Qwen3.5/Gemma 4 is stated by the vendor; upstream obligations beyond MIT were not verified.
- **llama.cpp support:** Official GGUF repo exists; card shows `llama-server -hf hf.co/ornith-ai/Ornith-1.5-9B-GGUF --port 8000 -c 262144`. Vision needs `--mmproj` and `--image-min-tokens 1024`. MTP is present but not auto-enabled; use `--spec-type draft-mtp`. Third-party logs show it running on llama.cpp builds b10385–b10549. Not tested on this machine.
- **Transformers / vLLM / SGLang:** Requires Transformers ≥ 5.8.1, vLLM ≥ 0.19.1, SGLang ≥ 0.5.9 (card).
- **Unsloth:** Unsloth publishes Ornith-1.0-9B repos and Ornith-1.5-122B-GGUF, but no `unsloth/Ornith-1.5-9B` repo was found via HF API or URL (401). The Ornith card shows an Unsloth Studio example that references `unsloth/Ornith-1.5-9B-GGUF`; that repo is unconfirmed. Unsloth fast-kernel support for the Qwen3.5 hybrid architecture is not confirmed in docs checked.

## 10. Fine-tune support on the card (Unsloth / QLoRA / LoRA)

- **Unsloth:** Not confirmed for Ornith-1.5-9B specifically (see section 9). Unsloth's generic table ([Unsloth Requirements](https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements)): 9B class → **QLoRA (4-bit) 6.5 GB minimum**, **LoRA (16-bit) 24 GB minimum**.
- **QLoRA estimate on RTX 3060 12 GB:** 4-bit weights ≈ 5.8 GB (same as Q4_K_M) + LoRA adapters/optimizer ≈ 0.3–0.6 GB + activations at 2k–4k ≈ 1.5–3 GB + CUDA overhead ≈ 1 GB → **~8–10 GB**. **Fits 12 GB** for text-only LoRA at 2k–4k sequences (Estimate, based on Unsloth's 9B minimum of 6.5 GB). Training the vision tower or using long sequences will exceed 12 GB.
- **bf16 LoRA / full fine-tune:** 16-bit weights alone = 19.3 GB > 12 GB. **Does not fit** (Unsloth lists 24 GB minimum for 16-bit LoRA).
- **Practical note:** Qwen3.5 hybrid linear-attention layers may not get Unsloth's fused fast kernels; standard PEFT/TRL LoRA is the fallback. No Unsloth-specific VRAM number found for Ornith-1.5-9B.

## 11. Fit with Bubba (Ultra Hybrid target)

| Speciality | Score | Reason |
|---|---|---|
| Memory | Partial | 262k native context and cheap KV (8 full layers), but no MMLU/LongBench/RAG scores published; SWE Atlas QnA 20.6. |
| Coding | Yes | SWE-bench Verified 70.6, SWE-bench Pro 47.5, Terminal-Bench 2.1 46.2–47.0, NL2Repo 32.4 (vendor). |
| Agentic workflow | Yes | ClawEval 66.5, MCP-Atlas 54.2, Toolathlon-Verified 41.2, BrowseComp 56.4; built for terminal coding agents. |
| Sub-agents | Yes | Dense 9B, fast, MTP head; strong coding sub-agent. |
| Reasoning | Yes | GPQA Diamond 86.4, HLE 20.2 (no tools) / 30.5 (with tools); thinking mode default. |
| Tool usage | Yes | MCP-Atlas 54.2, Toolathlon-Verified 41.2, WideSearch 59.5; XML tool calls with parsers. |

**Sidecar fit:**
- **Memory system:** Good for long-context reading at 128k (fits 12 GB); 256k needs Q8 KV (Estimate ~10.8 GB, tight).
- **J-Space (scratch/reasoning):** Strong. Native thinking mode, GPQA 86.4, HLE 30.5 with tools.
- **Graph RAG:** Partial. 262k context and cheap KV help, but no RAG/long-context benchmark numbers published.
- **256k context:** Model supports 262,144 natively. Q4 weights + FP16 KV at 256k = ~15.1 GB (does not fit 12 GB). Q4 weights + Q8 KV = ~10.8 GB (fits tight, Estimate, not tested here).
- **Role:** **Best main-model candidate in this group** for coding, agentic work and tool use on the RTX 3060, with vision as a bonus. Decode is borderline for the 50 tok/s minimum at short context (Estimate 40–50; scaled real runs 45–53) and drops at 128k unless MTP or Q8 KV is used. Not the fine-tune base for bf16 on this card; QLoRA fits.

## 12. Sources

1. https://huggingface.co/ornith-ai/Ornith-1.5-9B
2. https://huggingface.co/ornith-ai/Ornith-1.5-9B/raw/main/config.json
3. https://huggingface.co/ornith-ai/Ornith-1.5-9B/raw/main/README.md
4. https://huggingface.co/api/models/ornith-ai/Ornith-1.5-9B
5. https://huggingface.co/ornith-ai/Ornith-1.5-9B-GGUF
6. https://huggingface.co/api/models/ornith-ai/Ornith-1.5-9B-GGUF/tree/main
7. https://ornith.ai/ornith_1_5.html
8. https://huggingface.co/ornith-ai/Ornith-1.0-9B
9. https://llm-bench.io/models/ornith-1-5-9b
10. https://llm-bench.io/models/ornith-1-5-9b-gguf-q4-k-m
11. https://github.com/allanschramm/local-model-autotuning/blob/main/docs/models/ornith-1.5-9b.md
12. https://github.com/srmiles/local-llm-benchmarks/blob/main/models/tested/ornith-1.5-9b-first-bench.md
13. https://chinkeong.github.io/qwen-9b/report-ornith-1.5-9b.html
14. https://atomic.chat/blog/guides/how-to-run-ornith-1-5-locally
15. https://www.zxo.com/gguf/ornith-ai/ornith-1-5-9b-gguf
16. https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
17. https://huggingface.co/api/models?author=unsloth&search=Ornith&limit=10

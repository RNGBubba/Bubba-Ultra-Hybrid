# Qwen3.5-9B — Batch 5 research report

**Quick verdict for the RTX 3060 12 GB:** Fits fully at Q4_K_M (5.68 GB) up to about 128k context with FP16 KV cache. At 256k native context it needs a quantized KV cache (Q8 or Q4 KV) to fit. Strong hybrid (Gated DeltaNet + Gated Attention) 9.65B dense model with vision, MTP, thinking mode and tool calling. Apache-2.0. Estimate 40–50 tok/s decode at 4k on Q4_K_M, so it just misses the 50 tok/s floor; smaller quants reach or approach it (IQ4_XS 44–54, Q3_K_M 48–60).

## 1. Identity and licence
- **HF repo id:** `Qwen/Qwen3.5-9B` ([HF card](https://huggingface.co/Qwen/Qwen3.5-9B))
- **Author / org:** Qwen team, Alibaba Cloud (Tongyi Lab).
- **Release date:** 2 March 2026 (Qwen3.5 Small series: 0.8B, 2B, 4B, 9B; [AI.info record](http://ai.info/tracker/models/qwen3-5-9b), [GIGAZINE](https://gigazine.net/gsc_news/en/20260303-qwen-3-5-small)). The HF repo was created 27 Feb 2026 ([HF API](https://huggingface.co/api/models/Qwen/Qwen3.5-9B)). The wider Qwen3.5 family launched 16 Feb 2026 ([AI Wiki](https://aiwiki.ai/wiki/qwen3_5)).
- **Licence:** **Apache 2.0** (`license: apache-2.0` on the card and in the HF API; licence file `LICENSE` in the repo).
- **Rename allowed?** Yes. Apache 2.0 allows modified versions and new names. You must keep the Apache 2.0 licence text, keep copyright/attribution notices, and state that you changed the files. Apache 2.0 section 6 does **not** grant trademark rights, so do not present BubbaAI as endorsed by Qwen or Alibaba.
- **Redistribute allowed?** Yes, original, modified and quantized, for any purpose including commercial, under the same Apache 2.0 conditions.
- **Commercial use?** Yes, no revenue cap.
- **Base model / lineage:** fine-tuned from `Qwen/Qwen3.5-9B-Base` (card front matter). Related repos: `Qwen/Qwen3.5-9B-Base`, `unsloth/Qwen3.5-9B-GGUF`, `unsloth/Qwen3.5-9B` (4-bit), `unsloth/Qwen3.5-9B-MTP-GGUF`.

## 2. Architecture
All values are from `config.json` ([link](https://huggingface.co/Qwen/Qwen3.5-9B/raw/main/config.json)) and the model card.

| Item | Value |
| --- | --- |
| Class | `Qwen3_5ForConditionalGeneration` (text + vision) |
| Params | **9.65B dense** (HF safetensors metadata: 9,653,100,528 BF16 + 3,840 F32; card says "9B") |
| Text layers | 32, layout **8 × (3 × Gated DeltaNet → FFN, then 1 × Gated Attention → FFN)** |
| Meaning | Hybrid linear attention: 24 Gated DeltaNet layers + 8 full-attention ("Gated Attention") layers; one full attention layer every 4th layer |
| Full attention | 16 Q heads, **4 KV heads**, head_dim 256, RoPE dim 64 (`partial_rotary_factor` 0.25), rope_theta 10,000,000, mRoPE section [11, 11, 10] |
| Gated DeltaNet | 32 value heads and 16 QK heads, head dim 128, conv kernel 4; `mamba_ssm_dtype: float32` |
| Hidden / FFN | hidden 4096, intermediate 12288, SwiGLU (silu) |
| MoE | **No** – dense |
| MTP | **Yes** – 1 MTP layer (`mtp_num_hidden_layers: 1`); card says "trained with multi-steps" |
| Vision | Encoder 27 layers, hidden 1152, 16 heads, patch 16, spatial merge 2; text, image and video input |
| Context | **262,144 native**, extensible to 1,010,000 with YaRN ×4 (card) |
| Vocab | 248,320 (padded), tokenizer files `tokenizer.json` + `vocab.json` + `merges.txt` (BPE-style byte-level tokenizer in `transformers`) |
| Embeddings | Untied (`tie_word_embeddings: false`) |
| Sliding window | None (`sliding_window` not set) |

## 3. Benchmarks (with links)
All card scores are **vendor self-reported** by Qwen, from the benchmark table rendered on the [HF model page](https://huggingface.co/Qwen/Qwen3.5-9B). Comparison column in that table is Qwen3.5-9B.

| Category | Benchmark | Qwen3.5-9B | Source |
| --- | --- | ---: | --- |
| General knowledge | MMLU-Pro | 82.5 | HF card table |
| General knowledge | MMLU-Redux | 91.1 | HF card table |
| General knowledge | C-Eval | 88.2 | HF card table |
| Science | GPQA Diamond | 81.7 | HF card table / HF eval results |
| Instruction following | IFEval | 91.5 | HF card table |
| Instruction following | IFBench | 64.5 | HF card table |
| Instruction following | MultiChallenge | 54.5 | HF card table |
| Long context | AA-LCR | 63.0 | HF card table |
| Long context | LongBench v2 | 55.2 | HF card table |
| Reasoning / math | HMMT Feb 25 | 83.2 | HF card table |
| Reasoning / math | HMMT Nov 25 | 82.9 | HF card table |
| Reasoning / math | AIME 2026 | 92.5 | [MathArena leaderboard](https://huggingface.co/datasets/MathArena/aime_2026?eval_result=Qwen/Qwen3.5-9B) (linked on HF eval results) |
| Coding | LiveCodeBench v6 | 65.6 | HF card table |
| Coding | OJBench | 29.2 | HF card table |
| Tool calling | BFCL-V4 | 66.1 | HF card table |
| Agentic | TAU2-Bench | 79.1 | HF card table |
| Agentic | VITA-Bench | 29.8 | HF card table |
| Agentic | DeepPlanning | 18.0 | HF card table |
| Multilingual | MMMLU | 81.2 | HF card table |
| Multilingual | MMLU-ProX | 76.3 | HF card table |
| Independent | Artificial Analysis Intelligence Index | 32 (Reasoning) | [Artificial Analysis](https://artificialanalysis.ai/articles/qwen3-5-small-models) (5 Mar 2026), calls it "the most intelligent model under 10B parameters" |
| Vision | MMMU-Pro Vision | 70.1 | [HF eval results](https://huggingface.co/Qwen/Qwen3.5-9B/inference_api=true&inference_provider=ovhcloud) |

No string-level SWE-bench score appears on the card. Coding is reported through LiveCodeBench and OJBench. Artificial Analysis also warns the 9B uses 200M+ output tokens to run its index (long thinking).

## 4. Download size
| Format | Size | Source |
| --- | ---: | --- |
| BF16 safetensors | **19.32 GB** (4 shards: 5.28 + 5.34 + 5.37 + 3.33 GB) | [HF repo tree](https://huggingface.co/api/models/Qwen/Qwen3.5-9B/tree/main) |
| BF16 GGUF | 17.92 GB | [unsloth/Qwen3.5-9B-GGUF](https://huggingface.co/api/models/unsloth/Qwen3.5-9B-GGUF/tree/main) |
| **Q4_K_M GGUF** | **5.68 GB** (5,680,522,464 bytes) | unsloth GGUF tree |
| UD-Q4_K_XL (Unsloth dynamic) | 5.97 GB | unsloth GGUF tree |
| IQ4_XS | 5.17 GB | unsloth GGUF tree |
| Q3_K_M | 4.67 GB | unsloth GGUF tree |
| Q5_K_M | 6.58 GB | unsloth GGUF tree |
| Q6_K | 7.46 GB | unsloth GGUF tree |
| Q8_0 | 9.53 GB | unsloth GGUF tree |
| mmproj (vision) | F16 0.92 GB, F32 1.82 GB | unsloth GGUF tree |

GGUFs are published by **Unsloth** (third party but official Qwen partner access per Unsloth docs); there is no Qwen-authored GGUF repo. Unsloth also publishes `unsloth/Qwen3.5-9B-MTP-GGUF` for MTP.

## 5. KV cache and VRAM math
**Formulas and assumptions**
- FP16 KV, per token per full-attention layer = 2 (K and V) × n_kv_heads × head_dim × 2 bytes = 4 × 4 × 256 = **4096 bytes (4 KiB)**.
- Only **8** of 32 layers are full attention → 8 × 4 KiB = **32 KiB per token** (32,768 bytes).
- The 24 Gated DeltaNet layers keep a **fixed** recurrent state per sequence, not a growing KV cache. Estimate: state per layer = 32 value heads × 128 × 128 = 524,288 elements; at FP32 (config `mamba_ssm_dtype: float32`) = 2 MiB/layer × 24 = **48 MiB**, plus ~3 MiB conv state ≈ **51 MiB fixed** (Estimate; dtype in llama.cpp not measured).
- FP8 KV halves the numbers; Q8 KV in llama.cpp is roughly half of FP16; Q4 KV roughly a quarter (Estimate).
- Usable VRAM assumption: **11.0 GB** (allow 1 GB for Windows display out of 12 GB).
- llama.cpp/CUDA overhead assumption: **0.8 GB**.

| Context | Full-attention KV (FP16) | GDN state (fixed, est.) | Total KV |
| ---: | ---: | ---: | ---: |
| 4k | 128 MiB (0.13 GB) | ~51 MiB | 0.19 GB |
| 32k | 1.00 GiB (1.07 GB) | ~51 MiB | 1.12 GB |
| 128k | 4.00 GiB (4.29 GB) | ~51 MiB | 4.34 GB |
| 256k | 8.00 GiB (8.59 GB) | ~51 MiB | 8.64 GB |

| Context | Q4_K_M weights | KV (FP16) | Overhead | Total VRAM | Fit on 11 GB usable |
| ---: | ---: | ---: | ---: | ---: | --- |
| 4k | 5.68 GB | 0.19 GB | 0.8 GB | **6.67 GB** | **Fits fully** |
| 32k | 5.68 GB | 1.12 GB | 0.8 GB | **7.60 GB** | **Fits fully** |
| 128k | 5.68 GB | 4.34 GB | 0.8 GB | **10.82 GB** | Fits tight |
| 256k | 5.68 GB | 8.64 GB | 0.8 GB | 15.12 GB | **Does not fit** with FP16 KV |
| 256k with Q8 KV | 5.68 GB | ~4.35 GB (est.) | 0.8 GB | **10.83 GB** | Fits tight (Estimate) |
| 256k with Q4 KV | 5.68 GB | ~2.20 GB (est.) | 0.8 GB | **8.68 GB** | Fits (Estimate) |

Add ~0.92 GB if you load the F16 vision projector (mmproj). The card suggests running at 128k+ to keep thinking quality; text-only serving (`--language-model-only` in vLLM) frees the vision tower.

## 6. Speed estimates on the RTX 3060 12 GB (all **Estimate**)
Inputs: RTX 3060 12 GB memory bandwidth **360 GB/s**, FP16 tensor peak **~51 TFLOPS** (NVIDIA/ TechPowerUp specs). Efficiency assumptions: dense decode 0.65–0.80 of bandwidth; prompt compute 20–35% of tensor peak. No measurement was run on this PC.

**Decode (output tok/s)** = `(360 GB/s × efficiency) ÷ bytes read per token`.
At 4k, bytes/token ≈ Q4_K_M weights 5.68 GB (+ 0.13 GB KV read).
- Low: 360 × 0.65 = 234 GB/s; 234 ÷ 5.81 = **40.3 tok/s**
- High: 360 × 0.80 = 288 GB/s; 288 ÷ 5.81 = **49.6 tok/s**
- **Estimate: 40–50 tok/s at 4k**, Q4_K_M. With IQ4_XS (5.17 GB + 0.13 GB KV = 5.30 GB): 234 ÷ 5.30 = 44.2; 288 ÷ 5.30 = 54.3 → **44–54 tok/s**. With Q3_K_M (4.67 GB): 48–60 tok/s.
- At 32k (F16 KV read 1.07 GB): bytes 6.75 GB → **35–43 tok/s**.
- At 128k (F16 KV read 4.29 GB): bytes 9.97 GB → **23–29 tok/s**. With Q8 KV (2.15 GB read): 5.68 + 2.15 = 7.83 GB → 234 ÷ 7.83 = 29.9; 288 ÷ 7.83 = 36.8 → **30–37 tok/s**.
- Note: MTP GGUFs exist (`unsloth/Qwen3.5-9B-MTP-GGUF`). Speculative decoding can raise decode speed, but llama.cpp support for Qwen3.5 MTP was not verified here.

**Prompt read (tok/s)** = `(effective TFLOPS × 1e12) ÷ (2 × active params)`.
Dense 9.65B → 2 × 9.65e9 = 19.3 GFLOP per token. Effective compute = 51 × (0.20–0.35) = 10.2–17.85 TFLOPS.
- Low: 10.2e12 ÷ 19.3e9 = **528 tok/s**
- High: 17.85e12 ÷ 19.3e9 = **925 tok/s**
- **Estimate: ~500–950 tok/s prefill at short context.** At 128k input, the 8 full-attention layers add O(n²) attention work and the 24 GDN layers add linear work; expect a drop to roughly **400–800 tok/s** effective (Estimate; not measured).

## 7. What Bubba can edit (and how easy)
| Target | Possible? | Ease | Reason |
| --- | --- | --- | --- |
| Weights (LoRA/QLoRA adapters) | Yes | Easy–Medium | Unsloth supports Qwen3.5; QLoRA on 12 GB is unverified (conflicting sources, see §10) |
| Experts | N/A | — | Dense model, no MoE experts |
| Layers (add/remove) | Remove: Medium; add: Very hard | Medium / Very hard | Layer pruning + healing needs retraining; adding layers changes 3:1 GDN/full pattern and MTP |
| Attention (change layer type, heads) | No, not practical | Very hard | GDN state shapes and full-attn pattern are baked into weights; changing requires pretraining-scale work |
| KV cache layout | Quantized KV (q8_0/q4_0), context per slot | Easy | llama.cpp flags; no model change. Q8 KV halves cache with small quality loss (not measured here) |
| Tokenizer | Resize embeddings: Medium; replace: Hard | Medium–Hard | Resizing vocab works with adapter training; full new tokenizer needs embedding training and destroys MTP/head alignment otherwise |
| Embeddings | Yes (tune or resize) | Easy–Medium | 248k × 4096 untied embedding and LM head; resize needs new rows trained |
| Context extension | 256k native; YaRN ×4 to 1,010,000 | Easy (config) / Medium (quality) | Card gives exact YaRN settings (`rope_type: yarn`, `factor: 4.0`, `original_max_position_embeddings: 262144`); short-context quality can drop with static YaRN per card |
| Architecture changes (Mamba/GDN swap, MoE conversion) | No, not practical | Very hard | Needs new kernels and full retraining |
| Full retraining / continued pretraining | Partial continued pretraining with LoRA: Hard; full: Very hard | Hard / Very hard | bf16 full fine-tune needs ~60–80 GB (Estimate); 12 GB card cannot do a full fine-tune, and QLoRA/LoRA fit on 12 GB is unverified (see §10) |

## 8. What it already has
- **MoE:** No (dense 9.65B).
- **Hybrid attention:** Yes — Gated DeltaNet linear attention (24 layers) + gated full attention (8 layers, 1 in 4).
- **MTP:** Yes — 1 MTP layer trained; dedicated MTP GGUF exists.
- **Reasoning mode:** Yes — thinking mode with `<think>...</think>`; card says thinking is on by default and `chat_template_kwargs: {"enable_thinking": false}` turns it off. Unsloth's llama.cpp guide states that for 0.8B/2B/4B/9B reasoning is **disabled by default** in llama.cpp and must be enabled with `--chat-template-kwargs '{"enable_thinking":true}'`. Check the template you use.
- **Tool calling:** Yes — card recommends `qwen3_coder` tool-call parser (XML-style `<tool_call><function=...>` format); tool-use example with Qwen-Agent and MCP servers.
- **Vision / audio:** Vision yes (images and video, 27-layer encoder); audio no.
- **Long context:** Yes — 262,144 native, 1,010,000 with YaRN.
- **Chat template:** ChatML-style (`<|im_start|>role ... <|im_end|>`, `chat_template.jinja`), with `enable_thinking` switch and Qwen tool-call tags.
- **Other:** 201 languages and dialects per card; sampling guidance in card; OpenAI-compatible serving in vLLM/SGLang.

## 9. What cannot be added / limits
- **Architecture limits:** GDN + gated attention hybrid is fixed; a 3:1 pattern, 4 KV heads and head_dim 256 on the 8 full attention layers cannot be made uniform without retraining. Vision tower is separate and can be skipped for text-only runs.
- **Context training limit:** native 262,144; beyond that only via YaRN (card shows 1,010,000 config settings) and static YaRN may hurt short-text quality. 256k fits on the card only with quantized KV cache.
- **Skills never trained:** no audio input; no image generation; no document-specific SWE-bench score published (coding scores are competition-style). Agentic scores are good but DeepPlanning is low (18.0).
- **Licence limits:** Apache 2.0 has no revenue cap. Must keep notices, licence text, and state modifications. No trademark rights; do not use Qwen/Alibaba names to endorse BubbaAI.
- **llama.cpp / transformers / Unsloth gaps:** Needs transformers ~4.57+ (`Qwen3_5ForConditionalGeneration`, processor-based, `AutoModelForMultimodalLM`); llama.cpp support exists via Unsloth GGUFs and guide, but MTP decoding in llama.cpp and quality of Q8/Q4 KV were not verified here. Qwen3.5-9B does **not** support the old `/think` and `/nothink` soft switches (card). Thinking defaults differ between the HF card (on) and llama.cpp guide for small models (off) — verify before use.
- **Vision / video runtime:** card's video example uses SGLang/vLLM; llama.cpp multimodal support for video/frames was not tested.

## 10. Fine-tune support on the card (Unsloth / QLoRA / LoRA)
- **Unsloth:** model support exists. Unsloth lists Qwen3.5-9B GGUF, 4-bit/instruct and Base repos, has a Qwen3.5 guide (https://unsloth.ai/docs/models/qwen3.5) and a fine-tune guide (`https://unsloth.ai/docs/models/qwen3.5/fine-tune.md`), and a `unsloth/Qwen3.5-9B` repo (created 28 Feb 2026). This does not mean QLoRA is recommended for Qwen3.5 — see the conflict below.
- **Unsloth VRAM table** ([requirements page](https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements)): **9B QLoRA (4-bit) = 6.5 GB minimum; LoRA (16-bit) = 24 GB minimum.**
- **QLoRA on this card — conflicting sources, unverified:** `_progress.md` (batch 1) records that Unsloth says QLoRA is **not recommended** for Qwen3.5, while a third-party blog claims 12 GB QLoRA works for the 9B; batch 1 flagged this as unverified. Batch 5's formula-only estimate (4-bit weights ≈ 5.2–5.7 GB + adapters + activations + 0.5–1.0 GB overhead ≈ **~7–9 GB** at 2k–4k sequence length) agrees with the blog's claim on size, but it is an **Estimate** and does not override Unsloth's "not recommended" note. Treat QLoRA training of Qwen3.5-9B on 12 GB as **unverified**: test with small sequence length and batch 1 if you need it, or use a smaller Qwen3.5 model / a 24 GB card.
- **bf16 LoRA:** Unsloth table says 24 GB minimum → does **not** fit on 12 GB.
- **Full bf16 fine-tune:** weights 19.3 GB + gradients 19.3 GB + Adam states ~38.6 GB ≈ 77 GB (Estimate) → does not fit.
- **Vision fine-tuning:** the model is a VLM processor; Unsloth supports vision training generally, but Qwen3.5-9B multimodal training VRAM was not verified. Text-only SFT on the language backbone is the safe path.

## 11. Fit with Bubba (Ultra Hybrid target)
| Speciality | Score | Reason (grounded) |
| --- | --- | --- |
| Memory | Partial | 262k native and AA-LCR 63.0; no built-in memory tool, use as the brain with external memory system |
| Coding | Partial–Yes | LiveCodeBench v6 65.6, OJBench 29.2; no published SWE-bench Verified score; Gemma 4 12B and Ornith score higher on coding benchmarks in this batch |
| Agentic workflow | Yes | TAU2-Bench 79.1, BFCL-V4 66.1, VITA-Bench 29.8, DeepPlanning 18.0; trained with agentic RL per card |
| Sub-agents | Yes | Strong instruction following (IFEval 91.5), tool calling, OpenAI-compatible serving; cheap enough to run as a worker |
| Reasoning | Yes | MMLU-Pro 82.5, GPQA Diamond 81.7, HMMT 83, AIME 2026 92.5; AA index 32 (best under 10B per AA at release) but long token use |
| Tool usage | Yes | BFCL-V4 66.1, TAU2 79.1, `qwen3_coder` parser |

- **Sidecar fit:** memory system — good main brain; J-Space (scratch/reasoning space) — good, long thinking traces with 262k context; graph RAG — good, 262k native and strong long-context scores; 256k context — native, but on this card it fits only with Q8/Q4 KV cache (FP16 KV at 256k totals ~15.1 GB).
- **Verdict:** candidate for **main model** in a hybrid stack, and an excellent **sidecar** for multimodal/tool tasks. Speed at Q4_K_M (estimate 40–50 tok/s) is borderline against the 50 tok/s floor; IQ4_XS (44–54) and Q3_K_M (48–60) reach it only at the top of their ranges.

## 12. Sources
1. https://huggingface.co/Qwen/Qwen3.5-9B
2. https://huggingface.co/Qwen/Qwen3.5-9B/raw/main/README.md
3. https://huggingface.co/Qwen/Qwen3.5-9B/raw/main/config.json
4. https://huggingface.co/api/models/Qwen/Qwen3.5-9B
5. https://huggingface.co/api/models/Qwen/Qwen3.5-9B/tree/main
6. https://huggingface.co/api/models/unsloth/Qwen3.5-9B-GGUF/tree/main
7. https://unsloth.ai/docs/models/qwen3.5
8. https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
9. https://huggingface.co/api/models?author=unsloth&search=Qwen3.5-9B&limit=10
10. https://artificialanalysis.ai/articles/qwen3-5-small-models
11. http://ai.info/tracker/models/qwen3-5-9b
12. https://gigazine.net/gsc_news/en/20260303-qwen-3-5-small
13. https://aiwiki.ai/wiki/qwen3_5
14. https://huggingface.co/datasets/MathArena/aime_2026?eval_result=Qwen/Qwen3.5-9B
15. https://huggingface.co/Qwen/Qwen3.5-9B?inference_api=true&inference_provider=ovhcloud

## 13. Pass 117 addendum (2026-12-27): 8-bit memory and gap note

No RTX 3060 measurement of Qwen3.5-9B itself was found in this pass. The earlier rows stay estimates; the owner's own measured Qwen3.5-4B rows are in `Qwen_Qwen3.5-4B.md` section 13.

8-bit weights memory estimate: Q8_0 GGUF 9.53 GB ([unsloth/Qwen3.5-9B-GGUF](https://huggingface.co/unsloth/Qwen3.5-9B-GGUF), read 2026-12-27), q8_0 KV (half of fp16; 32 KiB/token fp16 = 16 KiB/token q8), plus 0.8 GB buffer:

| Context | KV q8_0 GB | Q8_0 weights + KV + buffer | Fits 12 GB? |
| --- | --- | --- | --- |
| 8k | 0.13 | 10.46 GB | yes (tight) |
| 32k | 0.54 | 10.87 GB | yes (tight) |
| 128k | 2.15 | 12.48 GB | no |
| 256k | 4.29 | 14.62 GB | no |

8-bit Qwen3.5-9B therefore runs only at short context on the card; 256k needs 4-bit weights plus q8_0 KV (about 10.8 GB). Prompt and output speed on RTX 3060: not measured in any source checked. To decide, measure Q4_K_M with q8_0 KV at 8k/32k/128k/256k and Q8_0 at 8k/32k, recording prompt and output tok/s and whole-GPU memory.

# allenai/Olmo-3-7B-Instruct

Batch 4 report. Machine target: Windows 10, RTX 3060 12 GB (360 GB/s, 12.74 TFLOPS FP32, 25.48 TFLOPS dense BF16, 50.95 TFLOPS dense FP16 tensor), i5-6600K, 32 GB RAM, CUDA 13.5, llama.cpp/GGUF, QLoRA/bf16 LoRA.
All speed numbers are **estimates** unless marked measured. All sizes are GB = 10^9 bytes unless marked GiB.

## 1. Identity and licence

| Field | Value |
|---|---|
| HF repo id | `allenai/Olmo-3-7B-Instruct` |
| Base checkpoint | `allenai/Olmo-3-1025-7B` (fully open base) |
| Author | Allen Institute for AI (Ai2), Olmo team |
| Release date | 2025-11-20 (Olmo 3 launch blog; paper arXiv:2512.13961) |
| Licence (exact) | Apache 2.0. Card also says "intended for research and educational use in accordance with Ai2's Responsible Use Guidelines" (a request, not an extra licence condition). |
| Rename allowed | Yes. Apache 2.0 lets you modify, rename and redistribute. Keep the licence, state your changes, keep NOTICE if present. Do not use Ai2's name/logo to imply endorsement. |
| Redistribute allowed | Yes, commercial and non-commercial, under Apache 2.0 terms. |
| "Fully open" claim check | Card says: "We are releasing all code, checkpoints, logs (coming soon), and associated training details." Data is public (Dolma 3 pretraining, Dolci post-training). So weights, code, data and training details are public; the card itself marks training logs as "coming soon". |

## 2. Architecture (from `config.json`, transformers 4.57.1)

- Params: 7.3B total, dense (HF page shows "7B params"; 7.30B from config math).
- Architecture class: `Olmo3ForCausalLM`, decoder-only transformer, RMSNorm, SwiGLU, post-norm style of OLMo 2.
- Layers: 32. Hidden size 4096. MLP intermediate 11008. Heads 32, KV heads 32 (full MHA, head_dim 128).
- Attention pattern: sliding-window attention (window 4096) on 24 of 32 layers; full attention on 8 layers (every 4th layer, last layer is full). This is the OLMo 3 3:1 SWA pattern (paper §3.2).
- No MoE, no MTP (multi-token prediction), no Mamba/GDN/MLA.
- Position: RoPE theta 500000, YaRN scaling factor 8.0, original_max_position_embeddings 8192.
- Context length: 65536 (64K) per config `max_position_embeddings`. NOT 256K.
- Vocab: 100278. Tokenizer: same as OLMo 2, derived from OpenAI cl100k (Dolma 2 tokenizer, byte-level BPE, tiktoken lineage) with Dolma/chat/tool special tokens (`<|im_start|>`, `<|im_end|>`, `<|endoftext|>`).
- Tied embeddings: no.
- Chat template: ChatML-like `<|im_start|>role ... <|im_end|>`. Default system prompt: "You are a helpful function-calling AI assistant. You do not currently have access to any functions. <functions></functions>". Recommended sampling: temperature 0.6, top_p 0.95, max_tokens 32768.

## 3. Benchmarks (from the HF model card)

| Skill | Benchmark | Olmo 3 Instruct 7B |
|---|---|---|
| Coding | HumanEvalPlus | 77.2 |
| Coding | MBPP+ | 60.2 |
| Coding | LiveCodeBench v3 | 29.5 |
| Reasoning | BigBenchHard | 71.2 |
| Reasoning | ZebraLogic | 32.9 |
| Reasoning | AGI Eval English | 64.4 |
| Math | MATH | 87.3 |
| Math | AIME 2024 / 2025 | 44.3 / 32.5 |
| General | MMLU | 69.1 |
| General | IFEval / IFBench | 85.6 / 32.3 |
| Tool use | BFCL | 49.8 |
| Tool use | SimpleQA / LitQA2 (listed under Tool Use on card) | 79.3 / 38.2 |
| Chat | AlpacaEval 2 LC | 40.9 |
| Safety | Safety | 87.3 |

Card also compares: Qwen 3 8B (no reasoning) MMLU 80.4, LiveCodeBench v3 53.2, BFCL 60.2. OLMo 3 7B Instruct is weaker than Qwen 3 8B on coding, tool use and knowledge.

## 4. Download size

| Format | Size | Source |
|---|---|---|
| BF16 safetensors (repo) | 14.6 GB | bartowski GGUF page BF16 row / 7.3B × 2 bytes |
| GGUF Q4_K_M | 4.47 GB | `unsloth/Olmo-3-7B-Instruct-GGUF` (4.47 GB), `bartowski/allenai_Olmo-3-7B-Instruct-GGUF` (4.47 GB) |
| GGUF Q8_0 | 7.76 GB | bartowski |
| GGUF Q4_K_L | 4.78 GB | bartowski |

GGUF arch tag: llama.cpp converts it as `olmo2`-family (Unsloth GGUF page lists Architecture "olmo2"). llama.cpp support exists. transformers ≥ 4.57.0 required.

## 5. KV cache and VRAM

Formula (bf16 cache, 2 bytes per number):
`KV GB = context_tokens × layers × kv_heads × head_dim × 2 (K+V) × 2 bytes / 10^9`
For this model: `per token = 4 × 32 × 32 × 128 = 524,288 bytes = 0.5 MiB/token`.

| Context | KV bf16, upper bound (all 32 layers) | If runtime keeps only the 4096 window on the 24 SWA layers |
|---|---|---|
| 4k | 2.15 GB (2.00 GiB) | 2.15 GB (same, window = 4k) |
| 32k | 17.18 GB (16 GiB) | 5.90 GB (4.30 + 1.61) |
| 128k | 68.72 GB (64 GiB) | 18.79 GB |
| 256k | 137.44 GB (128 GiB) | 35.97 GB |

Note: 128k and 256k are far beyond the trained 64k window. The SWA column assumes the runtime stores SWA layers at window size. llama.cpp has a `--swa-full` flag (default off), which implies recent builds can use a smaller SWA cache; check your build.

Total VRAM with Q4_K_M weights (4.47 GB) + KV + ~0.6–0.9 GB CUDA/runtime buffers (estimate):

| Context | Total VRAM (upper-bound KV) | Fits RTX 3060 12 GB? |
|---|---|---|
| 4k | 4.47 + 2.15 + 0.8 ≈ 7.4 GB | Yes, about 4 GB left |
| 32k | 4.47 + 17.18 + 0.8 ≈ 22.4 GB | No (needs SWA-sized cache ≈ 11.2 GB, still tight) |
| 256k | Does not fit on this card in any case | No |

## 6. Speed estimate on his machine (Q4_K_M, llama.cpp CUDA)

Memory-bandwidth math. RTX 3060 = 360 GB/s (TechPowerUp). Real efficiency 65–80% → **234–288 GB/s**.
Decode: `tok/s ≈ (360 × eff) / (Q4_weights_GB + KV_read_GB)`.

| Case | Bytes read per token | Output tok/s estimate |
|---|---|---|
| 4k context | 4.47 + 2.15 = 6.62 GB | 234/6.62 to 288/6.62 = **35–44 tok/s** |
| 32k, full KV read | 4.47 + 17.18 = 21.65 GB | **11–13 tok/s** |
| 32k, windowed attention read | 4.47 + 5.90 = 10.37 GB | **23–28 tok/s** |
| 128k, windowed read | 4.47 + 18.79 = 23.26 GB | **10–12 tok/s** |

Anchor for sanity: measured llama.cpp CUDA bench on RTX 3060 reports 2,111–2,137 tok/s prompt (pp512) and 72–76 tok/s decode (tg128) for a Llama 7B Q4_0 model (llama.cpp discussion #15013). Community RTX 3060 runs show ~55–65 tok/s for 7–8B Q4_K_M at short context (specpicks, tyolab). This model has 32 KV heads, so it has a larger cache than Llama 3 8B (8 KV heads), so its long-context speed is lower.

Prompt read (prefill) estimate: prefill FLOPs ≈ 2 × N × tokens. At ~15–30 TFLOPS effective (measured anchor above: 7B hits ~2,100 tok/s, i.e. ~30 TFLOPS): **~900–2,000 tok/s at short prompt**. At 32k context, attention cost grows: estimate **~300–700 tok/s**. Estimate only.

Evaluation vs 50 tok/s minimum: **Meets 50 tok/s only at short context in the optimistic case (top of range ~44 < 50 at 4k with full KV read; windowed math gives the same at 4k). It likely misses the 50 tok/s floor at 4k on this card.** Aspirational 200–300 tok/s: no.

## 7. What can be edited (and how easy)

| Part | Can edit? | Ease | Notes |
|---|---|---|---|
| Weights (full fine-tune) | Yes | Hard on 1 GPU (7.3B full FT needs far more than 12 GB; CPU offload very slow) | LoRA/QLoRA realistic |
| Experts | No experts (dense) | n/a | Could convert to MoE only by research retraining (very hard) |
| Layers (add/remove/width) | Yes, code is open (OLMo-core) | Hard | Any change needs retraining to keep quality |
| Attention (SWA/full pattern, GQA) | Yes, `layer_types` and `sliding_window` are config values; code open | Medium | Changing SWA pattern needs retraining; converting MHA→GQA needs a merge+SFT step |
| KV cache layout | Yes: llama.cpp KV quant types (q8_0, q4_0) and SWA cache flags | Easy | Weights fixed to 32 KV heads; real memory saving is from quantizing KV or SWA cache |
| Tokenizer | Yes: tokenizer files and code are open | Medium–Hard | Add tokens (easy with embeddings resize), retrain whole tokenizer (needs model retraining, hard) |
| Embeddings | Yes (`embed_tokens`, untied `lm_head`) | Medium | Resize + SFT for new tokens |
| Context extension | 64k → 128k: change YaRN factor; 256k: factor ~32 untrained | Medium (needs long-context SFT) | 256k quality is not guaranteed |
| Architecture changes | Yes: full training code, configs, checkpoints and data are public | Hard (research scale) | This is the strongest family for this goal |
| Full retraining | Yes, from scratch recipe is public (Dolma 3 + OLMo-core) | Very hard on this PC | Partial retraining (continued pretrain / SFT on 7B) feasible with QLoRA only in small form |

## 8. What it already has

- MoE: no.
- Hybrid attention: yes, 3:1 sliding-window/full attention (window 4096).
- MTP: no.
- Reasoning mode: no built-in thinking tags (that is the Think sibling). Can be emulated with prompts or trained in.
- Tool calling: yes, trained (BFCL 49.8), ChatML function-calling template.
- Vision/audio: no (text only).
- Long context: 64K trained (YaRN).
- Chat template: yes, embedded (`apply_chat_template`).

## 9. What cannot be added / limits

- 256k context is 4× the trained 64K window. YaRN extension beyond 64K needs long-context training; the code supports it, but quality at 256k is untested.
- No built-in reasoning mode; no vision/audio encoders.
- Tool-calling score 49.8 BFCL is modest; complex agentic workflows will be weaker than bigger/newer models.
- Knowledge cutoff December 2024 (card).
- Strongest open claim: logs marked "coming soon" on the card. Code, checkpoints and data are public.
- Card: "can easily be prompted to generate harmful content"; limited safety training.
- llama.cpp: supported via GGUF. Unsloth: listed in Unsloth's model mapper (`unsloth/Olmo-3-7B-Instruct-unsloth-bnb-4bit`) and GGUF exists.
- transformers: needs ≥ 4.57.0.

## 10. Fine-tune support on the RTX 3060 12 GB

| Method | Published minimum VRAM | Source | Fits 12 GB? |
|---|---|---|---|
| QLoRA 4-bit (7B row) | 5 GB | Unsloth requirements table | Yes, with small batch and moderate seq length |
| LoRA 16-bit (7B row) | 19 GB | Unsloth requirements table | No (does not fit) |
| Full FT | Not listed; far above 12 GB | — | No |

Unsloth support: mapper lists Olmo 3 7B Instruct 4-bit; Unsloth GGUF exists. Long-context QLoRA (e.g. 8k–16k tokens) will need gradient checkpointing and small micro-batch; 32k+ QLoRA on 12 GB is not realistic.

## 11. Fit with BubbaAI

Six specialities (short scores are judgement based on benchmarks above):

- Memory: medium. 64K native, strong openness lets you build custom memory modules; long-context speed on this card is poor.
- Coding: medium. HumanEval+ 77.2, but LiveCodeBench v3 29.5 is weak for agentic coding.
- Agentic workflow: medium-low. BFCL 49.8.
- Sub-agents: medium (cheap-ish Q4 size, but speed at 4k is ~35–44 tok/s, at the edge of the 50 tok/s floor).
- Reasoning: low without training (Instruct model; MATH 87.3 and AIME moderate).
- Tool usage: medium (trained, 49.8 BFCL).

Sidecar fit: at Q4 + 4k context ~7.4 GB VRAM leaves ~4 GB for the memory sidecar / J-Space / graph RAG embeddings, or those run on the 32 GB system RAM. 256k context is not viable on this card (KV alone 36–137 GB).

Overall: best-in-batch for "edit every part" (open data, code, checkpoints, training framework, full model flow of Base→SFT→DPO→RLVR). Weakest for raw long-context speed on 12 GB because of 32 KV heads (MHA) and 32 layers.

## 12. Sources

- HF card: https://huggingface.co/allenai/Olmo-3-7B-Instruct
- config.json: https://huggingface.co/allenai/Olmo-3-7B-Instruct/raw/main/config.json
- Olmo 3 paper: https://arxiv.org/abs/2512.13961 , HTML §3.2 architecture: https://arxiv.org/html/2512.13961
- Ai2 Olmo 3 blog (2025-11-20): https://allenai.org/blog/olmo3
- Ai2 dataset/stack page: http://allenai.org/olmo
- Unsloth GGUF: https://huggingface.co/unsloth/Olmo-3-7B-Instruct-GGUF
- bartowski GGUF: https://huggingface.co/bartowski/allenai_Olmo-3-7B-Instruct-GGUF
- Unsloth requirements: https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
- Unsloth mapper: https://github.com/unslothai/unsloth/blob/main/unsloth/models/mapper.py
- RTX 3060 specs: https://www.techpowerup.com/gpu-specs/geforce-rtx-3060-12-gb.c3682
- llama.cpp CUDA bench thread: https://github.com/ggml-org/llama.cpp/discussions/15013

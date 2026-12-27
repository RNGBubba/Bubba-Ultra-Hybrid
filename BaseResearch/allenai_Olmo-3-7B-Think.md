# allenai/Olmo-3-7B-Think

Batch 4 report. Machine target: Windows 10, RTX 3060 12 GB (360 GB/s), i5-6600K, 32 GB RAM, CUDA 13.5, llama.cpp/GGUF, QLoRA/bf16 LoRA. Speed numbers are **estimates** unless marked measured. GB = 10^9 bytes.

## 1. Identity and licence

| Field | Value |
|---|---|
| HF repo id | `allenai/Olmo-3-7B-Think` |
| Base checkpoint | `allenai/Olmo-3-1025-7B` |
| Author | Allen Institute for AI (Ai2), Olmo team |
| Release date | 2025-11-20 (Olmo 3 launch; paper arXiv:2512.13961) |
| Licence (exact) | Apache 2.0, with the same "intended for research and educational use in accordance with Ai2's Responsible Use Guidelines" note. |
| Rename allowed | Yes (Apache 2.0: modify, rename, redistribute; keep licence, state changes, no Ai2 endorsement). |
| Redistribute allowed | Yes, commercial and non-commercial. |
| "Fully open" claim check | Card: "We are releasing all code, checkpoints, logs (coming soon), and associated training details." Data public (Dolma 3, Dolci-Think SFT/DPO/RL). Logs marked coming soon on the card. |

## 2. Architecture (config.json, transformers 4.57.0)

- Params: 7.3B total, dense.
- `Olmo3ForCausalLM`: 32 layers, hidden 4096, MLP 11008, heads 32, KV heads 32 (MHA, head_dim 128).
- Attention: sliding window 4096 on 24 of 32 layers, full attention on 8 layers (every 4th).
- No MoE, no MTP, no Mamba/GDN/MLA.
- RoPE theta 500000; YaRN factor 8.0 over original 8192.
- Context: 65536 (64K).
- Vocab: 100278. Tokenizer: OLMo 2 / Dolma 2 tokenizer derived from cl100k (byte-level BPE).
- Tied embeddings: no.
- Reasoning mode: yes, long chain-of-thought inside ` thinking ... </think>` in the assistant turn. Default system prompt: "You are Olmo, a helpful AI assistant built by Ai2. Your date cutoff is December 2024, and your model weights are available at https://huggingface.co/allenai." Recommended: temperature 0.6, top_p 0.95, max_tokens 32768.

## 3. Benchmarks (from the HF model card)

| Skill | Benchmark | Olmo 3 Think 7B |
|---|---|---|
| Math | MATH | 95.1 |
| Math | AIME 2024 / 2025 | 71.6 / 64.6 |
| Reasoning | BigBenchHard | 86.6 |
| Reasoning | ZebraLogic | 66.5 |
| Reasoning | AGI Eval | 81.5 |
| Coding | HumanEval+ | 89.9 |
| Coding | MBPP+ | 64.7 |
| Coding | LiveCodeBench v3 | 75.2 |
| IF | IFEval / IFBench | 88.2 / 41.6 |
| General | MMLU | 77.8 |
| QA | GPQA | 46.2 |
| Chat | AlpacaEval 2 | 52.1 |
| Safety | Safety | 70.7 |

No BFCL / tool-use score on the card for this model. Card comparison: Qwen 3 8B (reasoning) LCB v3 86.2, MMLU 85.4; DeepSeek-R1-Distill-Qwen-7B LCB 58.8.

## 4. Download size

| Format | Size | Source |
|---|---|---|
| BF16 | 14.6 GB | Unsloth GGUF page BF16 row |
| GGUF Q4_K_M | 4.47 GB | `unsloth/Olmo-3-7B-Think-GGUF` |
| GGUF Q8_0 | 7.76 GB | Unsloth |
| GGUF Q4_0 | 4.23 GB | Unsloth |

GGUF arch tag listed as `olmo2` (llama.cpp family). transformers ≥ 4.57.0.

## 5. KV cache and VRAM

Formula (bf16): `KV GB = tokens × layers × kv_heads × head_dim × 4 / 10^9`.
Per token = 4 × 32 × 32 × 128 = 524,288 bytes = 0.5 MiB/token.

| Context | KV bf16 (all layers) | With 4096 window kept on 24 SWA layers |
|---|---|---|
| 4k | 2.15 GB | 2.15 GB |
| 32k | 17.18 GB | 5.90 GB |
| 128k | 68.72 GB | 18.79 GB |
| 256k | 137.44 GB | 35.97 GB |

Total VRAM estimate, Q4_K_M 4.47 GB + KV + 0.6–0.9 GB runtime:
- 4k: ~7.4 GB → fits 12 GB.
- 32k: ~22.4 GB with full cache → does not fit; ~11.2 GB with windowed SWA cache → borderline.
- 256k: does not fit.

## 6. Speed estimate (Q4_K_M, llama.cpp CUDA)

Decode: `tok/s ≈ (360 × eff) / (weights_GB + KV_read_GB)`, eff 65–80% → 234–288 GB/s.

| Case | Bytes read/token | Output tok/s estimate |
|---|---|---|
| 4k | 4.47 + 2.15 = 6.62 GB | **35–44 tok/s** |
| 32k full KV | 21.65 GB | **11–13 tok/s** |
| 32k windowed | 10.37 GB | **23–28 tok/s** |
| 128k windowed | 23.26 GB | **10–12 tok/s** |

Prefill (prompt read): estimate **~900–2,000 tok/s at short prompt** (anchor: measured 2,111–2,137 tok/s pp512 for Llama 7B Q4_0 on RTX 3060, llama.cpp #15013); **~300–700 tok/s at 32k**. Estimate.

Thinking mode adds many reasoning tokens per answer (card recommends up to 32768 max_tokens), so wall-clock time per user answer is several times the decode time of a short answer. 50 tok/s floor: likely missed at 4k (top of range 44); 200–300 aspirational: no.

## 7. What can be edited

| Part | Ease | Notes |
|---|---|---|
| Weights | Hard on 1 GPU | LoRA/QLoRA realistic |
| Experts | n/a (dense) | — |
| Layers / width | Hard | Open code (OLMo-core); needs retraining |
| Attention (SWA pattern, GQA) | Medium | Config values + open code; retrain needed |
| KV cache layout | Easy | llama.cpp KV quant + SWA cache flags |
| Tokenizer | Medium–Hard | Add tokens easy; full tokenizer retrain hard |
| Embeddings | Medium | Untied emb + lm_head |
| Context extension | Medium | YaRN factor change; long-context SFT needed for 128k/256k |
| Architecture changes | Hard | Full code/data/checkpoints public |
| Full retrain | Very hard on this PC | Partial retraining via QLoRA feasible |

## 8. What it already has

- MoE: no. Hybrid attention: yes (3:1 SWA/full, window 4096). MTP: no.
- Reasoning mode: yes, native ` thinking` long CoT.
- Tool calling: not documented on this card (Instruct sibling is the tool-use model, BFCL 49.8).
- Vision/audio: no. Long context: 64K. Chat template: yes.

## 9. What cannot be added / limits

- 256k not trained; 64K is the trained limit.
- No tool-calling training or template documented (use Instruct for tools, or fine-tune).
- Text only; English only (`English` tag).
- Thinking chains cost many tokens; on a 12 GB card long thinking runs are slow at long context.
- Logs "coming soon" on card (data/code/checkpoints are public).
- llama.cpp GGUF exists; Unsloth mapper lists `unsloth/Olmo-3-7B-Think-unsloth-bnb-4bit`.

## 10. Fine-tune support on the RTX 3060 12 GB

| Method | Minimum VRAM | Source | Fits 12 GB? |
|---|---|---|---|
| QLoRA 4-bit (7B row) | 5 GB | Unsloth requirements | Yes, small batch/seq |
| LoRA 16-bit (7B row) | 19 GB | Unsloth requirements | No |
| Full FT | — | — | No |

Unsloth: listed in model mapper (4-bit build exists). QLoRA fits; long-context (16k+) QLoRA is slow on 12 GB.

## 11. Fit with BubbaAI

- Memory: medium (64K, open stack; long-context speed weak on card).
- Coding: good for its size (HumanEval+ 89.9, LCB v3 75.2).
- Agentic workflow: medium (no tool-calling evidence on card).
- Sub-agents: medium (4.47 GB Q4, ~35–44 tok/s at 4k; thinking tokens slow it down).
- Reasoning: strong (AIME 2025 64.6, BBH 86.6, MMLU 77.8) — best reasoning in this 7B batch.
- Tool usage: unverified/absent.

Sidecar fit: same as Instruct 7B — ~7.4 GB VRAM at Q4 4k leaves ~4 GB for sidecar or keep sidecar on system RAM. 256k not viable.

Best use in Bubba: reasoning specialist / teacher model for distilling reasoning traces into a smaller or hybrid model; pair with Instruct 7B for tool calling.

## 12. Sources

- HF card: https://huggingface.co/allenai/Olmo-3-7B-Think
- config.json: https://huggingface.co/allenai/Olmo-3-7B-Think/raw/main/config.json
- Olmo 3 paper: https://arxiv.org/abs/2512.13961
- Ai2 blog: https://allenai.org/blog/olmo3
- Unsloth GGUF: https://huggingface.co/unsloth/Olmo-3-7B-Think-GGUF
- Unsloth requirements: https://docs.unsloth.ai/get-started/fine-tuning-for-beginners/unsloth-requirements
- Unsloth mapper: https://github.com/unslothai/unsloth/blob/main/unsloth/models/mapper.py
- RTX 3060 specs: https://www.techpowerup.com/gpu-specs/geforce-rtx-3060-12-gb.c3682
- llama.cpp CUDA bench: https://github.com/ggml-org/llama.cpp/discussions/15013

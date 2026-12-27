# Batch 3 done — Llama, GLM, Kimi, MiniMax, gpt-oss, Seed-OSS

Research date: December 17, 2026. Output folder: `E:\Bubba\BaseResearch\`. All speeds are **estimates** from memory-bandwidth math on the target PC (RTX 3060 12 GB, i5-6600K, 32 GB RAM); no model was loaded or run. `_index.md` and `_progress.md` were not touched.

| File | Repo id | Params | Short fit note |
|---|---|---|---|
| `meta-llama_Llama-3.2-3B-Instruct.md` | meta-llama/Llama-3.2-3B-Instruct | 3.21B dense | Fast utility sub-agent / draft model (94–116 tok/s at 4k, est.); too weak for core; 256k only with Q4 KV |
| `meta-llama_Llama-3.1-8B-Instruct.md` | meta-llama/Llama-3.1-8B-Instruct | 8.03B dense | Solid 8B baseline and sub-agent (43–53 tok/s at 4k, est.); meets 50 tok/s only at top of range; no reasoning mode |
| `meta-llama_Llama-3.3-70B-Instruct.md` | meta-llama/Llama-3.3-70B-Instruct | 70.6B dense | Strong scores but 42.5 GB Q4 > PC memory; 0.6–0.9 tok/s; not runnable |
| `meta-llama_Llama-4-Scout-17B-16E-Instruct.md` | meta-llama/Llama-4-Scout-17B-16E-Instruct | 109B total / 17B active MoE | 62–65 GB Q4; 2–4 tok/s est.; vision + 10M context; not runnable; EU multimodal licence limit |
| `meta-llama_Llama-4-Maverick-17B-128E-Instruct.md` | meta-llama/Llama-4-Maverick-17B-128E-Instruct | 402B total / 17B active MoE | 232–243 GB Q4; server only; not runnable on this card |
| `zai-org_GLM-4-9B-0414.md` | zai-org/GLM-4-9B-0414 | 9.4B dense | MIT; 37–45 tok/s at 4k est. (under 50); no official 9B benchmarks; not a reasoning model |
| `zai-org_GLM-4.5-Air.md` | zai-org/GLM-4.5-Air | 106B total / 12B active MoE | MIT; strong agent/tool scores but 68–73 GB Q4; not runnable |
| `zai-org_GLM-4.7-Flash.md` | zai-org/GLM-4.7-Flash | 31.2B total / ~3.6B active MoE | **Best on-card quality in batch**: MIT, 200K, thinking, tools, SWE-bench 59.2; 18.3 GB Q4, 18–27 tok/s at 4k est.; fails 50 tok/s |
| `moonshotai_Kimi-Linear-48B-A3B-Instruct.md` | moonshotai/Kimi-Linear-48B-A3B-Instruct | 48B total / 3B active MoE | MIT; hybrid KDA+MLA, tiny KV (2.1 GB at 256k), 1M context; weak tools/agentic; 30 GB Q4, 15–23 tok/s est. |
| `moonshotai_Kimi-K2.5.md` | moonshotai/Kimi-K2.5 | 1T total / 32B active MoE | Strong agent/reasoning; 621 GB Q4, even 1.8-bit 240 GB; not runnable; Modified MIT |
| `moonshotai_Kimi-K2.6.md` | moonshotai/Kimi-K2.6 | 1T total / 32B active MoE | Top scores; 584–632 GB Q4, 2-bit 340 GB; not runnable; Modified MIT |
| `MiniMaxAI_MiniMax-M2.1.md` | MiniMaxAI/MiniMax-M2.1 | 230B total / ~10B active MoE | Strong coding/agent; 131–138 GB Q4, 1-bit 55.7 GB; not runnable; Modified MIT with UI attribution |
| `MiniMaxAI_MiniMax-M3.1-Flash.md` | MiniMaxAI/MiniMax-M3.1-Flash | 428B total / 23B active MoE | 1M context, multimodal, strong scores; 249 GB Q4, 129 GB 1-bit; not runnable; Community licence (commercial attribution) |
| `openai_gpt-oss-20b.md` | openai/gpt-oss-20b | 20.91B total / 3.61B active MoE | **Best all-round fit**: Apache 2.0, reasoning levels, tools, hybrid SWA, 128K; 11.62 GB Q4 slightly over 12 GB; 20–45 tok/s at 4k est.; QLoRA 14 GB tight |
| `openai_gpt-oss-120b.md` | openai/gpt-oss-120b | 116.83B total / 5.13B active MoE | Apache 2.0; 62.8 GB Q4 > fast memory; 1–5 tok/s est.; not viable locally |
| `ByteDance-Seed_Seed-OSS-36B-Instruct.md` | ByteDance-Seed/Seed-OSS-36B-Instruct | 36.15B dense | Apache 2.0; strong reasoning + 512K context, thinking budget; dense 21.8 GB Q4 → 1.5–2.2 tok/s est.; not practical on this card |

## Not verified / caveats

- **All speeds and VRAM estimates** are math estimates, not measured on the target PC.
- **Llama configs** were read from HF mirrors where the gated repo blocked raw access; the licence rules were re-checked against the official licence text and match. The Llama 4 NoPE layer ratio is defined in model code, not the config (not verified).
- **GLM-4-9B-0414:** official 9B benchmark table absent from the card; BFCL-v3 42.9 is third-party.
- **Kimi-K2.6 Q4 size:** 584 GB (Unsloth docs) vs ~632 GB (GGUF file sum); Q8 figure 595 GB in docs looks odd — treat as reported.
- **MiniMax-M3.1-Flash KV:** full-cache estimate; MSA sparse attention may store less KV in some implementations, not verified for llama.cpp.
- **Kimi-Linear speed:** uses Q4_K_M **30.06 GB** (same as §4 and §5 of the file); **15–23 tok/s** at all contexts (estimate). The KDA fixed state (~21 MB) is a formula estimate from the config (heads 32, head_dim 128, fp16), not a measured value.
- **gpt-oss speed:** heavily depends on whether 11.6 GB fits in VRAM after Windows desktop use; range widened to 20–45 tok/s.
- **Llama-4-Scout/Maverick NoPE pattern** is not verified (defined in model code, not the config). The shared-expert layout (1 shared + 1 routed expert per token) is confirmed by Meta's Llama 4 blog / HF launch blog. Maverick Q4 size: HF GGUF files sum to 232.1 GB (UD-Q4_K_XL) and 242.8 GB (Q4_K_M); Unsloth docs quote ~243 GB, which matches Q4_K_M. Maverick fine-tune figures (QLoRA ~248–277 GB, LoRA ~798–901 GB) are third-party estimates (id8.co.in, cloudgpu.app); the 222.6 GB LoRA figure belongs to Scout.
- **Unsloth specific fine-tune figures** exist only for some models (gpt-oss, GLM-4.7-Flash, Llama 4); others use the general size table or Axolotl/QDNA/cloudgpu numbers, marked as such.
- `_index.md` and `_progress.md` were not read or edited (owned by chat "Base research 1").

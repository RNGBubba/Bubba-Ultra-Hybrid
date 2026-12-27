# BaseResearch - README

Updated: 2026-12-27 (pass 117). This folder holds one Markdown research note per open-weight base model that may run on the owner's PC: RTX 3060 12 GB, Intel i5-6600K, 32 GB RAM, Windows 10, CUDA 13.5. Research only: no model was downloaded, loaded or trained for these notes.

## How to read this folder

- Start with `SuggestedBase.md`: the recommendation, the full matrix, the six BubbaAI specialties and risks.
- `README.md` (this file): index of the files.
- `_index.md`: the merged index of the 78 earlier model files.
- `_progress.md`: what each research batch did and what is still open.
- Model files named `<family>_<model>.md`: one base each. Every Pass 117 file has the same 10 sections: identity and licence in plain words; parameters and context; benchmarks; 4-bit and 8-bit file sizes; KV cache and memory at 8k, 32k, 128k and 256k; RTX 3060 speed (measured, published or "not measured"); editability; weaknesses; verdict; sources with read date.

## What pass 117 added

21 new base files. Every one is a 2026 release not covered by the earlier 78 files, chosen because it can be hosted on a 12 GB RTX 3060 with 32 GB RAM (some as MoE offload), or because it is a strong small coding model. Four earlier files were extended: `Qwen_Qwen3.5-4B.md` (measured rows from this PC), `Qwen_Qwen3.5-9B.md` (8-bit memory and gap note), `google_gemma-4-12B-it.md` and `google_gemma-4-26B-A4B-it.md` (new measured 3060 rows).

| File | Model | Licence | Role in one line |
| --- | --- | --- | --- |
| `google_gemma-4-E2B-it.md` | Gemma 4 E2B (2.3B effective / 5.1B stored) | Apache 2.0 | Fast multimodal helper; 256k fits; weak reasoning scores. |
| `JetBrains_Mellum2.1-12B-A2.5B.md` | Mellum2.1 12B-A2.5B (Instruct / Thinking) | Apache 2.0 | Fast 12B MoE coding/agent model; 128k fits; strong code scores. |
| `XiaomiMiMo_MiMo-V2.6-Distill-Qwen-9B.md` | MiMo-V2.6-Distill-Qwen-9B (9.4B, dense) | MIT | Coding/agent fine-tune of Qwen3.5-9B; 256k with 8-bit KV; ~50 tok/s on 3060. |
| `Nanbeige_Nanbeige4.3-3B.md` | Nanbeige4.3-3B (4.17B stored / 3B non-embedding, looped) | Apache 2.0 | High-upside 3B looped agent/coding model; 49 tok/s @32k measured; 512k context but KV is heavy. |
| `sensenova_SenseNova-Loop-9B.md` | SenseNova-Loop-9B (9.7B stored / ~14.6B inference-equivalent) | Apache 2.0 | Strong 9B agent model; 128k fits at 31-33 tok/s; ~10 tok/s at 242k. |
| `Qwen_Qwen4-35B-A3B.md` | Qwen4-35B-A3B (35B main / 3.8B active + 20B n-gram table) | Apache 2.0 | Top agent/coding 35B MoE; needs offload and ~30 GB RAM; 42.5 tok/s @120k in tuned recipe. |
| `Qwen_Qwen3.6-35B-A3B.md` | Qwen3.6-35B-A3B (35.95B / 3B active) | Apache 2.0 | Proven 35B MoE on 3060: ~54 tok/s @4k, ~58-60 @128k, Q4 22.1 GB (offload). |
| `ornith-ai_Ornith-1.5-35B-A3B.md` | Ornith-1.5-35B-A3B (35.95B / ~3B active) | MIT | Best coding/agent MoE that fits 32 GB: 47.6 tok/s @32k, 30.6 @112k; 16 GB RAM floor for IQ4_XS. |
| `nvidia_NVIDIA-Nemotron-Labs-Dory2.0-4B.md` | Nemotron-Labs Dory2.0-4B (4.12B, looped hybrid) | OpenMDW 1.1 | Looped 4B reasoning/coding base; 70 tok/s Q8 1-loop measured; custom engine only on 3060. |
| `thinkingmachines_Inkling-2-Mini.md` | Inkling-2-Mini (26.4B stored / 3.4B active, 3x looped core) | Apache 2.0 | Top agent scores; 32.9 tok/s @64k on 3060 recipe, but IQ4_NL 17.6 GB offload and 62 GB host. |
| `microsoft_Aion-1.0-Instruct-2.3B.md` | Aion-1.0-Instruct-2.3B (2.29B dense) | MIT | Tiny 32K general model; low scores; no 3060 speed source; not a main pick. |
| `allenai_Olmicro-2.7B.md` | OLMicro-2.7B (2.69B base, hybrid linear attention) | Apache 2.0 | Fully open base model for further training; no instruct tune or tools; 24 KiB/token KV. |
| `LiquidAI_LFM3-1.7B.md` | LFM3-1.7B (1.73B hybrid conv/attention) | LFM Open License v1.0 (commercial only below US$10M revenue) | Fast 1.7B agent/tool model; 84 tok/s + 2,733 prefill @8k measured; licence has revenue cap. |
| `ibm-granite_granite-4.2-3b.md` | Granite 4.2 3B (3.66B dense) | Apache 2.0 | Fast all-round 3B: 52.6 tok/s @32k measured; 128k with q8 KV; 80 KiB/token KV. |
| `meta-llama_Llama-3.2-1B-Instruct.md` | Llama 3.2 1B Instruct (1.24B dense) | Llama 3.2 Community (700M MAU cap, naming rule) | Fast tiny helper; 188 tok/s + 6,070 prompt measured; naming and MAU rules apply. |
| `mistralai_Ministral-3-3B-Instruct-2512.md` | Ministral 3 3B Instruct 2512 (3.85B: 3.4B LM + 0.4B vision) | Apache 2.0 | Fast vision 3B: 90 tok/s @8k and 3,454 prefill measured; 128k with q8 KV. |
| `Qwen_Qwen2.5-Coder-3B.md` | Qwen2.5-Coder-3B-Instruct (3.09B dense) | Qwen Research License (non-commercial only) | Old 3B coder; research-only licence; no 3060 measurement; not for commercial BubbaAI. |
| `Qwen_Qwen2.5-Coder-1.5B.md` | Qwen2.5-Coder-1.5B-Instruct (1.54B dense) | Apache 2.0 | Tiny Apache 2.0 coder; 219.9 tok/s measured claim on 3060 (details missing); 32k native. |
| `OpenEuroLLM_Prelude-9B.md` | Prelude 9B base (9.10B dense, 36 languages) | Apache 2.0 | Open European 9B base; no instruct tune; 144 KiB/token KV limits 12 GB to ~32k. |
| `nvidia_Nemotron-Labs-Cascade-3-30B-A3B.md` | Nemotron-Labs Cascade-3 30B-A3B (31.58B / ~3B active) | OpenMDW 1.1 | Strong agentic 30B-A3B (SWE 75.7); offload only; no 3060 measurement; 32 GB tight. |
| `nvidia_NVIDIA-Nemotron-3.5-Lightning-30B-A3B.md` | Nemotron 3.5 Lightning 30B-A3B (31.58B / ~3.6B active) | OpenMDW 1.1 | Hybrid Mamba MoE with 1M RULER; offload only; coding scores lower than Cascade/Ornith; no 3060 data. |

## Earlier 78 model files (unchanged except the 4 addenda)

See `_index.md` for the full 78-row table (parameters, context, licence, Q4 size, 4k speed, VRAM, verdict). The files are:

- `01-ai_Yi-1.5-9B-Chat.md`
- `ByteDance-Seed_Seed-OSS-36B-Instruct.md`
- `CohereLabs_North-Mini-Code-1.0.md`
- `CohereLabs_c4ai-command-r7b-12-2024.md`
- `CohereLabs_command-a-plus-05-2026-bf16.md`
- `HuggingFaceTB_SmolLM2-1.7B-Instruct.md`
- `HuggingFaceTB_SmolLM3-3B.md`
- `LiquidAI_LFM2.5-8B-A1B.md`
- `MiniMaxAI_MiniMax-M2.1.md`
- `MiniMaxAI_MiniMax-M3.1-Flash.md`
- `Qwen_Qwen2.5-Coder-14B-Instruct.md`
- `Qwen_Qwen2.5-Coder-7B-Instruct.md`
- `Qwen_Qwen3-14B.md`
- `Qwen_Qwen3-30B-A3B-Instruct-2507.md`
- `Qwen_Qwen3-4B.md`
- `Qwen_Qwen3-8B.md`
- `Qwen_Qwen3-Coder-30B-A3B-Instruct.md`
- `Qwen_Qwen3-Next-80B-A3B-Instruct.md`
- `Qwen_Qwen3.5-0.8B.md`
- `Qwen_Qwen3.5-27B.md`
- `Qwen_Qwen3.5-2B.md`
- `Qwen_Qwen3.5-35B-A3B.md`
- `Qwen_Qwen3.5-4B.md`
- `Qwen_Qwen3.5-9B.md`
- `ServiceNow-AI_Apriel-1.6-15b-Thinker.md`
- `allenai_OLMoE-1B-7B-0125-Instruct.md`
- `allenai_Olmo-3-32B-Think.md`
- `allenai_Olmo-3-7B-Instruct.md`
- `allenai_Olmo-3-7B-Think.md`
- `baichuan-inc_Baichuan2-7B-Chat.md`
- `deepseek-ai_DeepSeek-R1-Distill-Llama-8B.md`
- `deepseek-ai_DeepSeek-R1-Distill-Qwen-14B.md`
- `deepseek-ai_DeepSeek-V3.2.md`
- `google_gemma-3-12B-it.md`
- `google_gemma-3-4B-it.md`
- `google_gemma-4-12B-it.md`
- `google_gemma-4-26B-A4B-it.md`
- `google_gemma-4-31B-it.md`
- `google_gemma-4-E4B-it.md`
- `ibm-granite_granite-3.3-8b-instruct.md`
- `ibm-granite_granite-4.0-h-small.md`
- `ibm-granite_granite-4.0-h-tiny.md`
- `ibm-granite_granite-4.2-8b.md`
- `internlm_internlm3-8b-instruct.md`
- `meta-llama_Llama-3.1-8B-Instruct.md`
- `meta-llama_Llama-3.2-3B-Instruct.md`
- `meta-llama_Llama-3.3-70B-Instruct.md`
- `meta-llama_Llama-4-Maverick-17B-128E-Instruct.md`
- `meta-llama_Llama-4-Scout-17B-16E-Instruct.md`
- `microsoft_Phi-3.5-mini-instruct.md`
- `microsoft_Phi-4-mini-instruct.md`
- `microsoft_Phi-4-mini-reasoning.md`
- `microsoft_phi-4.md`
- `mistralai_Devstral-Small-2507.md`
- `mistralai_Magistral-Small-2509.md`
- `mistralai_Ministral-3-14B-Reasoning-2512.md`
- `mistralai_Ministral-3-8B-Instruct-2512.md`
- `mistralai_Mistral-7B-Instruct-v0.3.md`
- `mistralai_Mistral-Nemo-Instruct-2407.md`
- `mistralai_Mistral-Small-3.2-24B-Instruct-2506.md`
- `moonshotai_Kimi-K2.5.md`
- `moonshotai_Kimi-K2.6.md`
- `moonshotai_Kimi-Linear-48B-A3B-Instruct.md`
- `nvidia_NVIDIA-Nemotron-3-Nano-30B-A3B-BF16.md`
- `nvidia_NVIDIA-Nemotron-3-Nano-4B-BF16.md`
- `nvidia_NVIDIA-Nemotron-Nano-9B-v2.md`
- `openai_gpt-oss-120b.md`
- `openai_gpt-oss-20b.md`
- `openbmb_MiniCPM4-8B.md`
- `openbmb_MiniCPM5-15B-A2.5B.md`
- `ornith-ai_Ornith-1.5-9B.md`
- `stabilityai_stablelm-2-12b-chat.md`
- `tencent_Hy-MT3-7B.md`
- `tiiuae_Falcon-H1-7B-Instruct.md`
- `tiiuae_Falcon-H1R-7B.md`
- `zai-org_GLM-4-9B-0414.md`
- `zai-org_GLM-4.5-Air.md`
- `zai-org_GLM-4.7-Flash.md`

## Supporting files

- `SuggestedBase.md` - decision summary and full matrix.
- `_index.md` - merged index of the earlier 78 files plus the pass 117 addition table.
- `_progress.md` - research status and gaps.
- `_audit-final.md`, `_audit-batch-*.md`, `_batch-*-done.md` - earlier audit and batch records.

## Rules used

- No speed or memory number is invented. Measured numbers name the card, engine and quant. Published estimates or calculators are labelled as estimates, not measurements. Where no source exists the cell says "not measured" and names what must be measured on the owner's card.
- Memory totals use the published GGUF size where one was checked, plus fp16 KV and a 0.8 GB buffer assumption. Where only a parameter count exists, the table says the size is an estimate.
- Licences with revenue or use caps are written in plain words. Qwen2.5-Coder-3B is research-only (not Apache); LFM3 has a US$10M revenue cap; Llama 3.2 has a 700M MAU cap and naming rule.

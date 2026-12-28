# Base Model Research

Status: **research only, pass 117, 2026-12-27**. No model was downloaded, loaded or run on the owner's PC for this note. Part: Model. Folder: `10 Model\`.

This note explains the base model research folder in plain words, gives the recommendation, and links every base file. Plain meanings of technical words are in [[Words List]]. Related notes: [[Main Brain - Bubba 4B]], [[Drafter Slot]], [[Ornith - Bubba 9B]], [[Index]].

## What a base model is and why we research it

A **base model** is the set of learned weights before Bubba-specific fine-tuning. Bubba 4B is built on the base Qwen3.5-4B. Changing the base is a big decision: it changes speed, memory, licence, context length, tool skills and how we train. This folder keeps one research file per base so the owner can compare them without loading each one.

The target PC is fixed: RTX 3060 12 GB, Intel i5-6600K, 32 GB RAM, Windows 10, CUDA 13.5. A base is useful only if it fits that machine at a usable speed and has a licence that lets BubbaAI rename and redistribute derived weights.

## What pass 117 changed

The folder already had 78 base files from batches 1 to 6. Pass 117 checked what was covered, kept those files, and added **21 new files** for 2026 releases that fit or nearly fit the PC: small multimodal models, small coders, 35B mixture-of-experts models that run with part of the weights in RAM, and new 4B-9B looped models. It also extended **4 earlier files** with missing numbers instead of rewriting them.

## How to read a base file

Every Pass 117 file has the same 10 sections, so a reader can compare any two files side by side:

1. **Identity and licence** - HF repo, author, release date, parameters, context, and the licence in plain words with revenue or use caps.
2. **Parameters, architecture, context** - layer count, attention type, experts, vocab, native context.
3. **Benchmarks** - scores published by the author or a named comparison table. They were not run here.
4. **Weight file sizes** - real 4-bit and 8-bit GGUF sizes where checked; estimates are labelled.
5. **KV cache and memory** - KV bytes per token, then total memory at 8k, 32k, 128k and 256k for 4-bit and 8-bit weights.
6. **Speed on RTX 3060** - measured or published output and prompt tok/s. If no source exists, the cell says "not measured" and names what to measure.
7. **What can be edited** - full fine-tune, LoRA/QLoRA, vocab resize, layer surgery, tool-calling format.
8. **Weaknesses** - what the model is bad at or what is unproven.
9. **Verdict for BubbaAI** - one paragraph.
10. **Sources** - every URL with the read date 2026-12-27.

## Plain words for the numbers

- **4-bit vs 8-bit weights:** 4-bit stores each weight in about 4 bits (small file, a little quality loss); 8-bit is about twice the size and closer to full quality. The tables show both.
- **KV cache:** the memory a model keeps for the tokens it has already read. It grows with context length. `KV bytes = layers x tokens x 2 x n_kv_heads x head_dim x 2 bytes` for fp16, plus any fixed sliding-window or recurrent state. This is why a model can fit at 4k and fail at 128k.
- **Measured vs estimate:** "measured" names a real RTX 3060 run (third party, or the owner's PC where named). An estimate comes from memory bandwidth math or a parameter count and is labelled. A calculator page is not a measurement.
- **The 256k truth:** memory and speed both get worse at 256k. No base in this research folder has a measured 256k output above 20 tok/s. Qwen3.5-4B is the only one measured on the owner's PC at 256k: 19.60 tok/s (24.29 with MTP).

## The recommendation in plain words

**Keep Qwen3.5-4B as the main brain for now.** It is the only base measured on the owner's PC at every context from 4k to 256k, it fits 256k on the card, it has a training path, Apache 2.0, tools and vision, and it is already set up.

**Three best candidates in this pass:**

1. **Ornith-1.5-35B-A3B (MIT).** Best coding and agent scores that still run on the PC: SWE-bench Verified 79.0, Terminal-Bench 67.8, GPQA 89.2. Measured 55.4 tok/s at 8k, 47.6 at 32k, 30.6 at 112k with Q4_K_M on a 3060. Risk: it offloads experts to RAM; Q4_K_M has a 24 GB RAM floor (mixed IQ4_XS-IQ3_S has a 16 GB floor), and the test host had 64 GB RAM, so 32 GB is not proven yet.
2. **Qwen3.5-4B (Apache 2.0).** The proven default. Owner's PC measured 77.68 / 59.94 / 31.45 / 19.60 tok/s at 4k / 32k / 128k / 256k; 256k fits at about 9.6 GB even with Q8 weights.
3. **Nanbeige4.3-3B (Apache 2.0).** A 3B-class looped model with measured ~49 tok/s at 32k and 8.7 GiB VRAM on a 3060, Q4_K_M only 2.79 GB, 512K native, and self-reported SWE-bench Pro 67.85 and Terminal-Bench 68.57. Risk: scores are self-reported, only one community speed run exists, and looped layers double the KV to about 176 KiB/token, so 128k needs q4 KV and 256k does not fit.

**Runner-up: SenseNova-Loop-9B (Apache 2.0).** Proven 128k at 10.6 GB and 31.7-33.5 tok/s (MTP), 15.8 tok/s at 120k and 10.2 at 242k. Good when agent sessions run at 128k; needs a recent llama.cpp build.

**Licence warnings in plain words:** Qwen2.5-Coder-3B is research-only (not Apache); LFM3 is commercial only below US$10M annual revenue; Llama 3.2 has a 700M monthly-user cap and requires derivative names to start with "Llama"; Qwen2.5-Coder-1.5B is the Apache 2.0 small coder. OpenMDW 1.1 and MIT allow commercial use and redistribution with notice copies.

**Owner's decision:** no model runs on the PC without the owner's go. The measurements to run first are listed in `SuggestedBase.md` section 7. The full matrix is in `SuggestedBase.md`; the index of all files is in `README.md`.

## All BaseResearch files (linked)

### New in pass 117 (21 files)

- [google_gemma-4-E2B-it.md](../../BaseResearch/google_gemma-4-E2B-it.md) - Gemma 4 E2B: fast multimodal helper, 256k fits, weak scores
- [JetBrains_Mellum2.1-12B-A2.5B.md](../../BaseResearch/JetBrains_Mellum2.1-12B-A2.5B.md) - Mellum2.1 12B-A2.5B: fast MoE coder, 128k fits, ~127 tok/s measured
- [XiaomiMiMo_MiMo-V2.6-Distill-Qwen-9B.md](../../BaseResearch/XiaomiMiMo_MiMo-V2.6-Distill-Qwen-9B.md) - MiMo-V2.6 9B: MIT coding SFT of Qwen3.5-9B, 256k with q8 KV
- [Nanbeige_Nanbeige4.3-3B.md](../../BaseResearch/Nanbeige_Nanbeige4.3-3B.md) - Nanbeige4.3-3B: 49 tok/s @32k measured, 512K, high self-reported scores
- [sensenova_SenseNova-Loop-9B.md](../../BaseResearch/sensenova_SenseNova-Loop-9B.md) - SenseNova-Loop-9B: strong 9B agent, 128k measured at 31-33 tok/s
- [Qwen_Qwen4-35B-A3B.md](../../BaseResearch/Qwen_Qwen4-35B-A3B.md) - Qwen4-35B-A3B: top 35B MoE, 42.5 tok/s @120k in tuned recipe, needs ~29 GB RAM
- [Qwen_Qwen3.6-35B-A3B.md](../../BaseResearch/Qwen_Qwen3.6-35B-A3B.md) - Qwen3.6-35B-A3B: proven 35B MoE on 3060, ~54 tok/s @4k
- [ornith-ai_Ornith-1.5-35B-A3B.md](../../BaseResearch/ornith-ai_Ornith-1.5-35B-A3B.md) - Ornith-1.5-35B-A3B: best coding/agent MoE that fits 32 GB, 47.6 tok/s @32k
- [nvidia_NVIDIA-Nemotron-Labs-Dory2.0-4B.md](../../BaseResearch/nvidia_NVIDIA-Nemotron-Labs-Dory2.0-4B.md) - Dory2.0-4B: looped 4B reasoning/coding, 70 tok/s Q8 k=1 in custom engine
- [thinkingmachines_Inkling-2-Mini.md](../../BaseResearch/thinkingmachines_Inkling-2-Mini.md) - Inkling-2-Mini: top agent scores, 32.9 tok/s @64k recipe, heavy offload
- [microsoft_Aion-1.0-Instruct-2.3B.md](../../BaseResearch/microsoft_Aion-1.0-Instruct-2.3B.md) - Aion 2.3B: tiny MIT model, 32K, low scores, no 3060 speed
- [allenai_Olmicro-2.7B.md](../../BaseResearch/allenai_Olmicro-2.7B.md) - OLMicro 2.7B base: fully open research base, no instruct tune
- [LiquidAI_LFM3-1.7B.md](../../BaseResearch/LiquidAI_LFM3-1.7B.md) - LFM3-1.7B: 84 tok/s + 2,733 prefill @8k, 256k fits, revenue-capped licence
- [ibm-granite_granite-4.2-3b.md](../../BaseResearch/ibm-granite_granite-4.2-3b.md) - Granite 4.2 3B: 52.6 tok/s @32k measured, 128k with q8 KV, Apache 2.0
- [meta-llama_Llama-3.2-1B-Instruct.md](../../BaseResearch/meta-llama_Llama-3.2-1B-Instruct.md) - Llama 3.2 1B: 188 tok/s + 6,070 prompt measured, old and weak, naming rule
- [mistralai_Ministral-3-3B-Instruct-2512.md](../../BaseResearch/mistralai_Ministral-3-3B-Instruct-2512.md) - Ministral 3 3B: 90 tok/s + 3,454 prefill @8k measured, vision, 256k
- [Qwen_Qwen2.5-Coder-3B.md](../../BaseResearch/Qwen_Qwen2.5-Coder-3B.md) - Qwen2.5-Coder-3B: research-only licence, no 3060 measurement
- [Qwen_Qwen2.5-Coder-1.5B.md](../../BaseResearch/Qwen_Qwen2.5-Coder-1.5B.md) - Qwen2.5-Coder-1.5B: Apache 2.0 tiny coder, 219.9 tok/s measured claim
- [OpenEuroLLM_Prelude-9B.md](../../BaseResearch/OpenEuroLLM_Prelude-9B.md) - Prelude 9B base: open European base, no instruct tune, 144 KiB/token KV
- [nvidia_Nemotron-Labs-Cascade-3-30B-A3B.md](../../BaseResearch/nvidia_Nemotron-Labs-Cascade-3-30B-A3B.md) - Cascade-3 30B-A3B: SWE 75.7, offload only, 32 GB tight, no 3060 data
- [nvidia_NVIDIA-Nemotron-3.5-Lightning-30B-A3B.md](../../BaseResearch/nvidia_NVIDIA-Nemotron-3.5-Lightning-30B-A3B.md) - Nemotron 3.5 Lightning 30B-A3B: 1M RULER, offload only, no 3060 data

### Extended in pass 117 (4 files, rest of the earlier file unchanged)

- [Qwen_Qwen3.5-4B.md](../../BaseResearch/Qwen_Qwen3.5-4B.md) - Qwen3.5-4B: owner's measured 4k-256k rows and 8-bit table
- [Qwen_Qwen3.5-9B.md](../../BaseResearch/Qwen_Qwen3.5-9B.md) - Qwen3.5-9B: 8-bit memory table and gap note
- [google_gemma-4-12B-it.md](../../BaseResearch/google_gemma-4-12B-it.md) - Gemma 4 12B: measured QAT 32k/64k rows
- [google_gemma-4-26B-A4B-it.md](../../BaseResearch/google_gemma-4-26B-A4B-it.md) - Gemma 4 26B-A4B: measured offload rows

### Earlier base files (78 files, from batches 1 to 6)

- [01-ai_Yi-1.5-9B-Chat.md](../../BaseResearch/01-ai_Yi-1.5-9B-Chat.md)
- [ByteDance-Seed_Seed-OSS-36B-Instruct.md](../../BaseResearch/ByteDance-Seed_Seed-OSS-36B-Instruct.md)
- [CohereLabs_North-Mini-Code-1.0.md](../../BaseResearch/CohereLabs_North-Mini-Code-1.0.md)
- [CohereLabs_c4ai-command-r7b-12-2024.md](../../BaseResearch/CohereLabs_c4ai-command-r7b-12-2024.md)
- [CohereLabs_command-a-plus-05-2026-bf16.md](../../BaseResearch/CohereLabs_command-a-plus-05-2026-bf16.md)
- [HuggingFaceTB_SmolLM2-1.7B-Instruct.md](../../BaseResearch/HuggingFaceTB_SmolLM2-1.7B-Instruct.md)
- [HuggingFaceTB_SmolLM3-3B.md](../../BaseResearch/HuggingFaceTB_SmolLM3-3B.md)
- [LiquidAI_LFM2.5-8B-A1B.md](../../BaseResearch/LiquidAI_LFM2.5-8B-A1B.md)
- [MiniMaxAI_MiniMax-M2.1.md](../../BaseResearch/MiniMaxAI_MiniMax-M2.1.md)
- [MiniMaxAI_MiniMax-M3.1-Flash.md](../../BaseResearch/MiniMaxAI_MiniMax-M3.1-Flash.md)
- [Qwen_Qwen2.5-Coder-14B-Instruct.md](../../BaseResearch/Qwen_Qwen2.5-Coder-14B-Instruct.md)
- [Qwen_Qwen2.5-Coder-7B-Instruct.md](../../BaseResearch/Qwen_Qwen2.5-Coder-7B-Instruct.md)
- [Qwen_Qwen3-14B.md](../../BaseResearch/Qwen_Qwen3-14B.md)
- [Qwen_Qwen3-30B-A3B-Instruct-2507.md](../../BaseResearch/Qwen_Qwen3-30B-A3B-Instruct-2507.md)
- [Qwen_Qwen3-4B.md](../../BaseResearch/Qwen_Qwen3-4B.md)
- [Qwen_Qwen3-8B.md](../../BaseResearch/Qwen_Qwen3-8B.md)
- [Qwen_Qwen3-Coder-30B-A3B-Instruct.md](../../BaseResearch/Qwen_Qwen3-Coder-30B-A3B-Instruct.md)
- [Qwen_Qwen3-Next-80B-A3B-Instruct.md](../../BaseResearch/Qwen_Qwen3-Next-80B-A3B-Instruct.md)
- [Qwen_Qwen3.5-0.8B.md](../../BaseResearch/Qwen_Qwen3.5-0.8B.md)
- [Qwen_Qwen3.5-27B.md](../../BaseResearch/Qwen_Qwen3.5-27B.md)
- [Qwen_Qwen3.5-2B.md](../../BaseResearch/Qwen_Qwen3.5-2B.md)
- [Qwen_Qwen3.5-35B-A3B.md](../../BaseResearch/Qwen_Qwen3.5-35B-A3B.md)
- [ServiceNow-AI_Apriel-1.6-15b-Thinker.md](../../BaseResearch/ServiceNow-AI_Apriel-1.6-15b-Thinker.md)
- [allenai_OLMoE-1B-7B-0125-Instruct.md](../../BaseResearch/allenai_OLMoE-1B-7B-0125-Instruct.md)
- [allenai_Olmo-3-32B-Think.md](../../BaseResearch/allenai_Olmo-3-32B-Think.md)
- [allenai_Olmo-3-7B-Instruct.md](../../BaseResearch/allenai_Olmo-3-7B-Instruct.md)
- [allenai_Olmo-3-7B-Think.md](../../BaseResearch/allenai_Olmo-3-7B-Think.md)
- [baichuan-inc_Baichuan2-7B-Chat.md](../../BaseResearch/baichuan-inc_Baichuan2-7B-Chat.md)
- [deepseek-ai_DeepSeek-R1-Distill-Llama-8B.md](../../BaseResearch/deepseek-ai_DeepSeek-R1-Distill-Llama-8B.md)
- [deepseek-ai_DeepSeek-R1-Distill-Qwen-14B.md](../../BaseResearch/deepseek-ai_DeepSeek-R1-Distill-Qwen-14B.md)
- [deepseek-ai_DeepSeek-V3.2.md](../../BaseResearch/deepseek-ai_DeepSeek-V3.2.md)
- [google_gemma-3-12B-it.md](../../BaseResearch/google_gemma-3-12B-it.md)
- [google_gemma-3-4B-it.md](../../BaseResearch/google_gemma-3-4B-it.md)
- [google_gemma-4-31B-it.md](../../BaseResearch/google_gemma-4-31B-it.md)
- [google_gemma-4-E4B-it.md](../../BaseResearch/google_gemma-4-E4B-it.md)
- [ibm-granite_granite-3.3-8b-instruct.md](../../BaseResearch/ibm-granite_granite-3.3-8b-instruct.md)
- [ibm-granite_granite-4.0-h-small.md](../../BaseResearch/ibm-granite_granite-4.0-h-small.md)
- [ibm-granite_granite-4.0-h-tiny.md](../../BaseResearch/ibm-granite_granite-4.0-h-tiny.md)
- [ibm-granite_granite-4.2-8b.md](../../BaseResearch/ibm-granite_granite-4.2-8b.md)
- [internlm_internlm3-8b-instruct.md](../../BaseResearch/internlm_internlm3-8b-instruct.md)
- [meta-llama_Llama-3.1-8B-Instruct.md](../../BaseResearch/meta-llama_Llama-3.1-8B-Instruct.md)
- [meta-llama_Llama-3.2-3B-Instruct.md](../../BaseResearch/meta-llama_Llama-3.2-3B-Instruct.md)
- [meta-llama_Llama-3.3-70B-Instruct.md](../../BaseResearch/meta-llama_Llama-3.3-70B-Instruct.md)
- [meta-llama_Llama-4-Maverick-17B-128E-Instruct.md](../../BaseResearch/meta-llama_Llama-4-Maverick-17B-128E-Instruct.md)
- [meta-llama_Llama-4-Scout-17B-16E-Instruct.md](../../BaseResearch/meta-llama_Llama-4-Scout-17B-16E-Instruct.md)
- [microsoft_Phi-3.5-mini-instruct.md](../../BaseResearch/microsoft_Phi-3.5-mini-instruct.md)
- [microsoft_Phi-4-mini-instruct.md](../../BaseResearch/microsoft_Phi-4-mini-instruct.md)
- [microsoft_Phi-4-mini-reasoning.md](../../BaseResearch/microsoft_Phi-4-mini-reasoning.md)
- [microsoft_phi-4.md](../../BaseResearch/microsoft_phi-4.md)
- [mistralai_Devstral-Small-2507.md](../../BaseResearch/mistralai_Devstral-Small-2507.md)
- [mistralai_Magistral-Small-2509.md](../../BaseResearch/mistralai_Magistral-Small-2509.md)
- [mistralai_Ministral-3-14B-Reasoning-2512.md](../../BaseResearch/mistralai_Ministral-3-14B-Reasoning-2512.md)
- [mistralai_Ministral-3-8B-Instruct-2512.md](../../BaseResearch/mistralai_Ministral-3-8B-Instruct-2512.md)
- [mistralai_Mistral-7B-Instruct-v0.3.md](../../BaseResearch/mistralai_Mistral-7B-Instruct-v0.3.md)
- [mistralai_Mistral-Nemo-Instruct-2407.md](../../BaseResearch/mistralai_Mistral-Nemo-Instruct-2407.md)
- [mistralai_Mistral-Small-3.2-24B-Instruct-2506.md](../../BaseResearch/mistralai_Mistral-Small-3.2-24B-Instruct-2506.md)
- [moonshotai_Kimi-K2.5.md](../../BaseResearch/moonshotai_Kimi-K2.5.md)
- [moonshotai_Kimi-K2.6.md](../../BaseResearch/moonshotai_Kimi-K2.6.md)
- [moonshotai_Kimi-Linear-48B-A3B-Instruct.md](../../BaseResearch/moonshotai_Kimi-Linear-48B-A3B-Instruct.md)
- [nvidia_NVIDIA-Nemotron-3-Nano-30B-A3B-BF16.md](../../BaseResearch/nvidia_NVIDIA-Nemotron-3-Nano-30B-A3B-BF16.md)
- [nvidia_NVIDIA-Nemotron-3-Nano-4B-BF16.md](../../BaseResearch/nvidia_NVIDIA-Nemotron-3-Nano-4B-BF16.md)
- [nvidia_NVIDIA-Nemotron-Nano-9B-v2.md](../../BaseResearch/nvidia_NVIDIA-Nemotron-Nano-9B-v2.md)
- gpt-oss-120b (BaseResearch note; local research file is not linked by its old vendor prefix)
- gpt-oss-20b (BaseResearch note; local research file is not linked by its old vendor prefix)
- [openbmb_MiniCPM4-8B.md](../../BaseResearch/openbmb_MiniCPM4-8B.md)
- [openbmb_MiniCPM5-15B-A2.5B.md](../../BaseResearch/openbmb_MiniCPM5-15B-A2.5B.md)
- [ornith-ai_Ornith-1.5-9B.md](../../BaseResearch/ornith-ai_Ornith-1.5-9B.md)
- [stabilityai_stablelm-2-12b-chat.md](../../BaseResearch/stabilityai_stablelm-2-12b-chat.md)
- [tencent_Hy-MT3-7B.md](../../BaseResearch/tencent_Hy-MT3-7B.md)
- [tiiuae_Falcon-H1-7B-Instruct.md](../../BaseResearch/tiiuae_Falcon-H1-7B-Instruct.md)
- [tiiuae_Falcon-H1R-7B.md](../../BaseResearch/tiiuae_Falcon-H1R-7B.md)
- [zai-org_GLM-4-9B-0414.md](../../BaseResearch/zai-org_GLM-4-9B-0414.md)
- [zai-org_GLM-4.5-Air.md](../../BaseResearch/zai-org_GLM-4.5-Air.md)
- [zai-org_GLM-4.7-Flash.md](../../BaseResearch/zai-org_GLM-4.7-Flash.md)

### Folder index and supporting files

- [README.md](../../BaseResearch/README.md)
- [SuggestedBase.md](../../BaseResearch/SuggestedBase.md)
- [_index.md](../../BaseResearch/_index.md)
- [_progress.md](../../BaseResearch/_progress.md)
- [_audit-batch-1-r2.md](../../BaseResearch/_audit-batch-1-r2.md)
- [_audit-batch-1.md](../../BaseResearch/_audit-batch-1.md)
- [_audit-batch-2-r2.md](../../BaseResearch/_audit-batch-2-r2.md)
- [_audit-batch-2-r3.md](../../BaseResearch/_audit-batch-2-r3.md)
- [_audit-batch-2.md](../../BaseResearch/_audit-batch-2.md)
- [_audit-batch-3-r2.md](../../BaseResearch/_audit-batch-3-r2.md)
- [_audit-batch-3-r3.md](../../BaseResearch/_audit-batch-3-r3.md)
- [_audit-batch-3.md](../../BaseResearch/_audit-batch-3.md)
- [_audit-batch-4-r2.md](../../BaseResearch/_audit-batch-4-r2.md)
- [_audit-batch-4.md](../../BaseResearch/_audit-batch-4.md)
- [_audit-batch-5-r2.md](../../BaseResearch/_audit-batch-5-r2.md)
- [_audit-batch-5.md](../../BaseResearch/_audit-batch-5.md)
- [_audit-final.md](../../BaseResearch/_audit-final.md)
- [_batch-2-done.md](../../BaseResearch/_batch-2-done.md)
- [_batch-3-done.md](../../BaseResearch/_batch-3-done.md)
- [_batch-4-done.md](../../BaseResearch/_batch-4-done.md)
- [_batch-5-done.md](../../BaseResearch/_batch-5-done.md)

## Related notes

- [[Main Brain - Bubba 4B]]
- [[Drafter Slot]]
- [[Ornith - Bubba 9B]]
- [[Benchmarks]]
- [[Index]]

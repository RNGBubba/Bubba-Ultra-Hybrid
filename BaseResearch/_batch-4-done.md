# Batch 4 done — OLMo, IBM Granite, Microsoft Phi, SmolLM

Files written by chat "Base research 4". `_index.md` and `_progress.md` were not touched.

| File | Repo id | Params | Short fit note (RTX 3060 12 GB) |
|---|---|---|---|
| allenai_Olmo-3-7B-Instruct.md | allenai/Olmo-3-7B-Instruct | 7.3B dense | Fully open (data/code/checkpoints); tools BFCL 49.8; 64K only; MHA KV 2.15 GB @4k → ~35–44 tok/s est @4k; good for "edit every part", borderline on speed/agentic |
| allenai_Olmo-3-7B-Think.md | allenai/Olmo-3-7B-Think | 7.3B dense | Same footprint as Instruct; strong reasoning (AIME25 64.6); no tool-calling evidence; ~35–44 tok/s est @4k; good reasoning sub-agent/teacher |
| allenai_Olmo-3-32B-Think.md | allenai/Olmo-3-32B-Think | 32.2B dense | Q4 19.5 GB does not fit 12 GB; 64K; no fine-tune on card (QLoRA min 26 GB); offline teacher only |
| allenai_OLMoE-1B-7B-0125-Instruct.md | allenai/OLMoE-1B-7B-0125-Instruct | 6.9B total / 1.3B active MoE | 4.2 GB Q4; 4K context only; weak MMLU 55.1 / no tool training; ~120–200 tok/s est @4k; fast small helper only |
| ibm-granite_granite-4.2-8b.md | ibm-granite/granite-4.2-8b | 8.8B dense | Best batch-4 scores for coding/agentic/tools (SWE-V 47.67, BFCL v4 52.39) + thinking modes; 128K native; 5.35 GB Q4; ~39–48 tok/s est @4k (just under 50 floor); 32k needs q8_0 KV |
| ibm-granite_granite-4.0-h-tiny.md | ibm-granite/granite-4.0-h-tiny | 7B total / 1B active, Mamba2+attn hybrid MoE | Top fit: 4.23 GB Q4, 128K with only 1.1 GB KV, ~150–280 tok/s est @4k, ~80–130 @128k; BFCL v3 57.65; no thinking mode; 256k untested |
| ibm-granite_granite-4.0-h-small.md | ibm-granite/granite-4.0-h-small | 32B total / 9B active, hybrid MoE | Q4 19.5 GB does not fit 12 GB; QLoRA min 26 GB; not runnable on card (offload ~3–10 tok/s est) |
| ibm-granite_granite-3.3-8b-instruct.md | ibm-granite/granite-3.3-8b-instruct | 8.17B dense | 4.94 GB Q4; 128K; thinking tags; superseded by Granite 4.2-8b in same footprint; ~42–51 tok/s est @4k |
| microsoft_Phi-4-mini-instruct.md | microsoft/Phi-4-mini-instruct | 3.8B dense | MIT; 2.49 GB Q4; 128K native (LongRoPE); ~77–95 tok/s est @4k, ~35–42 @32k; ~8 GB VRAM free @4k; great fast sub-agent |
| microsoft_phi-4.md | microsoft/phi-4 | 14.7B dense | MIT; 8.89 GB Q4; 16K context cap; ~24–30 tok/s est @4k (below 50 floor); tight with sidecar @4k only; no tool training |
| microsoft_Phi-3.5-mini-instruct.md | microsoft/Phi-3.5-mini-instruct | 3.8B dense | MIT; 2.39 GB Q4; MHA 32 KV heads → 384 KiB/token KV; 128K trained via LongRoPE but 32k needs q8_0 KV on card; ~59–72 tok/s est @4k; superseded by Phi-4-mini |
| microsoft_Phi-4-mini-reasoning.md | microsoft/Phi-4-mini-reasoning | 3.8B dense | MIT; math-only distilled reasoning (AIME 57.5, MATH-500 94.6); 2.49 GB Q4; ~77–95 tok/s raw @4k but long thinking chains; no tools; good math sub-agent |
| HuggingFaceTB_SmolLM3-3B.md | HuggingFaceTB/SmolLM3-3B | 3.08B dense | Apache 2.0; 1.92 GB Q4; 64K trained / 128K YaRN; BFCL 92.3 (no-think); ~105–130 tok/s est @4k, ~54–66 @32k; top tool-calling sub-agent, coding weak (LCB v4 15–30) |
| HuggingFaceTB_SmolLM2-1.7B-Instruct.md | HuggingFaceTB/SmolLM2-1.7B-Instruct | 1.71B dense | Apache 2.0; 1.06 GB Q4; 8K only; BFCL 27%; ~125–154 tok/s est @4k; tiny fast helper, not a main brain |

Model files in this batch: 14. Extra model added beyond the owner's list: microsoft/Phi-4-mini-reasoning (strong math-reasoning sibling in the Phi family).

Notes on method and open items:
- Every model has its own report with licence, architecture, benchmarks, download sizes, KV/VRAM math, speed estimate math, editability, gaps, fine-tune VRAM, Bubba fit and sources.
- Speed numbers are bandwidth-model estimates, not measurements on his PC. Anchors used: RTX 3060 specs (360 GB/s; TechPowerUp) and community llama.cpp CUDA numbers on RTX 3060 (llama.cpp discussion #15013, tyolab, specpicks).
- Not verified: (1) exact Unsloth fine-tune status for granite-4.2-8b (4.1 and 4.0 are documented, 4.2 not explicitly listed), OLMoE and Phi-3.5-mini (4-bit uploads exist, current docs not checked); (2) GGUF Q8_0 size for Olmo-3-32B-Think (page text cut off); (3) whether recent llama.cpp builds shrink SWA KV cache by default for Olmo 3 (`--swa-full` flag seen in docs, behaviour not tested); (4) LLM logs for OLMo 3 / OLMoE are marked "coming soon" on the cards.
- No GPU used, no model loaded, no existing repo files edited.

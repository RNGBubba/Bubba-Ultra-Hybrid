# Batch 2 done — Gemma, Mistral and DeepSeek families

16 model reports written in `E:\Bubba\BaseResearch\`. One line per file: file — repo id — params — short fit note. `_index.md` and `_progress.md` were not touched.

- `google_gemma-4-E4B-it.md` — `google/gemma-4-E4B-it` — 8B total (PLE), 4.5B effective, dense, Apache 2.0 — Fits 12 GB easily, 128K, vision+audio, MTP drafter, reasoning+tools; best small fast worker.
- `google_gemma-4-12B.md` — `google/gemma-4-12B` (+ `google/gemma-4-12B-it`) — 11.95B dense, Apache 2.0 — 256K native, hybrid attention, MTP, multimodal, Q4_K_M 7.12 GB (UD-Q4_K_XL 7.37 GB); strong main-brain candidate, 38.7 tok/s measured. **Merged into `google_gemma-4-12B-it.md` in batch 6; this file was deleted.**
- `google_gemma-4-26B-A4B-it.md` — `google/gemma-4-26B-A4B-it` — 25.2B total, 3.8B active MoE, Apache 2.0 — 256K, strong scores (MMLU Pro 82.6), but Q4_K_M 16.9 GB (Google QAT q4_0 14.44 GB) so not a clean 12 GB fit; needs offload.
- `google_gemma-4-31B-it.md` — `google/gemma-4-31B-it` — 30.7B dense, Apache 2.0 — 256K, top quality (MMLU Pro 85.2, GPQA 84.3), but Q4_K_M 18.7 GB (Google QAT q4_0 17.65 GB); only low quant or offload on 12 GB.
- `google_gemma-3-12B-it.md` — `google/gemma-3-12b-it` — 12B dense, Gemma Terms of Use — 128K, hybrid attention, vision, Q4 about 7.3 GB fits; older and weaker than Gemma 4 12B, licence is not Apache.
- `google_gemma-3-4B-it.md` — `google/gemma-3-4b-it` — 4B dense, Gemma Terms of Use — 128K, hybrid attention, vision, Q4 about 2.5 GB fits; fast, superseded by Gemma 4 E4B.
- `mistralai_Ministral-3-8B-Instruct-2512.md` — `mistralai/Ministral-3-8B-Instruct-2512` — 8.9B total (about 8.5B LM + 0.4B vision) dense, Apache 2.0 — 256K via YaRN scaling (factor 16 from 16,384), vision, tools, Q4_K_M 5.2 GB fits 12 GB; best small Mistral.
- `mistralai_Ministral-3-14B-Reasoning-2512.md` — `mistralai/Ministral-3-14B-Reasoning-2512` — 13.9B dense, Apache 2.0 — 256K via YaRN scaling (factor 16 from 16,384), reasoning+vision, Q4_K_M 8.24 GB fits 4k; 32k only with quantised KV (Q8 KV 11.4 GB, Q4 KV 10.1 GB); strong reasoning sub-agent.
- `mistralai_Magistral-Small-2509.md` — `mistralai/Magistral-Small-2509` — 24B dense, Apache 2.0 — 128K, thinking tokens, vision; strong reasoning (AIME24 86.14) but Q4 14.3 GB does not fit 12 GB; offload 4-9 tok/s.
- `mistralai_Mistral-Small-3.2-24B-Instruct-2506.md` — `mistralai/Mistral-Small-3.2-24B-Instruct-2506` — 24B dense, Apache 2.0 — 128K, vision, robust function calling; Q4 14.3 GB no fit on 12 GB.
- `mistralai_Mistral-Nemo-Instruct-2407.md` — `mistralai/Mistral-Nemo-Instruct-2407` — 12.2B dense, Apache 2.0 — 128K, text only, function calling; Q4 6.96 GB fits 4k and 32k (Q8 KV); 2024 skills, no reasoning mode.
- `mistralai_Mistral-7B-Instruct-v0.3.md` — `mistralai/Mistral-7B-Instruct-v0.3` — 7.25B dense, Apache 2.0 — 32K only, function calling, no benchmark table; fast (47-58 tok/s est. at 4k) but old and short context.
- `mistralai_Devstral-Small-2507.md` — `mistralai/Devstral-Small-2507` — 24B dense, Apache 2.0 — 128K, text-only agentic coder, SWE-bench Verified 53.6%; Q4 14.3 GB no fit on 12 GB.
- `deepseek-ai_DeepSeek-R1-Distill-Qwen-14B.md` — `deepseek-ai/DeepSeek-R1-Distill-Qwen-14B` — 14.8B dense, MIT (+ Apache 2.0 Qwen base) — 128K config, reasoning, no tool training; Q4 8.99 GB fits 4k; up to about 48k-50k only with Q4 KV; 24-29 tok/s est.
- `deepseek-ai_DeepSeek-R1-Distill-Llama-8B.md` — `deepseek-ai/DeepSeek-R1-Distill-Llama-8B` — 8.03B dense, MIT + Llama 3.1 Community License — 128K, reasoning, no tool training; Q4 4.92 GB fits to 32k (9.7 GB), 128k with Q4 KV; Llama naming rule blocks clean rename.
- `deepseek-ai_DeepSeek-V3.2.md` — `deepseek-ai/DeepSeek-V3.2` — 671B total per card (685B in HF safetensors, includes MTP), 37B active MoE, MLA + DSA + MTP, MIT — 163,840 ctx (card: 128K); Q4 GGUF 405.4 GB, not runnable on 12 GB VRAM + 32 GB RAM; design reference only.

Count: 16 model files.

Unverified or limited in batch 2:
- Benchmarks for Gemma 4 models come from Google's model card PDF and technical report; Gemma 3 cards are gated so config/card data came from the Unsloth mirrors and the official model card page.
- DeepSeek-V3.2 benchmark scores come from Table 2 of the technical report (arXiv 2512.02556); the HF card image itself was not read. SimpleQA Verified 27.5 comes from evals.report.
- Mistral-7B-Instruct-v0.3: bartowski GGUF page returned HTTP 401, so Q4_K_M size is an estimate; card has no benchmarks.
- Some HF pages (gated Mistral, Gemma 3, bartowski for Mistral-7B, some Unsloth bnb repos) returned HTTP 401; data came from mirrors and summary sites.
- J-Space details were not provided, so sidecar fit is judged on context and VRAM headroom only.
- All tok/s numbers are bandwidth-math estimates unless marked "measured"; VRAM figures add a 0.5 GB assumed runtime buffer.

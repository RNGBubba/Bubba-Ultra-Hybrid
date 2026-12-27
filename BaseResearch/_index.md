# BaseResearch index — all model files (merged index)

Updated: 2026-12-27 (pass 117). Covers every model file in `E:\Bubba\BaseResearch\`: **99 model files** (78 earlier files in 18 family groups + 21 pass 117 files). See the pass 117 section at the end and `README.md`. `google_gemma-4-12B.md` and `google_gemma-4-12B-it.md` were merged into one file (`google_gemma-4-12B-it.md`); the other was deleted.

Target machine: Windows 10, RTX 3060 12 GB (360 GB/s), Intel i5-6600K, 32 GB RAM, CUDA 13.5, llama.cpp/GGUF, QLoRA/bf16 LoRA on the card.

Rule used: every number comes from the model file. Speed numbers are bandwidth estimates (360 GB/s × 0.65–0.80 → 234–288 GB/s) unless the file marks them measured. "VRAM at 4k" is total VRAM at 4k context with Q4_K_M weights, FP16 KV cache and the file's own overhead assumption — compare with ~11.5–12 GB usable on the card.

**Fit score:** only 13 Qwen files give an x/10 fit score (all Qwen files except `Qwen_Qwen3.5-9B.md`, whose live file is batch 5's report and has none). The other 65 files give **no /10 score**; for them the last column quotes the file's own verdict words and says "(no score)". No score was invented.

## Answer at a glance

**Run at 50+ tok/s at 4k (Q4, fits 12 GB):** MiniCPM5-15B-A2.5B (143–176), LFM2.5-8B-A1B (145–210), granite-4.0-h-tiny (~150–280), OLMoE-1B-7B-0125-Instruct (163–200 raw; ~120–200 real), Qwen3.5-0.8B (200–350), Qwen3.5-2B (120–200), SmolLM2-1.7B (125–154), SmolLM3-3B (105–130), Llama-3.2-3B (94–116), Gemma-3-4B (87–107), Phi-4-mini-instruct and Phi-4-mini-reasoning (77–95 each), Nemotron-3-Nano-4B (78–96), Qwen3-4B (85–98, measured), Qwen3.5-4B (77–95, measured), Qwen2.5-Coder-7B (65–72, measured), Phi-3.5-mini (59–72).

**At or near the 50 line (top of the range only):** Gemma-4-E4B (central 50–80; 46–57 on the full file, 70–100 on the active path), Qwen3-8B (49–62 third-party measured; 42–51 formula), MiniCPM4-8B (46–58), Falcon-H1-7B and Falcon-H1R-7B (49–60 each), Mistral-7B-Instruct-v0.3 (47–58), InternLM3-8B (42–52), Yi-1.5-9B (41–50), granite-3.3-8b (42–51), Hy-MT3-7B (~41–51), Ornith-1.5-9B (~40–50; 45–53 scaled runs), Qwen3.5-9B (40–50; IQ4_XS 44–54, Q3_K_M 48–60).

**Reach 50 only with a trick:** Gemma 4 12B Unified (31–38 base; 43–84 with the MTP drafter, estimate). North-Mini-Code (104–128) and Nemotron-3-Nano-30B-A3B (84–103) would pass if fully on the GPU, but their Q4 files (18.7 / 24.6 GB) do not fit the card.

**Reach 128k or 256k on the card (Q4 weights):**
- 256k fits: Qwen3.5-0.8B (4.6 GB) and Qwen3.5-2B (5.3 GB) with FP16 KV; Qwen3.5-4B (FP16 tight 12.2 GB; Q8 KV 7.9 GB); Qwen3.5-9B (256k needs Q8/Q4 KV); Nemotron-3-Nano-4B (256k: 7.7–8.2 GB); Gemma 4 12B Unified (256k tight: 10.40 GB with unified FP16 KV, or 10.24 GB with Q8 KV; estimate).
- 128k fits: Gemma 4 E4B (128K native, 7.7 GB), Gemma 3 4B (128K, 5.8 GB), Gemma 3 12B (128K with Q4 KV, 10.0 GB), granite-4.0-h-tiny (128K, ~6 GB), SmolLM3-3B (128K YaRN, q8 KV 7.4 GB), Llama-3.1-8B-Instruct (128K with Q4 KV, ~9.9 GB).
- 128k+ trained but memory-bound sooner on this card: Mistral-Nemo (128K; ~100k Q4 KV, ~54k Q8 KV, ~27k bf16), Ministral 3 8B (256k YaRN; ~128k with Q4 KV), Falcon-H1-7B and H1R-7B (256k; ~128k fits), Ministral 3 14B (256k YaRN; 4k–32k on card), MiniCPM5-15B-A2.5B (512K native; fully fits to ~32k).

**Commercial-friendly licences:**
- Apache 2.0 or MIT (rename + commercial use allowed): Qwen (14), Gemma 4 (4), Mistral family (7), DeepSeek (3), GLM (3), gpt-oss (2), Granite (4), Phi (4), OLMo (4), Cohere North-Mini-Code and command-a-plus (2), SmolLM (2), MiniCPM (2), Yi, Seed-OSS, Apriel, InternLM3, Ornith, Hy-MT3, Kimi-Linear-48B. That is 58 of 78 files.
- Open licences with conditions (commercial use allowed, extra duties): Llama 3.x (3) and Llama 4 (2) community licences; Gemma 3 (2; Gemma Terms of Use); NVIDIA Nemotron (3; NVIDIA Open Model licences); Falcon (2; Falcon-LLM licence); LFM2.5 (LFM Open Licence: commercial only below US$10M revenue); Kimi-K2.5 and Kimi-K2.6 (Modified MIT); MiniMax-M2.1 (Modified MIT) and MiniMax-M3.1-Flash (MiniMax Community Licence); Baichuan2 (Baichuan2 Community Licence).
- Non-commercial only: `CohereLabs_c4ai-command-r7b-12-2024.md` (CC-BY-NC-4.0 + AUP) and `stabilityai_stablelm-2-12b-chat.md` (Stability AI Non-Commercial Research Community Licence).

**Too big for this machine (12 GB VRAM + 32 GB RAM):**
- Cannot run at useful speed; reference only (23): Llama-4-Maverick-17B-128E (242.8 GB), Llama-4-Scout-17B-16E (65.4), Llama-3.3-70B (42.5), DeepSeek-V3.2 (405.4), Kimi-K2.5 (621.2), Kimi-K2.6 (~632), Kimi-Linear-48B (30.1), MiniMax-M2.1 (138.3), MiniMax-M3.1-Flash (249.4), GLM-4.5-Air (73.0), gpt-oss-120b (62.8), command-a-plus (135.1), Nemotron-3-Nano-30B-A3B (24.6), granite-4.0-h-small (19.5), Qwen3-Next-80B-A3B (48.5), Seed-OSS-36B (21.8), Olmo-3-32B-Think (19.5), Cohere North-Mini-Code (18.7), Gemma-4-31B (18.7), Devstral-Small-2507 (14.3), Magistral-Small-2509 (14.3), Mistral-Small-3.2-24B (14.3), Qwen3.5-27B (16.7).
- Runs only with part of the weights in system RAM (slow offload): Qwen3.5-35B-A3B (8–18 tok/s est.), Qwen3-30B-A3B-Instruct-2507 (10–22), Qwen3-Coder-30B-A3B-Instruct (10–22), GLM-4.7-Flash (18–27), Gemma-4-26B-A4B (10–25; IQ2_M 50–100 if fully in VRAM).
- Borderline: gpt-oss-20b (Q4 total 12.42 GB at 4k — slightly over 12 GB; 20–45 tok/s, below 50 unless fully in VRAM).

## Qwen family — 14 files

| File | HF repo id | Params (total / active) | Context | Licence | Q4_K_M size | 4k decode tok/s (est.) | VRAM at 4k | Fit verdict / score |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `Qwen_Qwen3.5-9B.md` | `Qwen/Qwen3.5-9B` | 9.65B / dense | 262,144 native (YaRN to 1,010,000) | Apache 2.0 | 5.68 GB | 40–50 (IQ4_XS 44–54) | 6.67 GB | fits fully to ~128k; 256k needs Q8/Q4 KV; main-model candidate; just misses 50 tok/s (no score) |
| `Qwen_Qwen3.5-4B.md` | `Qwen/Qwen3.5-4B` | 4.66B / dense | 262,144 native (YaRN to 1,010,000) | Apache 2.0 | 2.74 GB | 77–95 (measured) | 3.7 GB | 8.5/10 |
| `Qwen_Qwen3.5-2B.md` | `Qwen/Qwen3.5-2B` | 2.27B / dense | 262,144 native (no YaRN claim) | Apache 2.0 | 1.28 GB | 120–200 | 2.2 GB | 7.0/10 |
| `Qwen_Qwen3.5-0.8B.md` | `Qwen/Qwen3.5-0.8B` | 0.87B / dense | 262,144 native (no YaRN claim) | Apache 2.0 | 0.533 GB | 200–350 | 1.4 GB | 5.2/10 |
| `Qwen_Qwen3.5-35B-A3B.md` | `Qwen/Qwen3.5-35B-A3B` | 35.95B / ~3B | 262,144 native (YaRN to 1,010,000) | Apache 2.0 | 22.0 GB | 8–18 (offload) | 23.0 GB | 6.0/10 |
| `Qwen_Qwen3.5-27B.md` | `Qwen/Qwen3.5-27B` | 27.78B / dense | 262,144 native (YaRN to 1,010,000) | Apache 2.0 | 16.7 GB | 3–8 (offload) | 18.0 GB | 4.2/10 |
| `Qwen_Qwen3-14B.md` | `Qwen/Qwen3-14B` | 14.77B / dense | 32,768 native (YaRN to 131,072) | Apache 2.0 | 9.0 GB | 24–30 formula; 31.2 measured | 10.5 GB | 6.3/10 |
| `Qwen_Qwen3-8B.md` | `Qwen/Qwen3-8B` | 8.19B / dense | 32,768 native (YaRN to 131,072) | Apache 2.0 | 5.03 GB | 49–62 measured; 42–51 formula | 6.4 GB | 7.4/10 |
| `Qwen_Qwen3-4B.md` | `Qwen/Qwen3-4B` | 4.02B / dense | 32,768 native (YaRN to 131,072) | Apache 2.0 | 2.50 GB | 85–98 (measured) | 3.9 GB | 7.1/10 |
| `Qwen_Qwen3-30B-A3B-Instruct-2507.md` | `Qwen/Qwen3-30B-A3B-Instruct-2507` | 30.53B / 3.3B | 262,144 native (1M via DCA/MInference) | Apache 2.0 | 18.6 GB | 10–22 (offload) | 19.8 GB | 6.5/10 |
| `Qwen_Qwen3-Coder-30B-A3B-Instruct.md` | `Qwen/Qwen3-Coder-30B-A3B-Instruct` | 30.53B / 3.3B | 262,144 native (1M via extrapolation) | Apache 2.0 | 18.6 GB | 10–22 (offload) | 19.8 GB | 6.4/10 |
| `Qwen_Qwen3-Next-80B-A3B-Instruct.md` | `Qwen/Qwen3-Next-80B-A3B-Instruct` | 81.3B / ~3B | 262,144 native (up to 1.01M config) | Apache 2.0 | 48.5 GB | 2–6 (offload) | 49.5 GB | 3.0/10 |
| `Qwen_Qwen2.5-Coder-14B-Instruct.md` | `Qwen/Qwen2.5-Coder-14B-Instruct` | 14.77B / dense | 32,768 native (YaRN to 131,072; llama.cpp conflict flagged) | Apache 2.0 | 8.99 GB | 30–36 (35.8 measured) | 10.6 GB | 5.9/10 |
| `Qwen_Qwen2.5-Coder-7B-Instruct.md` | `Qwen/Qwen2.5-Coder-7B-Instruct` | 7.62B / dense | 32,768 native (YaRN to 131,072; llama.cpp conflict flagged) | Apache 2.0 | 4.68 GB | 65–72 (69.3 measured) | 5.7 GB | 6.8/10 |

## Gemma family — 6 files

| File | HF repo id | Params (total / active) | Context | Licence | Q4_K_M size | 4k decode tok/s (est.) | VRAM at 4k | Fit verdict / score |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `google_gemma-4-12B-it.md` (merged; covers base `google/gemma-4-12B` and `-it`) | `google/gemma-4-12B-it` | 11.95B / dense | 256K | Apache 2.0 | 7.12 GB | 31–38 (43–84 with MTP) | 8.32 GB | multimodal sidecar / sub-agent; main brain only with MTP; fits to 128k, 256k tight with unified KV (no score) |
| `google_gemma-4-26B-A4B-it.md` | `google/gemma-4-26B-A4B-it` | 25.2B / 3.8B active (MoE) | 256K | Apache 2.0 | 16.9 GB | 10–25 (Q4 offload); 50–100 (IQ2_M) | 17.7 GB (does not fit) | not a 12 GB fit at Q4; IQ2_M compromise (no score) |
| `google_gemma-4-31B-it.md` | `google/gemma-4-31B-it` | 30.7B / dense | 256K | Apache 2.0 | 18.7 GB | 3–6 (offload) | 20.2 GB (does not fit) | not for this card (no score) |
| `google_gemma-4-E4B-it.md` | `google/gemma-4-E4B-it` | 8B total (PLE), 4.5B effective / dense | 128K | Apache 2.0 | 4.98 GB | central 50–80 (46–57 full file) | 5.6 GB | good fast helper; not the main 256K brain (no score) |
| `google_gemma-3-12B-it.md` | `google/gemma-3-12b-it` | 12B (about 12.2B with vision) / dense | 128K | Gemma Terms of Use | 7.3 GB | 30–36 | 8.4 GB | weaker than Gemma 4 12B; misses 50+ tok/s (no score) |
| `google_gemma-3-4B-it.md` | `google/gemma-3-4b-it` | 4B (about 4.3B with vision) / dense | 128K | Gemma Terms of Use | 2.49 GB | 87–107 | 3.2 GB | good fast helper, not a planner (no score) |

## Llama family — 5 files

| File | HF repo id | Params (total / active) | Context | Licence | Q4_K_M size | 4k decode tok/s (est.) | VRAM at 4k | Fit verdict / score |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `meta-llama_Llama-3.1-8B-Instruct.md` | `meta-llama/Llama-3.1-8B-Instruct` | 8.03B / dense | 128K | Llama 3.1 Community | 4.92 GB | 43–53 | 6.16 GB | fits; solid 8B baseline / fast sub-agent; not the core (no score) |
| `meta-llama_Llama-3.2-3B-Instruct.md` | `meta-llama/Llama-3.2-3B-Instruct` | 3.21B / dense | 128K | Llama 3.2 Community | 2.02 GB | 94–116 | 3.19 GB | fits; lightweight utility sub-agent / draft; not a core base (no score) |
| `meta-llama_Llama-3.3-70B-Instruct.md` | `meta-llama/Llama-3.3-70B-Instruct` | 70.6B / dense | 128K | Llama 3.3 Community | 42.52 GB | 0.6–0.9 | 44.56 GB | not a fit for the 12 GB card or 32 GB RAM (no score) |
| `meta-llama_Llama-4-Maverick-17B-128E-Instruct.md` | `meta-llama/Llama-4-Maverick-17B-128E-Instruct` | 402B / 17B active | 1M | Llama 4 Community | 242.8 GB | 2.1–3.2 | 233.6 GB | not a fit for this machine; data-center use only (no score) |
| `meta-llama_Llama-4-Scout-17B-16E-Instruct.md` | `meta-llama/Llama-4-Scout-17B-16E-Instruct` | 109B / 17B active | 10M (iRoPE) | Llama 4 Community | 65.4 GB | 2.4–3.6 | 63.51 GB | not runnable at target speed on this machine (no score) |

## Mistral family (Mistral, Ministral, Magistral, Devstral) — 7 files

| File | HF repo id | Params (total / active) | Context | Licence | Q4_K_M size | 4k decode tok/s (est.) | VRAM at 4k | Fit verdict / score |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `mistralai_Mistral-7B-Instruct-v0.3.md` | `mistralai/Mistral-7B-Instruct-v0.3` | 7.25B / dense | 32K | Apache 2.0 | about 4.4 GB (file estimate) | 47–58 | 5.4 GB | possible fast helper / classifier only (no score) |
| `mistralai_Mistral-Nemo-Instruct-2407.md` | `mistralai/Mistral-Nemo-Instruct-2407` | 12.2B / dense | 128K | Apache 2.0 | 6.96 GB | 31–38 | 8.1 GB | cheap text-only worker; not the main brain (no score) |
| `mistralai_Mistral-Small-3.2-24B-Instruct-2506.md` | `mistralai/Mistral-Small-3.2-24B-Instruct-2506` | 24B (23.6B) / dense | 128K | Apache 2.0 | 14.33 GB | 4–9 (offload) | 15.5 GB (does not fit) | 12 GB only with UD-Q2_K_XL or slow offload (no score) |
| `mistralai_Ministral-3-8B-Instruct-2512.md` | `mistralai/Ministral-3-8B-Instruct-2512` | 8.9B (8.5B LM + 0.4B vision) / dense | 256K (YaRN) | Apache 2.0 | 5.2 GB | 41–50 | 6.3 GB | good compact vision worker; borderline at 50 tok/s (no score) |
| `mistralai_Ministral-3-14B-Reasoning-2512.md` | `mistralai/Ministral-3-14B-Reasoning-2512` | 13.9B (13.5B LM + 0.4B vision) / dense | 256K (YaRN) | Apache 2.0 | 8.24 GB | 26–32 | 9.4 GB | strong reasoning sub-agent, 4k–32k; not a 256K main brain (no score) |
| `mistralai_Magistral-Small-2509.md` | `mistralai/Magistral-Small-2509` | 24B (23.6B) / dense | 128K (degrades past 40k) | Apache 2.0 | 14.3 GB | 4–9 (offload) | 15.5 GB (does not fit) | heavy reasoning sub-agent after GPU upgrade only (no score) |
| `mistralai_Devstral-Small-2507.md` | `mistralai/Devstral-Small-2507` | 24B (about 23.6B) / dense | 128K | Apache 2.0 | 14.3 GB | 4–9 (offload) | 15.5 GB (does not fit) | not practical at Q4 on 12 GB (no score) |

## DeepSeek family — 3 files

| File | HF repo id | Params (total / active) | Context | Licence | Q4_K_M size | 4k decode tok/s (est.) | VRAM at 4k | Fit verdict / score |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `deepseek-ai_DeepSeek-R1-Distill-Llama-8B.md` | `deepseek-ai/DeepSeek-R1-Distill-Llama-8B` | 8.03B / dense | 128K | MIT + Llama 3.1 Community | 4.92 GB | 43–53 | 6.0 GB | reasoning sub-agent, 4k–32k; Llama naming rule problem (no score) |
| `deepseek-ai_DeepSeek-R1-Distill-Qwen-14B.md` | `deepseek-ai/DeepSeek-R1-Distill-Qwen-14B` | 14.8B / dense | 128K | MIT (+ Apache 2.0 Qwen base) | 8.99 GB | 24–29 | 10.3 GB | reasoning sub-agent, 4k–48k; not a main brain (no score) |
| `deepseek-ai_DeepSeek-V3.2.md` | `deepseek-ai/DeepSeek-V3.2` | 671B per card / 685B in HF safetensors (37B active, MoE) | 163,840 config (card: 128K) | MIT | 405.4 GB | 10–13 hypothetical big GPU only; not runnable here | ~406 GB (does not fit) | reference only; none on this machine (no score) |

## GLM family (zai-org) — 3 files

| File | HF repo id | Params (total / active) | Context | Licence | Q4_K_M size | 4k decode tok/s (est.) | VRAM at 4k | Fit verdict / score |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `zai-org_GLM-4-9B-0414.md` | `zai-org/GLM-4-9B-0414` | 9.4B / dense | 32K (128K via YaRN) | MIT | 6.17 GB | 37–45 | 7.04 GB | good MIT 9B utility model; fails 50 tok/s; no strong agentic/reasoning scores (no score) |
| `zai-org_GLM-4.5-Air.md` | `zai-org/GLM-4.5-Air` | 106B / 12B active | 128K | MIT | 73.0 GB (UD-Q4_K_XL 67.7 GB) | no estimate (<1–2) | 69.17 GB | not runnable on the target card (no score) |
| `zai-org_GLM-4.7-Flash.md` | `zai-org/GLM-4.7-Flash` | 31.2B / ~3.6B active | 200K | MIT | 18.31 GB | 18–27 (with RAM offload) | 19.23 GB (12 GB VRAM + RAM) | top candidate for the "brain" if 18–27 tok/s is acceptable; fails 50 tok/s floor (no score) |

## Kimi family (moonshotai) — 3 files

| File | HF repo id | Params (total / active) | Context | Licence | Q4_K_M size | 4k decode tok/s (est.) | VRAM at 4k | Fit verdict / score |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `moonshotai_Kimi-K2.5.md` | `moonshotai/Kimi-K2.5` | 1T / 32B active | 256K | Modified MIT | 621.2 GB | no estimate (<1) | ~623 GB | not a fit for the RTX 3060; reference only (no score) |
| `moonshotai_Kimi-K2.6.md` | `moonshotai/Kimi-K2.6` | 1T / 32B active | 256K | Modified MIT | UD-Q4_K_XL ~632 GB | no estimate (<1) | 585–633 GB | not a fit for the target machine; reference only (no score) |
| `moonshotai_Kimi-Linear-48B-A3B-Instruct.md` | `moonshotai/Kimi-Linear-48B-A3B-Instruct` | 48B / 3B active | 1M | MIT | 30.06 GB | 15–23 | 30.81 GB | fails 50 tok/s; possible long-context memory-reading sidecar if speed is not critical (no score) |

## MiniMax family — 2 files

| File | HF repo id | Params (total / active) | Context | Licence | Q4_K_M size | 4k decode tok/s (est.) | VRAM at 4k | Fit verdict / score |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `MiniMaxAI_MiniMax-M2.1.md` | `MiniMaxAI/MiniMax-M2.1` | 230B / ~10B active | 192K | Modified MIT | 138.3 GB | no estimate (<2) | ~133–140 GB | not a fit for the RTX 3060; reference only (no score) |
| `MiniMaxAI_MiniMax-M3.1-Flash.md` | `MiniMaxAI/MiniMax-M3.1-Flash` | 428B / 23B active | 1M | MiniMax Community License | UD-Q4_K_XL 249.4 GB | no estimate (<1) | ~250.6 GB | not runnable on the target card; reference only (no score) |

## NVIDIA Nemotron family — 3 files

| File | HF repo id | Params (total / active) | Context | Licence | Q4_K_M size | 4k decode tok/s (est.) | VRAM at 4k | Fit verdict / score |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `nvidia_NVIDIA-Nemotron-3-Nano-30B-A3B-BF16.md` | `nvidia/NVIDIA-Nemotron-3-Nano-30B-A3B-BF16` | ~31.6B / ~3.5B active | 262K config (card up to 1M) | NVIDIA Nemotron Open Model License | 24.57 GB | 84–103 if fully on GPU | 25.15–25.65 GB | not for this card; revisit on a 24–32 GB GPU (no score) |
| `nvidia_NVIDIA-Nemotron-3-Nano-4B-BF16.md` | `nvidia/NVIDIA-Nemotron-3-Nano-4B-BF16` | 3.97B / dense | 262K | NVIDIA Nemotron Open Model License | 2.84 GB | 78–96 | 3.49–3.99 GB | best main-model candidate of the Nemotron batch; excellent fast sub-agent (no score) |
| `nvidia_NVIDIA-Nemotron-Nano-9B-v2.md` | `nvidia/NVIDIA-Nemotron-Nano-9B-v2` | ~8.89B / dense | 128K | NVIDIA Open Model License (Oct 2025) | 6.53 GB | 35–43 (IQ4_XS 43–53) | 7.24–7.74 GB | fits fully; main model or reasoning/tool sidecar; misses 50 tok/s at Q4_K_M (no score) |

## OpenAI gpt-oss family — 2 files

| File | HF repo id | Params (total / active) | Context | Licence | Q4_K_M size | 4k decode tok/s (est.) | VRAM at 4k | Fit verdict / score |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `openai_gpt-oss-120b.md` | `openai/gpt-oss-120b` | 116.83B / 5.13B active | 128K | Apache 2.0 | 62.8 GB | 1–5 | ~63.7 GB | not a fit for 12 GB VRAM + 32 GB RAM (no score) |
| `openai_gpt-oss-20b.md` | `openai/gpt-oss-20b` | 20.91B / 3.61B active | 128K | Apache 2.0 | 11.62 GB | 20–45 | 12.42 GB (slightly over) | strong agentic/reasoning core candidate; speed below 50 unless fully in VRAM (no score) |

## IBM Granite family — 4 files

| File | HF repo id | Params (total / active) | Context | Licence | Q4_K_M size | 4k decode tok/s (est.) | VRAM at 4k | Fit verdict / score |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `ibm-granite_granite-3.3-8b-instruct.md` | `ibm-granite/granite-3.3-8b-instruct` | 8.17B / dense | 128K | Apache 2.0 | 4.94 GB | 42–51 | ~6.4 GB | right at the 50 tok/s floor (top edge only); superseded by granite-4.2-8b (no score) |
| `ibm-granite_granite-4.0-h-small.md` | `ibm-granite/granite-4.0-h-small` | 32B / 9B active | 128K | Apache 2.0 | 19.5 GB | ~3–10 with offload (38–47 hypothetical) | ~20.6 GB (does not fit) | not runnable at usable speed on this card (no score) |
| `ibm-granite_granite-4.0-h-tiny.md` | `ibm-granite/granite-4.0-h-tiny` | 7B / 1B active | 128K | Apache 2.0 | 4.23 GB | ~150–280 practical (raw 257–316) | ~5.0 GB | fits fully with ~7 GB spare; best fit in batch 4 (no score) |
| `ibm-granite_granite-4.2-8b.md` | `ibm-granite/granite-4.2-8b` | 8.8B / dense | 128K (512K claimed with extension) | Apache 2.0 | 5.35 GB | 39–48 | ~6.8 GB | just under the 50 tok/s floor at 4k; best overall fit in batch 4 for coding + agentic + tools + reasoning together (no score) |

## Microsoft Phi family — 4 files

| File | HF repo id | Params (total / active) | Context | Licence | Q4_K_M size | 4k decode tok/s (est.) | VRAM at 4k | Fit verdict / score |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `microsoft_Phi-3.5-mini-instruct.md` | `microsoft/Phi-3.5-mini-instruct` | 3.8B / dense | 128K (LongRoPE) | MIT | 2.39 GB | 59–72 | ~4.8 GB | meets 50 tok/s at 4k, fails at 32k; superseded by Phi-4-mini (no score) |
| `microsoft_Phi-4-mini-instruct.md` | `microsoft/Phi-4-mini-instruct` | 3.8B / dense | 128K (LongRoPE) | MIT | 2.49 GB | 77–95 | ~3.7 GB | meets 50 tok/s up to ~16k–32k; excellent fast worker (no score) |
| `microsoft_Phi-4-mini-reasoning.md` | `microsoft/Phi-4-mini-reasoning` | 3.8B / dense | 128K (LongRoPE) | MIT | 2.49 GB | 77–95 | ~3.7 GB | good reasoning sub-agent; long chains cut effective speed (no score) |
| `microsoft_phi-4.md` | `microsoft/phi-4` | 14.7B / dense | 16K only | MIT | 8.89 GB | 24–30 | ~10.5 GB | below 50 tok/s everywhere; poor sidecar; 16K only (no score) |

## AllenAI OLMo family — 4 files

| File | HF repo id | Params (total / active) | Context | Licence | Q4_K_M size | 4k decode tok/s (est.) | VRAM at 4k | Fit verdict / score |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `allenai_OLMoE-1B-7B-0125-Instruct.md` | `allenai/OLMoE-1B-7B-0125-Instruct` | 6.9B / 1.3B active | 4096 only | Apache 2.0 | 4.21 GB | 163–200 raw; ~120–200 real | ~5.4 GB | meets 50 tok/s at 4k; 4k window only; excellent memory headroom (no score) |
| `allenai_Olmo-3-32B-Think.md` | `allenai/Olmo-3-32B-Think` | ~32.2B / dense | 64K | Apache 2.0 | 19.5 GB | 11–14 (if it fit) | ~21.5 GB | does not fit 12 GB; cannot be the main model here (no score) |
| `allenai_Olmo-3-7B-Instruct.md` | `allenai/Olmo-3-7B-Instruct` | 7.3B / dense | 64K | Apache 2.0 | 4.47 GB | 35–44 | ~7.4 GB | fits; likely misses 50 tok/s floor; best-in-batch for full editing (no score) |
| `allenai_Olmo-3-7B-Think.md` | `allenai/Olmo-3-7B-Think` | 7.3B / dense | 64K | Apache 2.0 | 4.47 GB | 35–44 | ~7.4 GB | 50 tok/s floor likely missed; reasoning specialist/teacher; 256k not viable (no score) |

## Cohere family — 3 files

| File | HF repo id | Params (total / active) | Context | Licence | Q4_K_M size | 4k decode tok/s (est.) | VRAM at 4k | Fit verdict / score |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `CohereLabs_North-Mini-Code-1.0.md` | `CohereLabs/North-Mini-Code-1.0` | 30.48B / 3B active | 256K | Apache 2.0 | 18.74 GB | 104–128 if fully on GPU | 18.64 GiB | does not fit at Q4; coding sub-agent only on 24 GB+ GPU (no score) |
| `CohereLabs_c4ai-command-r7b-12-2024.md` | `CohereLabs/c4ai-command-r7b-12-2024` | ~8.03B / dense | 128K | CC-BY-NC-4.0 + AUP (no commercial use) | 5.06 GB | 42–52 | ~6.4 GB | fits fully; optional non-commercial RAG/tool sidecar; 256k no (no score) |
| `CohereLabs_command-a-plus-05-2026-bf16.md` | `CohereLabs/command-a-plus-05-2026-bf16` | 218.75B / 25B active | 128K card (config 200k) | Apache 2.0 | 135.09 GB | 15.2–18.7 hypothetical GPU only | ~136.6 GB | not for this card; design reference only (no score) |

## HuggingFace SmolLM family — 2 files

| File | HF repo id | Params (total / active) | Context | Licence | Q4_K_M size | 4k decode tok/s (est.) | VRAM at 4k | Fit verdict / score |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `HuggingFaceTB_SmolLM2-1.7B-Instruct.md` | `HuggingFaceTB/SmolLM2-1.7B-Instruct` | 1.71B / dense | 8K only | Apache 2.0 | 1.06 GB | 125–154 | ~2.4 GB | meets 50 tok/s easily at 4k/8k; 8K window; good background helper (no score) |
| `HuggingFaceTB_SmolLM3-3B.md` | `HuggingFaceTB/SmolLM3-3B` | 3.08B / dense | 64K (128K with YaRN) | Apache 2.0 | 1.92 GB | 105–130 | ~2.8 GB | meets 50 tok/s up to ~32k; top sidecar recommendation of batch 4 (no score) |

## OpenBMB MiniCPM family — 2 files

| File | HF repo id | Params (total / active) | Context | Licence | Q4_K_M size | 4k decode tok/s (est.) | VRAM at 4k | Fit verdict / score |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `openbmb_MiniCPM4-8B.md` | `openbmb/MiniCPM4-8B` | 8.19B / dense | 32K native; 128K with LongRoPE | Apache 2.0 | 4.97 GB | 46–58 | 5.80 GB | fits fully 4k–128k (LongRoPE); sidecar / lightweight worker or fine-tune base (no score) |
| `openbmb_MiniCPM5-15B-A2.5B.md` | `openbmb/MiniCPM5-15B-A2.5B` | 15.0B / 2.5B active | 524,288 (512K) | Apache 2.0 | 9.12 GB | 143–176 | 9.94 GB | fits fully up to ~32k; best as main fast agent brain or sub-agent (no score) |

## TII Falcon family — 2 files

| File | HF repo id | Params (total / active) | Context | Licence | Q4_K_M size | 4k decode tok/s (est.) | VRAM at 4k | Fit verdict / score |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `tiiuae_Falcon-H1-7B-Instruct.md` | `tiiuae/Falcon-H1-7B-Instruct` | 7.59B / dense | 256K (about 128k fits on card) | Falcon-LLM License | 4.598 GB (4.28 GiB) | 49–60 | 5.38 GiB | good main-model candidate for general chat and long-context RAG; pair with Falcon-H1R-7B for reasoning (no score) |
| `tiiuae_Falcon-H1R-7B.md` | `tiiuae/Falcon-H1R-7B` | 7.59B / dense | 256K (about 128k fits on card) | Falcon-LLM License | 4.598 GB (4.28 GiB) | 49–60 | 5.38 GiB | strong reasoning sidecar / sub-agent; not the main agentic/tool model (no score) |

## Other single-model families — 9 files

| File | HF repo id | Params (total / active) | Context | Licence | Q4_K_M size | 4k decode tok/s (est.) | VRAM at 4k | Fit verdict / score |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `01-ai_Yi-1.5-9B-Chat.md` | `01-ai/Yi-1.5-9B-Chat` | 8.83B / dense | 4k | Apache 2.0 | 5.33 GB | 41–50 | 6.4 GB | fits fully and is fast; 4k context, no tool training, no reasoning mode, no vision; cheap general/Chinese sidecar only (no score) |
| `ByteDance-Seed_Seed-OSS-36B-Instruct.md` | `ByteDance-Seed/Seed-OSS-36B-Instruct` | 36.15B / dense | 512K | Apache 2.0 | 21.76 GB | 1.5–2.2 | 23.53 GB (needs RAM offload) | too slow (1.5–2.2 tok/s) and too big to fine-tune; cloud option or later upgrade target (no score) |
| `LiquidAI_LFM2.5-8B-A1B.md` | `LiquidAI/LFM2.5-8B-A1B` | 8.47B / 1.5B active | 128k | LFM Open License v1.0 (commercial only below $10M revenue) | 5.16 GB | 145–210 | 6.01 GB | strong sub-agent / tool-caller / fast front-end; not the main brain (no score) |
| `ServiceNow-AI_Apriel-1.6-15b-Thinker.md` | `ServiceNow-AI/Apriel-1.6-15b-Thinker` | ~15B / dense | ~49k trained (config 262k) | MIT | 8.79 GB | 24–30 | 10.40 GB text only (fits tight; 11.27 GB with vision) | short-context reasoning + vision + tool sidecar, not the main model (no score) |
| `baichuan-inc_Baichuan2-7B-Chat.md` | `baichuan-inc/Baichuan2-7B-Chat` | ~7.0B / dense | 4k | Baichuan2 Community License | 4.61 GB | 35–43 | 7.5 GB | legacy Chinese chat fallback only; do not build BubbaAI on it (no score) |
| `internlm_internlm3-8b-instruct.md` | `internlm/internlm3-8b-instruct` | 8.80B / dense | 32k | Apache 2.0 | 5.36 GB | 42–52 | 6.3 GB | fits fully; cheap bilingual reasoning/memory sidecar; not strong enough for the main model (no score) |
| `ornith-ai_Ornith-1.5-9B.md` | `ornith-ai/Ornith-1.5-9B` | 9.65B / dense | 262,144 native (1M via YaRN ×4) | MIT | 5.78 GB | ~40–50 (scaled real runs 45–53) | 6.66 GB | best main-model candidate in this group for coding, agentic work and tool use; QLoRA fits (no score) |
| `stabilityai_stablelm-2-12b-chat.md` | `stabilityai/stablelm-2-12b-chat` | 12.14B / dense | 4k | Stability AI Non-Commercial Research Community License | 7.37 GB | 29–35 | 8.9 GB | not for BubbaAI: fails 50 tok/s, 4k context only, non-commercial licence (no score) |
| `tencent_Hy-MT3-7B.md` | `tencent/Hy-MT3-7B` | 7.50B / dense | 8,192 recommended (config 262k) | Apache 2.0 | 5.15 GB | ~41–51 | 6.5 GB | optional translator sidecar/tool only; not the main model (no score) |

## Limits of this index

- No GPU inference or fine-tune was run here. Speed numbers are bandwidth estimates unless the file marks them measured (third-party runs on an RTX 3060 12 GB; those rows say "measured").
- Fit score x/10 exists only in 13 Qwen files. The other 65 files give their own skill/verdict words and no number; the last column quotes the file's words and says "(no score)". No score was invented.
- Rows were filled from each file's own summary and §1, §2, §4, §5, §6 and §11 sections. Where the file gives no 4k decode estimate (GLM-4.5-Air, Kimi-K2.5, Kimi-K2.6, MiniMax-M2.1, MiniMax-M3.1-Flash) the cell says "no estimate" with the file's upper bound; gpt-oss-120b, DeepSeek-V3.2, command-a-plus, Nemotron-3-Nano-30B-A3B and North-Mini-Code give only hypothetical "if fully on GPU" decode numbers.
- Items the files themselves label: Mistral-7B-Instruct-v0.3 Q4 size is an estimate (bartowski page returned HTTP 401); Kimi-K2.6 gives two Q4 figures (~632 GB Unsloth file listing, 584 GB Unsloth docs quote); Ornith-1.5-9B decode ~40–50 is its estimate plus scaled real runs 45–53.
- Conflicting or missing items are listed in `_progress.md` and inside each model file.

## Pass 117 additions (2026-12-27) - 21 files

Each Pass 117 file has the full 10-section format (licence plain words, params/context, benchmarks, 4-bit/8-bit sizes, KV and memory at 8k/32k/128k/256k, measured or "not measured" 3060 speed, edits, weaknesses, verdict, sources with read date 2026-12-27). Full table in `SuggestedBase.md` section 2; four earlier files extended (`Qwen_Qwen3.5-4B.md`, `Qwen_Qwen3.5-9B.md`, `google_gemma-4-12B-it.md`, `google_gemma-4-26B-A4B-it.md`).

| File | HF repo id | Params (total / active) | Licence | Context | 4-bit / 8-bit GB | 3060 measured output / prompt | 256k on 12 GB? |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `google_gemma-4-E2B-it.md` | `google/gemma-4-E2B-it` | 5.12B stored / 2.3B eff. | Apache 2.0 | 128K | 3.11 / 4.97 | 149.1 / ~13,720 at 512; 143.1 at 4k; 132.2 at 16k | Yes (5.5 / 7.4 GB) |
| `JetBrains_Mellum2.1-12B-A2.5B.md` | `JetBrains/Mellum2.1-12B-A2.5B-Instruct` | 12.15B / 2.5B | Apache 2.0 | 128K | 8.07 / 12.93 | ~127 short; prompt n.m. | No |
| `XiaomiMiMo_MiMo-V2.6-Distill-Qwen-9B.md` | `XiaomiMiMo/MiMo-V2.6-Distill-Qwen-9B` | 9.41B dense | MIT | 256K | 5.84 / 9.53 proxy | 53.5 / 1,479 at 1k; 49.0 / 1,511 at 8k; 50.3 / 1,440 at 16k (EXL3) | Yes with q8 KV |
| `Nanbeige_Nanbeige4.3-3B.md` | `Nanbeige/Nanbeige4.3-3B` | 4.17B stored / 3B non-emb. | Apache 2.0 | 512K | 2.79 / 4.43 | ~49.0 at 32k; prompt n.m. | No |
| `sensenova_SenseNova-Loop-9B.md` | `sensenova/SenseNova-Loop-9B` | 9.66B / 14.6B equiv. | Apache 2.0 | 512K | 5.82 / 9.80 | 31.7-33.5 / 829 at 8k; 15.8 / 571 at 120k; 10.2 at 242k | No at 8-bit KV |
| `Qwen_Qwen4-35B-A3B.md` | `Qwen/Qwen4-35B-A3B` | 56.82B stored / 3.8B | Apache 2.0 | 1M | 35.18 / 71.5 | 61.4 tuned / 459 at 8k; 54.9 / 430 at 32k; 42.5 / 432 at 120k | No (offload, recipe 131k) |
| `Qwen_Qwen3.6-35B-A3B.md` | `Qwen/Qwen3.6-35B-A3B` | 35.95B / 3B | Apache 2.0 | 256K | 22.13 / 36.9 | ~54 / 600-620 at 4k; ~58-60 / 500-530 at 128k (TQ3); ~48 / 500 Q5 | Offload |
| `ornith-ai_Ornith-1.5-35B-A3B.md` | `ornith-ai/Ornith-1.5-35B-A3B` | 35.95B / 3B | MIT | 256K | 20.2 / 36.9 est. | 55.4 at 8k; 47.6 at 32k; 30.6 at 112k; prompt n.m. | Offload |
| `nvidia_NVIDIA-Nemotron-Labs-Dory2.0-4B.md` | `nvidia/NVIDIA-Nemotron-Labs-Dory2.0-4B-BF16` | 4.12B | OpenMDW 1.1 | 256K | 2.4 est. / 4.4 est. | 70.0 Q8 at 1 loop; 40+ at 4 loops (custom engine) | Yes at 4-bit |
| `thinkingmachines_Inkling-2-Mini.md` | `thinkingmachines/Inkling-2-Mini` | 26.39B / 3.4B | Apache 2.0 | 1M | 17.63 / 27.82 | 32.9 / 568 at 8k; 29.0 / 470 at 32k; 14.6 at 124k | Offload |
| `microsoft_Aion-1.0-Instruct-2.3B.md` | `microsoft/Aion-1.0-Instruct-2.3B` | 2.29B | MIT | 32K | 1.4 est. / 2.5 est. | n.m. | Extrapolated only |
| `allenai_Olmicro-2.7B.md` | `allenai/olmicro-2.7b-base` | 2.69B base | Apache 2.0 | 64K | 1.5 est. / 2.9 est. | n.m. | Extrapolated only |
| `LiquidAI_LFM3-1.7B.md` | `LiquidAI/LFM3-1.7B` | 1.73B | LFM v1.0 (<$10M rev.) | 256K | 1.10 / 1.85 | 84.3 / 2,733.2 at 8k | Yes (5.3 / 6.1 GB) |
| `ibm-granite_granite-4.2-3b.md` | `ibm-granite/granite-4.2-3b` | 3.66B | Apache 2.0 | 128K | 2.24 / 3.89 | 105.3 short; 70.4 / 2,277 at 16k; 52.6 / 1,683 at 32k; 29.8 / 941 at 80k (NVFP4) | With q4 KV |
| `meta-llama_Llama-3.2-1B-Instruct.md` | `meta-llama/Llama-3.2-1B-Instruct` | 1.24B | Llama 3.2 Community | 128K | 0.81 / 1.32 | 188 / 6,070 short (llamafile) | Yes by memory (extrapolated) |
| `mistralai_Ministral-3-3B-Instruct-2512.md` | `mistralai/Ministral-3-3B-Instruct-2512` | 3.85B (3.4B + 0.4B vision) | Apache 2.0 | 256K | 2.15 / 3.65 | 115 / 4,114 at 512; 90.0 / 3,454 at 8k; 77.9 Q8 | With q4 KV |
| `Qwen_Qwen2.5-Coder-3B.md` | `Qwen/Qwen2.5-Coder-3B-Instruct` | 3.09B | Qwen Research (non-commercial) | 32K (+YaRN 128K) | 1.93 / 3.29 | n.m. | No (tight, beyond native) |
| `Qwen_Qwen2.5-Coder-1.5B.md` | `Qwen/Qwen2.5-Coder-1.5B-Instruct` | 1.54B | Apache 2.0 | 32K (+YaRN 128K) | 0.99 / 1.65 | 219.9 claim (details missing) | By memory (YaRN unverified) |
| `OpenEuroLLM_Prelude-9B.md` | `OpenEuroLLM/prelude-base` | 9.10B base | Apache 2.0 | 256K | 5.3 est. / 9.4 est. | n.m. | With q4 KV (est.) |
| `nvidia_Nemotron-Labs-Cascade-3-30B-A3B.md` | `nvidia/Nemotron-Labs-Cascade-3-30B-A3B` | 31.58B / 3B | OpenMDW 1.1 | 1M | 22 est. / 34 est. | n.m. | Offload only |
| `nvidia_NVIDIA-Nemotron-3.5-Lightning-30B-A3B.md` | `nvidia/NVIDIA-Nemotron-3.5-Lightning-30B-A3B-BF16` | 31.58B / 3.6B | OpenMDW 1.1 | 256K (+1M) | 22 est. / 34 est. | n.m. | Offload only |


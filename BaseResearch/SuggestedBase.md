# SuggestedBase - recommended base model for BubbaAI

Date: 2026-12-27 (pass 117). Scope: every base in `BaseResearch/` (78 earlier files + 21 new ones = 99 base files; 4 earlier files extended). Target PC: RTX 3060 12 GB, Intel i5-6600K, 32 GB RAM, Windows 10, CUDA 13.5, no rental money. Research only: no model was downloaded, loaded or run on the owner's PC for this pass.

Rules: no speed or memory number is invented. "Measured" means a cited third-party RTX 3060 12 GB run (or the owner's own PC where named). "Estimate" means bandwidth math or a parameter-count estimate and is labelled. "Not measured" means no source was found; the base file says what to measure. No model runs on this PC without the owner's go.

**The old pick still stands as the safe default: Qwen3.5-4B ("Bubba 4B").** It is the only base with measured numbers on the owner's own PC at every context (4k 77.68, 32k 59.94, 128k 31.45, 256k 19.60 tok/s), 256k fits with q8_0 KV, it is trainable on the card and Apache 2.0. The new research adds stronger candidates that must be tested before any switch.

## 1. Answer in one minute

1. **Best capability upgrade: Ornith-1.5-35B-A3B (MIT).** 35B-class SWE-bench Verified 79.0, Terminal-Bench 67.8, GPQA 89.2. Measured on a 3060: 55.4 tok/s at 8k, 47.6 at 32k, 30.6 at 112k with Q4_K_M and q8_0 KV. It is MoE offload: Q4_K_M 20.2 GB, RAM floor 24 GB (IQ4_XS-IQ3_S 16.4 GB, floor 16 GB). It fits 32 GB RAM on paper but the published test used 64 GB RAM; test peak RAM before trusting it.
2. **Best 3B wildcard: Nanbeige4.3-3B (Apache 2.0).** Measured ~49 tok/s at 32k on a 3060 with 8.7 GiB VRAM; Q4_K_M only 2.79 GB; 512K native; self-reported SWE-bench Pro 67.85 and Terminal-Bench 68.57. KV doubles with the 2 loops (176 KiB/token safe estimate), so 128k needs q4 KV and 256k does not fit on 12 GB. Only one community 3060 run exists; verify quality.
3. **Best proven 9B agent: SenseNova-Loop-9B (Apache 2.0).** 128k fits at 10.6 GB measured, 31.7-33.5 tok/s at 128k (MTP), 15.8 at 120k, 10.2 at 242k. Terminal-Bench 59.55, GAIA 69.90. Good when agent sessions run at 128k; weak only past 128k.
4. **Fast small all-rounders:** Granite 4.2 3B (52.6 tok/s at 32k, 128k with q8 KV, Apache 2.0) and Gemma 4 E2B (143 tok/s at 4k, 132 at 16k, 256k fits, Apache 2.0, weak scores). Gemma 4 E2B is the fastest multimodal helper; Granite is the better small text worker.
5. **Big offload, proceed with care:** Qwen4-35B-A3B (42.5 tok/s at 120k in a tuned recipe on a 62 GB RAM host) and Inkling-2-Mini (32.9 tok/s at 64k on a 62 GB host). Both need ~17-30 GB RAM plus 12 GB VRAM; the 32 GB PC is at or over the edge.

## 2. Full matrix - the 21 new base files

Columns: licence; params total / active; 4-bit and 8-bit weight size (GB); KV per token at fp16; can 256k run on 12 GB VRAM?; measured or published RTX 3060 output / prompt tok/s; what can be edited; main weakness. "Offload" means weights do not fit in 12 GB and must use system RAM. Full details, memory tables at 8k/32k/128k/256k, and all sources are in each file.

| Base (file) | Licence | Params | 4-bit / 8-bit GB | KV fp16 / token | 256k on 12 GB? | 3060 output / prompt tok/s (measured) | Edits | Weak at |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Ornith-1.5-35B-A3B `ornith-ai_Ornith-1.5-35B-A3B.md` | MIT | 35.95B / 3B | 20.2 / 36.9 est. | 20 KiB | Offload only; 256k needs q8 KV and more RAM | 55.4 / n.m. at 8k; 47.6 / n.m. at 32k; 30.6 / n.m. at 112k (Q4_K_M, q8 KV) | LoRA unconfirmed on 12 GB; 248k vocab; layers hard; tools qwen3_xml | Offload; 24 GB RAM floor Q4; 64 GB test host; prompt speed unmeasured; no vision |
| Qwen4-35B-A3B `Qwen_Qwen4-35B-A3B.md` | Apache 2.0 | 56.82B stored / 3.8B | 35.18 / 71.5 | 20 KiB (13.6 KB q8) | No; 1M needs 13.6 GB KV; recipe caps 131k | 61.4 / 459 at 8k; 54.9 / 430 at 32k; 42.5 / 432 at 120k (tuned, 62 GB host) | MoE LoRA documented; 12 GB+32 GB unverified | Needs ~29.4 GB RAM tuned; 32 GB edge; recent llama.cpp; 1M not on card |
| Qwen3.6-35B-A3B `Qwen_Qwen3.6-35B-A3B.md` | Apache 2.0 | 35.95B / 3B | 22.13 / 36.9 | 20 KiB | Offload only; 256k not measured | ~54 / 600-620 at 4k; ~58-60 / 500-530 at 128k (TQ3_4S); ~48 / 500 Q5 mainline | MoE LoRA possible; 12 GB+32 GB unverified | 64 GB host; 32 GB unverified; Q8 no; superseded by Ornith 35B |
| Inkling-2-Mini `thinkingmachines_Inkling-2-Mini.md` | Apache 2.0 | 26.39B / 3.4B (5.4B with loops) | 17.63 / 27.82 | 16 KiB + 80 MiB (lower bound) | No; 256k not measured; 128k at 14.6 tok/s | 32.9 / 568 at 8k; 29.0 / 470 at 32k; 26.4 empty, 14.6 after 124k / 85 at 124k | MoE LoRA heavy; loop core; 201k vocab | 62 GB host; 17.6 GB offload; recent master; long context slow |
| SenseNova-Loop-9B `sensenova_SenseNova-Loop-9B.md` | Apache 2.0 | 9.66B / 14.6B equiv. | 5.82 / 9.80 | 56 KiB (card table higher) | No at 8-bit KV (~15 GiB); 4-bit KV ~12 GiB marginal; 242k measured with q4 KV | 33.5 / 829 at 8k; prefill 759 at 32k; 15.8 / 571 at 120k; 10.2 at 242k | LoRA unconfirmed on custom loop; 248k vocab; tools Qwen-style | 256k needs q4 KV; loop slows it; one community recipe |
| Nanbeige4.3-3B `Nanbeige_Nanbeige4.3-3B.md` | Apache 2.0 | 4.17B stored / 3B non-emb. | 2.79 / 4.43 | 176 KiB | No; 128k only with q4 KV (~9.5 GB) | ~49.0 / n.m. at 32k (~8.7 GiB VRAM); Q6_K 37.9 | LoRA likely fits (support unconfirmed); XML tools; loop code | Self-reported scores; one 3060 run; no prompt speed; KV doubled by loops |
| MiMo-V2.6-Distill-Qwen-9B `XiaomiMiMo_MiMo-V2.6-Distill-Qwen-9B.md` | MIT | 9.41B dense | 5.84 / 9.53 proxy | 32 KiB | Yes with q8 KV (10.9 GB); fp16 no | 53.5 / 1,479 at 1k; 49.0 / 1,511 at 8k; 50.3 / 1,440 at 16k (EXL3 4.0bpw) | QLoRA only (conflicting support); 248k vocab | EXL3-only data; llama.cpp speed unknown; 9B on 50 line; Xiaomi use notice |
| Mellum2.1-12B-A2.5B `JetBrains_Mellum2.1-12B-A2.5B.md` | Apache 2.0 | 12.15B / 2.5B | 8.07 / 12.93 | 14 KiB + 42 MiB | No; 128k fits tight (10.8 GB) | ~127 / n.m. short (ban.com); calculators only otherwise | LoRA on `mellum` unconfirmed; 98k vocab; Hermes tools | One 3060 source, no prompt/depth; Q8 no fit; weak Japanese/geography |
| Granite 4.2 3B `ibm-granite_granite-4.2-3b.md` | Apache 2.0 | 3.66B dense | 2.24 / 3.89 | 80 KiB | Needs q4 KV (~8.3 GB); q8 KV 13.5 GB no | 105.3 short; 70.4 / 2,277 at 16k; 52.6 / 1,683 at 32k; 29.8 / 941 at 80k (NVFP4) | LoRA/QLoRA fits; tools; thinking modes | NVFP4 only measured; KV heavy; 512K extension unverified |
| Ministral 3 3B `mistralai_Ministral-3-3B-Instruct-2512.md` | Apache 2.0 | 3.85B (3.4B LM + 0.4B vision) | 2.15 / 3.65 | 104 KiB | q4 KV ~9.8 GB fits (est.); q8 KV 16.6 GB no | 115 / 4,114 at 512; 90.0 / 3,454 at 8k (Q4_K_M); Q8_0 77.9 / ~4,200 | LoRA fits; vision tower; Mistral tools | KV heavy; measured only to 8k; 3.85B capacity |
| LFM3-1.7B `LiquidAI_LFM3-1.7B.md` | LFM v1.0 (commercial < US$10M revenue) | 1.73B dense hybrid | 1.10 / 1.85 | 12 KiB + 2.5 MiB | Yes: 5.3 GB at 4-bit, 6.1 GB at 8-bit | 84.3 / 2,733.2 at 8k (llama.cpp) | LoRA easy; XML tools; 128k vocab | Revenue cap; card warns against agentic coding; no raw data past 8k |
| Gemma 4 E2B `google_gemma-4-E2B-it.md` | Apache 2.0 | 5.12B stored / 2.3B eff. | 3.11 / 4.97 | 6 KiB + 6 MiB | Yes: 4-bit 5.5 GB, 8-bit 7.4 GB | 149.13 / ~13,720 at 512; 143.10 / n.m. at 4k; 132.16 / n.m. at 16k (Q4_0) | QLoRA; 262k vocab; Gemma tools; vision+audio | Weak scores (LCB 44, MRCR 19.1); one source; no long-context speed |
| Nemotron-Labs Dory2.0-4B `nvidia_NVIDIA-Nemotron-Labs-Dory2.0-4B.md` | OpenMDW 1.1 | 4.12B dense looped | 2.4 est. / 4.4 est. | 28 KiB | Yes at 4-bit (~10.8 GB); 8-bit no (12.8 GB) | 70.0 Q8 at 1 loop; 40+ at 4 loops (custom CUDA engine); prompt n.m. | LoRA unconfirmed; loop k=1..4 selectable; English | Custom engine only on 3060; mainline llama.cpp unmeasured; k=4 slows it |
| Llama 3.2 1B `meta-llama_Llama-3.2-1B-Instruct.md` | Llama 3.2 Community (700M MAU, naming) | 1.24B dense | 0.81 / 1.32 | 32 KiB | Yes: 10.2 GB 4-bit, 10.7 GB 8-bit (extrapolated) | 188 / 6,070 short (Q4_K_M, llamafile) | LoRA easy; 128k vocab; Llama tools | Old/weak; derivative names must start "Llama"; no depth rows |
| Qwen2.5-Coder-1.5B `Qwen_Qwen2.5-Coder-1.5B.md` | Apache 2.0 | 1.54B dense | 0.99 / 1.65 | 28 KiB | Yes: 9.3 GB 4-bit, 9.9 GB 8-bit (YaRN unverified) | 219.9 / n.m. measured claim (quant/depth not stated) | LoRA easy; 152k vocab | Old 2024 model; not agent/tool focused; speed detail missing; 32k native |
| Qwen2.5-Coder-3B `Qwen_Qwen2.5-Coder-3B.md` | Qwen Research (non-commercial only) | 3.09B dense | 1.93 / 3.29 | 36 KiB | 12.1 GB 4-bit (tight; beyond 32k native); no 8-bit at 256k | Not measured; calculators ~128-130 (not measurements) | LoRA fits; 152k vocab; no tool training | Research-only licence; no 3060 data; 32k native; old |
| Aion-1.0-2.3B `microsoft_Aion-1.0-Instruct-2.3B.md` | MIT | 2.29B dense | 1.4 est. / 2.5 est. | 28 KiB + 168 MiB | Yes by memory (10.0-11.1 GB), but native is 32k only | Not measured | LoRA fits; custom code; tools unstated | Weak scores (MMLU-Pro 33); 32k only; no speed data |
| OLMicro-2.7B `allenai_Olmicro-2.7B.md` | Apache 2.0 | 2.69B dense base | 1.5 est. / 2.9 est. | 24 KiB | Yes by memory (8.7 GB), but native is 64k | Not measured | Continued training / LoRA; open data+code; 100k vocab | Base only: no instruct or tools; no speed data |
| Prelude 9B `OpenEuroLLM_Prelude-9B.md` | Apache 2.0 | 9.10B dense base | 5.3 est. / 9.4 est. | 144 KiB | q4 KV ~10.5 GB (est.); 8-bit weights 8k 11.6 GB no | Not measured | Continued training; QLoRA; 262k vocab | Base only; KV huge; 128k needs q8 KV; no speed data |
| Cascade-3 30B-A3B `nvidia_Nemotron-Labs-Cascade-3-30B-A3B.md` | OpenMDW 1.1 | 31.58B / 3B | 22 est. / 34 est. | 6 KiB + Mamba state | Offload only; Q4 total ~23-25 GB (est.); 8-bit no | Not measured | NeMo LoRA possible; Mamba+MoE hard; 131k vocab | No 3060 data; Q4 size unverified; 32 GB tight; HLE 15.4 low |
| Nemotron 3.5 Lightning 30B-A3B `nvidia_NVIDIA-Nemotron-3.5-Lightning-30B-A3B.md` | OpenMDW 1.1 | 31.58B / 3.6B | 22 est. / 34 est. | 6 KiB + Mamba state | Offload only; 1M needs 6.4 GB KV (no on 32 GB) | Not measured | NeMo LoRA possible; Mamba+MoE hard | No 3060 data; coding mid-tier; offload tight on 32 GB |

`n.m.` = not measured. `est.` = estimate from parameter count or architecture, not a published file size. For the 3 offload-heavy models with a 64 GB test host (Qwen4, Inkling, Qwen3.6, Ornith 35B), the 32 GB RAM case is unproven; treat it as the owner's decision and measure before any load.

## 3. Full matrix - best of the earlier 78 files (same columns)

Only the strongest or most relevant earlier files are repeated here so the choice can be made without opening 78 files. The full 78-row table is in `_index.md`.

| Base (file) | Licence | Params | 4-bit / 8-bit GB | KV fp16 / token | 256k on 12 GB? | 3060 output / prompt tok/s (measured) | Edits | Weak at |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Qwen3.5-4B (current pick) `Qwen_Qwen3.5-4B.md` | Apache 2.0 | 4.66B dense | 2.74 / 4.48 | 32 KiB | Yes with q8 KV (9.58 GB at 8-bit weights; 7.9 GB at Q4) | Owner's PC: 77.68 / 3,144 at 4k; 59.94 / 2,730 at 32k; 31.45 / 1,548 at 128k; 19.60 / 1,007 at 256k (MTP 24.29) | bf16 LoRA 10 GB tight; QLoRA not recommended; 248k vocab; tools | 50 floor misses at 128k/256k; no MoE; 1M only YaRN |
| Ornith-1.5-9B `ornith-ai_Ornith-1.5-9B.md` | MIT | 9.65B dense | 5.78 / about 9.5 est. | 32 KiB | Yes with q8 KV (about 10.8 GB; tight) | ~40-50 estimate; scaled real 45-53 | QLoRA fits; 248k vocab; tools | Around 50 floor; 256k tight |
| Qwen3.5-9B `Qwen_Qwen3.5-9B.md` | Apache 2.0 | 9.65B dense | 5.68 / 9.53 | 32 KiB | Q4 + q8 KV 10.9 GB yes; 8-bit no | No 3060 measurement found; estimate 40-50 at 4k | QLoRA conflicting; 248k vocab; tools/vision | Misses 50 floor; 8-bit only short context |
| Nemotron-3-Nano-4B `nvidia_NVIDIA-Nemotron-3-Nano-4B-BF16.md` | NVIDIA Open Model | 3.97B dense | 2.84 / about 4.5 est. | small hybrid | Yes (7.7-8.2 GB estimate) | Estimate 78-96 at 4k; 32-40 at 256k | QLoRA 4.4-6.1 GB; tools/reasoning | Estimates only here; licence Notice file |
| granite-4.0-h-tiny `ibm-granite_granite-4.0-h-tiny.md` | Apache 2.0 | 7B / 1B | 4.23 / about 6 est. | small hybrid | No; 128K trained max | Estimate 150-280 at 4k; 80-130 at 128k | QLoRA 5 GB; MoE+Mamba harder | No 256k; no new measured 3060 source in pass 117 |
| granite-4.2-8b `ibm-granite_granite-4.2-8b.md` | Apache 2.0 | 8.8B dense | 5.35 / about 9 est. | large | No; 128k does not fit | Estimate 39-48 at 4k | QLoRA fits; tools/thinking | Below 50 floor; 128k does not fit |
| Gemma 4 12B `google_gemma-4-12B-it.md` | Apache 2.0 | 11.95B dense | 7.12 / about 11 est. | 56 KiB? see file | Tight (~10.4 GB) | 32k QAT ~39 / ~1,000; 64k ~39 / ~810 (Ajay 3060) | QLoRA ~11 GB tight | 31-40 tok/s without big MTP gain; 256k tight |
| Gemma 4 E4B `google_gemma-4-E4B-it.md` | Apache 2.0 | 8B stored / 4.5B eff. | 4.98 / about 7 est. | 56 KiB | No; 128K native max | Measured cross-check: avg 53.4, peak 103.8 on 9 GPUs; prompt avg 890.9 | QLoRA 10 GB; vision+audio | 128K only; active-path speed uncertain |
| MiniCPM5-15B-A2.5B `openbmb_MiniCPM5-15B-A2.5B.md` | Apache 2.0 | 15.0B / 2.5B | 9.12 / about 14 est. | 56 KiB? see file | No; 256k not on card | Estimate 143-176 at 4k; 44-55 at 128k | QLoRA ~20 GiB no fit | 128k only with Q4 KV; no 256k |
| LFM2.5-8B-A1B `LiquidAI_LFM2.5-8B-A1B.md` | LFM v1.0 (< US$10M revenue) | 8.47B / 1.5B | 5.16 / about 8 est. | small hybrid | No; 128K max | Estimate 145-210 at 4k; 60-87 at 128k | QLoRA ~6.5-8.5 GB | Revenue cap; 128K max |
| Qwen3.5-2B `Qwen_Qwen3.5-2B.md` | Apache 2.0 | 2.27B dense | 1.28 / about 2.1 est. | 16 KiB? see file | Yes with fp16 KV (5.3 GB est.) | Estimate 120-200 at 4k; 100-170 at 32k | bf16 LoRA 5 GB; drafter/router | Small for main; no 128k/256k measured |
| Qwen2.5-Coder-7B `Qwen_Qwen2.5-Coder-7B-Instruct.md` | Apache 2.0 | 7.62B dense | 4.68 / about 8 est. | 112 KiB | No; 32k native | 69.3 decode measured at 4k; 36-46 at 32k est. | LoRA fits; 152k vocab | Old coder; 32k; YaRN/GGUF conflict |
| Qwen3-4B `Qwen_Qwen3-4B.md` | Apache 2.0 | 4.02B dense | 2.50 / about 4 est. | 32 KiB | No; q8 KV 13.0 GB at 128k | 85-98 at 4k measured | bf16 LoRA 8 GB; QLoRA 3.5 GB | 32k native only; old generation |
| DeepSeek-R1-Distill-Qwen-14B `deepseek-ai_DeepSeek-R1-Distill-Qwen-14B.md` | MIT (+ Apache Qwen) | 14.8B dense | 8.99 / about 15 est. | 64 KiB | No; on card only 4k-48k | 24-29 at 4k | LoRA heavy | Below 50 floor; 14B dense |

## 4. Recommendation for BubbaAI's six specialties

BubbaAI's six specialties are memory, coding, agentic workflow, sub-agents, reasoning and tool usage. One base does not have to win all six: the current design already keeps a main brain plus sidecars.

| Specialty | Main pick | Runner-up | Why | Watch |
| --- | --- | --- | --- | --- |
| **Memory** (long context, recall, RAG) | **Qwen3.5-4B** | Granite 4.2 3B; SenseNova-Loop-9B for agent memory | Qwen3.5-4B is the only base measured on the owner's PC at 256k (19.60 tok/s, prompt 1,007), with 256k fitting at 9.6 GB even with Q8 weights. Granite 4.2 3B gives 52.6 tok/s at 32k and 128k fits with q8 KV. SenseNova gives 33.5 tok/s at 128k and 10.2 at 242k. | Qwen3.5-4B is slow at 256k (below 50 floor); Granite has an 80 KiB/token KV; SenseNova 256k needs q4 KV. |
| **Coding** | **Ornith-1.5-35B-A3B** | Nanbeige4.3-3B (fast) or SenseNova-Loop-9B (safer) | Ornith 35B: SWE Verified 79.0, SWE Pro 59.6, Terminal-Bench 67.8, measured 47.6 tok/s at 32k and 30.6 at 112k. Nanbeige: measured 49 tok/s at 32k, Q4 2.79 GB, self-reported SWE Pro 67.85. SenseNova: Terminal-Bench 59.55, 128k at 31-33 tok/s. | Ornith needs offload and 24 GB RAM floor; Nanbeige scores are self-reported and its KV is doubled; SenseNova needs recent llama.cpp. |
| **Agentic workflow** (multi-step work) | **Ornith-1.5-35B-A3B** | SenseNova-Loop-9B | Ornith: MCP-Atlas 70.2, Terminal-Bench 68.5, measured 55.4 tok/s at 8k and 30.6 at 112k. SenseNova: GAIA 69.90, AutomationBench 36.67, proven at 128k on the 3060. | Both are offload or recent-runtime projects; Qwen4 has better long-context speed but needs 29.4 GB RAM tuned. |
| **Sub-agents** (fast workers, routing, drafts) | **Granite 4.2 3B** | LFM3-1.7B | Granite: 105 tok/s short, 52.6 at 32k, 2.24 GB Q4, 128k with q8 KV, Apache 2.0. LFM3: 84.3 tok/s and 2,733 prefill at 8k, 256k fits at 5-6 GB, tool scores strong for 1.7B. | LFM3 licence caps commercial use at US$10M revenue and the card warns against agentic coding; Granite needs q8/q4 KV past 32k. |
| **Reasoning** (hard problems, math, science) | **Ornith-1.5-35B-A3B** | Qwen3.5-4B or Dory2.0-4B at k=4 | Ornith: GPQA 89.2, HLE 25.6 without tools, SWE Pro 59.6. Qwen3.5-4B is proven, thinking-mode, 256k. Nanbeige reports AIME 95.08 and GPQA 89.4 but self-reported. | Dory2.0-4B only measured in a custom engine; Nanbeige needs verification; reasoning chains cut effective speed. |
| **Tool usage** (function calls, structured tools) | **Ornith-1.5-35B-A3B** | SenseNova-Loop-9B or Mellum2.1 Instruct | Ornith: MCP-Atlas 70.2, HLE-with-tools 33.4, `<tool_call>` output parsed by qwen3_xml. SenseNova: GAIA 69.90, agent training. Mellum2.1 Instruct: BFCL v4 46.5, ~127 tok/s short, Hermes tool parser. | Qwen4 tools were not measured in the 3060 recipe; Mellum2.1 Q8 does not fit; verify parser+template on any switch. |

**Single-base recommendation if only one model is kept:** stay on **Qwen3.5-4B** for the main brain until a replacement is measured on the PC. It is the only base proven at 4k through 256k on the owner's own machine and the only one already set up for fine-tuning. **First upgrade test:** Ornith-1.5-35B-A3B IQ4_XS-IQ3_S (16.4 GB, 16 GB RAM floor) and Q4_K_M (20.2 GB, 24 GB RAM floor), because it is the best coding/agent score that still runs at 47.6 tok/s at 32k. **Do not switch** until 8k, 32k and 112k RAM/VRAM peaks are measured on the 32 GB PC.

## 5. What each costs in speed at 256k

This is where memory and speed both bite. There is no measured 256k output above 20 tok/s in this whole research folder. The only 256k measurement on this PC is Qwen3.5-4B at 19.60 tok/s (24.29 with MTP).

| Base | 4k or short output | 32k output | 112k-128k output | 242k-256k output | Prompt at max context | What 256k costs / needs |
| --- | --- | --- | --- | --- | --- | --- |
| Qwen3.5-4B (pick) | 77.68 | 59.94 | 31.45 | **19.60** (MTP 24.29) | 1,006.7 at 256k | Fits; whole request 266 s; MTP is 298 s |
| Ornith-1.5-35B-A3B | 55.4 (8k) | 47.6 | 30.6 (112k) | not measured | not measured | Q4_K_M + q8 KV at 256k ~24 GB total; more RAM than 112k; expect below 30, unmeasured |
| Nanbeige4.3-3B | not measured | ~49.0 | not measured (q4 KV fits at 128k) | not runnable (~15.4 GB with q4 KV) | not measured | 256k and even 128k fp16 KV do not fit; q4 KV at 128k is the limit |
| SenseNova-Loop-9B | 31.7-33.5 (8k-128k) | not measured (~759 prefill) | 15.8 (120k) | 10.2 (242k) | 571 at 120k | 128k fits at 10.6 GB; 242k works at q4 KV; 256k ~15 GiB with 8-bit KV (over card) |
| Granite 4.2 3B | 105.3 | 52.6 | not measured (128k fits with q8 KV, 8.3 GB) | not measured (q4 KV 8.3 GB) | 941 at 80k | 128k needs q8 KV; 256k needs q4 KV and is beyond native window |
| Gemma 4 E2B | 143.1-149.1 | not measured | not measured | not measured | ~13,720 at 512 only | 256k fits (5.5 GB 4-bit, 7.4 GB 8-bit); speed past 16k unmeasured |
| Mellum2.1 12B-A2.5B | ~127 | not measured | not measured (128k fits, 10.8 GB) | no (12.67 GB 4-bit) | not measured | 128k is the realistic ceiling on 12 GB |
| Qwen4-35B-A3B | 61.4 tuned / 37.2 stock | 54.9 / 430 prefill | 42.5 (120k) | not measured (recipe caps 131k) | 432 at 124.5k | 1M KV is 13.6 GB, so 131k is the recipe ceiling; tuned needs 29.4 GB RAM |
| Inkling-2-Mini | 32.9 | 29.0 | 14.6 (124k) | not measured | 85 at 124k | 124k already drops to 14.6; 256k needs more KV and RAM |
| LFM3-1.7B | 84.3 (8k) | not measured | not measured | fits (5.3 GB 4-bit, 6.1 GB 8-bit) | 2,733 at 8k | Cheapest 256k memory; 256k speed unmeasured |
| Ministral 3 3B | 90.0-115 | not measured | fits with q8 KV (9.8 GB) | fits only with q4 KV (9.8 GB est.) | 3,454 at 8k | 256k needs q4 KV; speed unmeasured |
| Qwen3.6-35B-A3B | ~54 TQ3 / ~48 Q5 | not measured | ~58-60 TQ3 / 500-530 prefill | not measured | ~500-530 at 131k | 256k q8 KV total ~26 GB; 32 GB host unverified |

## 6. Risks

1. **32 GB RAM is the hard limit for MoE offload.** Qwen4 (29.4 GB peak RAM tuned), Inkling (17.6 GB file, 62 GB test host) and Ornith 35B (24 GB RAM floor for Q4_K_M) were measured only on 62-64 GB hosts. Ornith's IQ4_XS-IQ3_S 16 GB floor is the best fit; all others are unproven on 32 GB.
2. **Benchmarks are mostly self-reported.** Nanbeige's 3B scores and SenseNova/Ornith scores come from the model authors. Independent 3060 task tests are needed before replacing a proven base.
3. **KV math assumptions are estimates.** Nanbeige loop KV (176 KiB/token), SenseNova loop KV (56 KiB/token), Inkling loop KV (16 KiB/token lower bound) and Dory2 KV (last-loop caching) are derived from configs and card notes, not measured per layer. Real RAM/VRAM can differ.
4. **Runtime maturity.** Qwen4 needs a very recent llama.cpp (PR #33626), SenseNova landed via PR #32588, Inkling needs a late-2026 master, Dory2 needs `--override-kv dory2.num_loops`, Mellum uses `mellum` (Transformers 5.11+), LFM3 needs an LFM3 build. Test load before committing.
5. **Licence traps.** Qwen2.5-Coder-3B is research-only (not Apache); LFM3 is commercial only below US$10M annual revenue; Llama 3.2 derivatives must start with "Llama" and cap at 700M MAU; OpenMDW and MIT require notice copies; MiMo has a separate Xiaomi use notice. Qwen2.5-Coder-1.5B is the Apache 2.0 small coder.
6. **Speed at 256k is below the 50 tok/s floor for every base measured.** Only Qwen3.5-4B has a real 256k number (19.60). For quick chat at 256k, Gemma 4 E2B or LFM3 have the smallest KV but no long-context speed data; measure them.
7. **Fine-tuning path differs.** Ornith 35B / Qwen4 / Inkling 26B LoRA is documented only at larger memory; Qwen3.5-4B is the proven LoRA base on this PC. Do not assume a new base is trainable just because it runs.
8. **No model runs on the PC without the owner's go.** These notes are research only.

## 7. What to measure on the owner's card, in order

All of this waits for the owner's go. No model was downloaded or loaded for this pass.

1. **Ornith-1.5-35B-A3B** IQ4_XS-IQ3_S and Q4_K_M: load in llama.cpp, record peak VRAM and peak RAM at 8k, 32k, 112k (q8_0 KV) and 256k (q4_0 KV), plus prompt and output tok/s. This decides whether the top pick is safe on 32 GB.
2. **Nanbeige4.3-3B** Q4_K_M: output and prompt at 8k, 32k, 128k with q4_0 KV; check real task quality against its self-reported scores.
3. **SenseNova-Loop-9B** Q4_K_M: stock vs MTP at 8k, 32k, 128k, 242k; confirm whole-GPU memory with desktop open.
4. **Granite 4.2 3B** Q4_K_M: Q4 speed at 8k, 32k, 128k with q8_0 KV (the existing grid is NVFP4 only).
5. **Gemma 4 E2B** Q4_K_M: speed at 32k, 128k, 256k and vision/audio projector memory.
6. **Qwen3.5-4B**: already measured through 256k; only test Q8_0 at 8k/32k and fine-tune memory if the 8-bit table matters.

## 8. Reading path and files

- `BaseResearch/README.md`: index of all 99 model files and the 4 extended files.
- `BaseResearch/_index.md`: full 78-row table of earlier files plus the pass 117 addition table.
- `BaseResearch/_progress.md`: status and gaps.
- New 21 files in this pass: `google_gemma-4-E2B-it.md`, `JetBrains_Mellum2.1-12B-A2.5B.md`, `XiaomiMiMo_MiMo-V2.6-Distill-Qwen-9B.md`, `Nanbeige_Nanbeige4.3-3B.md`, `sensenova_SenseNova-Loop-9B.md`, `Qwen_Qwen4-35B-A3B.md`, `Qwen_Qwen3.6-35B-A3B.md`, `ornith-ai_Ornith-1.5-35B-A3B.md`, `nvidia_NVIDIA-Nemotron-Labs-Dory2.0-4B.md`, `thinkingmachines_Inkling-2-Mini.md`, `microsoft_Aion-1.0-Instruct-2.3B.md`, `allenai_Olmicro-2.7B.md`, `LiquidAI_LFM3-1.7B.md`, `ibm-granite_granite-4.2-3b.md`, `meta-llama_Llama-3.2-1B-Instruct.md`, `mistralai_Ministral-3-3B-Instruct-2512.md`, `Qwen_Qwen2.5-Coder-3B.md`, `Qwen_Qwen2.5-Coder-1.5B.md`, `OpenEuroLLM_Prelude-9B.md`, `nvidia_Nemotron-Labs-Cascade-3-30B-A3B.md`, `nvidia_NVIDIA-Nemotron-3.5-Lightning-30B-A3B.md`.
- Extended 4 files: `Qwen_Qwen3.5-4B.md` (section 13: owner's PC measurements + 8-bit table), `Qwen_Qwen3.5-9B.md` (section 13: 8-bit table + gap note), `google_gemma-4-12B-it.md` (section 13: measured QAT rows), `google_gemma-4-26B-A4B-it.md` (section 13: measured offload rows).
- Vault note: `vault/10 Model/Base Model Research.md` (teaching summary, linked to every BaseResearch file).

All web sources are listed with read date 2026-12-27 inside each base file. The owner's PC measurements come from `vault/10 Model/Main Brain - Bubba 4B.md` (Phase 9, 2026-12-19), and the third-party measured rows come from the URLs named in each file.

# Audit — BaseResearch batch 4 (OLMo, IBM Granite, Microsoft Phi, SmolLM)

Audit date: December 17, 2026. Scope: `_batch-4-done.md` and the 14 model files it lists.

Method: read-only. I read all 15 files, re-did every KV cache, Mamba state and VRAM calculation, re-ran the 360 GB/s speed math against every output row, checked prompt-read estimates against the F_eff/(2 × active) method, and checked the uncertain licence and benchmark claims against the HF model cards and licence/config files. No GPU was used, no model was loaded, and no repo code or model file was changed. Only this new file was added.

## Verdict summary

| # | File | Verdict | Faults | Correction pass? |
|---|---|---|---|---|
| 1 | `allenai_Olmo-3-7B-Instruct.md` | **PASS** | none | No |
| 2 | `allenai_Olmo-3-7B-Think.md` | **PASS** | none | No |
| 3 | `allenai_Olmo-3-32B-Think.md` | **FAIL (minor)** | 256k windowed KV wrong; 32k total slightly low | Yes |
| 4 | `allenai_OLMoE-1B-7B-0125-Instruct.md` | **FAIL (minor)** | verdict contradicts its own 32k range | Yes |
| 5 | `ibm-granite_granite-4.2-8b.md` | **FAIL (minor)** | "4.2 GB–class" footprint wrong | Yes |
| 6 | `ibm-granite_granite-4.0-h-tiny.md` | **FAIL (minor)** | prefill line: wrong units and basis | Yes |
| 7 | `ibm-granite_granite-4.0-h-small.md` | **PASS** | one note only | No |
| 8 | `ibm-granite_granite-3.3-8b-instruct.md` | **PASS** | none | No |
| 9 | `microsoft_Phi-4-mini-instruct.md` | **FAIL** | missing HumanEval/MBPP/BFCL scores; 64k q8 total wrong | Yes |
| 10 | `microsoft_phi-4.md` | **PASS** | none | No |
| 11 | `microsoft_Phi-3.5-mini-instruct.md` | **FAIL** | tied embeddings wrong (config says false); sliding_window wording | Yes |
| 12 | `microsoft_Phi-4-mini-reasoning.md` | **FAIL (minor)** | 64k q8 total wrong | Yes |
| 13 | `HuggingFaceTB_SmolLM3-3B.md` | **FAIL (minor)** | 64k total VRAM wrong | Yes |
| 14 | `HuggingFaceTB_SmolLM2-1.7B-Instruct.md` | **FAIL (minor)** | verdict sentence contradicts itself | Yes |
| — | `_batch-4-done.md` | **PASS** | none | No |

FAIL (minor) means: all required fields are present and the main conclusions hold, but one number or sentence needs a small fix.

## What I re-checked and found correct

- **Required fields.** No required field is missing from any of the 14 files. Each has identity, licence and rename rules, architecture, context, vocab/tokenizer, sourced benchmarks, bf16 and Q4 sizes, KV at 4k/32k/128k/256k with formula and dtype, total VRAM at 4k and 32k, output and prompt estimates labelled as estimates, edit list, what it has, limits, fine-tune on the 12 GB card, the six Bubba fit rows, sidecars, and a source list.
- **Licences.**
  - Apache 2.0: Olmo 3 (7B Instruct, 7B Think, 32B Think), OLMoE, Granite 4.2-8b, Granite 4.0-h-tiny, Granite 4.0-h-small, Granite 3.3-8b-instruct, SmolLM3-3B, SmolLM2-1.7B-Instruct — all match the cards.
  - MIT: Phi-4-mini-instruct, phi-4, Phi-3.5-mini-instruct, Phi-4-mini-reasoning — all match the cards (`license: mit`).
  - Rename/redistribution notes are right for both licences (keep the licence and notices; state changes; no name endorsement).
- **Architecture and identity.**
  - Olmo 3 7B: 32 layers, hidden 4096, 32 heads / 32 KV heads, MLP 11008, SWA 4096 on 24 of 32 layers, 8 full, 64K context, vocab 100278, untied — correct.
  - Olmo 3 32B: 64 layers, hidden 5120, 40 heads / 8 KV heads, MLP 27648, 48 SWA + 16 full — correct.
  - OLMoE: 16 layers, hidden 2048, 16 heads / 16 KV heads, 64 experts top-8, 4096 context, vocab 50304 — correct.
  - Granite 4.2-8b: 8.79B (= 8.8B) params, 40 layers, hidden 4096, 32 / 8 heads, head_dim 128, MLP 12800, RoPE θ 10,000,000, vocab 100352, 131072 context, BF16 17.58 GB, release Aug 25 2026, GFQA etc. — matches config and card.
  - Granite 4.0 hybrid: 40 layers (36 Mamba2 + 4 attention at indices 5/15/25/35), hidden 1536 (tiny) / 4096 (small), Mamba2 state 128, tied embeddings, 131072 context, vocab 100352 — correct.
  - Granite 3.3-8b: 40 layers, hidden 4096, 32 / 8 heads, MLP 12800, RoPE θ 10,000,000, vocab 49159, tied — correct.
  - Phi-4-mini-instruct and Phi-4-mini-reasoning: 32 layers, hidden 3072, 24 / 8 heads, head_dim 128, tied embeddings, partial rotary 0.75, LongRoPE, sliding_window 262144, vocab 200064 — correct.
  - phi-4: 40 layers, hidden 5120, 40 / 10 heads, head_dim 128, untied, RoPE θ 250000, 16384 context, vocab 100352 — correct.
  - Phi-3.5-mini: 32 layers, hidden 3072, 32 / 32 heads, head_dim 96, LongRoPE, vocab 32064 — correct (except the tied-embedding line listed below).
  - SmolLM3-3B: 36 layers, hidden 2048, 16 / 4 heads, NoPE on 9 layers (indices 3..35), 65536 context, vocab 128256 tied — correct.
  - SmolLM2-1.7B: 24 layers, hidden 2048, 32 / 32 heads, head_dim 64, 8192 context, vocab 49152 tied — correct.
- **Per-token KV formulas.** All 14 are correct and the dtype (bf16) is stated: Olmo 3 7B 524,288 B; Olmo 3 32B 262,144 B; OLMoE 131,072 B; Granite 4.2 / 3.3 163,840 B; Granite 4.0-h-tiny 8,192 B; Granite 4.0-h-small 16,384 B; Phi-4-mini / Phi-4-mini-reasoning 131,072 B; phi-4 204,800 B; Phi-3.5-mini 393,216 B; SmolLM3 73,728 B; SmolLM2 196,608 B.
- **Mamba2 state math (Granite hybrids).** h-tiny: 48 × 64 × 128 × 2 B = 786,432 B per layer, × 36 = 27 MiB, plus ~1 MiB conv → ≈ 0.03 GB — correct. h-small: 128 × 64 × 128 × 2 B = 2 MiB per layer, × 36 = 72 MiB = 0.075 GB — correct.
- **KV and VRAM rows.** Every row in every file is correct except the entries named below.
- **Output speed rows.** Every 4k/32k row follows the file's own `234–288 GB/s ÷ bytes_read` formula. The speed numbers are correct in all 14 files.
- **Prompt estimates.** All are labelled as estimates. All are consistent with F_eff ÷ (2 × active) at about 15–30 TFLOPS, except the h-tiny line noted below.
- **Benchmark cross-checks.**
  - Olmo-3-7B-Instruct: all listed values match the HF card (MATH 87.3, AIME 44.3/32.5, BBH 71.2, ZebraLogic 32.9, AGI Eval 64.4, HumanEvalPlus 77.2, MBPP+ 60.2, LCB v3 29.5, IFEval 85.6, IFBench 32.3, MMLU 69.1, AlpacaEval 2 LC 40.9, SimpleQA 79.3, LitQA2 38.2, BFCL 49.8, Safety 87.3; SimpleQA/LitQA2 are listed under Tool Use).
  - SmolLM3-3B: BFCL 92.3 (no thinking) / 88.8 (thinking) confirmed on the card; AIME 9.3 / 36.7, LCB v4 15.2 / 30.0, GPQA 35.7 / 41.7, IFEval 76.7 / 71.2, MixEval 26.9 / 30.8, Global MMLU 53.5 / 64.1 confirmed.
  - Phi-3.5-mini-instruct: MMLU 69, BBH 69, MMLU-Pro 47.4, GPQA 30.4, Arena Hard 37, GSM8K 86.2, MATH 48.5, HumanEval 62.8, MBPP 69.6, Multilingual MMLU 55.4, MGSM 47.9, RULER 84.1 (128K 63.6), RepoQA 77 all match the file's own card. (The Phi-4-mini card's comparison column shows different Phi-3.5-mini numbers, MMLU 65.5 / BBH 63.1 / Arena Hard 34.4, because Microsoft ran a different internal evaluation. That is not a fault in this file.)
  - Granite 4.2-8b: SWE 47.67, τ³ 58.06, AIME25 86.67, GPQA 64.14, MMLU-Pro 74.04, Arena-Hard-V2 65.19, IFBench 79.33, RULER 64K 80.99 / 128K 71.41, LCB v6 73.24 confirmed.
- **Unsloth requirements rows.** 3B 3.5/8, 7B 5/19, 8B 6/22, 14B 8.5/33, 32B 26/76 GB match the current table.
- **Honest caveats.** The items batch 4 marked "not verified" are marked as such in the files: Granite 4.2 Unsloth status, OLMoE and Phi-3.5-mini docs, the Olmo-3-32B Q8 size, and the llama.cpp SWA cache behaviour.
- **Folder consistency.** No contradiction with `_index.md`, `_progress.md`, `_batch-3-done.md` or `_audit-batch-3.md`: same machine (i5-6600K, 32 GB RAM), same 360 GB/s method, same runtime-overhead style. The two Granite hybrid files agree with each other except for the h-tiny prefill line listed below. `_batch-4-done.md` matches its 14 files.

## Faults by file

### 1. `allenai_Olmo-3-7B-Instruct.md` — PASS

- KV table (2.15 / 17.18 / 68.72 / 137.44 GB; windowed 2.15 / 5.90 / 18.79 / 35.97 GB) is correct.
- VRAM totals 7.4 / 22.4 / 11.2 GB are correct.
- Speed 35–44 / 11–13 / 23–28 / 10–12 tok/s and prompt 900–2,000 tok/s are correct.
- Benchmarks, sizes, Unsloth figures and licence rules check out.

**Missing:** nothing. **No correction pass.**

### 2. `allenai_Olmo-3-7B-Think.md` — PASS

- Same KV table and speed rows as the Instruct file, all correct.
- Architecture, context, vocab, licence and scores check out.

**Missing:** nothing. **No correction pass.**

### 3. `allenai_Olmo-3-32B-Think.md` — FAIL (minor)

- §5 table, line 73, 256k windowed column: **18.79 GB is wrong.** 48 SWA layers × 4096 window × 4,096 B/token/layer = 0.805 GB; 16 full layers at 256k = 17.18 GB; total = **17.98 GB**. The value 18.79 equals 17.18 + 1.61, which is the 7B model's SWA cache, not this model's 0.805 GB. The 128k row (9.40 = 8.59 + 0.81) uses the right value.
- §5 line 77: 32k full-cache total "**~28.6 GB**" sits below the file's own 0.8–1.2 GB overhead range: 19.5 + 8.59 = 28.09; +0.8–1.2 = **28.9–29.3 GB**. (4k ~21.5 GB and windowed ~23.5 GB are right.)
- Checked OK: per-token 262,144 B; KV 1.07 / 8.59 / 34.36 / 68.72 GB; windowed 1.07 / 2.95 / 9.40 GB; speed 11–14 / 8–10 / 10–13 tok/s; prompt 250–500 tok/s; QLoRA 32B 26 GB / LoRA 76 GB.

**Missing:** nothing.
**One fix needed:** change the 256k windowed entry to ~17.98 GB and the 32k total to ~28.9–29.3 GB.

### 4. `allenai_OLMoE-1B-7B-0125-Instruct.md` — FAIL (minor)

- §6 line 93: "Meets 50 tok/s at 4k: yes (estimate). **Does not meet it at 32k.**" contradicts the file's own 32k row, "**~40–55 tok/s**": the top of the range (55) is above 50. Say "meets 50 only at the top of the 32k range (and 32k is untrained)", or lower the 32k range.
- Checked OK: per-token 131,072 B; KV 0.537 / 4.29 / 17.18 / 34.36 GB; totals 5.4 / 9.1 / 22.2 GB; speed 4k 163–200 raw (practical 120–200), 32k 45–55, 128k 13–16 tok/s; the prompt estimate carries a MoE caveat; differences (Gemma Terms note in the post-training data, no tool training) are recorded.

**Missing:** nothing.
**One fix needed:** fix the "Does not meet it at 32k" sentence so it matches the 40–55 tok/s row.

### 5. `ibm-granite_granite-4.2-8b.md` — FAIL (minor)

- §11 line 150: "Sub-agents: good; **4.2 GB–class footprint** fits alongside sidecar at 4k". The footprint is Q4_K_M weights **5.35 GB**, and the file's own §5/§11 line 154 gives **~6.8 GB total VRAM at 4k**. "4.2 GB–class" is wrong; change to "~6.8 GB-class".
- Note (not a fault): §3 BFCL (v4) **52.39** matches the HF card, but IBM's HF blog and ibm.com list **50.29** for the 8B (52.41 is the 3B). The earlier chat report used 50.29. Add a one-line note so the reader sees both IBM figures.
- Checked OK: 8.8B dense; 40 layers, hidden 4096, 32 / 8 heads, MLP 12800; 131072 context; vocab 100352; Apache 2.0; release Aug 25 2026; BF16 17.6 GB; KV 163,840 B/token; KV 0.671 / 5.37 / 21.47 / 42.95 GB and q8 half values; totals 6.8 / 11.5 / 8.8 / 27.6 / 16.9 GB; speed 39–48 / 22–27 / 29–36 / 9–11 tok/s; prompt 800–1,900 tok/s; Unsloth 8B row 6 / 22 GB.

**Missing:** nothing.
**One fix needed:** change "4.2 GB–class" to "~6.8 GB-class" and add the 50.29 blog figure as a note.

### 6. `ibm-granite_granite-4.0-h-tiny.md` — FAIL (minor)

- §6 line 109: "Prefill: **active ~1.4B FLOPs** → estimate ~1,500–3,500 tok/s at short prompt". Two problems:
  - "1.4B FLOPs" is not a parameter count and does not match §2 ("7B total, 1B active").
  - The range is not shown and does not follow the `F_eff / (2 × active)` method the sibling `ibm-granite_granite-4.0-h-small.md` uses. h-small (9B active) gives 700–1,600 tok/s, which implies F_eff ≈ 12.6–28.8 TFLOPS. At 1B active the same method gives about **7,500–15,000 tok/s**; at a dense-equivalent 7B about 1,100–2,100 tok/s. State which basis is used and show the number.
- Checked OK: per-token 8,192 B; KV 0.0335 / 0.268 / 1.074 / 2.15 GB; Mamba state 786,432 B/layer × 36 = 27 MiB ≈ 0.03 GB; cache 0.064 / 0.30 / 1.10 / 2.18 GB; VRAM 5.0 / 5.2 / 6.0 / 7.1 GB; decode bytes 0.91 / 1.15 / 1.95 GB → 257–316 / 203–250 / 120–148 tok/s; practical ranges are labelled as lowered for MoE/Mamba overhead; benchmarks match the card; Unsloth 7B row 5 / 19 GB.

**Missing:** an F_eff value for prompt read.
**One fix needed:** replace "active ~1.4B FLOPs" with the real basis (1B active params) and state the F_eff used, using the same method as h-small.

### 7. `ibm-granite_granite-4.0-h-small.md` — PASS (one note)

- Note only, not a fault: §6 line 90, "0.28–0.35 × 19.5 GB ≈ 5.5–6.5 GB". 0.35 × 19.5 = 6.8 GB, so the range is **5.5–6.8 GB**. The 6.0 GB centre and all speed rows use 6.0 GB and are unaffected.
- Checked OK: per-token 16,384 B; KV 0.067 / 0.537 / 2.147 / 4.295 GB; Mamba state 2 MiB × 36 = 72 MiB = 0.075 GB; cache 0.142 / 0.61 / 2.22 / 4.37 GB; VRAM 20.6 / 21.1 / 22.7 / 24.9 GB; speed 38–47 / 35–44 / 28–35 tok/s; prompt 700–1,600 tok/s consistent with 9B active at ~13–29 TFLOPS; QLoRA 32B 26 GB / LoRA 76 GB.

**Missing:** nothing. **No correction pass** (the note is optional).

### 8. `ibm-granite_granite-3.3-8b-instruct.md` — PASS

- KV 163,840 B/token; rows 0.671 / 5.37 / 21.47 / 42.95 GB (q8 half values correct); totals 6.4 / 11.1 / 8.4 / 27.2 / 16.5 GB are correct.
- Speed 42–51 / 23–28 / 31–38 / 9–11 tok/s and prompt 800–1,900 tok/s are correct.
- Benchmarks, sizes, licence and Unsloth figures check out.

**Missing:** nothing. **No correction pass.**

### 9. `microsoft_Phi-4-mini-instruct.md` — FAIL

- Missing coding and tool-calling scores. §3 line 48 ("Card does not list HumanEval or any tool-calling benchmark (BFCL) score"), §8 line 114 ("no BFCL score on card"), §11 lines 143 and 147 ("no HumanEval on card", "no published BFCL score").
  - The HF README tables do not show these scores, so the first sentence is true. But Microsoft publishes for Phi-4-mini-instruct: **HumanEval (0-shot) 74.4, MBPP (3-shot) 65.3, BFCL 70.3** in its Function Calling and Code Generation tables (as shown on NVIDIA's build.nvidia.com model page for Phi-4-mini-instruct and on modelbeats). The earlier chat report used the same numbers. "No published BFCL score" is therefore wrong.
  - Add the three scores with a source, and say "not in the HF card tables" instead of "no published score".
- §5 line 76: "64k: ~11.9 GB → borderline; **with q8_0 KV ~8.8 GB** → fits." With q8_0 KV at 64k (131,072 B × 65,536 ÷ 2 = 4.29 GB): 2.49 + 4.29 + 0.7 = **7.5 GB**, not 8.8 GB. (The 128k q8 figure 11.8 GB is right.)
- Checked OK: per-token 131,072 B; KV 0.537 / 4.29 / 17.18 / 34.36 GB and q8 halves; totals 3.7 / 7.5 / 11.9 / 20.4 GB; speed 77–95 / 35–42 / 21–26 / 12–15 tok/s; prompt 1,800–3,800 tok/s; benchmarks MMLU 67.3, MMLU-Pro 52.8, BBH 70.4, ARC-C 83.7, GPQA 25.2, Arena Hard 32.8, GSM8K 88.6, MATH 64.0, Multilingual MMLU 49.3, MGSM 63.9, TruthfulQA 66.4, BoolQ 81.2 match the card; Unsloth 3B row 3.5 / 8 GB.

**Missing:** HumanEval 74.4, MBPP 65.3, BFCL 70.3 with their source.
**One fix needed:** add those scores (and their source) and correct 8.8 GB to 7.5 GB at 64k q8.

### 10. `microsoft_phi-4.md` — PASS

- KV 204,800 B/token; rows 0.839 / 1.68 / 3.36 / 6.71 / 26.84 / 53.69 GB (q8 half values correct); totals 10.5 / 11.4 / 13.1 / 11.4 / 16.4 GB are correct.
- Speed 24–30 / 22–27 / 19–24 tok/s and prompt 450–1,000 tok/s are correct.
- Benchmarks (MMLU 84.8, GPQA 56.1, MATH 80.4, MGSM 80.6, HumanEval 82.6, DROP 75.5, SimpleQA 3.0), architecture, licence, sizes and Unsloth 14B row 8.5 / 33 GB check out.

**Missing:** nothing. **No correction pass.**

### 11. `microsoft_Phi-3.5-mini-instruct.md` — FAIL

- §2 line 21 and §7 line 106: "**Tied embeddings**" is wrong. `config.json` has `"tie_word_embeddings": false`. Microsoft's Phi-4-mini-instruct card also lists "shared input and output embedding" as a new change vs Phi-3.5-mini. Change to "untied (separate input and output embeddings)" in both places.
- §2: "**sliding_window not set** (full attention)" is not accurate. The config has `"sliding_window": 262144`, which is larger than the 128K context, so attention is effectively full. Use the same wording as the `microsoft_Phi-4-mini-instruct.md` file ("sliding_window 262144 in config → effectively full attention").
- Note only: Microsoft says it does not officially support tool/function calls in Phi-3.5, so §8/§9 are right; the BFCL 66.1 in the Phi-4-mini card's comparison table is a comparison-column score, optional to mention.
- Checked OK: per-token 393,216 B; KV 1.61 / 12.88 / 51.5 / 103.0 GB, q8 and q4 columns; totals 4.8 / 16.0 / 9.7 / 6.5 / 54.8 / 29 / 16.0 GB; speed 59–72 / 15–19 / 27–33 / 15–19 tok/s; benchmarks match the file's own card; Unsloth 3B row 3.5 / 8 GB.

**Missing:** nothing.
**One fix needed:** change "tied" to "untied" in §2 and §7, and fix the sliding_window sentence.

### 12. `microsoft_Phi-4-mini-reasoning.md` — FAIL (minor)

- §5 line 66: "64k: ~11.9 GB → borderline (**q8_0 KV ~8.8 GB** fits)." Same slip as Phi-4-mini-instruct: with q8_0 KV at 64k (4.29 GB) the total is 2.49 + 4.29 + 0.7 = **7.5 GB**, not 8.8 GB.
- Checked OK: per-token 131,072 B; KV rows and q8 halves correct; totals 3.7 / 7.5 / 11.9 / 20.4 GB; speed 77–95 / 35–42 / 21–26 tok/s; the 4,000-token thinking chain at ~85 tok/s ≈ 47 s is right; AIME 57.5, MATH-500 94.6, GPQA Diamond 52.0 as the card; Unsloth 3B row 3.5 / 8 GB.

**Missing:** nothing.
**One fix needed:** change 8.8 GB to 7.5 GB.

### 13. `HuggingFaceTB_SmolLM3-3B.md` — FAIL (minor)

- §5 line 87: "64k: **~7.8 GB** → fits 12 GB." With the file's own numbers: 1.92 + 4.83 + 0.6 = **7.35 GB (~7.4)**, not 7.8 GB. The §6 64k row itself gives 1.92 + 4.83 = 6.75 GB read.
- Checked OK: per-token 73,728 B; KV 0.302 / 2.416 / 9.664 / 19.33 GB and q8 halves; totals 2.8 / 4.9 / 12.2 / 7.4 / 21.9 / 12.2 GB; speed 105–130 / 54–66 / 35–43 / 20–25 tok/s; prompt 2,200–4,500 tok/s; BFCL 92.3 / 88.8, AIME 9.3 / 36.7, LCB v4 15.2 / 30.0, GPQA 35.7 / 41.7, IFEval 76.7 / 71.2, MixEval 26.9 / 30.8, Global MMLU 53.5 / 64.1 confirmed; NoPE pattern correct; Unsloth 3B row 3.5 / 8 GB.

**Missing:** nothing.
**One fix needed:** change 7.8 GB to ~7.4 GB.

### 14. `HuggingFaceTB_SmolLM2-1.7B-Instruct.md` — FAIL (minor)

- §6 line 89: "Aspirational 200–300: **reachable only at very short context** with Q4_0/optimized builds (**top estimate 154 is below 200**)." The sentence contradicts itself: the estimate top is 154, so 200–300 is not reached. Rewrite as "not reached by this estimate (top 154 tok/s); only possible with a smaller quant or faster build".
- Checked OK: per-token 196,608 B; KV 0.805 / 1.61 / 6.44 / 25.77 / 51.54 GB and q8 halves; totals 2.4 / 3.2 / 8.0 / 53 GB; speed 125–154 / 88–108 / 31–38 tok/s; prompt 4,000–8,000 tok/s; benchmarks IFEval 56.7, MT-Bench 6.13, MMLU-Pro 19.3, BBH 32.2, GSM8K 48.2, BFCL 27% as the card; Unsloth rows.

**Missing:** nothing.
**One fix needed:** rewrite that verdict sentence so it does not contradict itself.

### `_batch-4-done.md` — PASS

- All 14 rows and fit notes match their files.
- The "Not verified" list matches the caveats in the files.
- No correction needed.

## Files that need a correction pass

1. `allenai_Olmo-3-32B-Think.md` — 256k windowed KV 17.98 GB (not 18.79); 32k full-cache total ~28.9–29.3 GB (not ~28.6).
2. `allenai_OLMoE-1B-7B-0125-Instruct.md` — "does not meet 50 tok/s at 32k" contradicts its own 40–55 tok/s row.
3. `ibm-granite_granite-4.2-8b.md` — "4.2 GB–class footprint" should be "~6.8 GB-class"; add the 50.29 BFCL figure from IBM's blog as a note.
4. `ibm-granite_granite-4.0-h-tiny.md` — prefill line "active ~1.4B FLOPs" is wrong in units and basis; state the F_eff used.
5. `microsoft_Phi-4-mini-instruct.md` — add HumanEval 74.4, MBPP 65.3, BFCL 70.3 with source; 64k q8 total is 7.5 GB (not 8.8).
6. `microsoft_Phi-3.5-mini-instruct.md` — embeddings are untied (`tie_word_embeddings: false`), not tied; fix the sliding_window sentence.
7. `microsoft_Phi-4-mini-reasoning.md` — 64k q8 total is 7.5 GB (not 8.8).
8. `HuggingFaceTB_SmolLM3-3B.md` — 64k total VRAM is ~7.4 GB (not 7.8).
9. `HuggingFaceTB_SmolLM2-1.7B-Instruct.md` — fix the self-contradictory "Aspirational 200–300" sentence.

Files that passed with no correction pass: `allenai_Olmo-3-7B-Instruct.md`, `allenai_Olmo-3-7B-Think.md`, `ibm-granite_granite-4.0-h-small.md` (one optional note), `ibm-granite_granite-3.3-8b-instruct.md`, `microsoft_phi-4.md`, and `_batch-4-done.md`.

No model file was changed during this audit.

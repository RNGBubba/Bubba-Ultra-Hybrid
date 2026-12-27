# Batch 4 re-audit (round 2) — BubbaAI

Date: December 17, 2026. Read-only audit. No GPU was used. No model was loaded.
This file is the only new file. No model file was changed.

Scope: the 9 files that failed `_audit-batch-4.md`:
`allenai_Olmo-3-32B-Think.md`, `allenai_OLMoE-1B-7B-0125-Instruct.md`, `ibm-granite_granite-4.2-8b.md`,
`ibm-granite_granite-4.0-h-tiny.md`, `microsoft_Phi-4-mini-instruct.md`, `microsoft_Phi-3.5-mini-instruct.md`,
`microsoft_Phi-4-mini-reasoning.md`, `HuggingFaceTB_SmolLM3-3B.md`, `HuggingFaceTB_SmolLM2-1.7B-Instruct.md`.

The 5 model files and `_batch-4-done.md` that passed round 1 were not in the correction scope.
I read `_batch-4-done.md` again to look for stale numbers from the old faults: none found. Its rows match the corrected files.

Method: each of the 9 files was read in full. Every edited sum and speed row was recalculated against the file's own formula:

- `KV bytes/token = tokens formula: 4 × layers × KV heads × head_dim` (bf16)
- `Total VRAM = Q4 weights + KV (+ fixed state) + runtime overhead`
- decode: `tok/s ≈ 234–288 GB/s ÷ bytes read per token` (eff 65–80 % of 360 GB/s)
- prompt: `tok/s ≈ F_eff ÷ (2 × active params)`

Verdict rule: **PASS** = every round-1 fault is fixed and no new fault was added by the edit.

## Verdict table

| # | File | Result | Note |
|---|---|---|---|
| 1 | `allenai_Olmo-3-32B-Think.md` | PASS | 256k windowed KV 17.98 GB; 32k total ~28.9–29.3 GB |
| 2 | `allenai_OLMoE-1B-7B-0125-Instruct.md` | PASS | 32k sentence now matches the 40–55 tok/s row |
| 3 | `ibm-granite_granite-4.2-8b.md` | PASS | "~6.8 GB-class" footprint; BFCL 50.29 note added |
| 4 | `ibm-granite_granite-4.0-h-tiny.md` | PASS | prefill now uses 1B active params with F_eff shown |
| 5 | `microsoft_Phi-4-mini-instruct.md` | PASS | HumanEval 74.4, MBPP 65.3, BFCL 70.3 added with sources; 64k q8 total 7.5 GB |
| 6 | `microsoft_Phi-3.5-mini-instruct.md` | PASS | untied embeddings; sliding_window wording fixed |
| 7 | `microsoft_Phi-4-mini-reasoning.md` | PASS | 64k q8 total 7.5 GB |
| 8 | `HuggingFaceTB_SmolLM3-3B.md` | PASS | 64k total ~7.4 GB |
| 9 | `HuggingFaceTB_SmolLM2-1.7B-Instruct.md` | PASS | "Aspirational 200–300" sentence no longer contradicts itself |

Score: 9 PASS, 0 FAIL.

## Fault-by-fault check

### 1. `allenai_Olmo-3-32B-Think.md` — PASS

| Round-1 fault | Status | Check |
|---|---|---|
| §5 256k windowed column 18.79 GB | Fixed | 48 SWA layers × 4096 tokens × 4096 B/token/layer = 0.805 GB; 16 full layers × 262,144 tokens × 4,096 B = 17.18 GB; total 17.98 GB. Table now 17.98. |
| §5 32k full-cache total ~28.6 GB | Fixed | 19.5 + 8.59 = 28.09 GB; + 0.8–1.2 GB runtime = 28.89–29.29 GB. File now says ~28.9–29.3 GB. Windowed 19.5 + 2.95 + 0.8–1.2 = 23.25–23.65 → ~23.5 GB ✓. 4k: 19.5 + 1.07 + ~0.9 = 21.5 ✓. |

Re-checked the rest: per token 262,144 B; KV 1.07 / 8.59 / 34.36 / 68.72 GB; windowed 1.07 / 2.95 / 9.40 / 17.98 GB (32k windowed = 2.147 + 0.805 = 2.95 ✓; 128k = 8.59 + 0.805 = 9.40 ✓). Speed rows: 20.57 → 11–14; 28.09 → 8–10; 22.45 → 10–13 ✓.
No new fault.

### 2. `allenai_OLMoE-1B-7B-0125-Instruct.md` — PASS

| Round-1 fault | Status | Check |
|---|---|---|
| §6 "Does not meet it at 32k" contradicted the 40–55 tok/s row | Fixed | Now: "At 32k: meets 50 only at the top of the ~40–55 tok/s estimate range, and 32k is untrained context. Aspirational 200–300: only the top of the raw estimate at 4k." Matches the rows. |

Re-checked: per token 131,072 B; KV 0.537 / 4.29 / 17.18 / 34.36 GB ✓. Totals 4.21 + KV + 0.7: 5.45 / 9.20 / 22.09 → file ~5.4 / ~9.1 / ~22.2 (uses 0.6–0.8 GB buffers) ✓. Speed: 4k 1.44 GB → 163–200; 32k 5.19 → 45–55 (row ~40–55); 128k 18.08 → 13–16 ✓.
No new fault.

### 3. `ibm-granite_granite-4.2-8b.md` — PASS

| Round-1 fault | Status | Check |
|---|---|---|
| §11 "4.2 GB–class footprint" | Fixed | Now "~6.8 GB-class footprint at 4k (Q4_K_M 5.35 GB + 0.67 GB KV + ~0.8 GB runtime)". 5.35 + 0.67 + 0.8 = 6.82 ✓. |
| §3 BFCL 50.29 (IBM blog) note missing | Fixed | §3 now has a BFCL note: card 52.39, IBM HF blog and model page 50.29 for the 8B (52.41 is the 3B); "treat BFCL as 50.29–52.39". §11 tool row cites both. IBM HF blog link is in §12. |

Re-checked: per token 163,840 B; KV 0.671 / 5.37 / 21.47 / 42.95 GB; q8 half values 0.336 / 2.69 / 10.74 / 21.47 ✓. Totals 5.35 + KV + 0.8: 6.8 / 11.5 / 8.8 (q8 at 32k) / 27.6 / 16.9 (q8 at 128k) ✓. Speed: 6.02 → 39–48; 10.72 → 22–27; 8.04 → 29–36; 26.82 → 9–11 ✓.
No new fault.

### 4. `ibm-granite_granite-4.0-h-tiny.md` — PASS

| Round-1 fault | Status | Check |
|---|---|---|
| §6 "active ~1.4B FLOPs → ~1,500–3,500 tok/s" had the wrong units and no F_eff | Fixed | §6 now says: basis is 1B active of 7B total (§2); method `tok/s ≈ F_eff / (2 × active_params)`, same as h-small. F_eff from h-small's 700–1,600 tok/s at 9B active: 700 × 2 × 9e9 = 12.6 TFLOPS to 1,600 × 2 × 9e9 = 28.8 TFLOPS. At 1B active: 12.6e12 / 2e9 = 6,300; 28.8e12 / 2e9 = 14,400 → ~6,300–14,400 tok/s. At 7B total: 12.6e12 / 14e9 = 900; 28.8e12 / 14e9 = 2,058 → ~900–2,100 tok/s. Both shown and correct. |

Note: the round-1 audit guessed ~7,500–15,000 tok/s from a 15–30 TFLOPS range. The file ties F_eff to h-small's own 700–1,600 tok/s (12.6–28.8 TFLOPS), so its range is a little lower. The arithmetic is right and the basis is stated. No fault.
Re-checked: per token 8,192 B; cache 0.064 / 0.30 / 1.10 / 2.18 GB; Mamba state 48 × 64 × 128 × 2 = 786,432 B per layer × 36 = 27 MiB ≈ 0.03 GB ✓. VRAM 5.0 / 5.2 / 6.0 / 7.1 GB ✓. Decode 0.91 → 257–316; 1.15 → 203–250; 1.95 → 120–148 ✓.
No new fault.

### 5. `microsoft_Phi-4-mini-instruct.md` — PASS

| Round-1 fault | Status | Check |
|---|---|---|
| Missing HumanEval/MBPP/BFCL; text said "no published BFCL score" | Fixed | §3 now has HumanEval (0-shot) 74.4, MBPP (3-shot) 65.3, BFCL 70.3, marked † "not in the HF card tables", with the Microsoft tables as source. §8 and §11 now say "published by Microsoft, not in the HF card tables" and cite §3. I opened the two cited sources: NVIDIA build.nvidia.com page and arXiv:2503.01743 (Table 7) both show BFCL 70.3, HumanEval 74.4, MBPP 65.3 for Phi-4-Mini (Phi-3.5-Mini column: 66.1 / 70.1 / 70.0). Correct. |
| §5 64k q8_0 total "~8.8 GB" | Fixed | 2.49 + 4.29 + 0.7 = 7.48 GB. File now says "2.49 + 4.29 + 0.7 = ~7.5 GB". |

Re-checked: per token 131,072 B; KV 0.537 / 4.29 / 17.18 / 34.36 GB ✓. Totals: 4k 3.73 (~3.7); 32k 7.48 (~7.5); 64k 11.78 (~11.9); 128k 20.37 (~20.4); q8 at 128k 11.78 (~11.8) ✓. Speed: 3.03 → 77–95; 6.78 → 35–42; 11.08 → 21–26; 19.67 → 12–15 ✓. Prompt 1,800–3,800 = 13.7–28.9 TFLOPS for 3.8B active ✓.
No new fault.

### 6. `microsoft_Phi-3.5-mini-instruct.md` — PASS

| Round-1 fault | Status | Check |
|---|---|---|
| §2/§7 "Tied embeddings" | Fixed | §2: "Untied embeddings (`tie_word_embeddings: false`; separate input and output embeddings)". §7: "untied (separate input and output embeddings)". Matches the config value found in round 1. |
| §2 "sliding_window not set (full attention)" | Fixed | Now: "`sliding_window: 262144` in config → larger than the 128K context, so effectively full attention on all 32 layers." Same wording style as Phi-4-mini-instruct. |

Re-checked: per token 393,216 B; KV 1.61 / 12.88 / 51.5 / 103.0 GB, q8 halves 0.81 / 6.44 / 25.8 / 51.5, q4 quarters 0.40 / 3.22 / 12.9 / 25.8 ✓. Speed: 4.00 → 59–72; 15.27 → 15–19; 8.83 → 27–33; 15.27 → 15–19 ✓.
Note (not a fault, no verdict change): four totals in §5 are 0.1–0.2 GB above the file's own 0.7 GB overhead: 4k ~4.8 (2.39 + 1.61 + 0.7 = 4.70), 32k q8 ~9.7 (9.53), 32k q4 ~6.5 (6.31), 128k ~54.8 (54.59). They were present in round 1, the round-1 audit accepted them, and this edit did not touch them. They are conservative, marked "~", and do not change any "fits / does not fit" result.

### 7. `microsoft_Phi-4-mini-reasoning.md` — PASS

| Round-1 fault | Status | Check |
|---|---|---|
| §5 64k q8_0 total "~8.8 GB" | Fixed | Now "(q8_0 KV 2.49 + 4.29 + 0.7 = ~7.5 GB → fits)". 7.48 ✓. |

Re-checked: per token 131,072 B; KV rows and q8 halves ✓. Totals: 4k 3.73 (~3.7); 32k 7.48 (~7.5); 64k 11.78 (~11.9); 128k 20.37 (~20.4); q8 at 128k 11.78 (~11.8) ✓. Speed: 3.03 → 77–95; 6.78 → 35–42; 11.08 → 21–26 ✓. 4,000-token thinking chain at ~85 tok/s ≈ 47 s ✓.
No new fault.

### 8. `HuggingFaceTB_SmolLM3-3B.md` — PASS

| Round-1 fault | Status | Check |
|---|---|---|
| §5 64k total "~7.8 GB" | Fixed | Now "~7.4 GB (1.92 + 4.83 + 0.6 = 7.35 GB)". Correct. |

Re-checked: per token 73,728 B; KV 0.302 / 2.416 / 9.664 / 19.33 GB; q8 halves ✓. Totals 1.92 + KV + 0.6: 2.82 / 4.94 / 7.35 (64k) / 12.18 / 7.35 (128k q8) / 21.85 / 12.18 (256k q8) → file ~2.8 / ~4.9 / ~7.4 / ~12.2 / ~7.4 / ~21.9 / ~12.2 ✓. Speed: 2.22 → 105–130; 4.34 → 54–66; 6.75 → 35–43; 11.58 → 20–25 ✓. Prompt 2,200–4,500 = 13.6–27.7 TFLOPS for 3.08B ✓.
No new fault.

### 9. `HuggingFaceTB_SmolLM2-1.7B-Instruct.md` — PASS

| Round-1 fault | Status | Check |
|---|---|---|
| §6 "Aspirational 200–300: reachable only at very short context ... (top estimate 154 is below 200)" | Fixed | Now: "Aspirational 200–300: not reached by this estimate (top 154 tok/s at 4k); only possible with a smaller quant or faster build." No contradiction with the 125–154 row. |

Re-checked: per token 196,608 B; KV 0.805 / 1.61 / 6.44 / 25.77 / 51.54 GB; q8 halves ✓. Totals 1.06 + KV + 0.5: 2.37 (~2.4) / 3.17 (~3.2) / 8.00 (~8.0) / 53.1 (~53) ✓. Speed: 1.87 → 125–154; 2.67 → 88–108; 7.50 → 31–38 ✓. Prompt 4,000–8,000 = 13.7–27.4 TFLOPS for 1.71B ✓.
No new fault.

## Not in scope

- Round-1 PASS files (not corrected, not re-reviewed): `allenai_Olmo-3-7B-Instruct.md`, `allenai_Olmo-3-7B-Think.md`, `ibm-granite_granite-4.0-h-small.md`, `ibm-granite_granite-3.3-8b-instruct.md`, `microsoft_phi-4.md`, `_batch-4-done.md`.
- The optional round-1 note in `ibm-granite_granite-4.0-h-small.md` (§6 "0.28–0.35 × 19.5 ≈ 5.5–6.5 GB" should be 5.5–6.8 GB) is still there. It is harmless: the file uses 6.0 GB as the centre and the speed rows do not change.
- `_batch-4-done.md` has no stale numbers from the old faults and matches the 14 corrected and uncorrected files.

## Faults that remain or were introduced

None. All 9 round-1 faults are fixed. No edit added a new numeric or text fault.

**Final verdict: Batch 4 is clean. All 9 corrected files PASS. No file still needs work.**

# Audit — BaseResearch batch 5, round 2 (after the correction pass)

Audit date: December 17, 2026.

Scope: the 8 batch-5 model files that failed round 1 (`_audit-batch-5.md`), plus `_batch-5-done.md`.

Method: read-only. I re-read `_audit-batch-5.md`, the edited sections of the 8 files, and `_batch-5-done.md`. I re-did every edited sum and speed row against the files' own formulas, searched the files for leftover round-1 values, and checked the duplicate notes in `_batch-5-done.md` against the folder and against `_index.md` / `_progress.md`. No GPU was used, no model was loaded, and no file was changed. Only this new file was added.

## Verdict summary

| # | File | Round 1 fault | Verdict | Still needs work? |
|---|---|---|---|---|
| 1 | `openbmb_MiniCPM5-15B-A2.5B.md` | 4k decode range mixed two bases | **PASS** | No |
| 2 | `ornith-ai_Ornith-1.5-9B.md` | 1M KV row wrong | **PASS** | No |
| 3 | `CohereLabs_North-Mini-Code-1.0.md` | decode rows left out sliding KV | **PASS** | No |
| 4 | `internlm_internlm3-8b-instruct.md` | 4k decode low end wrong | **PASS** | No |
| 5 | `Qwen_Qwen3.5-9B.md` | headline speed, IQ4_XS, 128k Q8 bytes, stray §7 text, QLoRA conflict | **PASS** | No |
| 6 | `google_gemma-4-12B-it.md` | unified totals, headline speed, MTP size | **PASS** | No |
| 7 | `LiquidAI_LFM2.5-8B-A1B.md` | headline speed and 128k total wrong | **PASS** | No |
| 8 | `ServiceNow-AI_Apriel-1.6-15b-Thinker.md` | headline speed wrong | **PASS** | No |
| — | `_batch-5-done.md` | false "no other files edited" claim; duplicates not marked | **PASS** | No |

FAIL (minor) means: all required sections are present and the main conclusions hold, but one number or one required item needs a small fix.

## Round-1 faults: confirmation and re-check

### 1. `openbmb_MiniCPM5-15B-A2.5B.md` — fixed

- Quick verdict: now "Estimate ~143–176 tok/s decode with KV read" ✓
- §6: active weight bytes 2.5B × 0.608 = 1.52 GB; at 4k add 0.12 GB KV → 1.64 GB; 360 × 0.65 / 1.64 = 143; 360 × 0.80 / 1.64 = 176 → **~143–176 tok/s with KV read**, with "(ignoring KV read: 154–190)" shown in brackets ✓ One basis is stated.
- §11: "Estimate 143–176 tok/s decode with KV read" ✓ Matches the quick verdict and §6.
- Checked unchanged and correct: 128k total 5.28 GB → 44–55 tok/s (234 ÷ 5.28 = 44.3; 288 ÷ 5.28 = 54.5); 128k Q8 3.40 GB → 69–85; 256k 9.04 GB → 26–32; 256k Q8 5.28 GB → 44–55; prompt 2 × 2.5B = 5.0 GFLOP → 2,040–3,570, estimate ~2,000–3,500; VRAM 9.94 / 10.76 / 13.58 / 17.34 GB; BF16 30.01 GB, Q4_K_M 9.12 GB.

### 2. `ornith-ai_Ornith-1.5-9B.md` — fixed

- §5 table, 1M row: now "1M (YaRN ×4; 1,048,576 tokens) | **34.36 GB (32 GiB)** | **17.18 GB**". Check: 1,048,576 × 32,768 B = 34,359,738,368 B = 34.36 GB; half = 17.18 GB ✓
- No old values (33.55 / 16.78) remain in the file ✓
- Checked unchanged and correct: KV 32,768 B/token; 4k 0.134, 32k 1.074, 128k 4.295, 256k 8.590 GB; GDN state 48 MiB; VRAM 6.66 / 7.60 / 10.83 / 15.12 GB (Q8 KV 256k 10.83); decode 40–50 / 23.2–28.6 / 16.3–20.0, Q8 29.5–36.3; prompt 528–924; BF16 19.3 GB, Q4_K_M 5.78 GB.

### 3. `CohereLabs_North-Mini-Code-1.0.md` — fixed

- §6 now adds the read from §5: "the fixed sliding-window KV 0.281 GiB = **0.302 GB** at every context ≥4k, plus the full-attention KV (0.109 GB at 4k; 0.872 GB at 32k)" ✓
- Decode rows:
  - Short context, Q4_K_M: 1.845 + 0.302 = 2.147 GB → 109–134 tok/s (360 × 0.65 / 2.147 = 109.0; 360 × 0.80 / 2.147 = 134.1) ✓
  - 4k, Q4_K_M: 1.845 + 0.411 = 2.256 GB → **104–128 tok/s** (103.7–127.7) ✓
  - 32k, Q4_K_M: 1.845 + 1.174 = 3.019 GB → **78–95 tok/s** (77.5–95.4) ✓
  - 4k, UD-Q2_K_XL: 10.48 × 0.0984 = 1.031 + 0.411 = 1.442 GB → **162–200 tok/s** (162.3–199.7) ✓
- No old decode numbers (120–147, 86–106, 205–253) remain in the file ✓
- Checked unchanged and correct: KV 26,624 B/token + 0.281 GiB sliding; §5 rows 0.411 / 1.174 / 3.792 / 7.281 GB; VRAM 18.64 / 19.35 GiB at Q4; UD-Q2_K_XL 10.94 GiB at 4k, 11.65 at 32k; prompt 1,700–2,975; BF16 60.97 GB → 30.48B; partial-offload caveat still stated.

### 4. `internlm_internlm3-8b-instruct.md` — fixed

- Quick verdict: "About **42–52 tok/s** decode at 4k (**Estimate**)" ✓
- §6, 4k row: bytes 5.359 + 0.201 = 5.560 GB; 234 ÷ 5.560 = 42.1; 288 ÷ 5.560 = 51.8 → "**42–52 tok/s**" ✓
- 32k row unchanged: 6.969 GB → 33.6–41.3 → 34–41 ✓
- Checked unchanged and correct: KV 49,152 B/token; 4k 0.201 GB, 32k 1.61 GB, 128k N/A (6.44 if forced), 256k N/A (12.9 if forced); VRAM 6.3 / 7.7 GB; prompt 579–1,015 (shown as ~580–1,000); BF16 17.61 GB → 8.80B; Q4_K_M 5.36 GB; Apache-2.0 verified.

### 5. `Qwen_Qwen3.5-9B.md` — fixed

- Quick verdict: now "Estimate **40–50 tok/s** decode at 4k on Q4_K_M, so it just misses the 50 tok/s floor; smaller quants reach or approach it (IQ4_XS 44–54, Q3_K_M 48–60)" ✓ matches §6.
- §6 IQ4_XS: "5.17 GB + 0.13 GB KV = 5.30 GB → 234 ÷ 5.30 = 44.2; 288 ÷ 5.30 = 54.3 → **44–54 tok/s**" ✓
- §6 128k with Q8 KV: "5.68 + 2.15 = **7.83 GB** → 234 ÷ 7.83 = 29.9; 288 ÷ 7.83 = 36.8 → **30–37 tok/s**" ✓
- §7: the leftover instruction-style paragraph is gone; the table now holds only report rows (weights, experts, layers, attention, KV layout, tokenizer, embeddings, context extension, architecture, full retraining) ✓
- §10: QLoRA conflict is now recorded. The file cites `_progress.md` (batch 1): Unsloth says QLoRA is not recommended for Qwen3.5, a third-party blog claims 12 GB works; the batch-5 ~7–9 GB figure is an estimate and does not override Unsloth; "treat QLoRA training of Qwen3.5-9B on 12 GB as unverified". This matches `_progress.md` and `_batch-5-done.md` ✓
- Checked unchanged and correct: 4k bytes 5.81 GB → 40.3–49.6 → 40–50; Q3_K_M 48–60; KV 32,768 B/token; GDN state ~51 MiB; 256k 8.00 GiB (8.59 GB), 15.12 GB total does not fit, 10.83 GB with Q8 KV; BF16 19.32 GB → 9.65B; Q4_K_M 5.68 GB.

### 6. `google_gemma-4-12B-it.md` — fixed

- Quick verdict: now "Estimate **31–38 tok/s** decode at Q4_K_M" ✓ matches §6 (234 ÷ 7.52 = 31.1; 288 ÷ 7.52 = 38.3).
- §5 VRAM table: 128k row now says "Fits tight (**9.33 GB** if unified K/V)" and 256k row says "**fits tight (10.40 GB)** with FP16 KV if unified K/V". Check: 7.12 + 1.41 + 0.8 = 9.33 GB; 7.12 + 2.48 + 0.8 = 10.40 GB ✓ The 256k fit statement now agrees with the arithmetic and with batch 2's `google_gemma-4-12B.md` (10.1 GB with 0.5 GB overhead).
- MTP: now 400M parameters everywhere (quick text, §2, §4, §6, §8); the "328M-class" figure is gone. Q8_0 MTP file 0.47 GB / 465 MB ✓
- Checked unchanged and correct: KV table 0.40 / 0.87 / 2.48 / 4.63 GB upper bound (unified 0.37 / 0.60 / 1.41 / 2.48); totals 8.32 / 8.79 / 10.40 / 12.55 / 10.24 (Q8) GB; decode 31.1–38.3, IQ4_XS 34.5–42.5, 32k 29–36, 128k 24–30 (unified 27–34); prompt 427–747; BF16 23.92 GB → 11.95B; Q4_K_M 7.12 GB; Apache-2.0.

### 7. `LiquidAI_LFM2.5-8B-A1B.md` — fixed

- Quick verdict: now "~**7.57 GB** total at 128k; **6.01 GB** at 4k, **6.36 GB** at 32k" ✓ matches §5 (6.01 / 6.36 / 7.57 GB).
- Quick verdict and §6: now "estimate **145–210 tok/s** decode at 4k (low confidence, expert-routing math)" ✓ §6: 360 × 0.45 = 162 GB/s; 162 ÷ 1.12 = 145; 234 ÷ 1.12 = 209 → ~145–210 ✓
- §11 Sub-agents row: "Very fast (est. 145–210 tok/s)" ✓ No old values (150–220, 6.7–7.9 GB) remain in the file ✓
- Checked unchanged and correct: 32k bytes 1.47 GB → 110–159; 128k bytes 2.68 GB → 60–87; Q8_0 11.42 GB over 11 GB usable, Q6_K 9.37 GB fits; BF16 16.94 GB → 8.47B; Q4_K_M 5.16 GB; LFM Open License v1.0 terms.

### 8. `ServiceNow-AI_Apriel-1.6-15b-Thinker.md` — fixed

- Quick verdict: now "Estimate **24–30 tok/s** decode at 4k, Q4_K_M, with KV read (below the 50 tok/s floor)" ✓
- §6: 234 ÷ 9.60 = 24.4; 288 ÷ 9.60 = 30.0 → **~24–30 tok/s at 4k**, with "(Ignoring KV read: 26.6–32.8 tok/s.)" in brackets ✓ §11 verdict also says "est. 24–30 tok/s" ✓
- Checked unchanged and correct: 32k F16 KV bytes 15.23 GB → 15–19; Q8 12.0 GB → 19.5–24.0; prompt 340–595 (shown as ~340–600); KV 196,608 B/token; VRAM 10.40 / 11.27 (+mmproj) / 16.03 / 12.81 / 11.20 GB; BF16 29.73 GB → ~15B; Q4_K_M 8.79 GB; mmproj 0.87 GB; MIT.

## `_batch-5-done.md` — fixed (PASS)

- **Table rows:** the two overlapping files are now marked in the table itself: `Qwen_Qwen3.5-9B.md` row says "**duplicate path — replaced batch 1's report (see note below)**"; `google_gemma-4-12B-it.md` row says "**duplicate of batch 2's google_gemma-4-12B.md (same weights, see note below)**" ✓
- **Count line:** "Two of the 20 overlap earlier batches: `Qwen_Qwen3.5-9B.md` replaced batch 1's file at the same path, and `google_gemma-4-12B-it.md` covers the same weights as batch 2's `google_gemma-4-12B.md`" ✓
- **"Duplicate files and overwrite (correction pass)" section** covers both cases:
  - `Qwen_Qwen3.5-9B.md`: says batch 1 wrote that path first, batch 5 overwrote it, the batch-1 text is gone from disk, and the file now records the QLoRA conflict from `_progress.md` and marks 12 GB QLoRA fit as unverified. This matches `_index.md`, `_progress.md` and the live file ✓
  - `google_gemma-4-12B-it.md`: says it covers the same weights as batch 2's `google_gemma-4-12B.md`, both files are kept for now, one report per model should be settled later, and the corrected numbers agree with batch 2 (unified K/V totals 9.33 GB at 128k, 10.40 GB at 256k, 256k fits tight at FP16 with unified K/V) ✓ matches both files.
- **Last bullet:** now says "No existing repo code, vault notes, `_index.md` or `_progress.md` were edited. One earlier chat's file was overwritten at a shared path (`Qwen_Qwen3.5-9B.md`, batch 1) — recorded in the duplicate note above." The false "other chats' files were not edited" claim is gone ✓
- **Table numbers vs files:** the 20 rows match the corrected files, including the 8 corrected values: Ornith est 40–50 tok/s; InternLM3 est 42–52 tok/s; Qwen3.5-9B est 40–50 tok/s (44–54 IQ4_XS); Gemma 4 12B it 256k fits tight with unified K/V (~10.40 GB), est 31–38 tok/s; LFM 7.57 GB at 128k, est 145–210 tok/s; Apriel est 24–30 tok/s ✓
- Note only: the count line "Model files in this batch: 20 (12 requested families ...)" is the same wording as round 1; the two duplicate files are now clearly marked, so the count is not misleading.

## Result

All 8 corrected model files pass, and `_batch-5-done.md` passes. No remaining fault and no file still needs work.

**Batch 5 is clean.**

No file was changed during this audit.

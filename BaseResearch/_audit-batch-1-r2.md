# Audit — BaseResearch batch 1, round 2 (Qwen family, after the correction pass)

Audit date: December 17, 2026.

Scope: the 10 batch-1 model files that failed round 1 (`_audit-batch-1.md`), plus `_index.md` and `_progress.md`. `Qwen_Qwen3.5-9B.md` is not audited here: batch 5 overwrote that path, and the live file was audited in `_audit-batch-5.md`.

Method: read-only. I re-read `_audit-batch-1.md`, the edited sections of the 10 files, and both `_index.md` and `_progress.md`. I re-did every edited sum and speed row against the files' own formula, checked the other sections for leftover old numbers, and checked the 9B row and status notes against the live `Qwen_Qwen3.5-9B.md` (batch 5 file) and the folder contents. No GPU was used, no model was loaded, and no file was changed. Only this new file was added.

## Verdict summary

| # | File | Round 1 fault | Verdict | Still needs work? |
|---|---|---|---|---|
| 1 | `Qwen_Qwen3.5-4B.md` | §5 4k and 32k totals high | **PASS** | No |
| 2 | `Qwen_Qwen3.5-2B.md` | §5 4k, 32k, 128k totals high | **PASS** | No |
| 3 | `Qwen_Qwen3.5-0.8B.md` | §5 4k, 32k, 128k totals high | **PASS** | No |
| 4 | `Qwen_Qwen3.5-27B.md` | §5 128k total high; §9 q8 256k high | **PASS** | No |
| 5 | `Qwen_Qwen3-4B.md` | §6/§9 32k estimate above formula | **PASS** | No |
| 6 | `Qwen_Qwen3-30B-A3B-Instruct-2507.md` | §6 missing decode formula | **PASS** | No |
| 7 | `Qwen_Qwen3-Coder-30B-A3B-Instruct.md` | §6 missing decode formula | **PASS** | No |
| 8 | `Qwen_Qwen3-Next-80B-A3B-Instruct.md` | §6 missing decode formula | **PASS** | No |
| 9 | `Qwen_Qwen3.5-35B-A3B.md` | §6 missing decode formula | **PASS** | No |
| 10 | `Qwen_Qwen2.5-Coder-7B-Instruct.md` | 128k q8 total 9.4 GB; two speed tops above ceiling | **PASS** | No |
| — | `_index.md` | 9B row and first short-answer bullet stale | **PASS** | No |
| — | `_progress.md` | status stale; 9B overwrite not recorded | **PASS** | No |

FAIL (minor) means: all required sections are present and the main conclusions hold, but one number or one required item needs a small fix. Notes below are optional and are not faults.

## Round-1 faults: confirmation and re-check

### 1. `Qwen_Qwen3.5-4B.md` — fixed

- §5 4k row: now **3.7 GB**. 2.74 + 0.13 GiB (0.134 GB) + 0.05 GiB (0.053 GB) + 0.80 = 3.73 GB ✓
- §5 32k row: now **4.7 GB**. 2.74 + 1.07 + 0.05 + 0.80 = 4.66 GB ✓
- Checked unchanged and correct: KV 32,768 B/token; GDN state 53 MB; 256k fp16 12.2 GB (12.18) and 256k q8 7.9 GB (7.88); §6 4k bytes 2.92 GB → 80–99 tok/s (234 ÷ 2.92 = 80.1, 288 ÷ 2.92 = 98.6); 32k bytes 3.86 GB → 61–75 (60.6–74.6), range shown as 60–75 with measured 68.1 inside; third-party 4k values 77.1 / 84.1 / 95.0 labelled, 95 × 2.92 = 277 GB/s under the 360 GB/s ceiling; §11 Sub-agents 77–95 and 60–75 matches §6.

### 2. `Qwen_Qwen3.5-2B.md` — fixed

- §5 4k row: now **2.2 GB**. 1.28 + 0.047 GiB + 0.02 GiB + 0.80 = 2.15 GB ✓
- §5 32k row: now **2.5 GB**. 1.28 + 0.40 + 0.02 + 0.80 = 2.50 GB ✓
- §5 128k row: now **3.7 GB**. 1.28 + 1.61 + 0.02 + 0.80 = 3.71 GB ✓
- Checked unchanged and correct: KV 12,288 B/token; 256k 5.3 GB (5.32); §6 4k bytes 1.35 GB → 173–213 tok/s (173.3–213.3), estimated range 120–200 labelled; 32k bytes 1.70 GB → 137–169 (137.6–169.4), estimated range 100–170 labelled; §11 Sub-agents 120–200 matches §6.

### 3. `Qwen_Qwen3.5-0.8B.md` — fixed

- §5 4k row: now **1.4 GB**. 0.533 + 0.050 + 0.021 + 0.80 = 1.40 GB ✓
- §5 32k row: now **1.8 GB**. 0.533 + 0.403 + 0.021 + 0.80 = 1.76 GB ✓
- §5 128k row: now **3.0 GB**. 0.533 + 1.61 + 0.021 + 0.80 = 2.96 GB ✓
- Checked unchanged and correct: KV 12,288 B/token; 256k 4.6 GB (4.57); §6 4k bytes 0.60 GB → 387–477 tok/s (387.4–476.8 with 0.604 GB), estimated range 200–350 labelled; 32k bytes 0.96 GB → 245–301 (244.7–301.3), estimated range 150–260 labelled; §11 Sub-agents 200–350 matches §6.

### 4. `Qwen_Qwen3.5-27B.md` — fixed

- §5 128k row: now **26.2 GB**. 16.7 + 8.59 + 0.15 + 0.80 = 26.24 GB ✓
- §9: q8 256k total is now **about 26.2 GB** ✓ (same formula: q8 halves 16 GiB to 8 GiB = 8.59 GB).
- Checked unchanged and correct: KV 65,536 B/token; GDN state 157 MB; 4k 18.0 GB (17.92, rounding accepted in round 1); 32k 19.8 GB (19.80); 256k fp16 34.9 GB (34.83); §6 full-VRAM ceiling 234–288 ÷ 16.7 = 14–17 tok/s (14.0–17.2), labelled hypothetical; offload 3–8 / 3–7 labelled estimate; §11 Sidecar fit "26–35 GB total" matches 26.2 (q8) and 34.9 (fp16).

### 5. `Qwen_Qwen3-4B.md` — fixed

- §6 32k: now "**Estimate 32-39 tok/s at 32k**" (234 ÷ 7.33 = 31.9, 288 ÷ 7.33 = 39.3), with attention cost noted as pulling it lower ✓
- §9: "**estimate 32-39**" ✓ (top of 39 × 7.33 = 286 GB/s, under the 360 GB/s ceiling).
- Checked unchanged and correct: KV 147,456 B/token; VRAM 3.9 / 8.1 / 5.7 / 22.6 / 13.0 / 13.0 GB; §6 4k bytes 3.10 GB → 76–93 tok/s; measured 91.0 and 98.1 labelled, 98.1 × 3.10 = 304 GB/s; observed range 85–98; q8 32k bytes 4.92 GB → 48–59 (47.6–58.5); §11 Sub-agents 85–98 matches §6.

### 6. `Qwen_Qwen3-30B-A3B-Instruct-2507.md` — fixed

- §6 now has the formula line `tok/s = (360 x efficiency) / bytes_read_per_token`, the active bytes (3.3B × 4.9 bits / 8 ≈ 2.0 GB), and the full-VRAM ceiling 234–288 ÷ 2.0 = **117–144 tok/s**, marked hypothetical ✓
- The offloaded estimates (10–22 at 4k, 8–18 at 32k) are labelled as estimates and sit below the ceiling ✓
- Checked unchanged and correct: KV 98,304 B/token; VRAM 19.8 / 22.6 / 32.3 / 45.2 / 32.3 GB; reference measurements labelled "not directly comparable"; §11 Sub-agents 10–22 matches §6.

### 7. `Qwen_Qwen3-Coder-30B-A3B-Instruct.md` — fixed

- §6 now has the same formula line, active bytes ≈ 2.0 GB, and ceiling **117–144 tok/s**, marked hypothetical ✓
- Estimates 10–22 / 8–18 labelled and below the ceiling ✓
- Checked unchanged and correct: KV 98,304 B/token; VRAM 19.8 / 22.6 / 32.3 / 45.2 / 32.3 GB; Unsloth "18 GB unified memory, 6+ tok/s" reference labelled; third-party QLoRA ~19.8 GB labelled as an estimate; §11 Sub-agents 10–22 matches §6.

### 8. `Qwen_Qwen3-Next-80B-A3B-Instruct.md` — fixed

- §6 now has the formula line, active bytes (3B × 4.9 / 8 ≈ 1.8 GB), and ceiling 234–288 ÷ 1.8 = **130–160 tok/s**, marked hypothetical ✓
- Rough estimate 2–6 / 1–5 labelled "very low confidence" and below the ceiling ✓
- Checked unchanged and correct: KV 24,576 B/token; GDN state ~80 MB; VRAM 49.5 / 50.2 / 52.6 / 55.8 GB; §11 Sub-agents 2–6 matches §6.

### 9. `Qwen_Qwen3.5-35B-A3B.md` — fixed

- §6 now has the formula line, active bytes (3B × 4.9 / 8 ≈ 1.8 GB), and ceiling **130–160 tok/s**, marked hypothetical ✓
- Estimate 8–18 / 7–16 labelled and below the ceiling ✓
- Checked unchanged and correct: KV 20,480 B/token; GDN state ~67 MB; VRAM 23.0 / 23.6 / 25.6 / 28.3 GB (23.0, 23.54, 25.55, 28.24); reference measurement (Q2, faster CPU) labelled "not directly comparable"; §11 Sub-agents 8–18 matches §6.
- Wording note only (optional): §6 "His RAM bandwidth is not recorded. assume 20-30 GB/s" — "assume" should start with a capital letter.

### 10. `Qwen_Qwen2.5-Coder-7B-Instruct.md` — fixed

- 128k q8 total: now **~9.2 GB** in §5 ("yes with q8 KV (~9.2 GB)"), §6 ("total about 9.2 GB") and §11 ("fits at about 9.2 GB"). Check: 4.68 + 3.76 + 0.80 = 9.24 GB ✓
- §6 4k observed range: now **65-72** ("72 is the 360 GB/s ceiling: 360 / 4.92"); 69.3 measured ✓ inside; 72 × 4.92 = 354 GB/s, under 360 (73 is the exact ceiling) ✓
- §6 32k: now "**estimate 36-46 tok/s at 32k**" (234 ÷ 6.56 = 35.7, 288 ÷ 6.56 = 43.9; 46 × 6.56 = 302 GB/s, under the 360 GB/s ceiling) ✓
- Checked unchanged and correct: KV 57,344 B/token; VRAM 5.7 / 7.4 / 13.0 / 13.0 GB; 4k bytes 4.92 GB → 48–59; 128k q8 25–35 still inside the ceiling; §10 QLoRA 5 GB / bf16 LoRA 19 GB; §11 numbers match §6.

## `_index.md` and `_progress.md`

### `_index.md` — fixed (PASS)

- **9B row:** now reads "n/a - file replaced by batch 5; batch-1 report (8.8/10) is gone". This matches the live batch-5 `Qwen_Qwen3.5-9B.md` (9.65B dense, no /10 fit score). ✓
- **Note under the table:** states that `Qwen_Qwen3.5-9B.md` was overwritten by batch 5 and that rows 2–14 are the batch-1 reports ✓
- **First short-answer bullet:** now says the live 9B file "estimates 40-50 tok/s at 4k on Q4_K_M and just misses the 50 tok/s floor; it cites no third-party 3060 measurement", with hybrid GDN attention, thinking/non-thinking, tool calling, vision and MTP, fp16 KV 8 GiB at 256k does not fit, q8_0 KV fits at about 10.8 GB. Live file check: "Estimate 40–50 tok/s at 4k", 8.00 GiB (8.59 GB) fp16 KV at 256k, 15.12 GB total "does not fit", 10.83 GB with Q8 KV "fits tight"; MTP, vision (mmproj), thinking and tool calling are all listed. ✓
- **Other bullets:** 4B bf16 LoRA ~10 GB and 2B ~5 GB; Qwen3-4B bf16 LoRA ~8 GB and QLoRA ~3.5 GB, 32k native, no vision; the "not 50+ tok/s and not 12 GB" and "do not pick" lists all match the files ✓
- **Rows 2–14:** repo ids, params and fit scores (8.5, 7.0, 5.2, 6.0, 4.2, 6.3, 7.4, 7.1, 6.5, 6.4, 3.0, 5.9, 6.8) match the files ✓
- **Other batches text:** says batches 2–5 are done, 65 non-Qwen files, 79 model files in total (14 Qwen + 65 non-Qwen), the Gemma 4 12B duplicate pair, and that a merged index is still owed. Folder check: 14 `Qwen_*.md` files, 79 model files in total, and `_batch-2-done.md` to `_batch-5-done.md` all exist ✓ Not indexing the non-Qwen files is accepted here, as instructed (the merged index is a later step).

### `_progress.md` — fixed (PASS)

- **Header:** "Updated: 2026-12-17 (batch 1 / Qwen family; correction pass after `_audit-batch-1.md`)" ✓
- **9B overwrite recorded:** item 1 says the path was overwritten by batch 5 and the batch-1 report and its 8.8/10 score are gone; the top block says "14 Qwen model reports. 13 of them remain on disk" ✓ (14 Qwen files are on disk, and the 9B path holds batch 5's report).
- **Overwrite note:** gives the live 9B figures (estimate 40–50 tok/s at 4k on Q4_K_M, just misses the 50 tok/s floor, no /10 score, no third-party 3060 measurement) and notes the Gemma 4 12B duplicate pair. All match the live files ✓
- **Other batches:** batches 2–5 are done with 65 non-Qwen files and 79 model files in total; "What remains" says the merged index is still owed and that non-Qwen families were not verified by batch 1 ✓
- **Checked OK:** the two source corrections listed in "What was verified" match the files (Qwen2.5-Coder blog `qwen.ai/blog?id=qwen2.5-coder`; Qwen3.5-4B includes the measured 84.1 tok/s at 4k and 68.1 at 32k) ✓ The "Known gaps" items still match the file text (no coding/vision scores on 0.8B/2B, no 1M claim on 0.8B/2B, partial non-thinking coverage on Qwen3-14B, QLoRA conflict, YaRN/GGUF conflict, 35B-A3B vision table partly copied, third-party values labelled) ✓

## Notes (optional, not faults)

- `Qwen_Qwen3-4B.md` §9: "Practical max is about 64k with q8 KV (total about 8 GB, estimate)" is conservative. The file's own numbers allow about 110k with q8 KV (96k = 2.50 + 7.25 + 0.80 = 10.55 GB). The sentence is unchanged from round 1 and was not faulted there, so it is not counted as a fault now. The 64k arithmetic itself is right (8.13 GB).
- `Qwen_Qwen3-4B.md` §6: "Measured 91-98 sits at/above the 80% line" is slightly generous for 91 tok/s (91 × 3.10 = 282 GB/s = 78 %). Unchanged from round 1; the third-party values are labelled and stay under the 360 GB/s ceiling.
- `Qwen_Qwen3.5-35B-A3B.md` §6: lowercase "assume" after a full stop (see fault 9 entry above).
- Leftover old numbers: a search of the 10 files for the round-1 wrong values (3.9 GB, 4.9 GB, 2.4 GB, 2.7 GB, 1.6 GB, 1.9 GB, 3.3 GB, 26.4, 26.7, 35-50, 65-75, 40-55, 9.4 GB) found only valid matches: `Qwen_Qwen3-4B.md` 4k total 3.9 GB (correct: 2.50 + 0.60 + 0.80), `Qwen_Qwen3.5-27B.md` 34.9 GB rows, and `Qwen_Qwen3.5-35B-A3B.md` BF16 "69.4 GB". No stale value remains.

## Result

All 10 corrected model files pass, and `_index.md` and `_progress.md` pass. No remaining fault and no file still needs work.

**Batch 1 is clean.**

No file was changed during this audit.

# Audit — BaseResearch batch 1 (Qwen family)

Audit date: December 17, 2026.

Scope: the 13 Qwen model files of batch 1 plus `_index.md` and `_progress.md`.
`Qwen_Qwen3.5-9B.md` is not audited here: batch 5 overwrote that path, and its copy was audited in `_audit-batch-5.md`.

Method: read-only. I read all 15 files. I re-did every KV cache, GDN state and VRAM sum, re-ran the 360 GB/s speed math against every output row, checked prompt-read figures against the method shown, checked every required field, and checked `_index.md` and `_progress.md` against the files present in the folder. I also checked the Unsloth Qwen3.5 LoRA table, the Unsloth requirements table, and the Qwen3.5-0.8B/2B/4B/27B/35B-A3B model cards against the files.
No GPU was used, no model was loaded, and no repo or model file was changed. Only this new file was added.

## Verdict summary

| # | File | Verdict | Faults |
|---|---|---|---|
| 1 | `Qwen_Qwen3.5-4B.md` | **FAIL (minor)** | §5 VRAM totals at 4k and 32k are high |
| 2 | `Qwen_Qwen3.5-2B.md` | **FAIL (minor)** | §5 VRAM totals at 4k, 32k and 128k are high |
| 3 | `Qwen_Qwen3.5-0.8B.md` | **FAIL (minor)** | §5 VRAM totals at 4k, 32k and 128k are high |
| 4 | `Qwen_Qwen3.5-35B-A3B.md` | **FAIL (minor)** | §6 does not show the decode formula |
| 5 | `Qwen_Qwen3.5-27B.md` | **FAIL (minor)** | §5 128k total high; §9 q8 256k total high |
| 6 | `Qwen_Qwen3-14B.md` | **PASS** | none |
| 7 | `Qwen_Qwen3-8B.md` | **PASS** | none |
| 8 | `Qwen_Qwen3-4B.md` | **FAIL (minor)** | §6 and §9 32k estimate is above the file's own formula |
| 9 | `Qwen_Qwen3-30B-A3B-Instruct-2507.md` | **FAIL (minor)** | §6 does not show the decode formula |
| 10 | `Qwen_Qwen3-Coder-30B-A3B-Instruct.md` | **FAIL (minor)** | §6 does not show the decode formula |
| 11 | `Qwen_Qwen3-Next-80B-A3B-Instruct.md` | **FAIL (minor)** | §6 does not show the decode formula |
| 12 | `Qwen_Qwen2.5-Coder-14B-Instruct.md` | **PASS** | none |
| 13 | `Qwen_Qwen2.5-Coder-7B-Instruct.md` | **FAIL (minor)** | 128k q8 total 9.4 GB (should be 9.2 GB); two speed range tops are above the card ceiling |
| — | `_index.md` | **FAIL (minor)** | 9B row and short answer describe the overwritten batch-1 report; 65 non-Qwen files not indexed |
| — | `_progress.md` | **FAIL (minor)** | status is stale (other batches are done; 9B overwrite not recorded) |

FAIL (minor) means: all required sections are present and the main conclusions hold, but one number or one required item needs a small fix.

## What I re-checked and found correct

- **Required fields.** All 13 files have: identity and licence with rename/redistribute rules, parameters total/active, architecture, context, vocab/tokenizer, benchmark tables with sources, bf16 and Q4 sizes, KV formula and dtype with 4k/32k/128k/256k rows, total VRAM at 4k and 32k (most also 128k/256k), speed section, edit list, what it already has, limits, fine-tune on the 12 GB card, the six Bubba skills plus sidecar and editability, fit score, and a source list.
- **Licences.** All 13 files are Apache-2.0 and state the rename/redistribute rules (keep licence and notices, state changes, no trademark grant). Qwen2.5-Coder-3B is the only Qwen Research licence model; the 7B and 14B files correctly record Apache-2.0.
- **Qwen3.5 card facts (checked online).** 0.8B/2B: 24 layers, hidden 1024/2048, intermediate 3584/6144, GDN 16 value + 16 QK heads, 8 Q + 2 KV heads with head_dim 256, 262,144 native context, non-thinking default. 4B: 32 layers, hidden 2560, intermediate 9216, GDN 32 value + 16 QK heads, 16 Q + 4 KV heads, 262,144 native plus 1,010,000 YaRN, thinking default. 27B: 64 layers, hidden 5120, intermediate 17,408, GDN 48 value + 16 QK heads, 24 Q + 4 KV heads, 1M extension. 35B-A3B: 256 experts, 8 routed + 1 shared, expert intermediate 512, GDN 32 value + 16 QK heads, 16 Q + 2 KV heads, 1M extension. Release dates: 0.8B/2B/4B on 2026-03-02 and 27B/35B-A3B on 2026-02-24 — all match the files.
- **Unsloth numbers (checked online).** Qwen3.5 bf16 LoRA: 0.8B 3 GB, 2B 5 GB, 4B 10 GB, 27B 56 GB, 35B-A3B 74 GB; QLoRA is "not recommended" for Qwen3.5. General table: 3B 3.5/8, 7B 5/19, 8B 6/22, 14B 8.5/33, 27B 22/64, 32B 26/76. All files match these.
- **BF16 sizes.** 2 × parameter count matches every file (for example 14.77B → 29.55 GB, 30.53B → 61.08 GB, 81.32B → 162.67 GB).
- **KV bytes per token (all 13 correct).**

| File | Bytes/token | Check |
|---|---|---|
| Qwen3.5-4B | 32,768 | 2 × 8 × 4 × 256 × 2 |
| Qwen3.5-2B | 12,288 | 2 × 6 × 2 × 256 × 2 |
| Qwen3.5-0.8B | 12,288 | same layout as 2B |
| Qwen3.5-27B | 65,536 | 2 × 16 × 4 × 256 × 2 |
| Qwen3.5-35B-A3B | 20,480 | 2 × 10 × 2 × 256 × 2 |
| Qwen3-14B | 163,840 | 2 × 40 × 8 × 128 × 2 |
| Qwen3-8B | 147,456 | 2 × 36 × 8 × 128 × 2 |
| Qwen3-4B | 147,456 | 2 × 36 × 8 × 128 × 2 |
| Qwen3-30B-A3B-2507 | 98,304 | 2 × 48 × 4 × 128 × 2 |
| Qwen3-Coder-30B-A3B | 98,304 | same layout as 2507 |
| Qwen3-Next-80B | 24,576 | 2 × 12 × 2 × 256 × 2 |
| Qwen2.5-Coder-14B | 196,608 | 2 × 48 × 8 × 128 × 2 |
| Qwen2.5-Coder-7B | 57,344 | 2 × 28 × 4 × 128 × 2 |

- **KV cache tables.** Every 4k/32k/128k/256k row in all 13 files is correct (GiB values and the q8/q4 halves).
- **GDN fixed state.** 4B 24 × 32 × 128 × 128 × 4 = 50.3 MB; 2B/0.8B 18 × 16 × 128 × 128 × 4 = 18.9 MB; 27B 48 × 48 × 128 × 128 × 4 = 151 MB; 35B-A3B 30 × 32 × 128 × 128 × 4 = 62.9 MB; Next 36 × 32 × 128 × 128 × 4 = 75.5 MB. All correct.
- **VRAM totals.** All rows are correct in Qwen3-14B, Qwen3-8B, Qwen3-4B, Qwen3-30B-A3B-2507, Qwen3-Coder-30B-A3B, Qwen3-Next-80B, Qwen2.5-Coder-14B, Qwen3.5-35B-A3B, and Qwen2.5-Coder-7B (except the 128k q8 note). The high rows are listed below.
- **Speed math.** Every row follows `234–288 GB/s ÷ bytes read` where the model fits in VRAM. Measured third-party values are labelled, and the ones I checked sit below the 360 GB/s card ceiling: Qwen3-14B 31.2, Qwen3-8B 55–62, Qwen3-4B 91–98, Qwen2.5-Coder-14B 35.8, Qwen2.5-Coder-7B 69.3, Qwen3.5-4B 77–95. Qwen3-4B (98 × 3.10 = 304 GB/s), Qwen2.5-Coder-14B (35.8 × 9.80 = 351 GB/s) and Qwen2.5-Coder-7B (69.3 × 4.92 = 341 GB/s) are correctly noted as high-efficiency results.
- **Fit scores.** All 13 fit scores match the `_index.md` rows (8.5, 7.0, 5.2, 6.0, 4.2, 6.3, 7.4, 7.1, 6.5, 6.4,3.0, 5.9, 6.8).

## Faults by file

### 1. `Qwen_Qwen3.5-4B.md` — FAIL (minor)

- §5 VRAM table, 4k row: **3.9 GB is high.** Weights 2.74 + KV 0.13 GiB (0.14 GB) + GDN state 0.05 + runtime 0.80 = **3.73 GB (~3.7)**.
- §5 VRAM table, 32k row: **4.9 GB is high.** 2.74 + 1.07 + 0.05 + 0.80 = **4.66 GB (~4.7)**.
- Checked OK: 256k fp16 12.2 GB (2.74 + 8.59 + 0.05 + 0.80 = 12.18) and 256k q8 7.9 GB (7.88); §6 4k 2.92 GB → 80–99 tok/s and 32k 3.86 GB → 61–75 tok/s; measured 77–95 tok/s at 4k is labelled third-party.

**One fix needed:** change the 4k total to ~3.7 GB and the 32k total to ~4.7 GB.

### 2. `Qwen_Qwen3.5-2B.md` — FAIL (minor)

- §5 VRAM table, 4k row: **2.4 GB is high.** 1.28 + 0.05 + 0.02 + 0.80 = **2.15 GB (~2.2)**.
- §5 VRAM table, 32k row: **2.7 GB is high.** 1.28 + 0.40 + 0.02 + 0.80 = **2.50 GB (~2.5)**.
- §5 VRAM table, 128k row: **4.1 GB is high.** 1.28 + 1.61 + 0.02 + 0.80 = **3.71 GB (~3.7)**.
- Checked OK: 256k 5.3 GB (1.28 + 3.22 + 0.02 + 0.80 = 5.32); §6 4k 1.35 GB → 173–213 tok/s and 32k 1.70 GB → 137–169 tok/s; Fit 7.0/10 matches the index.

**One fix needed:** change the 4k total to ~2.2 GB, the 32k total to ~2.5 GB and the 128k total to ~3.7 GB.

### 3. `Qwen_Qwen3.5-0.8B.md` — FAIL (minor)

- §5 VRAM table, 4k row: **1.6 GB is high.** 0.53 + 0.05 + 0.02 + 0.80 = **1.40 GB (~1.4)**.
- §5 VRAM table, 32k row: **1.9 GB is high.** 0.53 + 0.40 + 0.02 + 0.80 = **1.75 GB (~1.8)**.
- §5 VRAM table, 128k row: **3.3 GB is high.** 0.53 + 1.61 + 0.02 + 0.80 = **2.96 GB (~3.0)**.
- Checked OK: 256k 4.6 GB (0.53 + 3.22 + 0.02 + 0.80 = 4.57); §6 4k 0.60 GB → 387–477 tok/s and 32k 0.96 GB → 245–301 tok/s; Fit 5.2/10 matches the index.

**One fix needed:** change the 4k total to ~1.4 GB, the 32k total to ~1.8 GB and the 128k total to ~3.0 GB.

### 4. `Qwen_Qwen3.5-35B-A3B.md` — FAIL (minor)

- §6: the decode formula is not shown. The section states the bandwidth (360 GB/s, 234–288 GB/s at 65–80 %) and the active bytes (about 1.8 GB/token), then gives "8–18 tok/s decode at 4k, 7–16 tok/s at 32k" as an estimate with no formula or calculation. The required field "bandwidth formula shown" is missing, as in the other four MoE files below.
- Checked OK: KV 20,480 B/token; GDN state 62.9 MB; VRAM 23.0 / 23.6 / 25.6 / 28.3 GB all match (for example 22.0 + 0.67 + 0.07 + 0.80 = 23.54 at 32k); active bytes 3B × 4.9 bits / 8 = 1.84 GB; Fit 6.0/10 matches the index.

**One fix needed:** in §6, add the formula line (`tok/s = (360 × efficiency) / bytes_read_per_token`, 234–288 GB/s) and show the full-VRAM ceiling (234–288 ÷ active bytes = 130–160 tok/s, hypothetical because the model does not fit). Then state the offload estimate below that ceiling as an estimate.

### 5. `Qwen_Qwen3.5-27B.md` — FAIL (minor)

- §5 VRAM table, 128k row: **26.4 GB is high.** 16.7 + 8.59 + 0.15 + 0.80 = **26.24 GB (~26.2)**. (The 4k row 18.0 and the 256k row 34.9 are 0.06–0.08 GB above 17.92 and 34.84; that is rounding and needs no change.)
- §9: "q8 KV reduces KV to 8 GiB, total about **26.7 GB**". With the same formula: 16.7 + 8.59 + 0.15 + 0.80 = **26.2 GB**. The 26.7 figure does not match §5 or the formula. (128k fp16 also has an 8 GiB KV cache and the file's §5 row is 26.4/26.2.)
- Checked OK: KV 65,536 B/token; KV table 0.25 / 2.0 / 8.0 / 16.0 GiB; GDN state 151 MB + 6 MB = 157 MB; 32k 19.8 GB (19.80); §6 full-VRAM ceiling 234–288 ÷ 16.7 = 14–17 tok/s; Fit 4.2/10 and QLoRA 56 GB match the index and Unsloth.

**One fix needed:** change the §5 128k total to ~26.2 GB and the §9 q8 256k total from 26.7 GB to ~26.2 GB.

### 6. `Qwen_Qwen3-14B.md` — PASS

- KV 163,840 B/token; KV table 0.625 / 5.00 / 20.0 / 40.0 GiB; VRAM 10.5 / 15.2 / 12.5 / 11.1 / 15.2 / 20.5 GB all match the formula (for example 4k 9.0 + 0.67 + 0.80 = 10.47; 32k q8 9.0 + 2.68 + 0.80 = 12.48).
- Speed: 4k bytes 9.67 GB → 24–30 tok/s (measured 31.2 is slightly above the 80 % line); 32k fp16 14.37 GB → 16–20 tok/s; the offload and q8/q4 ranges are labelled estimates. Prompt: measured 972.6 / 678.2 tok/s and estimates labelled.
- Benchmarks: official table plus third-party AA/benchmarklist values labelled; non-thinking rows separated.
- §10 Unsloth 8.5 GB QLoRA / 33 GB LoRA matches the requirements table. Fit 6.3/10 matches the index.

**Missing:** nothing. No fix needed.

### 7. `Qwen_Qwen3-8B.md` — PASS

- KV 147,456 B/token; table 0.5625 / 4.50 / 18.0 / 36.0 GiB; VRAM 6.4 / 10.7 / 8.3 / 15.5 / 15.5 GB all match (4k 5.03 + 0.60 + 0.80 = 6.43; 32k 5.03 + 4.83 + 0.80 = 10.66).
- Speed: 4k 5.63 GB → 42–51 tok/s; 32k 9.86 GB → 24–29 tok/s. Third-party ranges 49–62 at 4k (62 × 5.63 = 349 GB/s) and 28–35 at 32k (35 × 9.86 = 345 GB/s) stay under the 360 GB/s ceiling.
- §10 Unsloth 6 GB QLoRA / 22 GB LoRA matches. Fit 7.4/10 matches the index.

**Missing:** nothing. No fix needed.

### 8. `Qwen_Qwen3-4B.md` — FAIL (minor)

- §6: "Estimate **35–50 tok/s at 32k** (uncertain; KV reads dominate)". The file's own formula gives 234–288 ÷ 7.33 = **32–39 tok/s**, and the sentence just before says attention "adds work", which can only lower the number. The top of 50 also needs 50 × 7.33 = 366 GB/s, more than the card's 360 GB/s. §9 repeats the same "estimate 35–50".
- Checked OK: KV 147,456 B/token; table matches; VRAM 3.9 / 8.1 / 5.7 / 22.6 / 13.0 / 13.0 GB all match (4k 2.50 + 0.60 + 0.80 = 3.90); 4k 3.10 GB → 76–93 tok/s and measured 91/98 sit at/below the ceiling (98 × 3.10 = 304 GB/s); q8 32k 4.92 GB → 48–59 tok/s; §10 8 GB bf16 LoRA / 3.5 GB QLoRA matches Unsloth; Fit 7.1/10 matches the index.

**One fix needed:** in §6 and §9, keep the 32k estimate inside the computed range (for example 32–39, or lower for attention cost). Do not go above 49 tok/s (360 ÷ 7.33).

### 9. `Qwen_Qwen3-30B-A3B-Instruct-2507.md` — FAIL (minor)

- §6: the decode formula is not shown. The section lists 360 GB/s / 234–288 GB/s and active bytes ≈ 2.0 GB, then gives "10–22 tok/s decode at 4k, 8–18 at 32k" as a rough estimate with no formula line or calculation. Prompt ranges (60–200 at 4k, 40–140 at 32k) are also rough estimates with no method shown.
- Checked OK: KV 98,304 B/token; table 0.375 / 3.0 / 12.0 / 24.0 GiB; VRAM 19.8 / 22.6 / 32.3 / 45.2 / 32.3 GB all match (4k 18.6 + 0.40 + 0.80 = 19.80); active 3.3B × 4.9 / 8 = 2.0 GB; §10 Unsloth 30 GB QLoRA (2507) and 76 GB LoRA row are labelled; Fit 6.5/10 matches the index.

**One fix needed:** in §6, add the formula line (`tok/s = (360 × efficiency) / bytes_read_per_token`, 234–288 GB/s) and the full-VRAM ceiling (234–288 ÷ 2.0 GB = 117–144 tok/s, hypothetical because 18.6 GB does not fit), then keep the offload estimate below it and label it as an estimate.

### 10. `Qwen_Qwen3-Coder-30B-A3B-Instruct.md` — FAIL (minor)

- §6: same gap as the 2507 file. No decode formula is shown and the 10–22 / 8–18 tok/s figures are a rough judgement (active bytes 2.0 GB are stated).
- Checked OK: KV 98,304 B/token; table matches; VRAM 19.8 / 22.6 / 32.3 / 45.2 / 32.3 GB all match; §10 third-party QLoRA ~19.8 GB is labelled as a third-party estimate, not an Unsloth minimum; Fit 6.4/10 matches the index.

**One fix needed:** in §6, add the formula line and the full-VRAM ceiling (117–144 tok/s from 2.0 GB active bytes), then label the offload estimate as an estimate below it.

### 11. `Qwen_Qwen3-Next-80B-A3B-Instruct.md` — FAIL (minor)

- §6: no decode formula is shown. The 2–6 tok/s (4k) and 1–5 tok/s (32k) estimates are labelled "very low confidence", but the bandwidth formula and calculation are not written (active bytes ≈ 1.8 GB are stated).
- Checked OK: KV 24,576 B/token; table 0.094 / 0.75 / 3.0 / 6.0 GiB; GDN state 75.5 MB + 4.5 MB ≈ 80 MB; VRAM 49.5 / 50.2 / 52.6 / 55.8 GB all match (4k 48.5 + 0.10 + 0.08 + 0.80 = 49.48); UD-Q2_K_XL 30.1 + ~3 GB KV + overhead = 32–35 GB; Fit 3.0/10 matches the index.

**One fix needed:** in §6, add the formula line and the full-VRAM ceiling (234–288 ÷ 1.8 GB = 130–160 tok/s, hypothetical), then keep the offload estimate as a labelled estimate.

### 12. `Qwen_Qwen2.5-Coder-14B-Instruct.md` — PASS

- KV 196,608 B/token; table 0.75 / 6.0 / 24.0 / 48.0 GiB; VRAM 10.6 / 16.2 / 13.0 / 11.4 / 16.2 / 61+ GB all match (4k 8.99 + 0.81 + 0.80 = 10.60; 32k 8.99 + 6.44 + 0.80 = 16.23; 32k q4 8.99 + 1.61 + 0.80 = 11.40).
- Speed: 4k 9.80 GB → 24–29 tok/s; measured 35.8 is correctly marked as near 97 % of 360 GB/s; observed range 30–36 stays under the ceiling (36 × 9.80 = 353 GB/s); 32k estimates and prompt estimates are labelled.
- The YaRN/GGUF context conflict is flagged in §2, §7 and §9 as required. §10 Unsloth 8.5 GB QLoRA / 33 GB LoRA matches. Fit 5.9/10 matches the index.

**Missing:** nothing. No fix needed.

### 13. `Qwen_Qwen2.5-Coder-7B-Instruct.md` — FAIL (minor)

- 128k q8 total: §5 table note ("yes with q8 KV (~9.4 GB)"), §6 ("128k with q8 KV (total about 9.4 GB)") and §11 ("128k q8 KV fits at about 9.4 GB") all say **~9.4 GB**. With the file's numbers: 4.68 + 3.76 (half of the 7.52 GB fp16 KV) + 0.80 = **9.24 GB (~9.2)**.
- §6, 4k: "Use **65–75 tok/s** at 4k as the observed range". The only measurement is 69.3 tok/s. The top of 75 would need 75 × 4.92 = 369 GB/s, above the 360 GB/s card ceiling. A top of 73 is the ceiling (360 ÷ 4.92).
- §6, 32k: "estimate **40–55 tok/s** at 32k". The file's own formula gives 36–44 tok/s (234–288 ÷ 6.56), and the text itself says attention cost lowers it. The top of 55 needs 55 × 6.56 = 361 GB/s, above the card ceiling. (With the observed 95 % efficiency, 342 ÷ 6.56 ≈ 52 tok/s is the most that can be claimed.)
- Checked OK: KV 57,344 B/token; table 0.219 / 1.75 / 7.0 / 14.0 GiB; VRAM 5.7 / 7.4 / 13.0 GB and 256k q8 13.0 GB all match (4k 4.68 + 0.23 + 0.80 = 5.71; 32k 4.68 + 1.88 + 0.80 = 7.36); 4k 4.92 GB → 48–59 tok/s; 128k q8 estimate 25–35 is inside the ceiling; §10 Unsloth 5 GB QLoRA / 19 GB LoRA matches; Fit 6.8/10 matches the index.

**One fix needed:** change the three "~9.4 GB" 128k q8 totals to "~9.2 GB", change the 4k observed range to 65–72 (or quote only 69.3), and lower the 32k estimate to stay under the ceiling (for example 36–46, at most about 50).

## `_index.md` and `_progress.md`

### `_index.md` — FAIL (minor)

Checked against the files:

- **Rows 2–14 (repo id, params, fit score):** all match the 13 files. For example Qwen3.5-4B 4.66B dense, 8.5/10; Qwen3.5-35B-A3B 35.95B / ~3B, 6.0/10; Qwen3-Next 81.32B / 3B, 3.0/10. No fault here.
- **Row 1, `Qwen_Qwen3.5-9B.md` (8.8/10):** the file at that path is now batch 5's report (see `_batch-5-done.md`). The batch-1 report is gone, so the 8.8/10 score cannot be checked, and the current file has no /10 fit score. The row should say the file was replaced by batch 5.
- **"Batch 1 short answer", first bullet:** "Best overall ... Qwen3.5-9B. It reaches about 50 tok/s at short context in third-party 3060 tests ...". The current batch-5 file gives **estimate 40–50 tok/s at 4k on Q4_K_M** and "just misses the 50 tok/s floor"; it cites no third-party 3060 measurement. This statement is stale. The rest of the bullet (8 GiB fp16 KV at 256k, q8 ~10.8 GB) matches the current file (10.83 GB).
- **Other bullets:** "Qwen3.5-4B (bf16 LoRA about 10 GB)", "Qwen3.5-2B (about 5 GB)", "Qwen3-4B ... 8 GB and QLoRA 3.5 GB", "not 50+ tok/s and not 12 GB: 35B-A3B, Coder-30B, 30B-2507", "Do not pick: 27B, Next-80B" all match the files.
- **Overwrite not mentioned:** the index does not record that `Qwen_Qwen3.5-9B.md` was overwritten by batch 5.

**Missing from the index (65 non-Qwen model files, no rows):**

- Batch 2 — 16 files: 6 Gemma (`google_gemma-4-E4B-it`, `google_gemma-4-12B`, `google_gemma-4-26B-A4B-it`, `google_gemma-4-31B-it`, `google_gemma-3-12b-it`, `google_gemma-3-4b-it`); 7 Mistral (`mistralai_Ministral-3-8B-Instruct-2512`, `Ministral-3-14B-Reasoning-2512`, `Magistral-Small-2509`, `Mistral-Small-3.2-24B-Instruct-2506`, `Mistral-Nemo-Instruct-2407`, `Mistral-7B-Instruct-v0.3`, `Devstral-Small-2507`); 3 DeepSeek (`deepseek-ai_DeepSeek-R1-Distill-Qwen-14B`, `DeepSeek-R1-Distill-Llama-8B`, `DeepSeek-V3.2`).
- Batch 3 — 16 files: 5 Llama (`meta-llama_Llama-3.1-8B-Instruct`, `Llama-3.2-3B-Instruct`, `Llama-3.3-70B-Instruct`, `Llama-4-Scout-17B-16E-Instruct`, `Llama-4-Maverick-17B-128E-Instruct`); 3 GLM (`zai-org_GLM-4-9B-0414`, `GLM-4.5-Air`, `GLM-4.7-Flash`); 3 Kimi (`moonshotai_Kimi-K2.5`, `Kimi-K2.6`, `Kimi-Linear-48B-A3B-Instruct`); 2 MiniMax (`MiniMaxAI_MiniMax-M2.1`, `MiniMax-M3.1-Flash`); 2 gpt-oss (`openai_gpt-oss-20b`, `gpt-oss-120b`); 1 Seed (`ByteDance-Seed_Seed-OSS-36B-Instruct`).
- Batch 4 — 14 files: 4 OLMo (`allenai_Olmo-3-7B-Instruct`, `Olmo-3-7B-Think`, `Olmo-3-32B-Think`, `OLMoE-1B-7B-0125-Instruct`); 4 Granite (`ibm-granite_granite-4.2-8b`, `granite-4.0-h-tiny`, `granite-4.0-h-small`, `granite-3.3-8b-instruct`); 4 Phi (`microsoft_Phi-4-mini-instruct`, `microsoft_phi-4`, `Phi-3.5-mini-instruct`, `Phi-4-mini-reasoning`); 2 SmolLM (`HuggingFaceTB_SmolLM3-3B`, `SmolLM2-1.7B-Instruct`).
- Batch 5 — 19 non-Qwen files (the 20th is the `Qwen_Qwen3.5-9B.md` path): 3 Nemotron (`nvidia_NVIDIA-Nemotron-Nano-9B-v2`, `NVIDIA-Nemotron-3-Nano-4B-BF16`, `NVIDIA-Nemotron-3-Nano-30B-A3B-BF16`); 2 MiniCPM (`openbmb_MiniCPM5-15B-A2.5B`, `MiniCPM4-8B`); 3 Cohere (`CohereLabs_c4ai-command-r7b-12-2024`, `command-a-plus-05-2026-bf16`, `North-Mini-Code-1.0`); 2 Falcon (`tiiuae_Falcon-H1-7B-Instruct`, `Falcon-H1R-7B`); `ornith-ai_Ornith-1.5-9B`; `tencent_Hy-MT3-7B`; `internlm_internlm3-8b-instruct`; `01-ai_Yi-1.5-9B-Chat`; `baichuan-inc_Baichuan2-7B-Chat`; `stabilityai_stablelm-2-12b-chat`; `LiquidAI_LFM2.5-8B-A1B`; `ServiceNow-AI_Apriel-1.6-15b-Thinker`; `google_gemma-4-12B-it` (duplicate weights of batch 2's `google_gemma-4-12B.md`).

Total in folder: 79 model files = 14 Qwen files + 65 non-Qwen files. The index only covers the Qwen files, as its text says. It gives no count or file list for the other batches and no note that only Qwen models have /10 fit scores.

**One fix needed:** change the `Qwen_Qwen3.5-9B.md` row (remove or mark the 8.8/10 score as from the old batch-1 report, state that batch 5 replaced the file) and fix the first "Batch 1 short answer" bullet to match the current 9B file (estimate 40–50 tok/s at 4k). Add one line in "Other batches" with the count (65 files in batches 2–5) and the `_batch-*-done.md` notes for reference.

### `_progress.md` — FAIL (minor)

- **Status is stale.** The header says "Updated: 2026-12-17 (batch 1 / Qwen family)" and "Other batches present in the same folder" says "Other chats are writing ... more files may arrive after this batch-1 note". In the folder, batches 2, 3, 4 and 5 are finished: `_batch-2-done.md`, `_batch-3-done.md`, `_batch-4-done.md` and `_batch-5-done.md` exist, and there are 65 non-Qwen model files (79 model files in total).
- **9B overwrite not recorded.** "Covered 14 Qwen models with full reports" and item 1 `Qwen/Qwen3.5-9B` describe a batch-1 report that is no longer on disk (batch 5 replaced `Qwen_Qwen3.5-9B.md`; see `_batch-5-done.md`). 13 of the 14 batch-1 reports are still on disk.
- **"What remains" is out of date:** the merged `_index.md` entry says "once every parallel batch is finished"; every other batch now has a done note, so the merge is due. Its reasons for not merging (no fit scores from other batches, mixed structures) still stand.
- **Checked OK:** the two source corrections listed in "What was verified" match the files (Qwen2.5-Coder blog `qwen.ai/blog?id=qwen2.5-coder` and `...-family`; Qwen3.5-4B includes the measured 84.1 tok/s at 4k and 68.1 at 32k). The "Known gaps" items (no coding/vision scores on 0.8B/2B, no 1M claim, Qwen3-14B partial non-thinking, QLoRA conflict, YaRN/GGUF conflict, 35B-A3B vision table partly copied, third-party values labelled) all match the files.

**One fix needed:** update the status block to say batches 2–5 are done (65 non-Qwen model files, 79 model files total), record that `Qwen_Qwen3.5-9B.md` was overwritten by batch 5, and change "Covered 14 Qwen models" to "13 batch-1 Qwen reports remain on disk; 1 path replaced by batch 5".

## Files that need a correction pass

1. `Qwen_Qwen3.5-4B.md` — §5: 4k total ~3.7 GB; 32k total ~4.7 GB.
2. `Qwen_Qwen3.5-2B.md` — §5: 4k ~2.2 GB; 32k ~2.5 GB; 128k ~3.7 GB.
3. `Qwen_Qwen3.5-0.8B.md` — §5: 4k ~1.4 GB; 32k ~1.8 GB; 128k ~3.0 GB.
4. `Qwen_Qwen3.5-27B.md` — §5: 128k total ~26.2 GB; §9: q8 256k total ~26.2 GB.
5. `Qwen_Qwen3-4B.md` — §6 and §9: 32k estimate must stay inside 32–39 tok/s (at most 49).
6. `Qwen_Qwen3-30B-A3B-Instruct-2507.md` — §6: add the decode formula and full-VRAM ceiling.
7. `Qwen_Qwen3-Coder-30B-A3B-Instruct.md` — §6: add the decode formula and full-VRAM ceiling.
8. `Qwen_Qwen3-Next-80B-A3B-Instruct.md` — §6: add the decode formula and full-VRAM ceiling.
9. `Qwen_Qwen3.5-35B-A3B.md` — §6: add the decode formula and full-VRAM ceiling.
10. `Qwen_Qwen2.5-Coder-7B-Instruct.md` — §5/§6/§11: 128k q8 total ~9.2 GB; §6: 4k range 65–72 and 32k estimate inside 36–50.
11. `_index.md` — fix the 9B row and first short-answer bullet; add the other-batch count and list note.
12. `_progress.md` — update the status (batches 2–5 done; 9B overwrite; 13 batch-1 reports on disk).

Files that passed: `Qwen_Qwen3-14B.md`, `Qwen_Qwen3-8B.md`, `Qwen_Qwen2.5-Coder-14B-Instruct.md`.
Not audited here: `Qwen_Qwen3.5-9B.md` (batch 5 file, audited in `_audit-batch-5.md`).

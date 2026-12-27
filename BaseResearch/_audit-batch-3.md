# Audit — BaseResearch batch 3 (Llama, GLM, Kimi, MiniMax, gpt-oss, Seed-OSS)

Audit date: December 17, 2026. Scope: `_batch-3-done.md` and the 16 model files it lists.

Method: read-only. I read all 17 files, re-did every KV cache and VRAM calculation, re-ran the 360 GB/s speed math against the ranges in each file, and checked licence and rename rules against the official licence texts. No GPU was used, no model was loaded, and no repo code or model file was changed. Only this new file was added.

## Verdict summary

| # | File | Verdict | Faults | Correction pass? |
|---|---|---|---|---|
| 1 | `meta-llama_Llama-3.2-3B-Instruct.md` | **FAIL (minor)** | 128k and 256k speed rows do not follow the formula | Yes |
| 2 | `meta-llama_Llama-3.1-8B-Instruct.md` | **FAIL (minor)** | 128k speed row, one wrong size figure, typo | Yes |
| 3 | `meta-llama_Llama-3.3-70B-Instruct.md` | **PASS** | none | No |
| 4 | `meta-llama_Llama-4-Scout-17B-16E-Instruct.md` | **FAIL** | speed not derived; one Q4 size used for totals and another for speed | Yes |
| 5 | `meta-llama_Llama-4-Maverick-17B-128E-Instruct.md` | **FAIL** | wrong LoRA VRAM figure; speed; size to check | Yes |
| 6 | `zai-org_GLM-4-9B-0414.md` | **FAIL (minor)** | 128k speed row; missing source link | Yes |
| 7 | `zai-org_GLM-4.5-Air.md` | **FAIL** | two wrong VRAM totals | Yes |
| 8 | `zai-org_GLM-4.7-Flash.md` | **FAIL** | wrong 200k KV/total; prompt formula contradicts its numbers | Yes |
| 9 | `moonshotai_Kimi-Linear-48B-A3B-Instruct.md` | **FAIL (minor)** | unsourced 21 MB state; layer index; speed range bottom | Yes |
| 10 | `moonshotai_Kimi-K2.5.md` | **PASS** | none | No |
| 11 | `moonshotai_Kimi-K2.6.md` | **PASS** | none | No |
| 12 | `MiniMaxAI_MiniMax-M2.1.md` | **PASS** | none (two notes) | No |
| 13 | `MiniMaxAI_MiniMax-M3.1-Flash.md` | **FAIL (minor)** | wrong 256k note; rename row contradicts §1 | Yes |
| 14 | `openai_gpt-oss-20b.md` | **FAIL (minor)** | free-text 32k KV contradicts the table | Yes |
| 15 | `openai_gpt-oss-120b.md` | **PASS** | none | No |
| 16 | `ByteDance-Seed_Seed-OSS-36B-Instruct.md` | **PASS** | none (one note) | No |
| — | `_batch-3-done.md` | **FAIL (minor)** | one caveat does not match the file | Yes |

FAIL (minor) means: the required fields are all present and the main conclusions hold, but at least one number or sentence needs a small fix.

## What I re-checked and found correct

- **Llama licence and rename rules.** The rules in the four Llama files match the official licence text:
  - a copy of the agreement goes with the materials;
  - "Built with Llama" is displayed;
  - the `Notice` file is kept;
  - a distributed model made with the materials or their outputs must have "Llama" at the **beginning** of its name (not the end);
  - the Acceptable Use Policy applies;
  - over 700 million monthly active users at the release date needs a separate Meta licence.
  - The files' reading that private, non-distributed use is not distribution, so Bubba can rename locally, is a fair reading of the text.
  - **Llama 4 EU rule.** The files place the EU curb correctly on the multimodal weights. The official Acceptable Use Policy says the section 1(a) grant is not given to an individual domiciled in the EU or a company with its principal place of business in the EU, and end users are exempt. Both Llama 4 files state this correctly.
  - The mirror caveat in `_batch-3-done.md` is therefore not a problem for the rules themselves; the caveat should be updated to say the rules were checked against the official text.
- **Llama 4 shared expert.** The claim of one shared expert plus 1 of 16 (Scout) or 1 of 128 (Maverick) routed experts is correct. Meta's Llama 4 blog and the HF launch blog confirm it. The `_batch-3-done.md` caveat "exact expert/shared layout not independently verified" can be removed or narrowed.
- **Unsloth requirements table.** All table numbers quoted in the files match the current Unsloth table: 3B 3.5/8, 8B 6/22, 9B 6.5/24, 32B 26/76, 70B 41/164, 81B 48/192, 90B 53/212, 405B 237/950 (QLoRA/LoRA GB).
- **Unsloth Llama 4.** Scout QLoRA at about 71 GB VRAM on an H100 80 GB is confirmed. Scout at 1.78-bit (33.8 GB) on a 24 GB GPU at about 20 tok/s is confirmed.
- **Kimi-K2.5 licence.** The official LICENSE is "Modified MIT" with the clause: more than 100 million monthly active users or more than $20 million monthly revenue requires a prominent "Kimi K2.5" display. The file is correct. K2.6 uses the same thresholds with its own label.
- **MiniMax-M2.1 licence.** The official LICENSE is MIT plus one sentence: commercial products must prominently display "MiniMax M2.1". There is no MAU or revenue threshold. The file is correct.
- **Per-token KV formulas.** All 16 byte-per-token formulas are correct: 3B 114,688; 8B 131,072; 70B 327,680; Scout/Maverick 196,608; GLM-4-9B 40,960; GLM-4.5-Air 188,416; GLM-4.7-Flash MLA 54,144; Kimi-Linear MLA 8,064; K2.5/K2.6 MLA 70,272; M2.1 253,952; M3.1-Flash 122,880; gpt-oss-20b 24,576 (plus 3.1 MB fixed); gpt-35-120b 36,864 (plus 4.7 MB fixed); Seed-OSS 262,144.
- **KV tables and VRAM totals.** Every row in all 16 files is correct except the rows named below (GLM-4.5-Air 128k/256k, GLM-4.7-Flash 200k, gpt-oss-20b 32k in text only).
- **bf16 and Q4 size arithmetic.** All correct.
- **Required fields.** No required field is missing from any of the 16 files. Each has identity, licence and rename rules, architecture, context, vocab/tokenizer, sourced benchmarks, bf16 and Q4 sizes, KV at 4k/32k/128k/256k with formula and dtype, total VRAM at 4k and 32k, output and prompt estimates labelled as estimates, edit list, what it has, limits, fine-tune on the 12 GB card, the six Bubba fit rows, sidecars, and a source list.
- **No contradictions with `_index.md` or `_progress.md`.** Those files only cover batch 1 (Qwen). Batch 3 files use the same target machine (i5-6600K, 32 GB RAM) and the same bandwidth method.

## Faults by file

### 1. `meta-llama_Llama-3.2-3B-Instruct.md` — FAIL (minor)

- §6 speed table, line 84 (128k, Q8 KV): "~12–18 tok/s". Own formula: Q4 weights 2.02 GB + Q8 KV 7.52 GB = 9.54 GB read per token. 234–288 GB/s ÷ 9.54 GB = **25–30 tok/s**. The row is about half the formula. Line 86 says "expect the lower half of each range", but the lower half is still about 25–28.
- §6 speed table, line 85 (256k, Q4 KV): same 9.54 GB read per token gives 25–30 tok/s; the file says "~18–24".
- Checked OK: 4k (94–116) and 32k (40–50) follow the formula exactly. KV table (0.47 / 3.76 / 15.03 / 30.07; totals 3.19 / 6.48 / 17.75 / 32.79) is correct. Benchmarks match the card.

**Missing:** the factor (if any) used for the 128k and 256k rows.
**One fix needed:** recompute lines 84–85 to about 25–30 tok/s, or state a kernel-efficiency factor and apply it to the 4k and 32k rows too.

### 2. `meta-llama_Llama-3.1-8B-Instruct.md` — FAIL (minor)

- §6 speed table, line 82 (128k, Q4 KV): reads = 4.92 weights + 4.30 KV = 9.22 GB per token. 234–288 ÷ 9.22 = **25–31 tok/s**. The row says "~18–26".
- §6 line 82 label: "weights+KV ≈ 9.6 GB" is wrong. 4.92 + 4.30 = **9.22 GB** (9.92 GB only if the 0.7 GB runtime overhead is added).
- §1 line 16: typo "AES AUP applies". Should be "the AUP applies".
- Checked OK: 4k (43–53) and 32k (25–31) follow the formula. KV table (0.54 / 4.30 / 17.18 / 34.36; totals 6.16 / 9.91 / 22.80 / 39.98) is correct. Prompt 498–934 matches the formula exactly. Benchmarks match the card.

**Missing:** nothing.
**One fix needed:** change the 128k row to about 25–31 tok/s, "9.6 GB" to "9.2 GB", and fix the typo.

### 3. `meta-llama_Llama-3.3-70B-Instruct.md` — PASS

- KV table (1.34 / 10.74 / 42.95 / 85.90; totals 44.56 / 53.96 / 86.17 / 129.12) is correct.
- Speed 0.6–0.9 tok/s follows from the 10 GB VRAM / 32.5 GB RAM split at 234–288 and 20–30 GB/s. Prompt 0.4–1.1 follows from 0.05–0.15 TFLOPS CPU-limited processing.
- Benchmarks, sizes, Unsloth figures and licence rules check out.

**Missing:** nothing. **No correction pass.**

### 4. `meta-llama_Llama-4-Scout-17B-16E-Instruct.md` — FAIL

- §6 line 76: active bytes "≈ 10.2 GB" are computed from 65.4 GB (Q4_K_M), but the §5 VRAM table uses 62.0 GB (UD-Q4_K_XL) with no label. With 62.0 GB the active bytes are 62.0 × 17/109 = **9.67 GB**.
- §6 line 82: 4k output "2.4–3.6 tok/s" does not follow from the stated method. 10.2 GB active at the stated 20–30 GB/s RAM path gives **2.0–2.9 tok/s**. No VRAM/RAM split is calculated and the 360 GB/s math is not shown for the 4k row.
- §6 line 76: prompt "1.5–4.4" matches F_eff 0.05–0.15 TFLOPS (CPU-bound), but that value is not written. With the stated GPU F_eff 8–15 TFLOPS the formula gives 235–441 tok/s.
- Checked OK: KV table (0.81 / 6.44 / 25.77 / 51.54 / 206.2 / 2,062; totals 63.51 / 69.14 / 88.47 / 114.24 / 268.9 / 2,125) is correct, but only when 62.0 GB is the weight base.
- Checked OK: "shared expert" is correct. NoPE caveat is present and honest. Benchmarks and GGUF sizes match sources.

**Missing:** one declared weight size for both tables, and the F_eff value for prompt.
**One fix needed:** pick one Q4 size (62.0 or 65.4 GB), label it, then show one worked line for the 4k output (active GB ÷ blended bandwidth).

### 5. `meta-llama_Llama-4-Maverick-17B-128E-Instruct.md` — FAIL

- §10 line 122 and §7: "LoRA ~222.6 GB+ VRAM" for Maverick. 222.6 GB is the **Scout** bf16-LoRA figure (see `meta-llama_Llama-4-Scout-17B-16E-Instruct.md` §10, line 130). Published figures for Maverick (402B): QLoRA about 200 GB (4×H100 80 GB class), bf16 LoRA about 800 GB. The number is wrong for Maverick and contradicts the Scout file.
- §5 table: totals use 232.1 GB (UD-Q4_K_XL). Unsloth's Llama 4 docs list UD-Q4_K_XL at **243 GB**. Check the 232.1 GB figure and cite where it comes from. If 243 GB is right, all totals rise by about 11 GB.
- §6: "< 1–2" tok/s does not follow from the stated method. 10.3 GB active, with about 4 % of weights in VRAM, splits to about 0.4 GB VRAM + 9.9 GB RAM: 1 / (0.4/250 + 9.9/25) ≈ **2.5 tok/s**. Prompt "~0.5–2" is below the 1.5–4.4 range from 0.05–0.15 TFLOPS (that value is not stated).
- Checked OK: KV per-token (196,608 B) and KV rows (0.81 / 6.44 / 25.77 / 51.54 / 206.2) are correct. Shared expert is correct. Benchmarks match the card.

**Missing:** correct Maverick fine-tune VRAM numbers with a source; verified UD-Q4_K_XL size.
**One fix needed:** replace "~222.6 GB" with the correct Maverick QLoRA/LoRA figures and cite them, then align §5 and §6 on one Q4 size.

### 6. `zai-org_GLM-4-9B-0414.md` — FAIL (minor)

- §6 speed table, line 66 (128k): "~15–22 tok/s". With fp16 KV: reads 6.17 + 5.37 = 11.54 GB → 234–288 ÷ 11.54 = **20–25 tok/s**. With Q8 KV: 6.17 + 2.68 = 8.85 GB → **26–33 tok/s**. The row matches neither, and it is labelled "Q8 KV safer" while computed on the fp16 size.
- §3 line 32: the third-party score "BFCL-v3 Overall 42.9 (ReLE leaderboard...)" has no URL in §12.
- Checked OK: 4k (37–45) and 32k (31–38) follow the formula exactly. Prompt 426–798 matches the formula exactly. KV table (0.17 / 1.34 / 5.37 / 10.74; totals 7.04 / 8.21 / 12.24 / 17.61) is correct.

**Missing:** the URL for the BFCL-v3 score.
**One fix needed:** recompute the 128k row (say which KV dtype it uses) and add the BFCL source link to §12.

### 7. `zai-org_GLM-4.5-Air.md` — FAIL

- §5 table, line 66 (128k): total VRAM **98.10 GB is wrong**. 67.7 (UD-Q4_K_XL) + 24.70 + 0.7 = **93.10 GB**.
- §5 table, line 67 (256k): total VRAM **127.79 GB is wrong**. 67.7 + 49.39 + 0.7 = **117.79 GB**.
- §6 (minor): prompt "~0.5–2" does not match the formula. F_eff 0.05–0.15 TFLOPS gives 2.1–6.25 tok/s (0.05e12 / 24e9 = 2.1; 0.15e12 / 24e9 = 6.25). State the F_eff used.
- Checked OK: 4k total 69.17 and 32k total 74.57 are correct. KV per-token 188,416 B and KV rows 0.77 / 6.17 / 24.70 / 49.39 are correct. Speed < 1–2 tok/s is a fair estimate for a 68–73 GB model on ~36 GB fast memory.

**Missing:** the F_eff value for the prompt column.
**One fix needed:** change 98.10 GB to 93.10 GB and 127.79 GB to 117.79 GB.

### 8. `zai-org_GLM-4.7-Flash.md` — FAIL

- §5 table, line 62 (200k native): KV **11.10 GB is wrong**. 54,144 B/token × 202,752 tokens = **10.98 GB**. Total = 18.31 + 10.98 + 0.7 = **29.99 GB** (not 30.11). Line 65: Q8 half is **5.49 GB** (not 5.55).
- §6 line 70 and the table: text says F_eff "~3–10 TFLOPS effective in mixed offload", but the prompt figures "7–21 tok/s" are exactly F_eff **0.05–0.15 TFLOPS** (0.05e12 / 7.2e9 = 6.9; 0.15e12 / 7.2e9 = 20.8). With 3–10 TFLOPS the formula gives about 417–1,389 tok/s. The text and the numbers contradict each other.
- §7 line 87: typo "QLoRA date/Q4 training".
- Checked OK: decode math at 4k (1.15/250 + 0.95/25 ≈ 43 ms → ~23 tok/s) is correct; range 18–27 matches 234–288 and 20–30 GB/s. KV per-token 54,144 B is correct; 4k/32k/128k/256k rows (0.22 / 1.77 / 7.10 / 14.19; totals 19.23 / 20.78 / 26.11 / 33.20) are correct.

**Missing:** the F_eff value actually used for prompt.
**One fix needed:** correct the 200k row to 10.98 GB KV and 29.99 GB total, then state F_eff = 0.05–0.15 TFLOPS for the prompt column.

### 9. `moonshotai_Kimi-Linear-48B-A3B-Instruct.md` — FAIL (minor)

- §5 line 61: "fixed KDA recurrent state of ~21 MB" has no source and no formula. It is added to every KV row (0.033 + 0.021 = 0.054 GB at 4k). The folder rule in `_index.md` says every number needs a source or shown math.
- §2 line 20: "MLA layers at indices 4, 8, 12, 16, 20, 24, 27" in a 27-layer model. Index 27 is out of range for 0-based indexing. Say "1-based" or "layers 4 to 27".
- §6: output range bottom "12 tok/s" is below the formula's 15 tok/s. Worked mid-point 52 ms → 19 tok/s is correct; with 234–288 and 20–30 GB/s the range is **15–23**.
- §10: "NeMo AutoModel: multi-GPU recipes (8 GPUs)" has no link.
- Checked OK: KV per-token 8,064 B is correct; KV rows (0.054 / 0.285 / 1.078 / 2.135; totals 30.81 / 31.04 / 31.84 / 32.90) are correct.

**Missing:** source or formula for the 21 MB state; NeMo link.
**One fix needed:** add the KDA state formula or source (or mark it as an estimate) and fix the layer list to "1-based: 4, 8, 12, 16, 20, 24, 27".

### 10. `moonshotai_Kimi-K2.5.md` — PASS

- KV per-token 70,272 B and rows (0.288 / 2.303 / 9.211 / 18.421; totals ~623 / 625 / 632 / 641 GB) are correct.
- Modified MIT licence with the 100M MAU / $20M monthly revenue clause is confirmed by the official LICENSE.
- Benchmarks are sourced to the card. Speed "< 1 tok/s" is fair for 621 GB of weights on ~34 GB fast memory.
- Note only, not a fault: §2 says the checkpoint is native INT4, so §4 "bf16 ~2.05 TB" is a dequantised equivalent size. A short word would help the reader.

**Missing:** nothing. **No correction pass.**

### 11. `moonshotai_Kimi-K2.6.md` — PASS

- KV rows (0.288 / 2.303 / 9.211 / 18.421; totals 585–633 / 587–635 / 594–642 / 603–651 GB) are correct.
- The Q4 discrepancy (584 vs ~632 GB) and the odd Q8 595 GB figure are flagged as reported, not hidden. This is the right way to handle it.
- Licence is the same Modified MIT with thresholds. Speed and sizes check out.

**Missing:** nothing. **No correction pass.**

### 12. `MiniMaxAI_MiniMax-M2.1.md` — PASS

- Licence is confirmed: MIT plus one sentence requiring "MiniMax M2.1" on the UI of commercial products, no MAU or revenue threshold. §1 is correct.
- KV per-token 253,952 B and rows (1.04 / 8.32 / 33.29 / 66.57; totals ~133–140 / 140–147 / 165–172 / 199–206 GB) are correct.
- Notes only, not faults:
  - §2 line 23 reads "3 MTP modules (`mtp_transformer_layers` = 1 config entry, 3 heads)" — hard to follow; tidy the wording.
  - §2 line 24 gives context as 196,608. One public source lists 204,800 for API pages; add a one-line note that the numbers differ by source.

**Missing:** nothing. **No correction pass.**

### 13. `MiniMaxAI_MiniMax-M3.1-Flash.md` — FAIL (minor)

- §5 table, line 71 (256k): the note "(past native 1M no issue; hardware the limit)" is wrong. 256k is well inside the 1M native context. The numbers are right: KV 32.21 GB; total 249.4 + 32.21 + 0.7 = 282.3 GB.
- §7 line 94: "Rename | **No** (free rename)" contradicts §1 and §11. §1 says renaming for redistribution is allowed when the attribution and notice terms are met. The table row reads as "rename not allowed".
- Checked OK: KV per-token 122,880 B and rows (0.50 / 4.03 / 16.11 / 32.21; totals 250.6 / 254.1 / 266 / 282 GB) are correct. The MSA full-cache caveat is present and honest.

**Missing:** nothing.
**One fix needed:** fix the 256k note and change the rename row to "Allowed with conditions (attribution + notice)".

### 14. `openai_gpt-oss-20b.md` — FAIL (minor)

- §5 line 66: "At 32k, ~1.1 GB KV + 11.6 GB weights → ~2 GB offload." The §5 table says **0.81 GB** KV at 32k. With 0.81 GB: 11.62 + 0.81 + 0.7 = 13.13 GB, so the over-12-GB amount is about **1.1 GB**, not about 2 GB.
- §6 (note): the 20–45 tok/s range is a practical judgement. The file's own formula gives about 117–144 tok/s (2.0 GB active at 234–288 GB/s). The text says llama.cpp overhead cuts this, but no factor is shown. Keep the range, but label it clearly as a practical estimate below the pure bandwidth ceiling.
- Checked OK: KV per-token 24,576 B, fixed SWA 3.1 MB, and table rows (0.104 / 0.808 / 3.224 / 6.446; totals 12.42 / 13.13 / 15.54 / 18.77 GB) are correct. Benchmarks match the model card. Licence rules correct.

**Missing:** nothing.
**One fix needed:** change the 32k KV to 0.81 GB and the offload to about 1.1 GB.

### 15. `openai_gpt-35-120b.md` — PASS

- KV per-token 36,864 B plus 4.7 MB fixed; rows (0.156 / 1.213 / 4.837 / 9.668; totals ~63.7 / 64.7 / 68.3 / 73.2 GB) are correct.
- Speed 1–5 tok/s matches the worked line (~0.3 s per token → ~3 tok/s). Prompt 1–5 is consistent.
- Benchmarks, sizes, Apache 2.0 rules and Unsloth figures check out.

**Missing:** nothing. **No correction pass.**

### 16. `ByteDance-Seed_Seed-OSS-36B-Instruct.md` — PASS

- KV per-token 262,144 B and rows (1.07 / 8.59 / 34.36 / 68.72 / 137.4; totals 23.53 / 31.05 / 56.82 / 91.18 / 159.9 GB) are correct.
- Output 1.5–2.2 tok/s matches the worked line (10/250 + 11.8/25 ≈ 0.51 s → ~2 tok/s) and the 234–288 / 20–30 GB/s range (1.6–2.3).
- Note only, not a fault: §6 line 77 says "~3–10 GFLOPS per GB on RAM". That units string is garbled. The table's prompt range 0.7–2.1 matches F_eff 0.05–0.15 TFLOPS (0.05e12 / 72.3e9 = 0.69; 0.15e12 / 72.3e9 = 2.07). Write that value instead.

**Missing:** nothing. **No correction pass.**

### `_batch-3-done.md` — FAIL (minor)

- Line 31: "**Kimi-Linear Q4:** 30.06 GB (Q4_K_M) vs 27.0 GB used in the speed script; range given for 29–30 GB." This does not match the file. `moonshotai_Kimi-Linear-48B-A3B-Instruct.md` §6 uses **30.06 GB** in the speed calculation and gives no 27.0 GB figure and no 29–30 GB range.
- Line 29: the caveat says "exact expert/shared layout not independently verified beyond config/card". The shared-expert layout is confirmed by Meta's blog (1 shared + 1 routed) and by vLLM code. Remove this item or narrow it to the NoPE pattern only.
- Note: the caveat about Llama licences read from mirrors can stay, with a line that the rules now match the official licence text.

**One fix needed:** rewrite line 31 to match the Kimi-Linear file, and update the shared-expert caveat.

## Files that need a correction pass

1. `meta-llama_Llama-3.2-3B-Instruct.md` — 128k and 256k output ranges do not follow the formula.
2. `meta-llama_Llama-3.1-8B-Instruct.md` — 128k output row, "9.6 GB" should be 9.2 GB, "AES AUP" typo.
3. `meta-llama_Llama-4-Scout-17B-16E-Instruct.md` — speed not derived; two different Q4 bases unlabelled.
4. `meta-llama_Llama-4-Maverick-17B-128E-Instruct.md` — wrong 222.6 GB LoRA figure (it is Scout's); check the 232.1 GB Q4 size; speed.
5. `zai-org_GLM-4-9B-0414.md` — 128k speed row; missing BFCL source link.
6. `zai-org_GLM-4.5-Air.md` — 128k total 93.10 GB (not 98.10); 256k total 117.79 GB (not 127.79).
7. `zai-org_GLM-4.7-Flash.md` — 200k KV 10.98 GB / total 29.99 GB (not 11.10 / 30.11); prompt F_eff text contradicts the numbers.
8. `moonshotai_Kimi-Linear-48B-A3B-Instruct.md` — 21 MB state has no source or formula; layer index 27 wording; speed range bottom.
9. `MiniMaxAI_MiniMax-M3.1-Flash.md` — 256k note says "past native 1M" (it is inside 1M); rename row contradicts §1.
10. `openai_gpt-oss-20b.md` — free-text "~1.1 GB KV" at 32k contradicts the table (0.81 GB).
11. `_batch-3-done.md` — stale Kimi-Linear caveat; shared-expert caveat can be updated.

Files that passed with no correction pass: `meta-llama_Llama-3.3-70B-Instruct.md`, `moonshotai_Kimi-K2.5.md`, `moonshotai_Kimi-K2.6.md`, `MiniMaxAI_MiniMax-M2.1.md`, `openai_gpt-oss-120b.md`, `ByteDance-Seed_Seed-OSS-36B-Instruct.md`.

No model file was changed during this audit.

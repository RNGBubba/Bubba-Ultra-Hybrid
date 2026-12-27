# Audit — BaseResearch batch 2, round 3 (final line-check on the Nemo §9 sentence)

Audit date: December 17, 2026.

Scope: the single remaining fault from `_audit-batch-2-r2.md`: `mistralai_Mistral-Nemo-Instruct-2407.md` §9, first sentence about the fit limit on 12 GB.

Method: read-only. I read `mistralai_Mistral-Nemo-Instruct-2407.md` §9, §5 and §11, and searched the whole file for the old wording ("slightly over", "fits at bf16", "about 32k fits"). I re-did the arithmetic with the file's own numbers. No GPU was used, no model was loaded, and no file was changed. Only this new file was added.

## Verdict

| File | Section | Verdict |
|---|---|---|
| `mistralai_Mistral-Nemo-Instruct-2407.md` | §9, first sentence | **PASS** |

## Check

- §9 now says: "On 12 GB about 27k fits at bf16 KV (32k needs 12.8 GB, over the card), about 54k with Q8 KV (48k = 6.96 + 4.03 + 0.5 = 11.5 GB; 54k is the edge), about 100k with Q4 KV (96k = 6.96 + 4.03 + 0.5 = 11.5 GB)."
- Old text: the word "slightly" no longer appears in the file, and the old clause "about 32k fits at bf16 KV (12.8 GB, slightly over)" is gone. A search for "slightly over", "fits at bf16" and "about 32k fits" found the new sentence only.
- Arithmetic for the bf16 limit: budget = 12 − 6.96 (Q4_K_M weights) − 0.5 (runtime buffer) = 4.54 GB. bf16 KV is 160 KiB/token = 163,840 B. 4.54 GB ÷ 163,840 B ≈ 27.7k tokens → **about 27k** ✓ At 27k: 6.96 + 4.53 + 0.5 = 11.99 GB, right at the 12 GB edge ✓
- Arithmetic for 32k with bf16 KV: 160 KiB × 32,768 = 5 GiB = 5.37 GB; 6.96 + 5.37 + 0.5 = 12.83 GB → **12.8 GB, over the card** ✓
- Arithmetic for the rest of the sentence (unchanged, still correct): Q8 KV = 80 KiB/token; 48k × 80 KiB = 3.75 GiB = 4.03 GB → 11.49 GB fits ✓; 54k = 4.53 GB → 11.99 GB is the edge ✓. Q4 KV = 40 KiB/token; 96k × 40 KiB = 3.75 GiB = 4.03 GB → 11.49 GB fits ✓; 108k = 4.53 GB → 11.99 GB is the edge (§5 row) ✓
- No other section was changed: §5 128k row still says "About 100k max with Q4 KV (96k = 6.96 + 4.03 + 0.5 = 11.5 GB; 108k = 12.0 GB is the edge)" and §11 still says "On the card, Q8 KV reaches about 54k and Q4 KV about 100k" ✓ These agree with §9.

## Result

The Nemo §9 sentence is fixed, and the arithmetic is right. All round-1 and round-2 faults in batch 2 are now fixed.

**Batch 2 is clean.**

No file was changed during this audit.

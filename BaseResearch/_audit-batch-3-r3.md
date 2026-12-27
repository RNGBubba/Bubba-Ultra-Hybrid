# Batch 3 line-check (round 3) — BubbaAI

Date: December 17, 2026. Read-only check. No GPU was used. No model was loaded.
This file is the only new file. No model file was changed.

Scope: the two text fixes listed in `_audit-batch-3-r2.md`. I read the changed sections (§9 and §11 of the Kimi-Linear file; §11 of the Maverick file) and searched both files for any old value.

## Result

| File | Change | Result |
|---|---|---|
| `moonshotai_Kimi-Linear-48B-A3B-Instruct.md` | "12–22" replaced in §9 and §11 | PASS |
| `meta-llama_Llama-4-Maverick-17B-128E-Instruct.md` | §11 Sub-agents row changed from "<2 tok/s" to "~2–3 tok/s" | PASS |

## Checks

### `moonshotai_Kimi-Linear-48B-A3B-Instruct.md` — PASS

§6 (unchanged) gives: 4k 15–23, 32k 15–23, 128k 15–22, 256k 14–22 tok/s. File range: 14–23.

- §9 line 122: "15–22 tok/s with RAM offload." Inside the §6 range. Good.
- §11 line 141 (Sub-agents): "14–23 tok/s overall." Matches the full §6 range (14 at 256k to 23 at 4k/32k). Good.
- §11 line 145 (Sidecar fit): "if 15–22 tok/s is okay." Inside the §6 range. Good.

No "12–22" remains in the file. Only these three text spots changed. No sum, KV row, VRAM total or formula was edited.

### `meta-llama_Llama-4-Maverick-17B-128E-Instruct.md` — PASS

§6 (unchanged) gives 2.1–3.2 tok/s at 4k and 32k.

- §11 line 137 (Sub-agents): "No | ~2–3 tok/s." Matches §6. The "No" fit is still correct. Good.

No "<2 tok/s" remains in the file. No other line changed. No sum, KV row, VRAM total or formula was edited.

## Batches after this check

- Round 2: 9 of 11 files PASS; 2 FAIL (minor): the two files above.
- Round 3: the 2 text fixes are correct. Both files now PASS.

All 11 files from batch 3 PASS. No fault remains. No new fault was found.

**Final verdict: Batch 3 is clean.**

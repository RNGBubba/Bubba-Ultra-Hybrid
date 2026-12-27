# Batch 3 re-audit (round 2) — BubbaAI

Date: December 17, 2026. Read-only audit. No GPU was used. No model was loaded.
This file is the only new file. No model file was changed.

Scope: the 11 files that failed `_audit-batch-3.md`:
10 model files + `_batch-3-done.md`.
The 6 files that passed round 1 were not in the correction scope and are not re-reviewed here.

Method: each file was read again in full. Every edited sum, KV row, VRAM total and speed row was
recalculated against that file's own formula:

- `KV bytes/token = 2 × layers × KV heads × head_dim × 2` (fp16)
- `Total = Q4 weights + KV (+ fixed state) + 0.7 GB overhead`
- decode: `tok/s ≈ BW_eff / bytes_read`, with BW_eff = 234–288 GB/s on the GPU part and 20–30 GB/s on the RAM part
- prompt: `tok/s ≈ F_eff / (2 × active_params)`, with F_eff = 0.05–0.15 TFLOPS when the file says it is offload-bound

Verdict rule: **PASS** = every round-1 fault is fixed and no new numeric or text fault is present.
**FAIL (minor)** = at least one fault remains or was added.

## Verdict table

| # | File | Result | Note |
|---|---|---|---|
| 1 | `meta-llama_Llama-3.2-3B-Instruct.md` | PASS | 128k/256k rows fixed; prompt formula shown |
| 2 | `meta-llama_Llama-3.1-8B-Instruct.md` | PASS | 128k row 25–31; 9.22 GB; typo fixed |
| 3 | `meta-llama_Llama-4-Scout-17B-16E-Instruct.md` | PASS | one Q4 base (62.0 GB); 4k output and F_eff now derived; 2–4 tok/s matches |
| 4 | `meta-llama_Llama-4-Maverick-17B-128E-Instruct.md` | **FAIL (minor)** | edits are correct, but §11 still says "<2 tok/s" while §6 gives 2.1–3.2 tok/s |
| 5 | `zai-org_GLM-4-9B-0414.md` | PASS | 128k rows 20–25 / 26–33; BFCL link added |
| 6 | `zai-org_GLM-4.5-Air.md` | PASS | 128k 93.10 GB; 256k 117.79 GB; F_eff shown |
| 7 | `zai-org_GLM-4.7-Flash.md` | PASS | 200k KV 10.98; total 29.99; Q8 5.49; typo fixed; F_eff shown |
| 8 | `moonshotai_Kimi-Linear-48B-A3B-Instruct.md` | **FAIL (minor)** | edits are correct, but §9 and §11 still say "12–22 tok/s" while §6 gives 15–23 (14–22 at 256k) |
| 9 | `MiniMaxAI_MiniMax-M3.1-Flash.md` | PASS | 256k note fixed; rename row matches §1 |
| 10 | `openai_gpt-oss-20b.md` | PASS | 32k text 0.81 GB KV, 1.1 GB over 12 GB; 20–45 range labelled |
| 11 | `_batch-3-done.md` | PASS | stale Kimi-Linear caveat fixed; shared-expert caveat narrowed; Maverick/Scout figures match the files |

Score: 9 PASS, 2 FAIL (minor).

## Fault-by-fault check

### 1. `meta-llama_Llama-3.2-3B-Instruct.md` — PASS

| Round-1 fault | Status | Check |
|---|---|---|
| §6 128k/256k rows 12–18 and 18–24 | Fixed | Q4 weights 2.02 GB + Q4 KV 7.52 GB = 9.54 GB. 234–288 ÷ 9.54 = 25–30 tok/s. Rows now 25–30. |
| §6 rows had no formula link | Fixed | Row text shows "234–288 ÷ 9.54 = 25–30". |

Re-checked the other rows: 4k 94–116 and 32k 40–50 are unchanged and follow the file's split formula. Prompt row: 8–15 TFLOPS ÷ (2 × 3.21B = 6.42e9) = 1,246–2,336 tok/s. Correct. KV (114,688 B/token) and totals unchanged and correct.
No new fault.

### 2. `meta-llama_Llama-3.1-8B-Instruct.md` — PASS

| Round-1 fault | Status | Check |
|---|---|---|
| §6 128k row 18–26 | Fixed | Q4 weights 4.92 GB + Q4 KV 4.30 GB = 9.22 GB. 234–288 ÷ 9.22 = 25–31 tok/s. Row now 25–31. |
| §6 label "weights+KV ≈ 9.6 GB" | Fixed | Now 9.22 GB (4.92 + 4.30). |
| §1 typo "AES AUP" | Fixed | Now "the AUP applies". |

Other rows (4k 116–143 with Q8 KV, 32k 58–71, prompt 498–934) and KV/VRAM totals unchanged and correct.
No new fault.

### 3. `meta-llama_Llama-4-Scout-17B-16E-Instruct.md` — PASS

| Round-1 fault | Status | Check |
|---|---|---|
| §5/§6 used 62.0 GB in the table but 65.4 GB in the text | Fixed | §4 lists Q4_K_M 65.4 GB and UD-Q4_K_XL 62.0 GB. §5 and §6 both state "Weight base: UD-Q4_K_XL = 62.0 GB", and §5 says Q4_K_M adds ~3.4 GB to each total. |
| §6 active bytes inconsistent | Fixed | 62.0 × 17 / 109 = 9.67 GB. Split: 10 / 62 = 16 % → 1.56 GB VRAM + 8.11 GB RAM. 9.67 × 0.16 = 1.55 and 9.67 × 0.84 = 8.12. Consistent. |
| §6 4k output 2.4–3.6 not derived | Fixed | 1.56 ÷ 234–288 = 5–7 ms; 8.11 ÷ 20–30 = 270–405 ms; total 0.28–0.41 s → 2.4–3.6 tok/s. Correct. |
| §6 prompt range had no F_eff | Fixed | F_eff = 0.05–0.15 TFLOPS → 0.05e12 ÷ 34e9 = 1.47; 0.15e12 ÷ 34e9 = 4.41 → 1.5–4.4 tok/s. Correct. |

Re-checked KV and totals: 196,608 B/token gives 0.81 / 6.44 / 25.77 / 51.54 / 206.2 / 2,062 GB. Totals with 62.0 + KV + 0.7: 63.51 / 69.14 / 88.47 / 114.24 / 268.9 / 2,125 GB. All correct. §9 "2–4 tok/s" and §11 "2–4 tok/s" match the 2.4–3.6 range. §10 Scout QLoRA ~71 GB / bf16 LoRA ~222.6 GB matches the Unsloth blog caveat.
No new fault.

### 4. `meta-llama_Llama-4-Maverick-17B-128E-Instruct.md` — FAIL (minor)

| Round-1 fault | Status | Check |
|---|---|---|
| §7/§10 "LoRA ~222.6 GB+" was Scout's number | Fixed | §10 now says 222.6 GB is Scout's; gives third-party Maverick estimates: QLoRA ≈ 248 GB (id8.co.in) and 276.9 GB (cloudgpu.app); bf16 LoRA ≈ 798 GB and 901 GB; links added. §7 says "QLoRA needs ~248–277 GB VRAM, bf16 LoRA ~798–901 GB (estimates)". Consistent with each other and with `_batch-3-done.md`. |
| §5/§6 used 232.1 GB vs Unsloth 243 GB | Fixed | §4 lists Q4_K_M 242.8 GB and UD-Q4_K_XL 232.1 GB (sums of GGUF shards) and says Unsloth's ~243 GB matches Q4_K_M. §5 and §6 state "Weight base: UD-Q4_K_XL = 232.1 GB"; §4 says Q4_K_M adds ~10.7 GB. |
| §6 speed and prompt not derived | Fixed | Active bytes 232.1 × 17 / 402 = 9.82 GB. 10 / 232.1 = 4.3 % → 0.42 GB VRAM + 9.40 GB RAM. 0.42 ÷ 234–288 = 1.5–1.8 ms; 9.39 ÷ 20–30 = 313–470 ms; total 0.32–0.47 s → 2.1–3.2 tok/s. Correct. Prompt: 0.05–0.15 TFLOPS ÷ 34e9 = 1.5–4.4 tok/s. Correct. |
| §11 Sub-agents row "<2 tok/s" (old range) | **NOT fixed** | §11 line 137 still says "| Sub-agents | No | <2 tok/s |". §6 now gives 2.1–3.2 tok/s. The row is below the file's own range. |

Re-checked KV and totals: 0.81 / 6.44 / 25.77 / 51.54 / 206.2 GB KV. Totals with 232.1 + KV + 0.7: 233.6 / 239.2 / 258.6 / 284.3 / 439.0 GB. All correct. §9 "232–243 GB Q4" and §1/§5 text match §4. §10 Unsloth 405B row 237 GB / 950 GB matches the requirements table.
New or remaining fault: §11 (Fit with Bubba), Sub-agents row, line 137.

**One fix needed:** in §11, change "<2 tok/s" to "~2–3 tok/s" to match §6.

### 5. `zai-org_GLM-4-9B-0414.md` — PASS

| Round-1 fault | Status | Check |
|---|---|---|
| §6 128k row 15–22 | Fixed | fp16 KV read: 6.17 GB weights + 5.37 GB KV = 11.54 GB → 234–288 ÷ 11.54 = 20–25 tok/s. Row now 20–25. Q8 KV row 26–33 (8.85 GB read → 26–33). Both match the formula. |
| §6 128k Q8 KV label | Fixed | Q8 KV 2.68 GB; total 9.55 GB. |
| §3/§12 BFCL source missing | Fixed | BFCL-v3 Overall 42.9 (ReLE leaderboard) now has its URL in §3 and §12; the alternate 50.9 third-party figure is also cited. |

Other rows (4k 37–45, 32k 31–38, prompt 426–798 = 8–15 TFLOPS ÷ 18.8e9) and KV (40,960 B/token) unchanged and correct.
No new fault.

### 6. `zai-org_GLM-4.5-Air.md` — PASS

| Round-1 fault | Status | Check |
|---|---|---|
| §5 128k total 98.10 GB | Fixed | 67.7 + 24.70 + 0.7 = 93.10 GB. Table now 93.10. |
| §5 256k total 127.79 GB | Fixed | 67.7 + 49.39 + 0.7 = 117.79 GB. Table now 117.79. |
| §6 prompt range had no F_eff | Fixed | F_eff = 0.05–0.15 TFLOPS → 0.05e12 ÷ 24e9 = 2.08; 0.15e12 ÷ 24e9 = 6.25 → 2.1–6.3. Correct. |

KV (188,416 B/token) and the other totals (4k, 32k) unchanged and correct.
No new fault.

### 7. `zai-org_GLM-4.7-Flash.md` — PASS

| Round-1 fault | Status | Check |
|---|---|---|
| §5 200k KV 11.10 GB, total 30.11 GB | Fixed | 54,144 B/token × 202,752 = 10.98 GB. 18.31 + 10.98 + 0.7 = 29.99 GB. Table now 10.98 and 29.99. |
| §5 Q8 half 5.55 GB | Fixed | 10.98 ÷ 2 = 5.49 GB. |
| §6 prompt text contradicted the table | Fixed | F_eff = 0.05–0.15 TFLOPS → 0.05e12 ÷ 7.2e9 = 6.9; 0.15e12 ÷ 7.2e9 = 20.8 → 7–21 tok/s. Table now 7–21. |
| §7 typo "QLoRA date/Q4 training" | Fixed | Now "QLoRA Q4 training on 12 GB is not documented by Unsloth". |

Worked decode line: 10 GB VRAM / 18.31 GB = 54.6 %; active 2.1 GB × 0.546 = 1.15 GB, × 0.454 = 0.95 GB. 1.15 ÷ 250 = 4.6 ms; 0.95 ÷ 25 = 38 ms; total 43 ms → 23 tok/s, inside the 18–27 range. Correct.
Other KV rows (0.22 / 1.77 / 7.10 / 14.19) and totals (19.23 / 20.78 / 26.11 / 33.20) unchanged and correct.
No new fault.

### 8. `moonshotai_Kimi-Linear-48B-A3B-Instruct.md` — FAIL (minor)

| Round-1 fault | Status | Check |
|---|---|---|
| §5 fixed KDA state 21 MB had no formula or source | Fixed | Formula added: 20 KDA layers × 32 heads × 128 × 128 × 2 B = 20,971,520 B ≈ 21 MB (20 MiB). Check: 20 × 32 × 128 × 128 × 2 = 20,971,520. Correct. Config values (num_heads 32, head_dim 128) and fp16 assumption stated; labelled a formula estimate. |
| §2 layer index wording | Fixed | Now "1-based layer numbers: 4, 8, 12, 16, 20, 24, 27" (7 full-attention layers, 20 KDA + 7 = 27). |
| §10 NeMo link missing | Fixed | https://github.com/NVIDIA-NeMo/AutoModel added in §10. |
| §9/§11 speed range bottom 12 tok/s | **Partly fixed** | §6 rows now 15–23 (4k, 32k), 15–22 (128k), 14–22 (256k). Formula: 1/3 of 1.88 GB = 0.627 GB ÷ 234–288 = 2.2–2.7 ms; 2/3 = 1.255 GB ÷ 20–30 = 41.8–62.7 ms; total 44–65 ms → 15–23 tok/s. Correct. But §9 and §11 still say "12–22 tok/s" in three places. |

Re-checked §5 rows: 8,064 B/token. 4k: 33.03 MB + 21 MB = 0.054 GB; total 30.06 + 0.054 + 0.7 = 30.81. 32k: 0.264 + 0.021 = 0.285; total 31.04. 128k: 1.057 + 0.021 = 1.078; total 31.84. 256k: 2.114 + 0.021 = 2.135; total 32.90. All correct.
Prompt: 0.05–0.15 TFLOPS ÷ 6e9 = 8.3–25 tok/s. Correct.

Remaining fault (text only): §9 (Limits) line 122 "12–22 tok/s with RAM offload"; §11 (Fit with Bubba) line 141 Sub-agents "12–22 tok/s overall"; §11 line 145 Sidecar "if 12–22 tok/s is okay".

**One fix needed:** change the three "12–22 tok/s" mentions in §9 and §11 to match §6 (for example "15–22 tok/s" or "14–23 tok/s").

### 9. `MiniMaxAI_MiniMax-M3.1-Flash.md` — PASS

| Round-1 fault | Status | Check |
|---|---|---|
| §5 256k note "past native 1M no issue" | Fixed | Now "(well inside the 1M native context; hardware is the limit)". Correct: 256k < 1M. |
| §7 rename row contradicted §1 | Fixed | Row is now "Allowed with conditions" and gives the same terms as §1: free non-commercial; commercial needs the "Built with MiniMax M3.1-Flash" display + notice to api@minimax.io (≤ $20M/year) or prior written authorisation (> $20M/year). |

Re-checked KV (122,880 B/token): 0.50 / 4.03 / 16.11 / 32.21 GB. Totals with 249.4 + KV + 0.7: 250.6 / 254.1 / 266.0 / 282.3 GB. Correct. §6 active bytes 249 × 23 / 428 = 13.4 GB. Correct.
No new fault.

### 10. `openai_gpt-oss-20b.md` — PASS

| Round-1 fault | Status | Check |
|---|---|---|
| §5 free text "~1.1 GB KV at 32k → ~2 GB offload" | Fixed | Now: "At 32k, KV is 0.81 GB (table): 11.62 + 0.81 + 0.7 = 13.13 GB, so about 1.1 GB is over 12 GB". Correct. |
| §6 20–45 tok/s not linked to a formula | Fixed | §6 shows the pure bandwidth ceiling: active 11.62 × 3.61 / 20.91 = 2.0 GB; 2.0 ÷ 234–288 → 117–144 tok/s. The table labels 20–45 as a practical estimate below that ceiling and says no factor is derived. Acceptable. |
| §6 prompt range | OK | Active 3.61B → 2 × 3.61e9 = 7.22e9. 8–15 TFLOPS ÷ 7.22e9 = 1,108–2,078; file says 1,100–2,000 and 150–500 practical. Consistent. |

Re-checked KV (24,576 B/token + 3.1 MB fixed): 0.104 / 0.808 / 3.224 / 6.446 GB. Totals: 12.42 / 13.13 / 15.54 / 18.77 GB. Correct.
No new fault.

### 11. `_batch-3-done.md` — PASS

| Round-1 fault | Status | Check |
|---|---|---|
| Line 31 stale Kimi-Linear caveat (27.0 GB, "29–30 GB range") | Fixed | Now: uses Q4_K_M 30.06 GB (same as §4 and §5 of the file); 15–23 tok/s at all contexts (estimate); KDA state ~21 MB is a formula estimate from the config (heads 32, head_dim 128, fp16), not measured. Matches the file. |
| Shared-expert caveat | Fixed | Now: shared-expert layout (1 shared + 1 routed expert per token) is confirmed by Meta's Llama 4 blog / HF launch blog. The NoPE pattern caveat is narrowed to the NoPE pattern only. |
| Llama mirror caveat | Fixed | Now says the licence rules were re-checked against the official licence text and match. |

Cross-check of the table rows against the files:
Scout "62–65 GB Q4; 2–4 tok/s est." = Scout §4/§6 (2.4–3.6). Maverick "232–243 GB Q4; not runnable" = Maverick §4/§6. Kimi-Linear "30 GB Q4, 15–23 tok/s est." = Kimi-Linear §5/§6. gpt-oss-20b "20–45 tok/s at 4k est." = gpt-oss-20b §6. GLM-4-9B "37–45 tok/s at 4k est." = GLM-4-9B §6. GLM-4.7-Flash "18–27 tok/s at 4k est." = GLM-4.7-Flash §6. M3.1-Flash "249 GB Q4, 129 GB 1-bit" = M3.1-Flash §4. All match.
The new Maverick caveat matches Maverick §4/§7/§10 and Scout §10.
No new fault.

## Summary of remaining faults

| File | Section | Fault | Fix |
|---|---|---|---|
| `moonshotai_Kimi-Linear-48B-A3B-Instruct.md` | §9 line 122; §11 lines 141 and 145 | Still says "12–22 tok/s" in three places. §6 now gives 15–23 (4k, 32k), 15–22 (128k), 14–22 (256k). | Replace "12–22" with 15–22 (or 14–23) in all three places. |
| `meta-llama_Llama-4-Maverick-17B-128E-Instruct.md` | §11 line 137 (Sub-agents row) | Says "<2 tok/s". §6 gives 2.1–3.2 tok/s. | Change to "~2–3 tok/s". |

Both faults are text-only. No numeric sum, KV row, VRAM total or speed range edited in this round is wrong.

Files still needing work:
- `BaseResearch/moonshotai_Kimi-Linear-48B-A3B-Instruct.md`
- `BaseResearch/meta-llama_Llama-4-Maverick-17B-128E-Instruct.md`

**Final verdict: Batch 3 is not clean. 9 of 11 files PASS. Two model files each need one small text fix (Kimi-Linear §9/§11 "12–22 tok/s"; Maverick §11 "<2 tok/s").**

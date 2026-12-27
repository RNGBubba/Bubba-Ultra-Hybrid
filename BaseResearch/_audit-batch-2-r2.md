# Audit — BaseResearch batch 2, round 2 (after the correction pass)

Audit date: December 17, 2026.

Scope: the 8 batch-2 model files that failed round 1 (`_audit-batch-2.md`), the wording fix in `mistralai_Magistral-Small-2509.md`, and `_batch-2-done.md`. `google_gemma-4-12B.md` was not edited (duplicate merge is a separate job) and is not re-audited here.

Method: read-only. I re-read `_audit-batch-2.md`, the changed sections of the 9 model files, and `_batch-2-done.md`. I re-did each edited sum and speed row with the files' own formulas (KV bytes per token, GiB→GB at 1,048,576 bytes per MiB, 360 GB/s × 0.65–0.80 = 234–288 GB/s), searched the corrected files for leftover round-1 values, and checked the new DeepSeek-V3.2 §3 scores with a web search against the technical report (arXiv 2512.02556, Table 2). No GPU was used, no model was loaded, and no file was changed. Only this new file was added.

## Verdict summary

| # | File | Round 1 fault | Verdict | Still needs work? |
|---|---|---|---|---|
| 1 | `google_gemma-4-E4B-it.md` | 256k KV 4.12 → 4.32 GB; §6 "sits inside" sentence wrong for the prompt average | **PASS** | No |
| 2 | `google_gemma-4-26B-A4B-it.md` | global KV 12.5 → 10 KiB (210 KiB/token); rows and two totals follow | **PASS** | No |
| 3 | `google_gemma-3-12B-it.md` | 256k KV 17.00 → 17.5 GB; 256k Q4 row follows | **PASS** | No |
| 4 | `google_gemma-3-4B-it.md` | 256k KV 5.23 → 5.5 GB; 256k Q4 row follows | **PASS** | No |
| 5 | `mistralai_Mistral-Nemo-Instruct-2407.md` | max context 64k → ~100k (Q4 KV); 32k → ~54k (Q8 KV) | **FAIL (minor)** | Yes — §9, one sentence |
| 6 | `mistralai_Ministral-3-8B-Instruct-2512.md` | §6 KV vs Qwen3 8B backwards; §2 split adds to 8.8, not 8.9 | **PASS** | No |
| 7 | `mistralai_Magistral-Small-2509.md` | wording note only ("a occasional ... his card") | **PASS** | No |
| 8 | `deepseek-ai_DeepSeek-R1-Distill-Qwen-14B.md` | §5 "about 32k" → about 48k–50k with Q4 KV | **PASS** | No |
| 9 | `deepseek-ai_DeepSeek-V3.2.md` | §3 no benchmark scores; §2 wrong source for 685B | **PASS** | No |
| — | `_batch-2-done.md` | Q4 size figures, "256K native", Gemma 3 file-name case | **PASS** | No |

FAIL (minor) means: all required sections are present and the main conclusions hold, but one sentence still needs a small fix.

## Round-1 faults: confirmation and re-check

### 1. `google_gemma-4-E4B-it.md` — fixed (PASS)

- §5 KV table, 256k row: now "4.32 GB (extrapolated, beyond native 128K) | 20 MiB + 4096 MiB = 4116 MiB (4,316 MB)". Check: 4,116 × 1,048,576 = 4,316,534,016 B = 4.32 GB ✓
- §6 measured cross-check: now "The decode average (53.4 tok/s) sits inside the 4k estimate band (50-80 tok/s). The prompt average (890.9 tok/s, across 9 GPUs) is below the 4k prompt estimate of 1,500-3,000 tok/s, so treat the prompt bands as an upper end for this card." The overstatement is gone; 53.4 is inside 50–80 and 890.9 is below 1,500–3,000 ✓
- Checked unchanged and correct: 56 KiB/token (40 KiB sliding fixed 20 MiB + 16 KiB global); 4k 0.09, 32k 0.56, 128k 2.17 GB; VRAM 5.6 / 6.0 / 7.7 GB; decode 46–57 (a) / 70–100 (b) → central 50–80; 42–52 (a) / 60–90 (b); 33–40 (a) / 45–65 (b).

### 2. `google_gemma-4-26B-A4B-it.md` — fixed (PASS)

- §5: now "Global: 5 layers × 2 KV heads × 512 dim × 1 (K=V unified) × 2 bytes = 2 KiB per token per layer → 10 KiB/token" and "Long-context total: 200 + 10 = 210 KiB/token". This follows from the §2 config (2 global KV heads, head_dim 512, K=V) ✓ The old 212.5 / 12.5 KiB / 2.5 KiB-per-layer text is gone from the file (search found 0 matches).
- §5 KV table rows: 4k 200 + 40 = 240 MiB (252 MB) → 0.25 GB ✓; 32k 200 + 320 = 520 MiB (545 MB) → 0.55 GB ✓; 128k 200 + 1280 = 1480 MiB (1552 MB) → 1.55 GB ✓; 256k 200 + 2560 = 2760 MiB (2894 MB) → 2.89 GB ✓
- §5 cross-check: "half (int8) is 0.27 GB, close to the report's 0.28 GB" ✓ now consistent.
- §5 VRAM table: 256k row "16.9 + 2.89 + 0.5 = 20.3 GB" ✓; 4k 17.7 (17.65) and 32k 18.0 unchanged ✓
- §5 smaller-quant table: UD-IQ2_M 128k "10.0 + 1.55 + 0.5 = 12.1 GB (12.05)" ✓; other rows 10.8 / 11.1 (11.05) / 12.2 (12.15) unchanged ✓
- §6 Case B: now "1.2 GB + KV 0.25 GB = ~1.45 GB read/token" ✓; the 80–130 theoretical and 50–100 / 45–95 practical estimates stand.

### 3. `google_gemma-3-12B-it.md` — fixed (PASS)

- §5 KV table, 256k row: now "17.5 GB (extrapolated, beyond native 128K) | 320 MiB + 16384 MiB = 16704 MiB (17,516 MB)". Check: 16,704 × 1,048,576 = 17,515,413,504 B = 17.5 GB ✓
- §5 VRAM table, 256k row: now "7.3 + 4.38 (Q4 KV) + 0.5 = 12.2 GB | Edge, not recommended". Check: 17.5 / 4 = 4.38 GB; sum 12.18 ✓
- Checked unchanged and correct: 64 KiB/token global + 320 MiB fixed; 4k 0.60, 32k 2.48, 128k 8.90 GB; VRAM 8.4 / 10.3 / 16.7 GB; 128k Q8 12.3 and Q4 10.0 GB; decode 30–36 / 24–29 / 25–30.

### 4. `google_gemma-3-4B-it.md` — fixed (PASS)

- §5 KV table, 256k row: now "5.5 GB (extrapolated, beyond native 128K) | 116 MiB + 5120 MiB = 5236 MiB (5,490 MB)". Check: 5,236 × 1,048,576 = 5,490,343,936 B = 5.5 GB ✓
- §5 VRAM table, 256k row: now "2.49 + 1.37 (Q4 KV) + 0.5 = 4.4 GB | Fits with quantised KV only (not native)". Check: 5.49 / 4 = 1.37 GB; sum 4.36 ✓
- Checked unchanged and correct: 20 KiB/token global + 116 MiB fixed; 4k 0.21, 32k 0.79, 128k 2.80 GB; VRAM 3.2 / 3.8 / 5.8 GB; decode 87–107 / 71–88 / 44–54.

### 5. `mistralai_Mistral-Nemo-Instruct-2407.md` — most faults fixed, one sentence still wrong (FAIL, minor)

- §5 VRAM table, 128k row: fixed. Now "No. About 100k max with Q4 KV (96k = 6.96 + 4.03 + 0.5 = 11.5 GB; 108k = 12.0 GB is the edge)". Check: 40 KiB/token Q4 KV × 96k = 3.75 GiB = 4.03 GB → 11.49 GB ✓; × 108k = 4.53 GB → 11.99 GB ✓
- §9: the Q8 and Q4 limits are now right: "about 54k with Q8 KV (48k = 6.96 + 4.03 + 0.5 = 11.5 GB; 54k is the edge), about 100k with Q4 KV (96k = 6.96 + 4.03 + 0.5 = 11.5 GB)". Check: 80 KiB/token Q8 KV × 48k = 4.03 GB → 11.49 GB ✓; × 54k = 4.53 GB → 11.99 GB ✓
- §11: fixed. "On the card, Q8 KV reaches about 54k and Q4 KV about 100k." ✓
- **Remaining fault, §9 first sentence:** "On 12 GB about 32k fits at bf16 KV (12.8 GB, slightly over), about 54k with Q8 KV ...". This is wrong and contradicts itself: at 32k with bf16 KV the total is 6.96 + 5.37 + 0.5 = 12.8 GB, which is over the 12 GB card, so 32k does not fit. The bf16 KV budget is 12 − 6.96 − 0.5 = 4.54 GB; bf16 KV is 160 KiB/token, so 4.54 GB ÷ 160 KiB ≈ 27k tokens (27k = 6.96 + 4.53 + 0.5 = 12.0 GB is the edge). The new clause says "fits" and "slightly over" in the same phrase.
- **Fix needed:** in §9 change "about 32k fits at bf16 KV (12.8 GB, slightly over)" to something like "about 27k fits at bf16 KV (32k needs 12.8 GB, over the card)".
- Checked unchanged and correct: 40 layers, 8 KV heads, head_dim 128; 160 KiB/token; table 0.67 / 5.37 / 21.47 / 42.90 GB; VRAM 8.1 / 12.8 / Q8 10.2 / 256k 18.2 GB; §6 7.63 / 9.65 / 12.33 GB → 31–38 / 24–30 / 19–23; measured Nemo Q5_K_M cross-check labelled.

### 6. `mistralai_Ministral-3-8B-Instruct-2512.md` — fixed (PASS)

- §6 measured cross-check: now "Ministral 3 8B's KV cache is close to, and slightly smaller than, Qwen3 8B's: 136 KiB/token here (34 layers × 4 KiB) vs 144 KiB/token for Qwen3 8B (36 layers × 4 KiB). So the Qwen3 8B measurements are a fair cross-check for long-context speed." ✓ The direction is now correct: 136 < 144.
- §2 params: now "8.9B total (HF repo listing): about 8.5B language model + 0.4B vision encoder = 8.9B; GGUF tensor table lists 8.5B" ✓ 8.5 + 0.4 = 8.9, and the 8.5B GGUF figure is the language model.
- Checked unchanged and correct: 136 KiB/token; table 0.57 / 4.56 / 18.25 / 36.50 GB; VRAM 6.3 / 10.3 / 24.0 GB; decode 5.77 and 9.76 GB → 41–50 / 24–30 / 24–30; §9 YaRN factor 16 from 16,384 explained; Qwen3 8B measured numbers labelled.

### 7. `mistralai_Magistral-Small-2509.md` — wording fix made (PASS)

- §6 last sentence now reads: "So this model is an \"occasional heavy reasoning\" model on this card, not a main worker." The typo ("his card") and the grammar slip are gone; the rest of the file is unchanged ✓
- No other change in the file. Round-1 PASS items still hold (160 KiB/token; 0.67 / 5.37 / 21.47 / 42.90 GB; 16–19 / 12–15 and 4–9 labelled; 4-9 tok/s in §11).

### 8. `deepseek-ai_DeepSeek-R1-Distill-Qwen-14B.md` — fixed (PASS)

- §5: now "So on 12 GB: 4k comfortable, about 48k-50k with Q4 KV cache (48k = 8.99 + 2.42 + 0.5 = 11.9 GB; 56k = 12.3 GB is over)". Check: 192 KiB/token → Q4 KV 48 KiB/token; 48k × 48 KiB = 2.25 GiB = 2.42 GB → 11.91 GB ✓; 56k = 2.62 GiB = 2.82 GB → 12.31 GB ✓; 50k = 2.52 GB → 12.01 GB (the edge) ✓
- §11: both lines changed: "on 12 GB only 4k-48k fits (Q4 KV cache at the top end)" and "reasoning sub-agent ... at 4k-48k" ✓ The old "32k" limit is gone.
- Checked unchanged and correct: 0.81 / 6.44 / 25.77 / 51.50 GB KV table; VRAM 10.3 / 15.9 GB, 128k Q4 15.9 GB; decode 9.80 / 10.60 / 15.43 GB → 24–29 / 22–27 / 15–19; BF16 29.6 GB, Q4_K_M 8.99 GB.

### 9. `deepseek-ai_DeepSeek-V3.2.md` — fixed (PASS)

- §2 params row: now "671B (model card PDF) / 685B in the HF safetensors (685.4B; the extra ~14B is the MTP module) | model card PDF; HF repo" ✓ The source now matches the value, and the 14B MTP difference explains 671 vs 685.
- §3: now has a benchmark table with 19 rows and scores (MMLU-Pro 85.0; GPQA Diamond 82.4; HLE 25.1 no tools / 40.8 with tools; AIME 2025 93.1; HMMT Feb/Nov 2025 92.5 / 90.2; IMOAnswerBench 78.3; LiveCodeBench 83.3; Codeforces 2386; SWE-bench Verified 73.1; SWE-bench Multilingual 70.2; Terminal-Bench 2.0 46.4; BrowseComp 51.4 / 67.6 with context management; BrowseComp-ZH 65.0; tau2-Bench 80.3; MCP-Universe 45.9; MCP-Mark 38.0; Tool-Decathlon 35.2; SimpleQA Verified 27.5). The rows cite Table 2 of arXiv 2512.02556 and link to it; SimpleQA Verified cites evals.report. The "not extracted" text is gone ✓
- Web check: the report's Table 2 (arxiv.org/html/2512.02556 and the paper PDF) shows MMLU-Pro 85.0, GPQA 82.4, HLE 25.1, AIME 2025 93.1, HMMT 92.5 / 90.2, LiveCodeBench 83.3, Codeforces 2386, SWE-bench Verified 73.1, Terminal-Bench 2.0 46.4, BrowseComp 51.4 without context management, BrowseComp-ZH 65.0, tau2-Bench 80.3 — all match the file. The GPT-5 comparison figures (MMLU-Pro 87.5, GPQA 85.7, AIME 94.6, LiveCodeBench 84.5, HLE 26.3, HMMT Feb 88.3) also match the table. The paper text confirms the 128K context and temperature 1.0 used for evaluation, as the file says.
- Checked unchanged and correct: §4 sizes (Q4_K_M 405.4 GB etc.), §5 KV 68.6 KiB/token + 7.6 KiB indexer, table 0.29 / 2.30 / 9.21 / 18.42 GB, hypothetical 10–13 tok/s, MIT licence.

## `_batch-2-done.md` — fixed (PASS)

- `google_gemma-4-12B.md` row: now "Q4_K_M 7.12 GB (UD-Q4_K_XL 7.37 GB)" ✓ matches the file.
- `google_gemma-4-26B-A4B-it.md` row: now "Q4_K_M 16.9 GB (Google QAT q4_0 14.44 GB)" ✓
- `google_gemma-4-31B-it.md` row: now "Q4_K_M 18.7 GB (Google QAT q4_0 17.65 GB)" ✓
- `mistralai_Ministral-3-14B-Reasoning-2512.md` row: now "Q4_K_M 8.24 GB fits 4k; 32k only with quantised KV (Q8 KV 11.4 GB, Q4 KV 10.1 GB)" ✓
- Ministral 3 8B and 14B rows: now "256K via YaRN scaling (factor 16 from 16,384)" for both ✓ (the 8B row also keeps "vision, tools").
- File names: now `google_gemma-3-12B-it.md` and `google_gemma-3-4B-it.md` (capital B) ✓ match the files on disk; repo ids stay lower case ✓
- DeepSeek-V3.2 row: "671B total per card (685B in HF safetensors, includes MTP), 37B active MoE" ✓; the limitation bullet now says the scores come from Table 2 of arXiv 2512.02556 and that the card image itself was not read ✓ matches the file.
- Other rows and the limitation notes are unchanged and still match the files (checked R1-Qwen-14B row "up to about 48k-50k only with Q4 KV" ✓, Nemo row "fits 4k and 32k (Q8 KV)" ✓).

## Result

7 of the 8 corrected model files pass, the Magistral typo fix passes, and `_batch-2-done.md` passes.

One file still needs work:

- `mistralai_Mistral-Nemo-Instruct-2407.md`, §9, first sentence: "On 12 GB about 32k fits at bf16 KV (12.8 GB, slightly over)". 32k with bf16 KV needs 12.8 GB, which is over the card; the bf16 limit is about 27k. Change it to about 27k and say 32k is over.

All other round-1 faults are fixed, and every edited sum and speed row re-checks.

**Batch 2 is not clean.** It becomes clean when the Nemo §9 sentence is fixed.

No file was changed during this audit.

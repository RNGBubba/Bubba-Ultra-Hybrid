# Audit — BaseResearch batch 2 (Gemma, Mistral, DeepSeek)

Audit date: December 17, 2026.

Scope: `_batch-2-done.md` and the 16 model files it lists (6 Gemma, 7 Mistral, 3 DeepSeek), plus the duplicate check against batch 5's `google_gemma-4-12B-it.md`.

Method: read-only. I read `_batch-2-done.md`, all 16 batch-2 files and the current `google_gemma-4-12B-it.md`. I re-did every KV cache and VRAM sum, re-ran every output speed row against the files' own 360 GB/s (× 0.65–0.80) formula, checked prompt-read figures against the method shown, and checked every required field. I checked the Gemma 4 configuration facts (layers, sliding/global split, KV heads, head dims, K=V, KV sharing, context, vocab) against the Hugging Face `config.json` listings and the DeepMind Gemma 4 code, and the KV/token figures against Raschka's KV-cache calculation page. I checked DeepSeek-V3.2 parameter counts against the model card PDF and the HF repo page, and the Unsloth fine-tune VRAM table.
No GPU was used, no model was loaded, and no model file was changed. Only this new file was added.

## Verdict summary

| # | File | Verdict | Faults | Correction pass? |
|---|---|---|---|---|
| 1 | `google_gemma-4-E4B-it.md` | **FAIL (minor)** | §5 KV 256k row low (4.12 → 4.32 GB); §6 "sits inside" sentence wrong for prompt average | Yes |
| 2 | `google_gemma-4-12B.md` | **PASS** | none (see duplicate section) | No |
| 3 | `google_gemma-4-26B-A4B-it.md` | **FAIL (minor)** | §5 global KV 12.5 KiB (2.5 KiB/layer) does not follow from §2 config; should be 10 KiB (210 KiB/token); rows and two totals follow | Yes |
| 4 | `google_gemma-4-31B-it.md` | **PASS** | none | No |
| 5 | `google_gemma-3-12B-it.md` | **FAIL (minor)** | §5 KV 256k row 17.00 → 17.5 GB; 256k Q4 row follows | Yes |
| 6 | `google_gemma-3-4B-it.md` | **FAIL (minor)** | §5 KV 256k row 5.23 → 5.5 GB; 256k Q4 row follows | Yes |
| 7 | `mistralai_Mistral-7B-Instruct-v0.3.md` | **PASS** | none (two notes only) | No |
| 8 | `mistralai_Mistral-Nemo-Instruct-2407.md` | **FAIL (minor)** | §5/§9 max-context claims understated (64k → ~105k with Q4 KV; 32k → ~54k with Q8 KV) | Yes |
| 9 | `mistralai_Mistral-Small-3.2-24B-Instruct-2506.md` | **PASS** | none | No |
| 10 | `mistralai_Ministral-3-8B-Instruct-2512.md` | **FAIL (minor)** | §6 says its KV is larger than Qwen3 8B (it is smaller: 136 vs 144 KiB/token); §2 8.4 + 0.4 = 8.8, not 8.9 | Yes |
| 11 | `mistralai_Ministral-3-14B-Reasoning-2512.md` | **PASS** | one note only | No |
| 12 | `mistralai_Magistral-Small-2509.md` | **PASS** | one wording note only | No |
| 13 | `mistralai_Devstral-Small-2507.md` | **PASS** | none | No |
| 14 | `deepseek-ai_DeepSeek-R1-Distill-Qwen-14B.md` | **FAIL (minor)** | §5 "about 32k with Q4 KV cache" → about 48k–50k | Yes |
| 15 | `deepseek-ai_DeepSeek-R1-Distill-Llama-8B.md` | **PASS** | none | No |
| 16 | `deepseek-ai_DeepSeek-V3.2.md` | **FAIL (minor)** | §3 has no benchmark scores (required field empty); §2 cites the model card for 685B, card PDF says 671B | Yes |
| — | `_batch-2-done.md` | **FAIL (minor)** | Q4 size figures mix Q4_K_M with QAT q4_0 for 3 Gemma files; Ministral 14B Q4 size; "256K native" for two YaRN models; file name case for the two Gemma 3 files | Yes |

FAIL (minor) means: all required sections are present and the main conclusions hold, but at least one number or sentence needs a small fix. Notes do not need a correction pass.

## Duplicate: `google_gemma-4-12B.md` (batch 2) vs `google_gemma-4-12B-it.md` (batch 5)

Both files cover the same weights (`google/gemma-4-12B-it`). Batch 2's file states this in its header and §1 and is written for base plus `-it`. Batch 5 wrote a second report for the `-it` twin. `_audit-batch-5.md` marked the batch-5 file FAIL (minor). The copy now on disk already has those fixes (unified totals 9.33 GB at 128k and 10.40 GB at 256k; headline 31–38 tok/s; MTP head 400M). Batch 2's file is internally correct. Below is what still disagrees, so the two can be merged.

**Agrees:**
- Licence and rules (Apache 2.0, notices, no trademark), 11.95B dense, 48 layers, 40 sliding layers (window 1024) + 8 global layers, global layers 1 KV head / head_dim 512 / K=V unified / p-RoPE 0.25, 262,144 context, vocab 262,144, tied embeddings.
- Sizes: BF16 23.8–23.92 GB, Q4_K_M 7.12 GB, UD-Q4_K_XL 7.37 GB, Q5_K_M 8.41 GB, Q6_K 9.79 GB, Q8_0 12.67–12.7 GB, mmproj 0.18 GB.
- KV: 320 MiB fixed sliding; 8 KiB/token global with K=V; unified KV 0.37 / 0.60 / 1.41 / 2.48 GB at 4k / 32k / 128k / 256k (batch 5's "unified" column).
- 4k decode estimate: 31–38 tok/s, both files.
- MTP size: **agrees now.** Batch 2: 400M-parameter drafter head, Q8_0 465 MB. Batch 5 (current): 400M, 465 MB / 0.47 GB (`mtp-gemma-4-12b-it.gguf`). The "328M-class" figure that `_audit-batch-5.md` flagged is no longer in the batch-5 file.
- Shared benchmarks (MMLU Pro 77.2, MMMLU 83.4, GPQA 78.8, AIME 2026 77.5, HLE 5.2, BBEH 53.0, LiveCodeBench v6 72.0, Codeforces 1659, Tau2 69.0, MRCR 43.4, CoVoST 38.5, FLEURS 0.069).

**Still disagrees:**
1. **256k fit.** Batch 2: fits, 7.12 + 2.48 + 0.5 = **10.1 GB**, "Yes, tight (about 1.9 GB left)", with K=V treated as fact. Batch 5: the main table uses the separate-K/V **upper bound** (4.63 GB KV → **12.55 GB**, "does not fit" on 11.0 GB usable) and keeps the unified-K/V case as a side note (2.48 GB KV → **10.40 GB**, "fits tight"); it also says 256k needs Q8 KV (10.24 GB) if K and V are stored separately. The KV figure agrees (2.48 GB unified). The totals differ only by the overhead (0.5 GB vs 0.8 GB) and the usable-VRAM assumption (12 GB vs 11 GB). The framing differs: batch 2 gives one answer ("fits tight"), batch 5 gives two (fits only if K=V is unified; otherwise Q8 KV).
2. **Prompt read speed.** Batch 2: 1,000–1,400 tok/s at 4k, 500–800 at 32k, 200–350 at 128k, 100–200 at 256k, calibrated on the measured RTX 3060 run (1,293 tok/s prompt, 38.7 tok/s output, rinrin.pages.dev). Batch 5: one figure only, **~430–750 tok/s prefill at short context** from the compute formula (51 TFLOPS × 20–35 % ÷ 2 × 11.96B), with no context rows and no measured anchor. The two differ by about 2×. The measured 1,293 tok/s supports batch 2's 4k band.
3. **Decode at 32k and 128k (same cause as the 256k framing).** Batch 2: 32k 30–37, 128k 27–34, 256k 24–30 (unified K=V). Batch 5: 32k 29–36, 128k 24–30 (separate-KV upper bound); its unified line at 128k (27–34) matches batch 2.
4. **Other differences to reconcile when merging (no arithmetic fault):** overhead 0.5 GB (batch 2) vs 0.8 GB (batch 5); QLoRA evidence — batch 2 interpolates ~8 GB minimum from the Unsloth table, batch 5 adds Google's official tuning table (~11 GB at 2k, "borderline"); batch 5 adds Q4_0 / IQ4_XS / Q3_K_M sizes and the official Google QAT repo note; batch 2 adds SciCode 38.0, Terminal Bench Hard 18.0, IFEval 97.2 / IFBench 74.0, MMMU Pro 69.1 / MATH-Vision 79.7 (batch 5 omits them); role verdict — batch 2 "strong candidate for the main brain", batch 5 "multimodal sidecar / sub-agent".

Merge note: keep one report. If `google_gemma-4-12B.md` survives, add batch 5's Google tuning-table QLoRA figure, the separate-K/V upper bound and the extra quant sizes; if `google_gemma-4-12B-it.md` survives, add batch 2's prompt bands, the 1,293 tok/s measurement and the four missing benchmark rows.

## What I re-checked and found correct

- **Required fields.** All 16 files have: repo id, author, release date, licence with rename/redistribute rules, params total/active, architecture, context, vocab/tokenizer, benchmarks with source links (or a sourced "not published" row), bf16 and Q4 sizes, KV at 4k/32k/128k/256k with formula and dtype, total VRAM at 4k and 32k (and more), output and prompt speeds labelled as estimates with the bandwidth formula shown, edit list, what it already has, limits, fine-tune on the 12 GB card, the six Bubba skills plus sidecar fit, and a source list. `DeepSeek-V3.2.md` is the only file whose benchmark section has no numbers (see fault 16).
- **Licences.** Gemma 3 files correctly say Gemma Terms of Use (not Apache 2.0) with the notice and prohibited-use duties; Gemma 4 files correctly say Apache 2.0; Mistral files say Apache 2.0 with the gated-repo note; R1-Qwen-14B correctly says MIT plus the Apache 2.0 Qwen2.5 base; R1-Llama-8B correctly says MIT plus Llama 3.1 Community License and the "Llama" derivative-name rule; DeepSeek-V3.2 correctly says MIT.
- **KV bytes per token.** Every file's formula and per-layer arithmetic is correct:

| File | Bytes/token | Check |
|---|---|---|
| gemma-4-E4B-it | 56 KiB (KV-shared: 24 layers) | 20 sliding × 2 KiB (capped 512) + 4 global × 4 KiB |
| gemma-4-12B | 328 KiB (320 fixed + 8) | 40 × 8 KiB (capped 1024) + 8 × 1 KiB (K=V) |
| gemma-4-26B-A4B-it | **210 KiB** (200 fixed + 10); file says 212.5 | 25 × 8 KiB + 5 × 2 KiB (K=V); see fault 3 |
| gemma-4-31B-it | 840 KiB (800 fixed + 40) | 50 × 16 KiB + 10 × 4 KiB (K=V) |
| gemma-3-12B-it | 64 KiB/token + 320 MiB fixed | 8 global × 8 KiB; 40 sliding capped |
| gemma-3-4B-it | 20 KiB/token + 116 MiB fixed | 5 global × 4 KiB; 29 sliding capped |
| Mistral-7B-Instruct-v0.3 | 128 KiB | 32 × 4 KiB |
| Mistral-Nemo-Instruct-2407 | 160 KiB | 40 × 4 KiB |
| Mistral-Small-3.2-24B | 160 KiB | 40 × 4 KiB |
| Ministral-3-8B-Instruct-2512 | 136 KiB | 34 × 4 KiB |
| Ministral-3-14B-Reasoning-2512 | 160 KiB | 40 × 4 KiB |
| Magistral-Small-2509 | 160 KiB | 40 × 4 KiB |
| Devstral-Small-2507 | 160 KiB | 40 × 4 KiB |
| R1-Distill-Qwen-14B | 192 KiB | 48 × 4 KiB |
| R1-Distill-Llama-8B | 128 KiB | 32 × 4 KiB |
| DeepSeek-V3.2 | 68.6 KiB + 7.6 KiB indexer (estimate) | 61 × (512 + 64) × 2 = 70,272 B; 128 × 61 = 7,808 B |

- **KV cache tables.** Every 4k/32k/128k row in all 16 files is correct (GiB→GB conversion included), with these exceptions: E4B 256k, 26B-A4B global part, Gemma 3 12B 256k, Gemma 3 4B 256k. The 128k/256k extrapolated rows are marked as such.
- **VRAM totals.** Every 4k and 32k total matches `weights + KV + 0.5` in all 16 files (for example E4B 4.98 + 0.09 + 0.5 = 5.57; 31B 18.7 + 2.18 + 0.5 = 21.38; R1-Llama 4.92 + 4.29 + 0.5 = 9.71; V3.2 405.4 + 0.29 ≈ 406 GB, not runnable on 44 GB). The high 256k rows in 26B-A4B and the two Gemma 3 files follow the KV fault above. The Q8/Q4 KV rows (128k/256k) and the smaller-quant rows are correct elsewhere.
- **Speed math (360 GB/s × 0.65–0.80 = 234–288 GB/s).** Every decode row matches 234–288 ÷ bytes read: 12B 31–38 / 30–37 / 27–34 / 24–30 and MTP 43–84; E4B 46–57 (full file) and 42–52 / 33–40; 31B 12–15 / 11–14; Gemma 3 12B 30–36 / 24–29 / 25–30 (Q4 KV); Gemma 3 4B 87–107 / 71–88 / 44–54; 7B 47–58 / 27–33; Nemo 31–38 / 24–30 (Q8) / 19–23 (bf16); Small 3.2 16–19 / 12–15; Ministral 8B 41–50 / 24–30; Ministral 14B 26–32 / 21–26 (Q8) / 17–21 (bf16); Magistral and Devstral 16–19 / 12–15; R1-Qwen-14B 24–29 / 22–27 (Q4) / 15–19 (bf16); R1-Llama-8B 43–53 / 25–31; V3.2 10–13 (22.7 GB active read). No estimate row exceeds the 360 GB/s ceiling. The offload cases (26B-A4B Case A 10–25, 31B 3–6, Small 3.2 / Magistral / Devstral 4–9, 26B-A4B Case B 50–100) are labelled as estimates. Measured third-party values are labelled and all stay under 360 GB/s (38.7 × 7.49 = 290 GB/s; 29.4 × 9.8 = 288; 55.2 × 5.77 = 319).
- **Gemma 4 config facts (checked online).** Config listings and the DeepMind code confirm: E4B 42 layers (7 global), window 512, 2 KV heads local and global, head dims 256/512, `num_kv_shared_layers` 18; 12B 48 layers (8 global), 16 Q / 8 KV local, 1 global KV head, head dims 256/512, K=V global; 26B-A4B 30 layers (5 global), 16 Q heads, hidden 2816, 128 experts of 704 with 8 routed, 8 KV local / 2 global, head dims 256/512, K=V global, `num_kv_shared_layers` 0; 31B 60 layers (10 global), 32 Q heads, 16 / 4 KV, head dims 256/512, K=V global. All match the files. Raschka's KV-cache calculation page gives 56 KiB (E4B), 328 KiB (12B), 210 KiB (26B-A4B) and 840 KiB (31B); the first, second and fourth match the files.
- **Gemma 4 arithmetic cross-checks.** 12B int8 32k (0.28 GB) matches half of 0.60 GB; 31B int8 32k (1.10) matches half of 2.18; 26B-A4B int8 32k (0.28) matches half of the corrected 0.55 GB (the file's 0.63 gives 0.31, which is why it said "close").
- **DeepSeek facts (checked online).** The DeepSeek V3.2 model card PDF says 671B total / 37B active and 128K context; the HF repo page lists "685B params" (main model plus the MTP module). The file's config facts (61 layers, MLA 512 + 64, DSA indexer 128 × 61, `index_topk` 2048, vocab 129,280, 163,840 config context) match the linked sources. The R1-distill benchmark rows (Qwen-14B: AIME 69.7, MATH-500 93.9, GPQA 59.1, LCB 53.1, Codeforces 1481; Llama-8B: 50.4, 89.1, 49.0, 39.6, 1205) are the published R1 distillation table values.
- **Unsloth fine-tune table.** The rows quoted in the files match: 3B 3.5/8, 7B 5/19, 8B 6/22, 9B 6.5/24, 11B 7.5/29, 14B 8.5/33, 27B 22/64, 32B 26/76 (GB, QLoRA/LoRA). The Gemma 4 guide quotes (E4B 10 GB QLoRA, 17 GB LoRA; 31B 22 GB; 26B-A4B LoRA > 40 GB, MoE QLoRA not recommended) match the files.
- **Benchmark sources.** Gemma 4/3 rows cite the Google model card / tech report; Mistral rows cite the model cards; the Gemma 3 Arena Hard / WildBench rows cite the Ministral 3 card as third-party comparison and say so. The files that say "no benchmark table" (Mistral-7B v0.3) or "no coding/agentic numbers" (Nemo, Devstral, Ministral 3) state this correctly.
- **`_index.md` and `_progress.md`.** Batch 2 did not touch them (the done note says so). Both now state that batches 2–5 are done, that there are 65 non-Qwen files, and that `google_gemma-4-12B-it.md` duplicates `google_gemma-4-12B.md`. No batch-2 fault there.

## Faults by file

### 1. `google_gemma-4-E4B-it.md` — FAIL (minor)

- §5 KV table, 256k row: **4.12 GB is low.** "20 MiB + 4096 MiB" = 4,116 MiB = **4,316 MB = 4.32 GB** (the same conversion used in every other row). The 4k (0.09), 32k (0.56) and 128k (2.17) rows are correct.
- §6, measured cross-check: "average 53.4 tok/s, peak 103.8 tok/s, average prompt processing 890.9 tok/s. That sits inside the estimate range." The decode numbers sit inside 50–80 at 4k, but the prompt average (890.9 tok/s, across 9 GPUs) is **below** the file's 4k prompt estimate of 1,500–3,000 tok/s. The sentence overstates the match.
- Checked OK: per-layer 2 KiB sliding / 4 KiB global; fixed sliding 20 MiB; VRAM 5.6 / 6.0 / 7.7 GB; decode 46–57 and 42–52 / 33–40; core figures 7.6B effective bytes estimate labelled; BF16 15.1 GB, Q4_K_M 4.98 GB; E4B QLoRA 10 GB / LoRA 17 GB.

**One fix needed:** change the 256k KV row to **4.32 GB**, and limit the "sits inside the estimate range" sentence to the decode numbers (or say the 9-GPU prompt average is below the 3060 4k prompt estimate).

### 2. `google_gemma-4-12B.md` — PASS

- KV 328 KiB/token long-context (320 MiB fixed + 8 KiB/token); table 0.37 / 0.60 / 1.41 / 2.48 GB; VRAM 8.0 / 8.2 / 9.0 / 10.1 GB and 8.9 GB with Q8 KV at 256k all match.
- Speed: 7.49 / 7.72 / 8.53 / 9.60 GB → 31–38 / 30–37 / 27–34 / 24–30; MTP 43–84 labelled; measured 38.7 tok/s / 1,293 prompt labelled and sits at the top of the band.
- Config facts (48 layers, 40 + 8, K=V global, 1 global KV head, head dim 512, p-RoPE 0.25) confirmed online; BF16 23.8 GB, Q4_K_M 7.12 GB; Apache 2.0; QLoRA text matches the Unsloth table.
- Notes only: the 256k fit relies on K=V unified (the card states it); batch 5 adds Google's ~11 GB QLoRA figure (see duplicate section).

**Missing:** nothing. No fix needed.

### 3. `google_gemma-4-26B-A4B-it.md` — FAIL (minor)

- §5: "Global: Raschka's total is 212.5 KiB/token, so global layers add 212.5 − 200 = **12.5 KiB/token** (5 layers, about **2.5 KiB per layer** per token)." This does not follow from §2's own config (global layers: 2 KV heads, head_dim 512, K=V unified): 2 KV heads × 512 dim × 1 (K=V) × 2 bytes = **2 KiB per layer** → 5 layers = **10 KiB/token** → total **210 KiB/token**. That is also the value on Raschka's current KV-cache calculation page ("210 KiB for Gemma 4 26B-A4B"); the 212.5 figure is from an older gallery entry. The file's own tech-report cross-check fits 210 better: 32k = 0.55 GB, half = 0.27 ≈ the report's 0.28 GB int8 (the file got 0.31 from 0.63).
- §5 KV table rows (200 MiB fixed sliding + 10 KiB × tokens):
  - 4k: 200 + 40 = 240 MiB = **0.25 GB** (file 0.26).
  - 32k: 200 + 320 = 520 MiB = **0.55 GB** (file 0.63).
  - 128k: 200 + 1280 = 1480 MiB = **1.55 GB** (file 1.89).
  - 256k: 200 + 2560 = 2760 MiB = **2.89 GB** (file 3.57).
- §5 VRAM table, 256k row: 16.9 + 2.89 + 0.5 = **20.3 GB** (file 21.0). The 4k row (17.7) and 32k row (18.0) are unchanged (17.65 and 17.95).
- §5 smaller-quant table, UD-IQ2_M 128k row: 10.0 + 1.55 + 0.5 = **12.1 GB** (file 12.4). The other rows (10.8, 11.1, 12.2) are unchanged.
- §6 Case B: "KV 0.26 GB" → 0.25 GB, and the bytes read is ~1.45 GB (still "~1.5 GB"); the 50–100 / 45–95 estimates stand.
- Checked OK: layers 30, 25 sliding + 5 global, 16 Q heads, 8 KV local / 2 global, head dims 256/512, K=V, hidden 2816, 128 experts of 704, 8 routed, 3.8B active, 262,144 context, vocab 262,144; sliding per layer 8 KiB; BF16 50.5 GB, Q4_K_M 16.9 GB, QAP q4_0 14.44 GB; MTP 430M, 462 MB; benchmarks; fine-tune (not feasible on 12 GB).

**One fix needed:** in §5 replace 212.5 / 12.5 KiB (2.5 KiB per layer) with **210 KiB/token (10 KiB = 5 × 2 KiB)**, change the rows to **0.25 / 0.55 / 1.55 / 2.89 GB**, the 256k total to **20.3 GB**, the IQ2_M 128k total to **12.1 GB**, and the §6 "0.26 GB" to 0.25 GB.

### 4. `google_gemma-4-31B-it.md` — PASS

- KV 840 KiB/token (800 MiB fixed + 40 KiB/token); table 1.01 / 2.18 / 6.21 / 11.58 GB; VRAM 20.2 / 21.4 / 30.8 GB and QAT 4k 19.2 GB all match.
- Speed: 19.71 and 20.88 GB → 12–15 and 11–14 (hypothetical full GPU); offload 3–6 labelled as estimate; prompt bands labelled.
- Config (60 layers, 50 + 10, 32 Q, 16/4 KV, head dims 256/512, K=V) and Raschka 840 KiB confirmed; BF16 62.5/64.0 GB, Q4_K_M 18.7 GB, QAT 17.65 GB; benchmarks with links; Unsloth 32B rows.

**Missing:** nothing. No fix needed.

### 5. `google_gemma-3-12B-it.md` — FAIL (minor)

- §5 KV table, 256k row: **17.00 GB is low.** 320 MiB + 16,384 MiB = 16,704 MiB = **17,516 MB = 17.5 GB**. (The 128k row 8.90 GB is fine; 8,512 MiB = 8.93 GB.)
- §5 VRAM table, 256k row: with the corrected KV, Q4 KV is 17.5/4 = **4.38 GB**, so 7.3 + 4.38 + 0.5 = **12.2 GB** (file 12.1 with 4.25).
- Checked OK: 48 layers, 40 sliding + 8 global (every 6th), 8 KiB/layer, 320 MiB fixed, 64 KiB/token; 4k 0.60, 32k 2.48, 128k 8.90 GB; VRAM 8.4 / 10.3 / 16.7 GB, 128k Q8 12.3 and Q4 10.0 GB; speed 30–36 / 24–29 / 25–30; Gemma Terms of Use wording; BF16 23.5 GB, Q4_K_M 7.3 GB; Unsloth 11B/14B rows.

**One fix needed:** change the §5 256k KV row to **~17.5 GB** and the 256k Q4 row to **4.38 (Q4 KV) → 12.2 GB**.

### 6. `google_gemma-3-4B-it.md` — FAIL (minor)

- §5 KV table, 256k row: **5.23 GB is low.** 116 MiB + 5,120 MiB = 5,236 MiB = **5,490 MB = 5.5 GB**. (The 128k row 2.80 GB is fine; 2,676 MiB = 2.81 GB.)
- §5 VRAM table, 256k row: with the corrected KV, Q4 KV is 5.49/4 = **1.37 GB**, so 2.49 + 1.37 + 0.5 = **4.4 GB** (file 4.3 with 1.31).
- Checked OK: 34 layers, 29 sliding + 5 global, 4 KiB/layer, 116 MiB fixed, 20 KiB/token; 4k 0.21, 32k 0.79, 128k 2.80 GB; VRAM 3.2 / 3.8 / 5.8 GB; speed 87–107 / 71–88 / 44–54; Gemma Terms of Use; BF16 7.77 GB, Q4_K_M 2.49 GB; Unsloth 3B/7B rows and kojen figures labelled.

**One fix needed:** change the §5 256k KV row to **~5.5 GB** and the 256k Q4 row to **1.37 (Q4 KV) → 4.4 GB**.

### 7. `mistralai_Mistral-7B-Instruct-v0.3.md` — PASS

- KV 128 KiB/token; table 0.54 / 4.29 / 17.18 / 34.40 GB; VRAM 5.4 / 9.2 GB, 128k Q4 9.2, 256k Q4 13.5 GB all match.
- Speed: 4.94 and 8.69 GB → 47–58 and 27–33; measured llama 7B Q4_0 2,111–2,408 prompt / 72.1–76.9 output cited from the llama.cpp scoreboard and labelled.
- Config (32 layers, 32 Q / 8 KV, head_dim 128, 32K context, 32,768 vocab) correct; Apache 2.0 with gated-repo note; Unsloth 7B row.
- Notes only: §4 Q4_K_M (~4.4 GB) and Q8_0 (~7.7 GB) are labelled estimates because bartowski returned HTTP 401 (the done note records this); §3 says correctly that the model card has no benchmark table.

**Missing:** nothing. No fix needed.

### 8. `mistralai_Mistral-Nemo-Instruct-2407.md` — FAIL (minor)

- §5 VRAM table, 128k row: "No. **About 64k max with Q4 KV** (6.96 + 2.69 + 0.5 = 10.2 GB)". With the file's own numbers the 12 GB budget is 12 − 6.96 − 0.5 = 4.54 GB; Q4 KV is 40 KiB/token, so 4.54 GB ÷ 40 KiB ≈ **106k tokens** (96k = 6.96 + 4.03 + 0.5 = 11.5 GB fits; 108k = 11.98 GB is the edge). 64k is 1.7× too low.
- §9: "On 12 GB only **about 32k fits with Q8 KV**, about 64k with Q4 KV." Q8 KV is 80 KiB/token → 4.54 GB ÷ 80 KiB ≈ **54k** (48k = 6.96 + 4.03 + 0.5 = 11.5 GB fits). "About 32k" is 1.7× too low.
- Checked OK: 40 layers, 8 KV heads, head_dim 128; 160 KiB/token; table 0.67 / 5.37 / 21.47 / 42.90 GB; VRAM 8.1 / 12.8 / Q8 10.2 (10.15) / Q4 128k 12.8 / 256k 18.2 GB; speed 7.63 / 9.65 / 12.33 GB → 31–38 / 24–30 / 19–23; measured Nemo Q5_K_M cross-check labelled; Apache 2.0; BF16 24.4 GB estimate and Q4_K_M 6.96 GB; Unsloth 11B/14B rows.

**One fix needed:** change §5 "about 64k max with Q4 KV" to **about 100k (96k = 6.96 + 4.03 + 0.5 = 11.5 GB)** and §9 to **about 54k with Q8 KV (48k = 11.5 GB), about 100k with Q4 KV**; update §11 if it repeats the limit.

### 9. `mistralai_Mistral-Small-3.2-24B-Instruct-2506.md` — PASS

- KV 160 KiB/token; table 0.67 / 5.37 / 21.47 / 42.90 GB; VRAM 15.5 / 20.2 / 36.3 GB; UD-Q2_K_XL 4k 10.5 and 32k 15.2; Q3_K_M 4k 12.6 GB; speed Case A 16–19 / 12–15, Case B 4–9 labelled; prompt bands labelled.
- Config (40 layers, 8 KV heads, head_dim 128, 131,072 context, Tekken 128K vocab, Pixtral vision) correct; Apache 2.0; BF16 47.2 GB, Q4_K_M 14.33 GB; benchmarks with card link; Unsloth 4-bit build and 14B/27B rows.

**Missing:** nothing. No fix needed.

### 10. `mistralai_Ministral-3-8B-Instruct-2512.md` — FAIL (minor)

- §6 measured cross-check: "Ministral 3 8B has a **larger** KV cache than Qwen3 8B (136 KiB/token, full attention) so its long-context numbers are at the low end." This is backwards: Qwen3 8B has 36 layers × 8 KV heads × 128 × 4 = **144 KiB/token**, which is larger than 136 KiB/token (it is also the value in our audited `Qwen_Qwen3-8B.md` and on Raschka's page).
- §2: "8.4B language model + 0.4B vision encoder = **8.9B**". 8.4 + 0.4 = 8.8. (The HF repo count of 8.9B is fine; the split shown does not add up.)
- Checked OK: 34 layers, 8 KV heads, head_dim 128; 136 KiB/token; table 0.57 / 4.56 / 18.25 / 36.50 GB; VRAM 6.3 / 10.3 / 24.0 GB, 128k Q8 14.8 and Q4 10.3, 256k Q4 14.8 GB; speed 5.77 and 9.76 GB → 41–50 / 24–30 / 24–30; Qwen3 8B measured numbers (1,697 / 55.2 at 4k; 1,119 / 42.0 at 16k; 765 / 31.9 at 32k) labelled; YaRN factor 16 from 16,384 explained; BF16 17 GB (16.99), Q4_K_M 5.2 GB; Apache 2.0; Unsloth 8B/9B rows.

**One fix needed:** change the §6 sentence to say Ministral 3 8B's 136 KiB/token KV is **close to (slightly smaller than) Qwen3 8B's 144 KiB/token**, so the Qwen3 8B measurements are a fair cross-check; and make the §2 split add up (for example "8.9B total, about 8.5B language model + 0.4B vision").

### 11. `mistralai_Ministral-3-14B-Reasoning-2512.md` — PASS

- KV 160 KiB/token; table 0.67 / 5.37 / 21.47 / 42.90 GB; VRAM 9.4 / 14.1 GB (Q8 11.4, Q4 10.1), 128k Q4 14.1, 256k Q4 19.5 GB; speed 8.91 / 10.93 / 13.61 GB → 26–32 / 21–26 / 17–21; measured Qwen3 14B and R1 14B cross-checks labelled.
- Config (40 layers, 8 KV heads, YaRN factor 16 from 16,384), BF16 27 GB, Q4_K_M 8.24 GB, Apache 2.0, benchmarks, Unsloth 14B row.
- One note only (not a fault): §5/§11 "about 64k max with Q4 KV" is conservative — the formula allows ~76k on 12 GB (at 64k the total is 11.4 GB).

**Missing:** nothing. No fix needed.

### 12. `mistralai_Magistral-Small-2509.md` — PASS

- KV 160 KiB/token; table 0.67 / 5.37 / 21.47 / 42.90 GB; VRAM 15.5 / 20.2 / 36.3 GB; UD-Q2_K_XL 4k 10.5 / 32k 15.2; speed Case A 16–19 / 12–15, Case B 4–9 labelled; 40k degradation warning carried from the card.
- Config, BF16 47.2 GB, Q4_K_M 14.3 GB, Apache 2.0, Magistral 2509 benchmarks, Unsloth 4-bit build and 14B/27B rows.
- One wording note only: §6 last sentence has a typo and a grammar slip — "a \"occasional heavy reasoning\" model on **his** card" should be "an \"occasional heavy reasoning\" model on **this** card". Optional fix.

**Missing:** nothing. No fix needed (the typo is optional).

### 13. `mistralai_Devstral-Small-2507.md` — PASS

- KV 160 KiB/token; table 0.67 / 5.37 / 21.47 / 42.90 GB; VRAM 15.5 / 20.2 / 36.3 GB; speed Case A 16–19 / 12–15, Case B 4–9 labelled.
- Config (40 layers, hidden 5120, intermediate 32,768, text only, vision encoder removed), SWE-bench Verified 53.6% with card link, BF16 47.2 GB, Q4_K_M 14.3 GB, Apache 2.0, Unsloth 4-bit build and 14B/27B rows.

**Missing:** nothing. No fix needed.

### 14. `deepseek-ai_DeepSeek-R1-Distill-Qwen-14B.md` — FAIL (minor)

- §5: "So on 12 GB: 4k comfortable, **about 32k with Q4 KV cache**." With the file's numbers the budget is 12 − 8.99 − 0.5 = 2.51 GB; Q4 KV is 192/4 = 48 KiB/token, so 2.51 GB ÷ 48 KiB ≈ **50k tokens** (48k = 8.99 + 2.42 + 0.5 = 11.9 GB fits; 56k = 12.3 GB is over). 32k is 1.55× too low.
- Checked OK: 48 layers, 8 KV heads, head_dim 128, vocab 152,064; 192 KiB/token; table 0.81 / 6.44 / 25.77 / 51.50 GB; VRAM 10.3 / 15.9 GB (Q8 12.7, Q4 11.1), 128k Q4 15.9 GB; speed 9.80 / 10.60 / 15.43 GB → 24–29 / 22–27 / 15–19; measured R1 14B 29.4 and Qwen3 14B cross-checks labelled; benchmarks (AIME 69.7/80.0, MATH-500 93.9, GPQA 59.1, LCB 53.1, Codeforces 1481); MIT + Apache 2.0 base; Q4_K_M 8.99 GB; Unsloth 14B row.

**One fix needed:** change "about 32k with Q4 KV cache" to **about 48k–50k with Q4 KV cache** (and §11 "only 4k–32k fits" to 4k–48k).

### 15. `deepseek-ai_DeepSeek-R1-Distill-Llama-8B.md` — PASS

- KV 128 KiB/token; table 0.54 / 4.29 / 17.18 / 34.40 GB; VRAM 6.0 / 9.7 / 128k Q4 9.7 / 256k Q4 14.0 GB; speed 5.46 and 9.21 GB → 43–53 / 25–31 / 25–31; measured Llama 3.1 8B cross-check labelled.
- Config (32 layers, 32 Q / 8 KV, head_dim 128, RoPE theta 500k with Llama-3 scaling, vocab 128,256), benchmarks (AIME 50.4/80.0, MATH-500 89.1, GPQA 49.0, LCB 39.6, Codeforces 1205), MIT + Llama 3.1 licence with correct "Llama" naming rule and 700M MAU clause, BF16 16.07 GB, Q4_K_M 4.92 GB, Unsloth 8B row.

**Missing:** nothing. No fix needed.

### 16. `deepseek-ai_DeepSeek-V3.2.md` — FAIL (minor)

- §3: **no benchmark scores.** The section says the card publishes results as an image and "Numeric values were not extracted in this session"; the table says "not extracted". The required field "benchmark scores with sources" is empty; only the news claims are quoted. The sources are already in the file (HF repo, launch news, card PDF).
- §2, params row: "685B (685.4B) | **model card** / selfhost.directory / openmodeldrops". The file's own §12 says the model card PDF gives "671B/37B", and the card PDF indeed says "671B parameters, of which 37B are activated for each token". The 685B figure is the HF repo safetensors count ("685B params", main model plus the 14B MTP module). The citation is wrong.
- Checked OK: 61 layers (3 dense first), 256 + 1 experts, 8 routed, MLA 512/1536/128/64/128, DSA indexer 64 heads × 128 with top-2048, 1 MTP layer, 163,840 config context / 128K card, vocab 129,280, FP8 source; MLA KV (512 + 64) × 2 = 1,152 B/layer × 61 = 70,272 B = 68.6 KiB/token; indexer 128 × 61 = 7,808 B = 7.6 KiB; table 0.29 / 2.30 / 9.21 / 18.42 GB bf16, FP8 halves, indexer 0.03 / 0.26 / 1.02 / 2.05 GB; ~406 GB total at 4k; Q4_K_M 405.4 GB, smallest 161.28 GB; hypothetical 10–13 tok/s (22.7 GB active read); MIT; fine-tune not feasible.

**One fix needed:** fill §3 with the headline scores from the DeepSeek-V3.2 model card image or technical report (with the link), and change §2 to "**671B (model card PDF; 685B in the HF safetensors, includes the MTP module)**" with sources "model card PDF / HF repo".

## `_batch-2-done.md` — FAIL (minor)

- 16 rows, one per model file, and all 16 file names are present. Repo ids, params and the fit notes match the files, except:
  - `google_gemma-4-12B.md` row: "Q4 about **7.4 GB**". The file gives Q4_K_M **7.12 GB** (7.37 GB is UD-Q4_K_XL).
  - `google_gemma-4-26B-A4B-it.md` row: "Q4 about **14.4 GB** so not a clean 12 GB fit". The file gives Q4_K_M **16.9 GB**; 14.44 GB is the Google QAT q4_0 file. The fit conclusion (needs offload) still holds.
  - `google_gemma-4-31B-it.md` row: "Q4 **17.65 GB**". The file gives Q4_K_M **18.7 GB**; 17.65 GB is the Google QAT q4_0 file.
  - `mistralai_Ministral-3-14B-Reasoning-2512.md` row: "Q4 about **8.5 GB** fits 4k, tight at 32k". The file gives Q4_K_M **8.24 GB**, and at 32k it fits only with Q8/Q4 KV (bf16 KV is 14.1 GB).
  - `mistralai_Ministral-3-8B-Instruct-2512.md` row: "**256K native**". The file says 256K comes from YaRN scaling (factor 16, original max 16,384), "native-ish (YaRN)". Same wording for the 14B row ("256K native"): its file also says YaRN factor 16 from 16,384.
  - File names written `google_gemma-3-12b-it.md` and `google_gemma-3-4b-it.md`; the files on disk are `google_gemma-3-12B-it.md` and `google_gemma-3-4B-it.md` (capital B; the repo ids `google/gemma-3-12b-it` / `google/gemma-3-4b-it` are correct in lower case). This only works on a case-insensitive file system.
- Checked OK: "16 model reports", "`_index.md` and `_progress.md` were not touched" (true), the "0.5 GB assumed runtime buffer" statement (true for all 16 files), the "all tok/s are estimates unless marked measured" statement, and the limitation notes (Gemma 4 card/tech report, Gemma 3 mirrors, DeepSeek-V3.2 benchmarks not extracted, Mistral-7B 401 and no benchmark table, J-Space not provided).

**One fix needed:** correct the Q4 figures (12B 7.12 GB; 26B-A4B 16.9 GB with QAT 14.44 GB; 31B 18.7 GB with QAT 17.65 GB; Ministral 14B 8.24 GB and "32k only with quantised KV"), change "256K native" to "256K via YaRN" for Ministral 3 8B and 14B, and fix the two Gemma 3 file names to capital B.

## Files that need a correction pass

1. `google_gemma-4-E4B-it.md` — §5 256k KV 4.32 GB; §6 limit "sits inside the estimate range" to decode.
2. `google_gemma-4-26B-A4B-it.md` — §5 global KV 10 KiB/token (2 KiB/layer), 210 KiB/token total; rows 0.25 / 0.55 / 1.55 / 2.89 GB; 256k total 20.3 GB; IQ2_M 128k 12.1 GB; §6 0.25 GB.
3. `google_gemma-3-12B-it.md` — §5 256k KV ~17.5 GB; 256k Q4 4.38 GB → 12.2 GB.
4. `google_gemma-3-4B-it.md` — §5 256k KV ~5.5 GB; 256k Q4 1.37 GB → 4.4 GB.
5. `mistralai_Mistral-Nemo-Instruct-2407.md` — §5/§9/§11 max context ~105k (Q4 KV) and ~54k (Q8 KV).
6. `mistralai_Ministral-3-8B-Instruct-2512.md` — §6 KV comparison with Qwen3 8B (136 vs 144 KiB/token); §2 param split adds to 8.8, not 8.9.
7. `deepseek-ai_DeepSeek-R1-Distill-Qwen-14B.md` — §5/§11 "about 32k" → about 48k–50k with Q4 KV.
8. `deepseek-ai_DeepSeek-V3.2.md` — §3 add benchmark scores with link; §2 params 671B card / 685B HF (includes MTP).
9. `_batch-2-done.md` — Q4 figures for the 12B, 26B-A4B, 31B and Ministral 14B rows; "256K via YaRN" for Ministral 8B and 14B; Gemma 3 file name case.
10. Duplicate (merge pass, not a fault in batch 2's file): `google_gemma-4-12B.md` and `google_gemma-4-12B-it.md` — reconcile 256k-fit framing, prompt speed, overhead and the extras listed in the Duplicate section, then keep one file.

Files that passed (no correction pass): `google_gemma-4-12B.md` (merge note above), `google_gemma-4-31B-it.md`, `mistralai_Mistral-7B-Instruct-v0.3.md` (two notes), `mistralai_Mistral-Small-3.2-24B-Instruct-2506.md`, `mistralai_Ministral-3-14B-Reasoning-2512.md` (one note), `mistralai_Magistral-Small-2509.md` (one wording note), `mistralai_Devstral-Small-2507.md`, `deepseek-ai_DeepSeek-R1-Distill-Llama-8B.md`.

No model file was changed during this audit.

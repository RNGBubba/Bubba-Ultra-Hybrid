# Audit — BaseResearch batch 5 (Nemotron, MiniCPM, Ornith, Hy-MT, Cohere, Falcon, InternLM, Yi, Baichuan, StableLM + 2026 surprises)

Audit date: December 17, 2026. Scope: `_batch-5-done.md` and the 20 model files it lists, plus the duplicate check against the folder.

Method: read-only. I read `_batch-5-done.md` and all 20 model files, re-did every KV cache, Mamba/GDN state and VRAM sum, re-ran the output speed rows against the files' own 360 GB/s (× 0.65–0.80) formula, checked prompt-read estimates against the F_eff/(2 × active) method, checked licence tags and parameter counts against the Hugging Face API and licence texts where a claim looked uncertain, and checked the Unsloth fine-tune VRAM table. No GPU was used, no model was loaded, and no model file was changed. Only this new file was added.

## Verdict summary

| # | File | Verdict | Faults | Correction pass? |
|---|---|---|---|---|
| 1 | `nvidia_NVIDIA-Nemotron-Nano-9B-v2.md` | **PASS** | none | No |
| 2 | `nvidia_NVIDIA-Nemotron-3-Nano-4B-BF16.md` | **PASS** | one note only | No |
| 3 | `nvidia_NVIDIA-Nemotron-3-Nano-30B-A3B-BF16.md` | **PASS** | none | No |
| 4 | `openbmb_MiniCPM5-15B-A2.5B.md` | **FAIL (minor)** | decode range mixes two bases | Yes |
| 5 | `openbmb_MiniCPM4-8B.md` | **PASS** | one optional note | No |
| 6 | `ornith-ai_Ornith-1.5-9B.md` | **FAIL (minor)** | 1M KV number wrong | Yes |
| 7 | `tencent_Hy-MT3-7B.md` | **PASS** | none | No |
| 8 | `CohereLabs_c4ai-command-r7b-12-2024.md` | **PASS** | none | No |
| 9 | `CohereLabs_command-a-plus-05-2026-bf16.md` | **PASS** | none | No |
| 10 | `CohereLabs_North-Mini-Code-1.0.md` | **FAIL (minor)** | decode rows omit sliding KV | Yes |
| 11 | `tiiuae_Falcon-H1-7B-Instruct.md` | **PASS** | one note only | No |
| 12 | `tiiuae_Falcon-H1R-7B.md` | **PASS** | one note only | No |
| 13 | `internlm_internlm3-8b-instruct.md` | **FAIL (minor)** | 4k decode range wrong | Yes |
| 14 | `01-ai_Yi-1.5-9B-Chat.md` | **PASS** | none | No |
| 15 | `baichuan-inc_Baichuan2-7B-Chat.md` | **PASS** | none | No |
| 16 | `stabilityai_stablelm-2-12b-chat.md` | **PASS** | none | No |
| 17 | `Qwen_Qwen3.5-9B.md` | **FAIL (minor)** | 3 numeric slips + leftover instruction text | Yes |
| 18 | `google_gemma-4-12B-it.md` | **FAIL (minor)** | unified totals wrong; headline speed wrong | Yes |
| 19 | `LiquidAI_LFM2.5-8B-A1B.md` | **FAIL (minor)** | quick verdict speed and VRAM wrong | Yes |
| 20 | `ServiceNow-AI_Apriel-1.6-15b-Thinker.md` | **FAIL (minor)** | quick verdict speed wrong | Yes |
| — | `_batch-5-done.md` | **FAIL (minor)** | false "no other chat's file was edited" claim; duplicates not marked | Yes |

FAIL (minor) means: all required fields are present and the main conclusions hold, but at least one number or sentence needs a small fix.

## Duplicate model files (requested check)

Two batch-5 files overlap earlier batches. No other duplicate model files were found in the folder.

### 1. `Qwen_Qwen3.5-9B.md` — duplicate path; batch 5 overwrote the batch-1 file

- `_index.md` lists `Qwen_Qwen3.5-9B.md` in its "Batch 1 model files (14)" table (fit 8.8/10). `_progress.md` lists `Qwen/Qwen3.5-9B` as batch 1 item 1. Batch-1 files use plain headings (for example `Qwen_Qwen3.5-4B.md` starts "# Qwen/Qwen3.5-4B").
- The file on disk now starts "# Qwen3.5-9B — Batch 5 research report". So there is only one file now; the batch-1 text is gone (replaced by batch 5).
- Numbers compared with the batch-1 record in `_index.md` and `_progress.md`:
  - 256k FP16 KV: batch 1 record says "8 GiB and does not fit with the model" — batch 5 gives 8.00 GiB (8.59 GB), total 15.12 GB, does not fit. **Agrees.**
  - 256k with Q8 KV: batch 1 record says "fits at about 10.8 GB" — batch 5 gives 10.83 GB. **Agrees.**
  - Speed: batch 1 record says "about 50 tok/s at short context in third-party 3060 tests" — batch 5 gives 40–50 tok/s at 4k Q4_K_M, formula only, no 3060 measurement cited. **Agrees at the top of the range only.**
  - Fine-tune: `_progress.md` records "Qwen3.5 QLoRA support is conflicting: Unsloth says QLoRA is not recommended; a third-party blog claims 12 GB QLoRA for 9B. Flagged as unverified." Batch 5 §10 says Unsloth supports it and estimates QLoRA fits at ~7–9 GB. **Disagrees; needs one reconciled statement.**
- Extra fault: `_batch-5-done.md` says "other chats' files were not edited", which is false because of this overwrite.

### 2. `google_gemma-4-12B-it.md` (batch 5) vs `google_gemma-4-12B.md` (batch 2) — two files for the same weights

- `google_gemma-4-12B.md` is batch 2's report; it states it covers both `google/gemma-4-12B` (base) and `google/gemma-4-12B-it` (instruct twin). `google_gemma-4-12B-it.md` is batch 5's report for the instruct model. Same model, two reports.
- **Agrees:** Apache 2.0 licence; 11.95B dense, 48 layers; 40 sliding layers (window 1024) + 8 global layers; global layers 1 KV head, head_dim 512, K=V unified, p-RoPE 0.25; 262,144 context; vocab 262,144; tied embeddings; BF16 ~23.8–23.92 GB; Q4_K_M 7.12 GB; UD-Q4_K_XL 7.37 GB; Q5 8.41; Q6 9.79; Q8 12.67–12.7; mmproj 0.18 GB; MTP file ~0.47 GB; sliding KV 320 MiB fixed; global KV 8 KiB/token if K=V (batch 5's "unified" column matches batch 2); all shared benchmark rows (MMLU Pro 77.2, MMMLU 83.4, GPQA 78.8, AIME 2026 77.5, HLE 5.2, BBEH 53.0, LCB v6 72.0, Codeforces 1659, Tau2 69.0, MRCR 43.4, CoVoST 38.5, FLEURS 0.069); 4k decode 31–38 tok/s.
- **Disagrees:**
  - 256k fit with FP16 KV. Batch 2: fits (10.1 GB total with 0.5 GB overhead, using K=V unified). Batch 5: does not fit (12.55 GB, using the separate-KV upper bound) and says 256k needs Q8 KV. Batch 5 also has an arithmetic slip: its own "unified" total should be ~10.40 GB, which would fit; it wrote 11.49 GB.
  - Decode at 32k and 128k: batch 2 gives 30–37 / 27–34; batch 5 gives 29–36 / 24–30 (separate-KV global). With unified K/V batch 5 agrees with batch 2 (27–34 at 128k).
  - Prompt read: batch 2 gives 1,000–1,400 tok/s at 4k, calibrated on a measured RTX 3060 run (1,293 prompt, 38.7 output). Batch 5 gives only the formula 430–750 tok/s. These differ by about 2×.
  - Overhead assumption: batch 2 uses 0.5 GB; batch 5 uses 0.8 GB.
  - MTP drafter size: batch 2 says 400M (tech report); batch 5 says "328M-class".
  - Benchmark coverage: batch 2 also lists SciCode 38.0, Terminal Bench Hard 18.0, IFEval 97.2 / IFBench 74.0, MMMU Pro 69.1 / MATH-Vision 79.7; batch 5 omits them.
  - Role verdict: batch 2 calls it a main-brain candidate that fits 256k; batch 5 calls it a multimodal sidecar with 256k requiring quantized KV.

## What I re-checked and found correct

- **Required fields.** No required field is missing from any of the 20 files: repo id, author, date, licence with rename/redistribute rules, params total/active, architecture, context, vocab/tokenizer, sourced benchmarks, bf16 and Q4 sizes, KV at 4k/32k/128k/256k with formula and dtype, total VRAM at 4k and 32k, output and prompt estimates labelled as estimates, edit list, what it has, limits, fine-tune on the 12 GB card, the six Bubba fit rows, sidecar fit, and a source list. Where a model's context is below 256k (MiniCPM4, Command R7B, Baichuan2, StableLM, LFM2.5) the 256k row is marked N/A with the reason; that is acceptable.
- **Licences checked against the source.**
  - `stabilityai/stablelm-2-12b-chat`: repo LICENSE is "STABILITY AI NON-COMMERCIAL RESEARCH COMMUNITY LICENSE AGREEMENT, Dated: December 06, 2023"; the redistribution notice quoted in the file matches the text; no trademark licence; non-commercial only. **File is correct.**
  - `internlm/internlm3-8b-instruct`: HF API tag `license:apache-2.0`; params 8,804,241,408; repo created 2025-01-13. **File is correct.**
  - `baichuan-inc/Baichuan2-7B-Chat`: HF API `license_name: baichuan2-community-license` with the same PDF link; repo created 2023-08-29. **File is correct** (the PDF itself was not read by me or by batch 5; marked as such in the file).
  - `tiiuae/Falcon-H1-7B-Instruct`: HF API `license:other`, `license_name: falcon-llm-license`, same licence link; params 7,585,654,880; tokenizer and `<tools>`/`<tool_call>` template match. **File is correct**, with the version caveat it already carries.
  - `CohereLabs/c4ai-command-r7b-12-2024`: HF API `license:cc-by-nc-4.0`, gated "auto" with the non-commercial checkbox; params 8,028,033,... (~8.03B); repo created 2024-12-11; 23 languages. **File is correct.**
  - `google/gemma-4-12B-it`: HF API `license:apache-2.0`, `license_link` `https://ai.google.dev/gemma/docs/gemma_4_license`, params 11,959,730,224, repo created 2026-05-23, chat template header "Published: 2026-07-09". **Both Gemma files are correct on these points.**
- **Unsloth fine-tune table rows cited.** Current table rows: 3B 3.5/8; 7B 5/19; 8B 6/22; **9B 6.5/24**; **11B 7.5/29**; 14B 8.5/33; 32B 26/76; 90B 53/212; 405B 237/950 GB (QLoRA/LoRA). Every citation matches, including the 9B and 11B rows used by Nemotron-9B, Ornith, InternLM3, Yi-1.5, StableLM, Command A+ and Apriel.
- **Per-token KV formulas and dtype.** All 20 are correct and state FP16 (bf16) as the base dtype:
  - Nemotron-Nano-9B-v2 and Nemotron-3-Nano-4B: 4 attention layers × 4,096 B = 16,384 B/token.
  - Nemotron-3-Nano-30B-A3B: 6 layers × 1,024 B = 6,144 B/token.
  - MiniCPM5-15B-A2.5B: 28 layers × 1,024 B = 28,672 B/token.
  - MiniCPM4-8B: 32 layers × 1,024 B = 32,768 B/token.
  - Ornith-1.5-9B: 8 full layers × 4,096 B = 32,768 B/token.
  - Hy-MT3-7B: 32 layers × 4,096 B = 131,072 B/token.
  - Command R7B and Command A+: 8 global layers × 4,096 B = 32,768 B/token + fixed 24-layer sliding cache 0.403 GB (384 MiB).
  - North Mini-Code-1.0: 13 full layers × 2,048 B = 26,624 B/token + fixed 36-layer sliding cache 0.281 GiB (288 MiB).
  - Falcon-H1-7B-Instruct and Falcon-H1R-7B: 44 layers × 1,024 B = 45,056 B/token.
  - InternLM3-8B-Instruct: 48 layers × 1,024 B = 49,152 B/token.
  - Yi-1.5-9B-Chat: 48 layers × 2,048 B = 98,304 B/token.
  - Baichuan2-7B-Chat: 32 layers × 16,384 B = 524,288 B/token (512 KiB, full MHA).
  - StableLM-2-12B-Chat: 40 layers × 5,120 B = 204,800 B/token (head_dim 160).
  - Qwen3.5-9B: 8 full layers × 4,096 B = 32,768 B/token.
  - Gemma 4 12B it: 8 global layers × 2,048 B = 16 KiB/token (upper bound) + fixed 320 MiB sliding; 8 KiB/token if K=V.
  - LFM2.5-8B-A1B: 6 layers × 2,048 B = 12,288 B/token.
  - Apriel-1.6-15b-Thinker: 48 layers × 4,096 B = 196,608 B/token.
- **State formulas.**
  - Nemotron-9B-v2: 27 × 128 × 80 × 128 = 141.6 MB FP32 + ~4.4 MB conv = ~146 MB. Correct.
  - Nemotron-3-Nano-4B: 21 × 96 × 80 × 128 = 82.6 MB FP32 + ~2.6 MB conv = ~85 MB. Correct.
  - Nemotron-3-Nano-30B-A3B: 23 × 64 × 64 × 128 = 48.2 MB FP32 + ~1.5 MB conv = ~50 MB. Correct.
  - Falcon H1/H1R: 44 × 24 × 128 × 256 = 34,603,008 elements = 138.4 MB FP32 = 132 MiB. Correct.
  - Ornith: 24 × 32 × 128 × 128 × 4 B = 24 × 2 MiB = 48 MiB. Correct.
  - Qwen3.5-9B: 24 × 32 × 128 × 128 × 4 B = 48 MiB + ~3 MiB conv = ~51 MiB. Correct.
- **KV and VRAM rows.** Every row in every file is correct except the entries named in the fault list.
- **Output speed rows.** Every row follows 234–288 GB/s ÷ bytes read, except North Mini-Code (fault listed) and the small notes on Falcon (state not counted).
- **Prompt estimates.** All follow 10.2–17.85 TFLOPS ÷ (2 × active params) and are labelled as estimates, except the low-confidence LFM low end noted below.
- **Cross-file agreement where expected.** Nemotron 9B v2 and 4B agree on architecture, context and licence terms. Falcon-H1-7B-Instruct and Falcon-H1R-7B agree on KV/VRAM/speed (only vocab 130,049 vs 130,048 and Mamba chunk 256 vs 128 differ, as stated). MiniCPM4 points to MiniCPM5 as the newer sibling. Qwen3.5-9B and Ornith share the Qwen3.5 hybrid layout and agree on KV per token (32 KiB/token) and GDN state (~48–51 MiB). Command R7B and Command A+ agree on the hybrid KV method; North Mini-Code's decode rows do not (fault listed).
- **Honest caveats.** The items batch 5 marked "not verified" are marked as such in the files: gated Command R7B config, Command A+ card/config conflicts, Falcon licence version page, InternLM3 128k RULER vs 32k config, Yi image-only chart, Baichuan licence PDF, llama.cpp state dtypes, Unsloth status gaps, Qwen3.5 thinking default, Apriel template issues.

## Faults by file

### 1. `nvidia_NVIDIA-Nemotron-Nano-9B-v2.md` — PASS

- KV 16,384 B/token: 4k 0.067 GB, 32k 0.537, 128k 2.147, 256k N/A (4.295 if forced). Mamba state 146 MB FP32. VRAM 7.24–7.74 / 7.71–8.21 / 9.32–9.82 GB.
- Decode 35–43 / 32–40 / 27–33 tok/s; IQ4_XS 43–53; prompt 575–1,000 tok/s. All correct.
- BF16 17.78 GB → 8.89B; Q4_K_M 6.53 GB; licence and rename/redistribute rules check out.

**No correction pass.**

### 2. `nvidia_NVIDIA-Nemotron-3-Nano-4B-BF16.md` — PASS (one note)

- Note only, not a fault: §5 text "With Q8_0 weights (~5 GB per Unsloth) plus 4.3 GB KV at 256k plus overhead, total is ~10.3–10.8 GB". With the file's own numbers and overhead rule: 5.0 + 4.295 + 0.085 (state) + 0.5–1.0 = **~9.9–10.4 GB**. The conclusion ("very tight") is unchanged.
- Everything else checks out: KV 16,384 B/token, state 85 MB, VRAM 3.49–3.99 / 3.96–4.46 / 5.57–6.07 / 7.72–8.22 GB; decode 78–96 / 68–83 / 46–57 / 32–40 tok/s; prompt 1,285–2,250 tok/s; BF16 7.95 GB → 3.97B; Q4_K_M 2.84 GB; QLoRA estimate 4.4–6.1 GB; licence summary.

**No correction pass.**

### 3. `nvidia_NVIDIA-Nemotron-3-Nano-30B-A3B-BF16.md` — PASS

- KV 6,144 B/token: 0.025 / 0.201 / 0.805 / 1.611 / 6.442 GB (1M). State 50 MB FP32. VRAM 25.15–25.65 / 25.33–25.83 / 25.93–26.43 / 26.74–27.24 / 31.57–32.07 GB; Q3_K_M and Q2_K_L fits on a 24 GB card correct.
- Decode (MoE approximation) 84–103 / 79–97 / 53–66 / 25–31 tok/s; prompt 1,460–2,550 tok/s. BF16 63.16 GB → 31.6B; Q4_K_M 24.57 GB.

**No correction pass.**

### 4. `openbmb_MiniCPM5-15B-A2.5B.md` — FAIL (minor)

- §6 "Decode (output tok/s)", and the same range in the quick verdict and §11: "**Estimate: ~145–190 tok/s**". The file's own numbers give **143–176 tok/s with KV read** (234 ÷ 1.64 = 143; 288 ÷ 1.64 = 176) and **154–190 tok/s ignoring KV read**. The headline range takes the low end from one basis and the high end from the other.
- Checked OK: KV 28,672 B/token (0.117 / 0.940 / 3.758 / 7.516 / 15.03 GB; Q8 halves); VRAM 9.94 / 10.76 / 13.58 (Q8 11.70; Q4 10.76) / 17.34 GB (Q8 13.58; Q4 11.70); 128k 44–55 (Q8 69–85); 256k 26–32 (Q8 44–55); prompt 2,040–3,570; BF16 30.01 GB → 15.00B; Q4_K_M 9.12 GB; QLoRA ~20 GiB per OpenBMB; licence summary.

**One fix needed:** change the 4k decode range to **~143–176 tok/s** with KV read (or ~154–190 without) in §6, the quick verdict and §11, and state one basis.

### 5. `openbmb_MiniCPM4-8B.md` — PASS (one optional note)

- Note only: §10 QLoRA estimate adds to 7.3–9.6 GB (4.5–5.0 weights + 0.3–0.6 adapters + 1.5–3 activations + 1 overhead), written as "~7–9 GB". Optional to widen.
- Checked OK: KV 32,768 B/token (0.134 / 1.074 / 4.295 GB; 256k N/A); VRAM 5.80 / 6.74 / 9.97 GB; decode 46–58 / 38.7–47.7 / 25.2–31.1 (Q8 KV 32.9–40.4); prompt 623–1,090; BF16 16.37 GB → 8.19B; Q4_K_M 4.97 GB.

**No correction pass.**

### 6. `ornith-ai_Ornith-1.5-9B.md` — FAIL (minor)

- §5 table, row "1M (YaRN ×4)": "**33.55 GB | 16.78 GB**" is wrong. 1M = 1,048,576 tokens × 32,768 B/token = **34.36 GB (32 GiB)**; Q8 half = **17.18 GB**. The value 33.55 GB equals 1,024,000 tokens, not 1M. (The Nemotron-30B file in this batch uses 1,048,576 for its 1M row.)
- Checked OK: KV 32,768 B/token; 4k 0.134, 32k 1.074, 128k 4.295, 256k 8.590 GB; GDN state 48 MiB; VRAM 6.66 / 7.60 / 10.83 / 15.12 GB (Q8 KV 256k 10.83); decode 40–50 / 23.2–28.6 / 16.3–20.0 and Q8 29.5–36.3; scaled measurements 53.4 / 48.5 / 48.8; prompt 528–924; BF16 19.3 GB; Q4_K_M 5.78 GB.

**One fix needed:** change the 1M row to **34.36 GB** FP16 and **17.18 GB** Q8.

### 7. `tencent_Hy-MT3-7B.md` — PASS

- KV 131,072 B/token: 0.537 (4k), 1.074 (8k), 4.295 (32k), 17.18 (128k), 34.36 (256k). VRAM 6.5 / 7.0 / 10.2 GB.
- Decode 41–51 (4k), 38–46 (8k), 25–31 (32k); prompt 680–1,190. BF16 15.01 GB → 7.50B; Q4_K_M 5.15 GB. Tied embeddings. Tied-embedding and 256k sidecar note (39.5 GB) correct.

**No correction pass.**

### 8. `CohereLabs_c4ai-command-r7b-12-2024.md` — PASS

- Hybrid KV: global 8 layers 32,768 B/token + sliding 24 × 4,096 tokens × 4,096 B = 0.403 GB. 4k 0.537, 32k 1.477, 128k 4.698 GB; 256k N/A (8.99 if forced). VRAM 6.4 / 7.3 / 10.6 GB; Q8 KV 128k 8.2 GB.
- Decode 42–52 / 36–44 / 24–30 tok/s (Q8 32–39); prompt 635–1,111. BF16 16.06 GB → ~8.03B; Q4_K_M 5.06 GB. Licence (CC-BY-NC-4.0 + gated non-commercial checkbox) verified.

**No correction pass.**

### 9. `CohereLabs_command-a-plus-05-2026-bf16.md` — PASS

- Same hybrid KV rows as R7B (0.537 / 1.477 / 4.698 GB). VRAM 136.6 / 137.6 GB at Q4; IQ2_XXS 63.8 GB. MoE decode 135.09 × 25/218.75 = 15.44 GB → 15.2–18.7 tok/s; prompt 204–357. BF16 437.5 GB → 218.75B; QLoRA weight floor ~109 GB. Card/config conflicts (shared experts 1 vs 4, AA index 6 vs 37, context 200k vs 128K) recorded honestly.

**No correction pass.**

### 10. `CohereLabs_North-Mini-Code-1.0.md` — FAIL (minor)

- §6 decode table: the "Bytes read/token" column adds only the **full-attention KV** (0.109 GB at 4k; 0.872 GB at 32k) and leaves out the fixed sliding-window KV (0.281 GiB = 0.302 GB) that the file's own §5 table counts in "Total KV" (0.411 GB at 4k; 1.174 GB at 32k). The same batch's Command R7B and Command A+ files include the sliding KV in their decode bytes.
  - 4k, Q4_K_M: should be 1.845 + 0.411 = 2.256 GB → **104–128 tok/s** (file: 120–147).
  - 32k, Q4_K_M: should be 1.845 + 1.174 = 3.019 GB → **78–95 tok/s** (file: 86–106).
  - 4k, UD-Q2_K_XL: should be 1.031 + 0.411 = 1.442 GB → **162–200 tok/s** (file: 205–253).
- Checked OK: KV 26,624 B/token + 0.281 GiB sliding; 0.383 / 1.094 / 3.531 / 6.781 GiB (0.411 / 1.174 / 3.792 / 7.281 GB); VRAM 18.64 / 19.35 GiB at Q4; UD-Q2_K_XL 10.94 GiB at 4k, 11.65 at 32k; prompt 1,700–2,975; BF16 60.97 GB → 30.48B; power-law MoE approximation 1.845 GB; licence summary.

**One fix needed:** add the 0.302 GB sliding KV to every decode bytes figure and recompute the three rows (104–128, 78–95, 162–200 tok/s).

### 11. `tiiuae_Falcon-H1-7B-Instruct.md` — PASS (one note)

- Note only: §6 "Bytes read per token ≈ Q4_K_M weight file + KV cache read" adds the attention KV only (0.185 GB at 4k) and not the FP32 Mamba state (0.138 GB) or conv state (2.5 MB). With state: 4k 4.921 GB → 48–59 tok/s (file 49–60); 32k, 128k, 256k shift by ~1 tok/s. The same batch's Nemotron files include the state in decode bytes. Small (~3%).
- Checked OK: KV 45,056 B/token; cache rows 0.323 / 1.615 / 6.044 / 11.950 GB; Mamba state 132 MiB; VRAM 5.38 / 6.59 / 10.71 / 16.21 GiB; Q8_0 weights 8.62 / 9.82 / 13.94 GiB; decode 49–60 / 39–47 / 22–27 / 14–18; prompt 672–1,177 with the attention additions (+7% / +58% / +233%) correct; BF16 15.17 GB → 7.59B; Q4_K_M 4.598 GB.

**No correction pass.**

### 12. `tiiuae_Falcon-H1R-7B.md` — PASS (one note)

- Same note as Falcon-H1-7B-Instruct: decode bytes exclude the 0.138 GB FP32 Mamba state; ~1 tok/s difference at 4k.
- Checked OK: same KV/VRAM/speed numbers; reasoning time 10,000 tokens at 50 tok/s ≈ 3.3 min; BF16 15.17 GB; Q4_K_M 4.598 GB; licence summary; weak agentic scores recorded honestly.

**No correction pass.**

### 13. `internlm_internlm3-8b-instruct.md` — FAIL (minor)

- §6 decode table, 4k row, and the quick verdict: "**40–52 tok/s**". The formula the row itself shows gives 234 ÷ 5.560 = **42.1** and 288 ÷ 5.560 = **51.8**, so the range is **42–52 tok/s**. The low end does not follow the file's own formula (the 32k row, 34–41 from 33.6–41.3, is correctly rounded).
- Checked OK: KV 49,152 B/token (0.201 / 1.61 / 6.44 / 12.9 GB if forced); VRAM 6.3 / 7.7 GB; prompt 579–1,015; BF16 17.61 GB → 8.80B; Q4_K_M 5.36 GB; licence Apache-2.0 verified.

**One fix needed:** change "40–52" to **42–52 tok/s** in §6 and the quick verdict.

### 14. `01-ai_Yi-1.5-9B-Chat.md` — PASS

- KV 98,304 B/token: 0.403 (4k), 1.61 (16k), 3.22 (32k), 12.9 (128k), 25.8 (256k). VRAM 6.4 / 7.6 GB. Decode 41–50 (4k), 34–42 (16k); prompt 578–1,011. BF16 17.66 GB → 8.83B; Q4_K_M 5.33 GB. Licence Apache-2.0 with the attribution request recorded.

**No correction pass.**

### 15. `baichuan-inc_Baichuan2-7B-Chat.md` — PASS

- KV 524,288 B/token (512 KiB); 4k 2.147 GB, 8k 4.29, 32k 17.2, 128k 68.7, 256k 137 GB. VRAM 7.5 GB at 4k. Decode 35–43; prompt 729–1,275. BF16 14.0 GB; Q4_K_M 4.61 GB. Licence name and PDF link match the HF API; commercial-use terms recorded.

**No correction pass.**

### 16. `stabilityai_stablelm-2-12b-chat.md` — PASS

- KV 204,800 B/token (head_dim 160): 4k 0.839, 32k 6.71, 128k 26.8, 256k 53.7 GB. VRAM 8.9 GB at 4k; Q5_K_M 10.2 GB. Decode 29–35 (weights-only ceiling 39); prompt 420–737. Benchmark average 68.45 = mean of the six listed scores. BF16 24.29 GB → 12.14B; Q4_K_M 7.37 GB. Licence text verified (non-commercial research licence, notice text exact, no trademark licence, terminates on breach).

**No correction pass.**

### 17. `Qwen_Qwen3.5-9B.md` — FAIL (minor)

- Quick verdict: "**Estimate 41–51 tok/s decode at Q4_K_M**, so it just misses the 50 tok/s floor". §6 gives 40.3–49.6 → "40–50 tok/s". The headline 41–51 does not match §6, and a top of 51 would meet, not miss, the floor.
- §6: "With IQ4_XS (5.17 GB): **43–55 tok/s**". 5.17 + 0.13 = 5.30 GB → 234 ÷ 5.30 = 44.2 and 288 ÷ 5.30 = 54.3 → **44–54 tok/s**. (The Q3_K_M row 48–60 is correct.)
- §6: "At 128k … With Q8 KV (2.15 GB read): **8.0 GB** → 29–36 tok/s". 5.68 + 2.15 = **7.83 GB** → 29.9–36.8 → **30–37 tok/s**.
- §7 contains a leftover instruction-style paragraph: "Eight rows/items (weights, experts, ...). For each: possible / not practical, and Easy / Medium / Hard / Very hard, with the reason (e.g. \"MoE router needs routing-aware training\" ...). Be honest: full retraining a 9B on one 12 GB card is Very hard / not feasible beyond small LoRA." This is prompt text, not report content; remove it.
- Also: the file is the batch-5 overwrite of batch 1's report (see Duplicate section), and its §10 QLoRA claim conflicts with the batch-1 note in `_progress.md`.
- Checked OK: KV 32,768 B/token; GDN state ~51 MiB; table 0.19 / 1.12 / 4.34 / 8.64 GB; VRAM 6.67 / 7.60 / 10.82 / 15.12 / 10.83 (Q8) / 8.68 (Q4) GB; decode 4k 40.3–49.6, 32k 35–43, 128k 23–29; prompt 528–925; BF16 19.32 GB → 9.65B; Q4_K_M 5.68 GB.

**One fix needed:** align the quick verdict to §6 (40–50 tok/s), fix the IQ4_XS row to 44–54 and the 128k Q8 bytes to 7.83 GB (30–37 tok/s), delete the §7 stray paragraph, and reconcile the QLoRA statement with `_progress.md`.

### 18. `google_gemma-4-12B-it.md` — FAIL (minor)

- §5 VRAM table: "128k … Fits tight (**9.44 GB** if unified K/V)" and "256k … **11.49 GB** if unified". With the file's own numbers: 128k unified = 7.12 + 1.41 + 0.8 = **9.33 GB**; 256k unified = 7.12 + 2.48 + 0.8 = **10.40 GB**. The 256k slip changes the fit statement: with unified K/V, FP16 KV at 256k totals ~10.4 GB, which fits 11 GB usable (tight), the same conclusion as batch 2's 10.1 GB. §6 already uses the correct unified bytes (8.53 GB → 27–34 tok/s).
- Quick verdict: "Estimate **33–40 tok/s** decode at Q4_K_M". §6 gives 234 ÷ 7.52 = 31.1 and 288 ÷ 7.52 = 38.3 → **31–38 tok/s**. The headline does not follow the formula.
- Note (cross-file): §6 calls the MTP head "328M-class"; batch 2's `google_gemma-4-12B.md` says 400M per the tech report. Reconcile.
- Checked OK: KV 16 KiB/token upper bound (8 KiB unified) + 320 MiB sliding; table 0.40 / 0.87 / 2.48 / 4.63 GB (unified column 0.37 / 0.60 / 1.41 / 2.48 correct); totals 8.32 / 8.79 / 10.40 / 12.55 / 10.24 (Q8) GB; decode 31.1–38.3, IQ4_XS 34.5–42.5, 32k 29–36, 128k 24–30 (unified 27–34); prompt 427–747; BF16 23.92 GB → 11.95B; Q4_K_M 7.12 GB; licence Apache-2.0 verified.

**One fix needed:** correct the unified-KV totals to ~9.33 GB (128k) and ~10.40 GB (256k, so 256k fits at FP16 with unified K/V), change the quick verdict to **31–38 tok/s**, and reconcile the 328M/400M MTP figure with batch 2.

### 19. `LiquidAI_LFM2.5-8B-A1B.md` — FAIL (minor)

- Quick verdict: "rough estimate **150–220 tok/s** decode at 4k". §6 gives 162 ÷ 1.12 = 144.6 and 234 ÷ 1.12 = 208.9 → **145–210 tok/s**; §11 and `_batch-5-done.md` also say 145–210. The headline disagrees with the body.
- Quick verdict: "fits fully at Q4_K_M (5.16 GB) at the full 128k context (**~6.7–7.9 GB total**)". §5 table gives 6.01 GB at 4k, 6.36 GB at 32k, **7.57 GB at 128k**. The 6.7–7.9 GB range matches nothing in the file.
- Note only, not a fault: §6 prompt range "~1,500–4,000 tok/s" is labelled low confidence, but its low end is not derived from the shown numbers (compute ceiling 3,400–5,950; memory time 20 ms for 512 tokens).
- Checked OK: KV 12,288 B/token (0.05 / 0.40 / 1.61 GB; 256k N/A); VRAM 6.01 / 6.36 / 7.57 GB; Q8_0 11.42 GB over, Q6_K 9.37 GB fits; decode 145–209 / 110–159 / 60–87; active bytes 0.91 + tied head 0.16 = 1.07 GB; prompt ceiling 3,400–5,950; BF16 16.94 GB → 8.47B; Q4_K_M 5.16 GB; licence terms (revenue threshold $10M, notices, no trademark rights).

**One fix needed:** change the quick verdict to 145–210 tok/s and ~7.6 GB total at 128k (6.0–7.6 GB across 4k–128k).

### 20. `ServiceNow-AI_Apriel-1.6-15b-Thinker.md` — FAIL (minor)

- Quick verdict: "Estimate **26–33 tok/s** decode at Q4_K_M". §6 gives 234 ÷ 9.60 = 24.4 and 288 ÷ 9.60 = 30.0 → **24–30 tok/s at 4k**; 26–33 is the "ignoring KV read" range (26.6–32.8) that §6 shows in brackets. §11 and `_batch-5-done.md` say 24–30.
- Checked OK: KV 196,608 B/token (0.81 / 6.44 / 25.77 / 51.54 GB; Q8 and Q4 columns correct); VRAM 10.40 / 11.27 (+mmproj) / 16.03 / 12.81 / 11.20 / 35.36 / 61.13 GB; decode 24–30, 32k 15–19 (Q8 19.5–24); prompt 340–595; BF16 29.73 GB → ~15B; Q4_K_M 8.79 GB; mmproj 0.87 GB; licence MIT.

**One fix needed:** change the quick verdict to **24–30 tok/s** (text-only, 4k, with KV read).

### `_batch-5-done.md` — FAIL (minor)

- Last bullet: "No existing repo code, vault notes, `_index.md`, `_progress.md` or **other chats' files were edited**." False for `Qwen_Qwen3.5-9B.md`: that path was batch 1's report (listed in `_index.md` and `_progress.md`) and now holds the batch-5 report. Batch 5 replaced another chat's file.
- The table lists `Qwen_Qwen3.5-9B.md` and `google_gemma-4-12B-it.md` as batch-5 files without noting that both duplicate earlier batches (batch 1 and batch 2 respectively). The "Model files in this batch: 20" line hides that one of the 20 is a replacement and one duplicates coverage.
- All 20 rows otherwise match the files' body numbers (including the LFM 145–210 and the internlm3 40–52 that the files themselves show).

**One fix needed:** correct the "other chats' files were not edited" sentence, and add a duplicate note for `Qwen_Qwen3.5-9B.md` (batch 1 overwritten) and `google_gemma-4-12B-it.md` (same model as batch 2's `google_gemma-4-12B.md`).

## Files that need a correction pass

1. `openbmb_MiniCPM5-15B-A2.5B.md` — 4k decode range 145–190 mixes bases; state one range (143–176 with KV read, or 154–190 without).
2. `ornith-ai_Ornith-1.5-9B.md` — 1M KV row: 34.36 GB FP16 / 17.18 GB Q8 (not 33.55 / 16.78).
3. `CohereLabs_North-Mini-Code-1.0.md` — add the 0.302 GB sliding KV to the decode bytes; 4k 104–128, 32k 78–95, Q2_K_XL 162–200 tok/s.
4. `internlm_internlm3-8b-instruct.md` — 4k decode range is 42–52 tok/s, not 40–52.
5. `Qwen_Qwen3.5-9B.md` — quick verdict 40–50; IQ4_XS 44–54; 128k Q8 bytes 7.83 GB (30–37 tok/s); delete §7 stray paragraph; reconcile QLoRA statement with `_progress.md`.
6. `google_gemma-4-12B-it.md` — unified totals 9.33 GB (128k) and 10.40 GB (256k); quick verdict 31–38 tok/s; MTP 328M vs 400M.
7. `LiquidAI_LFM2.5-8B-A1B.md` — quick verdict 145–210 tok/s and ~7.6 GB total at 128k.
8. `ServiceNow-AI_Apriel-1.6-15b-Thinker.md` — quick verdict 24–30 tok/s.
9. `_batch-5-done.md` — correct the "other chats' files were not edited" line; mark the two duplicates.

Files that passed with no correction pass: `nvidia_NVIDIA-Nemotron-Nano-9B-v2.md`, `nvidia_NVIDIA-Nemotron-3-Nano-4B-BF16.md` (one note), `nvidia_NVIDIA-Nemotron-3-Nano-30B-A3B-BF16.md`, `openbmb_MiniCPM4-8B.md`, `tencent_Hy-MT3-7B.md`, `CohereLabs_c4ai-command-r7b-12-2024.md`, `CohereLabs_command-a-plus-05-2026-bf16.md`, `tiiuae_Falcon-H1-7B-Instruct.md` (one note), `tiiuae_Falcon-H1R-7B.md` (one note), `01-ai_Yi-1.5-9B-Chat.md`, `baichuan-inc_Baichuan2-7B-Chat.md`, `stabilityai_stablelm-2-12b-chat.md`.

Duplicate decision for the owners (not a model-file edit): keep one report per model. For Gemma 4 12B, merge the batch-5 extras (Google tuning table, per-quant sizes, `-it` repo id) into batch 2's `google_gemma-4-12B.md` or keep the `-it` file and remove the batch-5 duplication; for Qwen3.5-9B, restore the batch-1 report if a copy exists, or keep the batch-5 file and update `_index.md` and `_progress.md` to say it was replaced.

No model file was changed during this audit.

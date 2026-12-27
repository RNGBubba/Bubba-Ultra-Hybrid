# Audit — final document audit of `E:\Bubba\BaseResearch\` (batch 6, step 3)

Audit date: December 17, 2026.

Scope: every document in `E:\Bubba\BaseResearch\`: 78 model files, `_index.md`, `_progress.md`, `SuggestedBase.md`, `_batch-2-done.md` to `_batch-5-done.md`, the 12 earlier audit files, and this new `_audit-final.md` (98 `.md` files in total). Read-only outside the folder. No GPU, no model load. Only doc files were edited during this audit (`SuggestedBase.md`, `_batch-2-done.md`, `_batch-5-done.md`, `_progress.md`); no model file was changed; this new audit file is the only new file.

Method: file listing and exact name match against `_index.md`; an automated check that the first Q4-size number and the first 4k-VRAM number in every index row appear verbatim in that row's report file; targeted reads of the reports behind the `SuggestedBase.md` numbers; label/source checks; Bubba-name check; searches for personal names, TODO/TBD text, empty table cells, and references to the deleted file.

## Summary verdict

**CLEAN — after 4 fixes made during this audit. 0 failures remain open.**

- First pass: 5 checks PASS (1, 3, 4, 5, 8), 3 checks FAIL (2, 6, 7) — all 3 fixed here.
- 78 model files on disk; 0 model files changed; no factual error found in a model file in this audit.
- 4 fixes: 1 in `SuggestedBase.md`, 1 in `_batch-2-done.md`, 1 in `_batch-5-done.md`, 1 in `_progress.md` (three small text edits in that file).

## PASS/FAIL list

| # | Check | Result | Evidence |
| --- | --- | --- | --- |
| 1 | File count and names | **PASS** | 78 model files (one `.md` per model). `google_gemma-4-12B.md` is gone; only `google_gemma-4-12B-it.md` remains (merged report). `_index.md` has 78 table rows whose file names match the folder list exactly (diff empty). The only other non-underscore file is `SuggestedBase.md` (a document, not a model row). No duplicate model files. |
| 2 | Cross-file consistency (`_index.md`, `SuggestedBase.md` vs model files) | **FAIL → fixed** | One mismatch: `SuggestedBase.md` ranked row 1 (Qwen3.5-4B) said "fits fully to 128k", a fit total the report does not give (the report gives totals only at 4k 3.7 GB, 32k 4.7 GB and 256k fp16 12.2 GB / q8_0 7.9 GB; its 128k KV row is 4.00 GiB). Fixed with the report's own numbers. All other checked numbers match: automated check over all 78 `_index.md` rows found the first Q4-size number and the first 4k-VRAM number of every row in its report file (0 misses); spot checks in `SuggestedBase.md` matched the reports (Qwen3.5-4B 77–95 measured, 61–75 / 68.1 measured, 2.74 GB, 10 GB LoRA, BFCL-V4 50.3, TAU2 79.9; Ornith 10.83 GB, 10.7 GB at 131k measured, 40–50 / 45–53, 23.2–28.6, QLoRA 8–10 GB, SWE-bench Verified 70.6, ClawEval 66.5, GPQA 86.4; Nemotron-3-Nano-4B 78–96 / 68–83 / 46–57 / 32–40, 7.72–8.22 GB, QLoRA 4.4–6.1 GB; Qwen3.5-9B 5.68 GB, 40–50, 23–29, 10.83 GB; granite-4.0-h-tiny ~5.0 / ~5.2 / ~6.0 GB, 150–280 / 120–220 / 80–130; MiniCPM5 143–176, 44–55, 26–32, QLoRA ~20 GiB; LFM 145–210 / 110–159 / 60–87, 6.01 / 6.36 / 7.57 GB, QLoRA ~6.5–8.5 GB; Qwen3-4B 85–98 / 32–39, 3.9 / 8.1 GB, QLoRA 3.5 GB; Gemma 4 12B 31–38, 43–84 MTP, 10.40 / 10.24 GB; Gemma 4 E4B 50–80 central, 7.7 GB at 128k; Falcon-H1 49–60 / 39–47 / 22–27; Qwen3.5-2B 120–200 / 100–170, 5.3 GB at 256k; Qwen3.5-0.8B 200–350, 4.6 GB; Qwen2.5-Coder-7B 69.3 measured, 36–46; Qwen3-8B 15.5 GB; Ministral 3 8B 14.8 GB at 256k; SmolLM3-3B 20–25 at 128k; Qwen3.5-9B / Ornith / Gemma 12B licence and fit scores). |
| 3 | Estimates labelled; non-estimates sourced | **PASS** | `_index.md`: the decode column header says "4k decode tok/s (est.)", the rule paragraph says bandwidth estimates unless marked measured, and "measured" rows name the basis. `SuggestedBase.md`: every speed column headed "tok/s" with rule line ("estimates unless marked measured"); §1 says measured vs formula; 50 tok/s floor table marks measured; sidecar table says est. where applicable. Numbers come from reports (sources listed in §7; official links are inside the reports). Model files were audited in rounds 1–5; no unlabelled estimate or unsourced number found in the two new documents. |
| 4 | Naming style (new documents) | **PASS** | `SuggestedBase.md` Bubba names: dense = "Bubba 4B", "Bubba 9B", "Bubba 2B", "Bubba 0.8B", "Bubba 12B", "Bubba E4B" (Gemma 4 E4B keeps its vendor name because it is dense but has 8B total / 4.5B effective PLE parameters — the report's own label), with family tags "Bubba 4B (Nemotron)", "Bubba 4B (Qwen3)", "Bubba 9B (Qwen)", "Bubba 8B (Qwen3)", "Bubba 8B (Ministral)", "Bubba 8B (Granite)", "Bubba 12B (Mistral)", "Bubba 14B (DeepSeek R1)", "Bubba 7B (Falcon)", "Bubba 36B", "Bubba 3B", "Bubba Coder 7B". MoE = total then active: "Bubba 7B A1B MoE", "Bubba 15B A2.5B MoE", "Bubba 8B A1.5B MoE", "Bubba 35B A3B MoE", "Bubba 30B A3.3B MoE", "Bubba Coder 30B A3.3B MoE", "Bubba 81B A3B MoE", "Bubba 26B A3.8B MoE", "Bubba 21B A3.6B MoE", "Bubba 30B A3B MoE" (North), "Bubba 32B A3.5B MoE" (Nemotron), "Bubba 31B A3.6B MoE" (GLM). `_index.md` uses vendor model names only and has no Bubba names, so nothing to break there. |
| 5 | Stray names | **PASS with report** | "mrbubba" appears in 0 files. "the owner" appears in 20 files: `SuggestedBase.md` (line 3 "for the owner", line 109 heading "§6 Open items for the owner"), `_progress.md` (lines 47, 70), `_batch-4-done.md` (line 22), `_batch-5-done.md` (line 36), and 16 model files: `Qwen_Qwen2.5-Coder-14B-Instruct.md`, `Qwen_Qwen2.5-Coder-7B-Instruct.md`, `Qwen_Qwen3-14B.md`, `Qwen_Qwen3-30B-A3B-Instruct-2507.md`, `Qwen_Qwen3-4B.md`, `Qwen_Qwen3-8B.md`, `Qwen_Qwen3-Coder-30B-A3B-Instruct.md`, `Qwen_Qwen3-Next-80B-A3B-Instruct.md`, `Qwen_Qwen3.5-0.8B.md`, `Qwen_Qwen3.5-27B.md`, `Qwen_Qwen3.5-2B.md`, `Qwen_Qwen3.5-35B-A3B.md`, `Qwen_Qwen3.5-4B.md`, `CohereLabs_North-Mini-Code-1.0.md`, `microsoft_phi-4.md`, `stabilityai_stablelm-2-12b-chat.md`. Personal name only; no email, address or secret. This is acceptable for this internal folder (rule in the task), so it was not changed. External authors named only as source citations (for example Raschka, Unsloth, DeepSeek, Qwen) are not stray names. |
| 6 | `_progress.md` all steps done; batch-done files; audit file list | **FAIL → fixed** | `_progress.md` still said "Next: step 3 — final doc audit" and "Step 3 — final doc audit (next)". Fixed: header now says all batch 6 steps done; a "Step 3 is done" bullet lists `_audit-final.md` and the fixes; "What remains" now says batch 6 is complete and lists only open research items. All four batch-done notes are present: `_batch-2-done.md`, `_batch-3-done.md`, `_batch-4-done.md`, `_batch-5-done.md`. There is no `_batch-1-done.md` (batch 1 used `_progress.md` and `_index.md` instead; recorded as a note, not a fault). Audit files present after this one (13): `_audit-batch-1.md`, `_audit-batch-1-r2.md`, `_audit-batch-2.md`, `_audit-batch-2-r2.md`, `_audit-batch-2-r3.md`, `_audit-batch-3.md`, `_audit-batch-3-r2.md`, `_audit-batch-3-r3.md`, `_audit-batch-4.md`, `_audit-batch-4-r2.md`, `_audit-batch-5.md`, `_audit-batch-5-r2.md`, `_audit-final.md`. |
| 7 | Broken links / references to deleted `google_gemma-4-12B.md` | **FAIL → fixed** | No markdown link anywhere points to the deleted file (files use code spans, not links). Two stale text references were fixed: `_batch-2-done.md` listed `google_gemma-4-12B.md` as a live batch-2 file (now annotated: merged into `google_gemma-4-12B-it.md` in batch 6; this file was deleted); `_batch-5-done.md` duplicate note said "Both files are kept for now; one report per model should be settled later" (now says settled in batch 6 by the merge; batch 2's file deleted). Remaining mentions are correct history or merge notes: `_index.md` line 3, `_progress.md` lines 8 and 65, `google_gemma-4-12B-it.md` line 3, and the audit records `_audit-batch-2*.md`, `_audit-batch-5*.md`, `_audit-final.md`. |
| 8 | TODO / placeholder / TBD / empty table cells | **PASS** | Search for TODO, TBD, FIXME, XXX, PLACEHOLDER, "fill in", "to be added/filled/written": no hit except "placeholder tokens" in `microsoft_Phi-4-mini-instruct.md` lines 26 and 107 (a real tokenizer term, not a placeholder). No empty table cells in `_index.md`, `SuggestedBase.md`, `_progress.md` or the batch-done notes. Known gaps are marked in words, not left blank: "(no score)" / "no /10 score" for the 65 files without a /10 score, "no estimate" for the 5 files without a 4k decode estimate (GLM-4.5-Air, Kimi-K2.5, Kimi-K2.6, MiniMax-M2.1, MiniMax-M3.1-Flash), "not published" for missing benchmarks, and the embedding-model gap in `SuggestedBase.md` §5. |

## Fixed during this audit

1. `SuggestedBase.md`, §3 ranked table row 1 (Qwen3.5-4B): "fits fully to 128k" replaced with the report's own numbers: "total VRAM 3.7 GB at 4k and 4.7 GB at 32k (128k total not stated in the report; KV there is 4.00 GiB FP16)".
2. `_batch-2-done.md`, batch-2 file list row for `google_gemma-4-12B.md`: added "Merged into `google_gemma-4-12B-it.md` in batch 6; this file was deleted."
3. `_batch-5-done.md`, duplicate section bullet for `google_gemma-4-12B-it.md`: "Both files are kept for now; one report per model should be settled later" replaced with the settlement note (merged in batch 6 into `google_gemma-4-12B-it.md`; batch 2's `google_gemma-4-12B.md` deleted; one report per model remains).
4. `_progress.md`: header line, the "Next: step 3" bullet and the "What remains" entry updated to show step 3 done, `_audit-final.md` written, and batch 6 complete.

No change was needed in `_index.md`, and no model file was edited.

## Remaining known gaps (acceptable, already marked in the files)

- No /10 fit score in 65 of the 78 model files. The files say so in words in `_index.md`; only 13 Qwen files give a number.
- "no estimate" for the 4k decode speed of 5 models (GLM-4.5-Air, Kimi-K2.5, Kimi-K2.6, MiniMax-M2.1, MiniMax-M3.1-Flash) and for several max-context speeds, including Qwen3.5-4B at 128k/256k.
- Recommended base Qwen3.5-4B: speed at 128k and 256k is not estimated in its report; 256k needs `q8_0` KV; bf16 LoRA at 10 GB was not tested on Windows 10 + CUDA 13.5; QLoRA for Qwen3.5 is conflicting (Unsloth says not recommended).
- No embedding / reranker model report in the 78 files; `SuggestedBase.md` §5 marks the gap.
- No `_batch-1-done.md` (batch 1 recorded its work in `_progress.md` and the old `_index.md`).
- "the owner" remains in 20 internal files (item 5).
- Real tests on the PC were never run by any batch: exact tok/s, 256k with q8 KV, LoRA memory, MTP speed, merge/rename test.
- Qwen families and other models not covered (listed in `_progress.md`).
- `google_gemma-4-12B.md` is mentioned as history in the old audit files (`_audit-batch-2*.md`, `_audit-batch-5*.md`) and in the merge notes; this is correct history, not a broken reference.

## Left for follow-up

1. Model files: none. No factual error was found in a model file during this audit. (Model files with open questions are already marked inside each file, for example Qwen3.5 QLoRA conflict, Qwen2.5-Coder YaRN/GGUF conflict.)
2. Optional cleanup: replace "the owner" with "mrbubba" or "you" in the docs if the folder is shared outside this PC.
3. Research: choose an embedding / reranker model (no report yet); cover the Qwen families listed in `_progress.md` if wanted.
4. Real tests on the PC: 4k / 32k / 128k / 256k generation speed for Qwen3.5-4B; 256k with `q8_0` KV; bf16 LoRA at 10 GB; MTP drafter speed; rename test with Apache 2.0 notice.

**Final verdict: CLEAN (0 open failures; 4 doc fixes made during this audit).**

No model file was changed during this audit.


# BaseResearch progress

Updated: 2026-12-27 (pass 117: 21 new base files, 4 earlier files extended, `README.md`, `SuggestedBase.md` rewritten, vault note written)

## Pass 117 (2026-12-27)

- Added 21 new base files for 2026 releases: Gemma 4 E2B, Mellum2.1 12B-A2.5B, MiMo-V2.6-Distill-Qwen-9B, Nanbeige4.3-3B, SenseNova-Loop-9B, Qwen4-35B-A3B, Qwen3.6-35B-A3B, Ornith-1.5-35B-A3B, Nemotron-Labs Dory2.0-4B, Inkling-2-Mini, Aion-1.0-2.3B, OLMicro-2.7B base, LFM3-1.7B, Granite 4.2 3B, Llama 3.2 1B, Ministral 3 3B, Qwen2.5-Coder-3B, Qwen2.5-Coder-1.5B, Prelude 9B base, Nemotron-Labs Cascade-3 30B-A3B, Nemotron 3.5 Lightning 30B-A3B.
- Extended 4 earlier files: `Qwen_Qwen3.5-4B.md` (owner's measured 4k-256k rows plus 8-bit table), `Qwen_Qwen3.5-9B.md` (8-bit table, gap note), `google_gemma-4-12B-it.md` and `google_gemma-4-26B-A4B-it.md` (measured 3060 rows from Ajay9o9).
- Added `README.md` (index of files), updated this file and `_index.md`, rewrote `SuggestedBase.md` with a full matrix, six-specialty recommendation, 256k speed costs and risks; added vault note `vault/10 Model/Base Model Research.md`.
- No code was changed. No model was downloaded, loaded or run. No speed or memory number was invented; missing numbers say "not measured" and name what to measure. Licences with caps were checked: Qwen2.5-Coder-3B is Qwen Research (non-commercial), LFM3 has a US$10M revenue cap, Llama 3.2 has a 700M MAU cap and naming rule. OpenMDW 1.1 allows commercial use and redistribution with notice.
- Top three candidates: Ornith-1.5-35B-A3B (best coding/agent score that still runs at 47.6 tok/s at 32k on a 3060, but 24 GB RAM floor Q4_K_M, 64 GB test host), Qwen3.5-4B (proven on the owner's PC from 4k to 256k, 19.60 tok/s at 256k), Nanbeige4.3-3B (49 tok/s at 32k, 2.79 GB Q4, 512K, self-reported high scores, needs verification). Runner-up: SenseNova-Loop-9B (128k measured at 31-33 tok/s, 242k at 10.2).
- Gaps left open: no 3060 measurement for Aion, OLMicro, Prelude, Cascade-3, Lightning, Qwen2.5-Coder-3B; 32 GB RAM unproven for Qwen4, Inkling, Qwen3.6, Ornith 35B (test hosts had 62-64 GB); 256k output unmeasured for all new bases; loop KV assumptions need real measurement.
- Old pass 117 temp builder files `_build117.py`, `_p1.py` to `_p4.py` are removed before commit.

## Status summary

- **All five batches are done and audited clean.** Batch 1: `_audit-batch-1-r2.md`; batch 2: `_audit-batch-2-r3.md`; batch 3: `_audit-batch-3-r2.md` and `_audit-batch-3-r3.md`; batch 4: `_audit-batch-4-r2.md`; batch 5: `_audit-batch-5-r2.md`.
- **Duplicate merge is done.** `google_gemma-4-12B.md` (batch 2) and `google_gemma-4-12B-it.md` (batch 5) were two reports for the same weights. They are merged into one report, `google_gemma-4-12B-it.md` (covers base `google/gemma-4-12B` and instruct `google/gemma-4-12B-it`; all benchmarks are for the -it weights), and `google_gemma-4-12B.md` was deleted. The folder now has 78 model files. The merged report reconciles the four disagreements:
  - 256k fit: unified K=V is the main case (card says `attention_k_eq_v: true`): 7.12 + 2.48 + 0.8 = 10.40 GB → fits tight on 11.0 GB usable (estimate). Separate K/V (upper bound 4.63 GB) → 12.55 GB does not fit at FP16; Q8 KV (2.32 GB) → 10.24 GB fits tight (estimate). Overhead 0.8 GB and usable 11.0 GB are used; the old 0.5 GB / 12 GB values give 10.1 GB. Overhead and usable VRAM are estimates.
  - Prompt speed: the measured community RTX 3060 12 GB run (1,293 tok/s prompt, 38.7 tok/s output) is the anchor for the bands (4k 1,000–1,400; 32k 500–800; 128k 200–350; 256k 100–200). The compute formula (51 TFLOPS × 20–35% ÷ 2 × 11.96B) gives ~430–750 tok/s and is the conservative lower bound.
  - Decode at 32k and 128k: unified K/V main answer 30–37 (7.72 GB) and 27–34 (8.53 GB); separate K/V upper bound 29–36 (7.99 GB) and 24–30 (9.60 GB). 4k is 31–38 either way; 256k 24–30 (unified).
  - Role verdict: primary role = multimodal sidecar / sub-agent; a main-brain candidate only with the MTP drafter (43–84 tok/s, estimate) or a smaller quant (IQ4_XS 34–42 tok/s). Plain Q4_K_M at 31–38 tok/s misses the 50 tok/s floor.
- **Merged index is done.** `_index.md` now lists every model file in the folder: 78 files in 18 family groups, one row per model (file, HF repo id, params total/active, context, licence, Q4_K_M size, 4k decode tok/s estimate, VRAM at 4k, fit verdict/score the file gives). The "Answer at a glance" section covers 50+ tok/s models, 128k/256k reach, commercial-friendly licences and too-big models. Fit score x/10 exists only in 13 Qwen files; other rows quote the file's own verdict and say "(no score)".
- **Step 2 is done.** `SuggestedBase.md` is written: pick = **Qwen3.5-4B** ("Bubba 4B"), with the ranked candidates, speed-floor check at 4k/32k/128k/256k, "why not" list, named sidecars and open items. Note: its speed at 128k/256k has no estimate in the report.
- **Step 3 is done — final doc audit written.** `_audit-final.md`: verdict CLEAN after fixes. Fixed in the audit: one phrase in `SuggestedBase.md` (Qwen3.5-4B 128k fit, now the report's own numbers), stale `google_gemma-4-12B.md` references in `_batch-2-done.md` and `_batch-5-done.md`, and this file's status. No model file was changed. All batch 6 steps are complete.

## Batch 1 — Qwen family (done)

Batch 1 wrote 14 Qwen model reports. 13 of them remain on disk. `Qwen_Qwen3.5-9B.md` was overwritten by batch 5; the live file at that path is batch 5's report (see `_batch-5-done.md`).

1. `Qwen/Qwen3.5-9B` - required (path overwritten by batch 5; batch-1 report and its 8.8/10 score are gone)
2. `Qwen/Qwen3.5-4B` - required
3. `Qwen/Qwen3.5-2B` - extra
4. `Qwen/Qwen3.5-0.8B` - required "one small Qwen"
5. `Qwen/Qwen3.5-35B-A3B` - required
6. `Qwen/Qwen3.5-27B` - extra
7. `Qwen/Qwen3-14B` - required
8. `Qwen/Qwen3-8B` - required
9. `Qwen/Qwen3-4B` - required
10. `Qwen/Qwen3-30B-A3B-Instruct-2507` - required
11. `Qwen/Qwen3-Coder-30B-A3B-Instruct` - required
12. `Qwen/Qwen3-Next-80B-A3B-Instruct` - required
13. `Qwen/Qwen2.5-Coder-14B-Instruct` - required
14. `Qwen/Qwen2.5-Coder-7B-Instruct` - required

## What was verified for batch 1

- Hugging Face repo ids, authors, Apache-2.0 licences, parameter counts, layer layouts, expert counts, context limits, vocab sizes and architecture flags from the model cards and `config.json` files.
- Benchmark tables from official Qwen model cards/blogs and, where noted, Artificial Analysis or benchmark aggregator pages.
- GGUF Q4/Q8 sizes from Unsloth/official GGUF repos and third-party size lists (as cited in each report).
- Unsloth fine-tuning requirement tables and model-specific guides.
- Third-party RTX 3060 12 GB speed tests, cited with URLs, plus bandwidth math for estimates.
- After writing, two source corrections were applied: Qwen2.5-Coder blog URLs now point to the official Qwen2.5-Coder posts; Qwen3.5-4B now includes a measured llama.cpp RTX 3060 run (4k 84.1 tok/s, 32k 68.1 tok/s, experimental localmaxxing data).

## Known gaps / not verified (still open)

- No tests on the owner's exact PC. Speeds for his i5-6600K + DDR4 are estimates unless a third-party 3060 test is cited.
- Qwen3.5-0.8B and 2B cards do not publish coding, agentic-coding or vision benchmark scores; recorded as "not published".
- Qwen3.5-0.8B/2B do not claim the 1,010,000-token YaRN extension on their cards; only 262,144 native is recorded.
- Qwen3-14B official card gives a thinking table and some non-thinking scores; non-thinking coverage is partial. No MMLU-Pro in the official table, so third-party values are labelled.
- Qwen3.5 llama.cpp support (hybrid GDN, vision `mmproj`, MTP tensors) was confirmed from llama.cpp pull requests and model cards, but the exact current build behaviour was not run here.
- Qwen3.5 QLoRA support is conflicting: Unsloth says QLoRA is not recommended; a third-party blog claims 12 GB QLoRA for 9B. Flagged as unverified (also recorded in `Qwen_Qwen3.5-9B.md` §10).
- Qwen2.5-Coder YaRN/GGUF context conflict: official card says GGUF only 32,768 and only vLLM supports YaRN; Unsloth says 128K GGUFs. Flagged to test.
- Qwen3.5-35B-A3B GGUF LoRA on 12 GB + 32 GB RAM: Unsloth documents the method for Qwen models (example Qwen4-35B-A3B), but no exact Qwen3.5-35B-A3B 12 GB number was found.
- Qwen3.5-35B-A3B vision benchmark table not fully copied; only rows that were read are quoted.
- Qwen3-8B third-party BFCL V4 42.6 and Qwen3-14B third-party Artificial Analysis/benchmarklist values are labelled third-party and use different settings than official tables.
- Qwen families not covered: Qwen3.5-122B-A10B/397B, Qwen3.6/Qwen3.8/Qwen4 (seen in 2026 search results), Qwen3-30B-A3B-Thinking-2507, Qwen3-4B/8B/14B-Instruct-2507 and other Thinking variants, Qwen3-VL, Qwen2.5-Coder-32B/3B/1.5B/0.5B, Qwen3-Coder-Next, small Qwen3-0.6B/1.7B (not requested).
- Non-Qwen files: each file lists its own unverified items (gated Mistral/Gemma 3 pages, Mistral-7B GGUF 401, no J-Space design details given, etc.).

## Batches 2–5 (done, audited clean)

Batches 2–5 wrote the 64 non-Qwen model files: Gemma, Mistral family, DeepSeek (batch 2, 15 files remain after the merge); plus batch 3, batch 4 and batch 5 families. See `_batch-2-done.md`, `_batch-3-done.md`, `_batch-4-done.md`, `_batch-5-done.md` and `_index.md`. The audit files are listed under Status summary above.

- The only overwrite: batch 5 wrote `Qwen_Qwen3.5-9B.md` at batch 1's path (batch-1 report and 8.8/10 score are gone). The live file is batch 5's report: estimate 40–50 tok/s at 4k on Q4_K_M, just misses the 50 tok/s floor, no /10 fit score, no third-party 3060 measurement cited.
- The only duplicate: `google_gemma-4-12B-it.md` (batch 5) duplicated `google_gemma-4-12B.md` (batch 2). Resolved in batch 6 by the merge described above.

## What remains

- **Batch 6 is complete** (merge, merged index, `SuggestedBase.md`, `_audit-final.md`). No documentation step is open.
- Open research item: the Qwen families not covered (list below), and the embedding/reranker model, which no report covers.
- Real tests the owner should run later (all wait for the owner's go): exact tok/s on the PC, 256k context with q8 KV cache, QLoRA/LoRA memory on the card for shortlisted bases, the merged 12B's MTP speed, a merge/rename test with licence notices, and the pass 117 measurements listed in `SuggestedBase.md` section 7.

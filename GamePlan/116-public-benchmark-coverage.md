# Pass 116 — public benchmark coverage (2026-12-27)

**Superseded at pass 119 (2026-12-27):** the NVIDIA EULA PDF is at `tools/llama.cpp/b13435/NVIDIA-CUDA-13.5-EULA.pdf` (pass 117), the `GamePlan/98-coding-workspace.md` line refs were re-pointed (pass 118), and `phase2_vault_check.py` PASSES; the vault-check FAIL below is the dated pass 116 run.

Goal: add three public-style benchmark suites so a stranger can compare our runs with published numbers for other models. They are built the same way as the official suites in `scripts/public_bench.py` (catalog entry, pinned dataset folder with a manifest, loader, prompt builder, code scorer, saved run). They are **our own builds of public formats, not official leaderboard runs**: no published reference scores are shown for them, no card E chart bars are added, and card F shows each one in the run dropdown under "Public-style suites (our own, not official leaderboards)".

No fake numbers, no graded-by-eye results. Every score comes from the code scorer. The judge pass stays optional and is not added to public runs (same rule as the official public suites). No model was loaded, no GPU was used, no run was pushed. No browser page was viewed this pass; page changes were checked in the source files and with `node --check website/app.js`.

## Files added or changed

- `scripts/public_suites.py` (new; `VERSION` `ps116-1`): catalog `SUITES` for the three suites, manifests/status/payload, loaders, quick/full samplers, prompt builders, code scorers, run summarizers and markdown renderer.
- `benchmarks/data/livecodebench_style/sample.json` and `manifest.json` (8 hand-made problems with hidden tests).
- `benchmarks/data/bfcl_style/sample.json` and `manifest.json` (12 hand-made items).
- `benchmarks/data/longctx_style/spec.json` and `manifest.json` (seed 20261227; windows 8192, 32768, 131072, 262144; 4 items per window full, 2 quick).
- `scripts/public_bench.py`: dispatches the three suites through `benchmark_by_id`, `dataset_status`, `load_items`, `sample_items`, `build_prompt_messages`, `score_item`, `max_tokens_for`; `reference_payload` adds `suites` and `suite_note`; `render_markdown` adds the suite block. The official `BENCHMARKS` list stays at 18 entries (the pass 72 tests assert 18), so "All benchmarks (one after another)" still sweeps only the official 7.
- `scripts/benchmark_service.py`: runs suites in `start_public_run` (code scorer, per-suite settings, BFCL multi-turn replay through per-turn chat calls, saved prompt/output timings, `suite_summary` and `speed` on completion); `public_bench_state` adds measured suite scores; a suite run in full-stack mode `all` is refused in plain words ("public-style suites run one mode at a time; pick Model only or one serving mode").
- `scripts/fetch_public_benchmarks.py`: pinned downloader `build_livecodebench_style` (builder name `livecodebench_style`) for the official LiveCodeBench data at run time.
- `website/app.js` and `website/index.html`: card F dropdown optgroup, `pbSuites()`, suite branch in `pbBench`, run note with sample size, time estimate, spec version, limits, help and source URLs before a run starts, and saved-run lines for `suite_summary` and suite limits. Card E picker stays official benchmarks only. No external URL and no em dash in the public-benchmark JS or card F (pass 72 rule kept).
- `scripts/public_suites_test.py` (new): 9 checks, see Tests below.

## What each suite is and how it is scored

### 1. LiveCodeBench-style coding (`livecodebench_style`)

- **Mirrors:** LiveCodeBench `release_v6`, contest window 2023-05-01 to 2025-04-30; official set 1,055 problems. Pinned Hugging Face dataset `livecodebench/code_generation_lite` at revision `0fe84c3912ea0c4d4a78037083943e8f0c4dd505`; `test.jsonl` to `test6.jsonl`; rows dated after the cut-off are excluded.
- **Scoring:** reply is the extracted Python code block; code runs in a separate `python -I` subprocess with a about 10 s limit against every stored test (sample tests and hidden tests). A problem passes only when all its tests pass. Score = pass@1 = mean over problems of per-problem pass@1 (one sample, so 1 or 0); `pass_at_k` uses the official unbiased formula from `compute_scores.py` (`1 - C(n-c, k) / C(n, k)`). Per-problem pass@1 is saved in the run record and `run.md`.
- **Data:** official problem statements are download-only (fair-use; the harness is MIT), so the repository ships an 8-problem hand-made sample (`lcb-style-*`, easy/medium, short tests, dated in the window) that runs offline. The loader prefers `official.jsonl` (written by the downloader) and falls back to `sample.json`.
- **Sample sizes:** Quick = 4 problems; Full = all 8 offline problems (official set = 1,055; expected time on official data is hours). Time estimates shown before a run: Quick about 4 minutes; Full about 10 minutes offline.
- **Limits:** 8 hand-made problems are easier than the real release; our runner is less safe than the official Linux container sandbox (separate Python process with a time limit, not Docker); official pass@1 averages 10 samples at temperature 0.2, ours uses 1 sample at temperature 0, so our number is a guide and not comparable to published LiveCodeBench scores.

### 2. BFCL-style tool calling (`bfcl_style`)

- **Mirrors:** Berkeley Function Calling Leaderboard (BFCL) V4, 2025-07-17 release, 22 scoring categories. V4 weights: Non-Live 10%, Live 10%, Irrelevance 10%, Multi-Turn 30%, Agentic 40%.
- **Scoring:** three kinds. Multiple-choice tool choice: chosen option letter must equal the gold tool. Single-turn call: one call parsed from the reply (JSON or Python call syntax); function name must match, every required parameter present, no unexpected parameter, each value one of the allowed values or the declared type (BFCL AST checker rules; int accepted for float, string not accepted for int). Multi-turn chain: model calls replay turn by turn on a small stateful backend; after every turn with ground truth the public state must equal the ground-truth state and every ground-truth call result must appear in the model's results so far (BFCL state and response checker rules); a turn with empty ground truth is executed but not checked; the entry passes only if every checked turn passes. Category score = percent correct. Covered overall = BFCL V4 weights renormalised over the segments present here (Non-Live 0.10 and Multi-Turn 0.30 become 25% and 75%).
- **Data:** 12 hand-made items shipped (4 multiple-choice, 4 single-turn, 4 multi-turn chains of 2 to 3 turns). Official BFCL V4 data (over 5,000 entries) is not shipped.
- **Sample sizes:** Quick = 6 items; Full = 12 items. Time estimates: Quick about 5 minutes; Full about 10 minutes.
- **Limits:** 12 hand-made items; does not cover Live, Irrelevance, Agentic (Web Search, Memory) or parallel categories; the multiple-choice tool-choice kind is our added form (BFCL's own "multiple" category expects a call, not a letter); multi-turn turns are replayed as separate chat calls with the earlier transcript in the prompt, not native tool-call messages. Easier than full BFCL V4; covered overall is not an official BFCL V4 score.

### 3. Long-context recall and accuracy (`longctx_style`)

- **Mirrors:** RULER-style configurable long-context recall (COLM 2024) with a LongBench v2 style 4-way multiple-choice accuracy item.
- **Scoring:** the same task family at 8k, 32k, 128k and 256k windows: a free-form recall item (hidden code in the document, answer with the code) and a 4-way accuracy item (policy fact in the document, pick the matching option). Recall is correct when the answer code appears exactly in the reply; accuracy is correct when the chosen letter matches. Overall score = percent of items correct from the code scorer. Output and prompt tokens per second come from llama-server `timings` and are reported **separately** per window; they never change the accuracy score. A full-stack run has no llama-server timings, so tok/s is `n/a` there.
- **Data:** deterministic synthetic generator (seed 20261227), no external data. 16 items full = 4 per window (2 recall + 2 accuracy); Quick = 8 items, 2 per window (1 recall + 1 accuracy). Windows are filled to about 0.75 English words per estimated token (words 6144 / 24576 / 98304 / 196608 for the four windows); the real prompt token count comes from llama-server and is saved with each row.
- **Sample sizes:** Quick = 8 items; Full = 16 items. Time estimates: Quick about 25 to 45 minutes; Full about 50 to 90 minutes.
- **Limits:** 16 synthetic items are smaller and simpler than RULER's 13 tasks or LongBench v2's 503 questions; it is one recall family and one accuracy family per window; speed is measured only for model-only calls.

## Source URLs (read 2026-12-27)

- LiveCodeBench repository: https://github.com/LiveCodeBench/LiveCodeBench
- LiveCodeBench scoring (`compute_scores.py`, pass@k formula): https://github.com/LiveCodeBench/LiveCodeBench/blob/main/lcb_runner/evaluation/compute_scores.py
- LiveCodeBench data (`code_generation_lite`, release_v6 files): https://huggingface.co/datasets/livecodebench/code_generation_lite
- BFCL (Berkeley Function Calling Leaderboard): https://github.com/ShishirPatil/gorilla/tree/main/berkeley-function-call-leaderboard
- BFCL V4 changelog (weights and category rules): https://github.com/ShishirPatil/gorilla/blob/main/berkeley-function-call-leaderboard/CHANGELOG.md
- BFCL paper: https://raw.githubusercontent.com/mlresearch/v267/main/assets/patil25a/patil25a.pdf
- RULER: https://github.com/NVIDIA/RULER and https://arxiv.org/abs/2404.06654
- LongBench: https://github.com/THUDM/LongBench

The same URLs are in each suite's `source_urls`, `help` and limits text, in the card F run note, in the vault notes, and in the suite markdown block at the end of `run.md`.

## What each suite can and cannot claim

- **Can claim:** the run score is a code-scored result on the shipped sample or, for LiveCodeBench, on the official release_v6 files once downloaded; the scorer version (`ps116-1`), sample size, cut-off window, spec version and limits are saved in the run record; per-problem pass@1 (coding), category scores and covered overall (tool calling), per-window accuracy, recall, choice accuracy and tok/s (long context) are saved.
- **Cannot claim:** an official leaderboard score or a direct comparison with published LiveCodeBench, BFCL V4, RULER or LongBench v2 numbers; that the sample is as hard or as large as the public sets; that the sandbox is as safe as LiveCodeBench's container; that the judge pass applies (it does not run on public suites).

## Tests and checks (2026-12-27)

- `node --check website/app.js`: exit 0 (`logs/pass116-node-check.txt`).
- `python -B -m py_compile` on the changed Python files: exit 0 (`logs/pass116-pycompile.txt`).
- New `python -B scripts/public_suites_test.py`: **PASS 9/9** (`logs/pass116-public-suites.txt`). Checks: suite registration, manifests, sample counts, help/limits/source URLs and official list still 18; quick/full sample load and determinism; LiveCodeBench scoring math (hidden tests, pass@1, official pass@k formula, no-code score 0); BFCL scoring math (multiple choice, AST checker rules, multi-turn state/response and empty-ground-truth turn, V4 weights and renormalisation); long-context windows, word sizes, determinism, recall/accuracy scoring and speed reported separately from accuracy; offline fallback (no `official.jsonl`) and official row decoding; page and runner source wiring with no URL or em dash in the public JS/card F; runner integration against a fake llama-swap server that scores a full LiveCodeBench-style run (8/8, pass@1 1.0), a full BFCL-style run (all categories 100%, covered overall 100%) and a quick long-context run (8 items, 100%, all four windows, speed 50 tok/s) and writes `run.md` with scorer version, limits and source URLs; plain refusal of a suite full-stack all-mode run.
- Existing suites: `do_not_touch_test.py` 327/327; `coding_workspace_test.py` 128/128; `website_settings_v2_test.py` 35/35; `website_settings_test.py` 27/27 (`logs/pass116-*.txt`).
- `scripts/finetune_bench_test.py` was not run to completion this pass: it already fails before the benchmark checks on this repo state because the website tabs moved in pass 111 (no `tab-finetune` element) and a temp-site full-system POST reaches live upstreams. Its pass-72 invariants (`BENCHMARKS` length 18, the exact card F dropdown lines, no URL or em dash in the public JS and card F) were kept and are also checked by the new test.
- `phase2_vault_check.py`: FAIL on this run, only for files owned by the two other active chats: `LICENSES/NVIDIA-CUDA-13.5-EULA.pdf` (new untracked binary, UTF-8 read error in the control scan) and `GamePlan/98-coding-workspace.md` (line refs to `scripts/coding_workspace.py`, changed by another chat at 15:21). Zero control-character hits, forbidden-name hits, drive-letter hits or unresolved wikilinks; the pass 116 docs and refs pass. Re-run after those chats finish.
- Backup before edits: `backups/slot1/2026-12-27/pass116/` (backup rotated out in pass 127) (701 files).
- Commit: local commit as MrBubba, message `116: public benchmark coverage`, not pushed (hash is the commit that contains this report).

Links: [[Benchmarks]], [[Fine-tuner and Benchmarks]], [[Phase 9 - Tests and Benchmarks]].

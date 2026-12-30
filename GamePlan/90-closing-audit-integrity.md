# 90 — Closing outsider audit: diagnostic benchmarks, score integrity and docs

Date: 2026-12-26. Pass 90. Read-only audit of `the project root` at HEAD `b2d677e`.

Scope: suites S1 to S8, the optional judge layer, card H, scoring integrity, training-data leakage, public claim wording, docs against code, judge wording and the teaching rule. Code, fakes and scan scripts only: no GPU, no model load, no training and no real benchmark run. No source or doc file was changed in this pass; only this report is added. `GamePlan\74b-diagnostic-benchmark-design.md` and `GamePlan\78-outsider-audit-of-fine-tuner-honesty.md` stayed untracked and untouched. No browser page was viewed; page claims below come from reading the HTML/JS/CSS and from the fake-record command shown.

## Verdict table

| Area | Verdict | Basis |
| --- | --- | --- |
| 1. Score honesty (no number the code did not compute; no cached, partial-as-complete, mode-copied or judge-as-code score) | PASS | Code paths traced and one fake-record command run; no wrong-score fault found. The missing per-part bars (F1) are a display/docs fault, listed under area 4. |
| 2. Training-data leakage (six sets against all S1–S8 item texts, public prompts, judge prompt) | WARN | Zero hits for all 44,873 indexed public prompts, 3,275 diagnostic item strings, 16 judge prompt strings, 60 more 4–7 token public prompts and all indexed IDs. Six 2–3 token public prompt stems hit generic phrases in training rows, 4 one-token public prompts could not be scanned, and 360 one-token diagnostic metadata/gold strings were skipped. No complete prompt, no item text and no judge prompt leaked. |
| 3. Public claim wording | FAIL | F2, F3 (model-card scores shown as Bubba 4B quality and "only real measured numbers" claims contradicted by the model-card table). No "passed", "complete" or "in line with" claim for a suite without a real run was found. |
| 4. Docs against code | FAIL | F1 (per-part bars documented as shown, stripped by the API), F4, F5 (stale omissions). Root `README.md` is 70 lines with six `##`; `GamePlan\README.md` is 80 lines with six `##`. |
| 5. Judge wording | PASS | The plain line is in the page, the markdown, the run record and the judge summary; the gap callout names both numbers and only lists judge-passed/code-failed items with the code rule broken. |
| 6. Teaching rule | FAIL | F6 (stale absolute "no judge model is used" lines after pass 88), F7 (bad report path), plus the stale judge omission in F4/F5. Terms and wikilinks in the pass 86–88 sections are present. |

Counts: **FAIL 3, WARN 1, PASS 2**.

## Fault list

### F1 — Card H never shows the per-part/per-job score bars (area 4)

- **What is wrong:** the service summary that feeds card H drops `subscores`, while the page renders bars only from `r.subscores`. Every saved run shown through the API therefore has no per-job bars, even though the run record (`run.json`) has them and the reports/vault note say the page shows them.
- **Exact files and lines:**
  - `scripts/benchmark_service.py:4143-4179` (`_diag_run_summary`); the result fields contain no `subscores`.
  - `website/app.js:3009-3014` (`loadDiagBench` sets `state.diag = data` from `GET /api/benchmarks/diagnostic`; line 3014 is the only assignment to `state.diag`).
  - `website/app.js:3259` (`const parts = r.subscores || [];`).
  - Docs that claim bars are shown: `vault/60 Website/Fine-tuner and Benchmarks.md:204, 220, 236, 244, 255, 266, 276`; `GamePlan/79-diagnostic-suite-s2.md:19`; `GamePlan/82-diagnostic-suite-s1.md:22`; `GamePlan/83-diagnostic-suite-s4.md:82`; `GamePlan/84-diagnostic-suite-s5.md:97`; `GamePlan/85-diagnostic-suite-s6.md:90`; `GamePlan/86-diagnostic-suite-s7.md:109`; `GamePlan/87-diagnostic-suite-s8.md:114`.
- **How proved:** a real Python command imported `scripts.benchmark_service`, built a fake saved record whose result has `subscores: [{"job": "single_hop", "label": "Single hop", "passed": 1, "total": 2, "score": 50.0}]`, and called `_diag_run_summary(rec)`. Output:
  - `SUMMARY KEYS: ['error', 'failure_counts', 'failure_items', 'failure_map', 'honesty', 'items_done', 'judge', 'mode', 'mode_name', 'not_applicable', 'partial_score', 'passed', 'plain', 'score', 'stack_load', 'state', 'total', 'unload_before']`
  - `HAS subscores: False`
  - `RECORD subscores: [{'job': 'single_hop', 'label': 'Single hop', 'passed': 1, 'total': 2, 'score': 50.0}]`
  - `grep -n "state\.diag\b\|state\.diag =" website/app.js` shows only lines 3014 (assignment) and read sites; nothing sets `state.diag` from the run response.
- **Severity:** cosmetic (display only; overall score, plain line and failure map still show the computed values), with a false docs claim.
- **Smallest fix:** add `"subscores": r.get("subscores") or [],` to the result dict in `_diag_run_summary` (one field). No doc edit needed after that.

### F2 — Root README labels model-card scores as "Bubba 4B" without saying they were not measured here (area 3)

- **What is wrong:** the quality chart gives `Bubba 4B` bars MMLU-Pro 79.1, GPQA Diamond 76.2 and LiveCodeBench 55.8, identical to the Qwen3.5-4B rows. No quality benchmark was run on this PC for Bubba 4B; the caption only says "Bubba 4B uses the same weights as Qwen3.5-4B" and the Sources line cites the model cards. A reader can take the bars as measured Bubba 4B results, especially next to the line "Bubba 4B measured on the author's test PC" above the speed table.
- **Exact files and lines:** `README.md:50` (caption), `README.md:54, 57, 60` (Bubba 4B bars), `README.md:65` (card sources, read 2026-12-17). Vault contrast: `vault/70 Tests and benchmarks/Benchmarks and proof/Benchmarks.md:39` says "our own measurements exist for speed and service tests only".
- **How proved:** `benchmarks/runs` holds zero run folders (`runs_count=0` from `find benchmarks/runs -mindepth 1 -maxdepth 1 -type d | wc -l`), so no local public benchmark or quality run exists; the three Bubba bars equal the Qwen3.5-4B bars on lines 55/58/61. The upstream Qwen card values were not fetched (offline audit), so I checked the local claim, not the card text.
- **Severity:** misleading public claim (a quality score shown under the project model name with no local measurement; the chart is titled "Model-card quality scores" and cites the cards, which is a partial mitigation).
- **Smallest fix:** rename the three bars to `Qwen3.5-4B card` (with "Bubba 4B uses these weights in a Q4_K_M file; quality not measured on this PC") or remove the Bubba 4B quality bars until a real public benchmark run is made; keep read date 2026-12-17.

### F3 — "Only real measured numbers from this PC" is contradicted by the model-card table in the same note (area 3)

- **What is wrong:** the vault Benchmarks note says only real measured numbers from this PC go there, then has a comparison table of model-card scores (Bubba/Qwen/Gemma) and itself says own measurements exist only for speed and service tests. `GamePlan\README.md` repeats "Real measured numbers only."
- **Exact files and lines:** `vault/70 Tests and benchmarks/Benchmarks and proof/Benchmarks.md:28` against `vault/70 Tests and benchmarks/Benchmarks and proof/Benchmarks.md:37-49` (table; line 39 says "our own measurements exist for speed and service tests only"); `GamePlan/README.md:16` ("Real measured numbers only. Rows exist ... through Phase 9.").
- **How proved:** read the file lines in this session: line 28, line 39, and table rows 43-49 with `(model card)` values from the Qwen/Gemma cards.
- **Severity:** misleading public claim (internal contradiction; line 39 qualifies the table, so a careful reader can recover).
- **Smallest fix:** line 28: "Only real measured numbers from this PC for speed and service rows; model-card scores are labelled and were not measured here." Line 16 of `GamePlan\README.md`: "Measured numbers with source and date; model-card numbers labelled as such."

### F4 — Root README does not mention the optional judge layer or report 88 (areas 4 and 6)

- **What is wrong:** line 67 describes card H and the eight suites but lists reports only through 87 and says nothing about the optional judge pass added in pass 88. There is no false statement (the existing suite descriptions are accurate), but the README is stale for a part changed in pass 88.
- **Exact files and lines:** `README.md:67`; code and page: `website/index.html:771`, `website/app.js:3280-3306`, `scripts/diagnostic_bench.py:205`; report exists: `GamePlan/88-optional-judge-layer.md`. `git log --oneline --name-only` for pass 88 shows docs commit `b2d677e` touched only `GamePlan/88-optional-judge-layer.md`, `GamePlan/README.md` and the vault note.
- **How proved:** read line 67 and the page/service code; checked the report list and the pass 88 commit file list.
- **Severity:** cosmetic (documentation omission; root README stays 70 lines and six `##`).
- **Smallest fix:** append one sentence on the optional judge pass and `GamePlan/88-optional-judge-layer.md` to line 67, keeping the 70-line budget.

### F5 — Vault Benchmarks note stops at pass 74 and has no card H, S7, S8 or judge section (areas 4 and 6)

- **What is wrong:** the benchmark vault note ends at "Pass 74" and never mentions the diagnostic card H, suites S1–S8 or the pass 88 judge layer; those live only in `vault/60 Website/Fine-tuner and Benchmarks.md`. A reader of the Benchmarks note does not learn about the card H / judge changes made in passes 86–88.
- **Exact files and lines:** `vault/70 Tests and benchmarks/Benchmarks and proof/Benchmarks.md:1148-1153` is the last section (Pass 74); `grep -n "diagnostic\|card H\|S1\|S8\|judge"` on that file shows only line 1144 ("LLM judge" for MultiChallenge), nothing about card H or diagnostics.
- **How proved:** grep output above and file line count 1153; the diagnostic sections are at `vault/60 Website/Fine-tuner and Benchmarks.md:199-286`.
- **Severity:** cosmetic (stale coverage, no false number).
- **Smallest fix:** add one closing line to Benchmarks.md pointing to the diagnostic sections in `Fine-tuner and Benchmarks.md` and to report 88.

### F6 — S4–S8 note lines still say "no judge model is used" without the pass 88 qualifier (area 6)

- **What is wrong:** the pass 83–87 sections state without qualification that S4, S5, S6, S7 and S8 use no judge model. Since pass 88 an optional judge pass can run on every suite S1 to S8; the code scorer still uses no judge, but the sentence as written is stale for a judged run.
- **Exact files and lines:** `vault/60 Website/Fine-tuner and Benchmarks.md:234` (S4 "No tool, file or judge model is used by S4"), `:242` (S5 "and no judge model is used"), `:252` (S6 "No judge model is used."), `:262` (S7 "No tool, file or judge model is used."), `:273` (S8 "no judge model is used."). Code: `scripts/benchmark_service.py:4215-4271` (`_diag_judge_config` for any suite) and `_judge_saved_run_on_disk` (pass 88); page controls `website/index.html:736-771`.
- **How proved:** read the five lines and searched the service/page; pass 88 report and tests describe the optional judge on all suites. The scorer-only lines (`:227, :235, :243, :265`) remain true because they describe the scorer, not the run.
- **Severity:** cosmetic (stale wording; the pass 88 section at line 279 corrects the overall picture).
- **Smallest fix:** add "by the code scorer (the optional judge pass, pass 88, is off by default and separate)" to the five lines, or "with the optional judge off (the default)".

### F7 — Malformed report path in the S3 vault section (area 6)

- **What is wrong:** the report path is written `GamePlan?-diagnostic-suite-s3.md`; the real file is `GamePlan/77-diagnostic-suite-s3.md`. The `?` is not a valid path and the report number is missing.
- **Exact file and line:** `vault/60 Website/Fine-tuner and Benchmarks.md:205`.
- **How proved:** grep for `GamePlan?` returned only that line; a grep in this session read `GamePlan/77-diagnostic-suite-s3.md:17`, so the report exists and the number is 77.
- **Severity:** cosmetic (broken reference).
- **Smallest fix:** replace with `GamePlan\77-diagnostic-suite-s3.md`.

## 1. Score honesty — PASS

What I traced in code and fake data:

- **No cached score shown as fresh.** Card H reads `GET /api/benchmarks/diagnostic`; `diagnostic_bench_state` (`scripts/benchmark_service.py` symbol `diagnostic_bench_state`) builds `runs` and `latest` from saved `run.json` files at read time. `website/app.js:3009-3014` is the only code that assigns `state.diag`. Public benchmark state (`public_bench_state`, line 3037) also rebuilds from saved runs each time; there is no score cache.
- **No complete run built from a partial one.** `_diag_run_summary` copies `score` only from the stored `result["score"]`. In `_run_diagnostic`, `res["score"]` is set only when `res["state"] == "complete"` (`scripts/benchmark_service.py:4838`), and stopped/failed runs show `passed of total (state)` or `X of Y items passed so far` (`website/app.js:3251, 3346`). `diagnostic_bench_state.latest` keeps stopped/failed entries with `score: None`; the chip prints `passed of total (state)` when `score` is not a number (`website/app.js:3195`). Public `pick_measured` accepts only `state == "complete"` with a numeric score (`scripts/public_bench.py:772-787`), and Quick samples are labelled "Quick sample" / "not leaderboard comparable" (`website/app.js:2454, 2470, 2582`).
- **No mode copies another mode's result.** Rows are kept in `rows_by_mode[k]` keyed by the mode letter (or `""` for model only), `refresh(l)` recomputes each mode's summary from its own rows (`scripts/benchmark_service.py:4808-4859`), and S7 not-applicable items are per-mode (`na_by_mode`). A sweep record has `score: None` and one result per mode; a single-mode run takes `res0["score"]`. A stopped sweep can show a completed mode's valid score beside a stopped mode; that is a genuinely completed mode, not a copy.
- **No judge number where a code number belongs.** `_judge_saved_run_on_disk` writes only `record["judge"]` and `r["judge"]`; it never writes `score`, `passed` or rows (`scripts/benchmark_service.py:3950-4088`). `build_judge_mode_summary` computes `code_score` from saved rows / the passed code score and keeps `judge_score` separate (`scripts/diagnostic_bench.py:295-370`). The page shows `W/O Judge: <code score>` from `jg.code_score` or `r.score`, and `With Judge` only from `jg.judge_score` (`website/app.js:3280-3306`). The markdown does `code_sc = r.get("score") if r.get("score") is not None else jg.code_score`, so 0 is preserved (`scripts/diagnostic_bench.py:6421-6422`). A failed judge pass writes a failed judge block with the unchanged `code_score` and the page says "The code score above is unchanged" (`website/app.js:3292`; `scripts/benchmark_service.py:4045-4058`).
- **Public scores only from saved runs.** `public_bench_state` returns `runs` and measured bars from `pb.list_public_runs`/`pb.measured_by_benchmark`; `benchmarks/runs` has 0 run folders, and the vault says Bubba 4B has "not run yet" on public benchmarks (`vault/70 Tests and benchmarks/Benchmarks and proof/Benchmarks.md:1150`).

**Limit of this area:** I did not run a real suite or open the page. The fake-record command above confirms the summary path; the page wiring was read, not viewed.

## 2. Training-data leakage — WARN

**Sets and row counts actually scanned** (every line of each `train.jsonl`; character counts are Python `len(line)`):

| Set | Rows | Characters | Main hits |
| --- | ---: | ---: | ---: |
| agent-trajectories | 403 | 40,680,554 | 0 |
| subagent-pairs | 284 | 1,283,042 | 0 |
| commitpackft-python | 4,000 | 7,886,905 | 0 |
| memory-notes-sft | 3,000 | 93,348,518 | 0 |
| s1k-reasoning | 958 | 30,279,611 | 0 |
| xlam-tool-calling | 5,000 | 8,101,635 | 0 |
| **Total** | **13,645** | **181,580,265** | **0** |

**What was indexed and how.** Logs: `logs\pass90-leak-scan.txt`, `logs\pass90-leak-scan-uncovered.txt`, `logs\pass90-leak-scan-excluded.txt`, `logs\pass90-leak-scan-uncovered-examples.txt`.

- Public benchmark prompts: 45,060 raw rows across the seven files (gpqa_diamond 198, hmmt_feb_2025 30, hmmt_nov_2025 30, ifeval 541, mmlu_pro 12,032, mmlu_redux 5,700, supergpqa 26,529). The guard loader had 44,925 prompt entries; the main index used 44,873 of them.
- Diagnostic item texts: 1,161 items over S1–S8, seeds 900001–900003 for Quick and Full (S7 Full seed 900001 only), generated with `unique_tag="pb90scan"`. `collect_item_strings` collected all strings of 40+ characters except `id`, `suite`, `job`, `kind`, `gold`: S1 540, S2 423, S3 195, S4 258, S5 258, S6 329, S7 261, S8 1,011 = 3,275 strings, all indexed. A separate scan covered the excluded fields (see below).
- Judge prompt: 16 strings (system + user message for one item per suite via `diagnostic_bench.judge_prompt`), all indexed.
- Total index: 48,164 strings (44,873 public + 3,275 diagnostic + 16 judge); 1,467,060 unique 8-token shingles; normalized by lowercasing, removing `_ { }`, replacing non-word characters with spaces. Matching rule: exact 8-token anchor containment for any prompt of 8+ tokens (full token-sequence compare); near match for prompts with 10+ tokens using distinct-shingle votes from rare shingles (document frequency ≤ 8), flagged at coverage ≥ 0.75 or Jaccard ≥ 0.85. The 510 prompts with at least 3 shingles all at df > 8 were indexed separately and checked with the same thresholds. Prompts with fewer than 10 tokens were checked by exact containment only.
- **Main result: 0 hits, 0 rows with hits.**

**Supplement 1 — raw public prompts the main index did not take** (`logs\pass90-leak-scan-uncovered.txt`):

- 190 raw public prompts (mmlu_pro 81, mmlu_redux 67, supergpqa 42) are missing from the main index; 135 of the raw prompts are below the guard's normalized 20-character prompt floor and the rest are multiset/duplicate differences. Token-length distribution `{1: 4, 2: 38, 3: 88, 4: 30, 5: 19, 6: 9, 7: 2}`.
- Exact token containment scanned 186 of them with 2+ tokens; the 4 one-token prompts (`Inflation` mmlu_pro and mmlu_redux, `Osteoclasts` mmlu_redux, `Theories` mmlu_redux) were skipped.
- **0 hits for all 60 prompts of 4–7 tokens.**
- 2–3 token prompts gave 2,709 hit positions in 536 distinct training rows, from 6 distinct prompt texts (hit counts include duplicate benchmark rows where the same stem is in mmlu_pro and mmlu_redux):

| Short public prompt | Hits | Example file:line (row contains it) |
| --- | ---: | --- |
| `−4 +  ( −3 )=` (normalizes to `4 3`) | 2,658 | `training/data/agent-trajectories/train.jsonl:35` (`...5 4 3 2 1...`) |
| `Marketing research:` | 18 | `training/data/memory-notes-sft/train.jsonl:1217` ("full service marketing research firm...") |
| `Neural networks:` | 14 | `training/data/memory-notes-sft/train.jsonl:188` ("convolutional neural networks...") |
| `(1+i)^10 =` (normalizes to `1 i 10`) | 14 | `training/data/memory-notes-sft/train.jsonl:1234` ("for i 1 i 10 i...") |
| `Crowding out` | 4 | `training/data/memory-notes-sft/train.jsonl:705` ("without crowding out travel costs...") |
| `X-chromosome inactivation` | 1 | `training/data/s1k-reasoning/train.jsonl:111` ("x chromosome inactivation in females") |

These are 2–3 token phrase/term collisions, not full-prompt copies; one is a biology topic term and four are common English or code tokens. A strict "zero literal occurrences" reading is not met at this length.

**Supplement 2 — excluded diagnostic item fields** (`logs\pass90-leak-scan-excluded.txt`):

- 1,172 distinct values from `id`, `suite`, `job`, `kind`, `gold` across the 1,161 generated items; 812 had 2+ normalized tokens (gold 385, id 427) and were scanned by exact token containment; 360 one-token values (suite/job/kind/short gold) were skipped.
- **66 hits, all key `gold`**: 61 are two-token numeric/boolean values (`31, 48`, `FALSE 12`, `FALSE 20`, `51; 27`, `63; 45`, `74; 30`, `FALSE 140`, ...) found as digit pairs in rows (e.g. `training/data/agent-trajectories/train.jsonl:3` `aria-expanded="false 20..."`, `memory-notes-sft/train.jsonl:248` `31 48`); 5 are the required phrase `I DO NOT KNOW` (`memory-notes-sft/train.jsonl:2455, 2746`; `s1k-reasoning/train.jsonl:31, 198, 345`). No `id` hit. No item id, suite id, job name, kind or longer gold answer hit.

**Verdict for area 2:** no diagnostic item text, no judge prompt text and no public prompt of 4+ tokens occurs in the six training sets; the only literal hits are 2–3 token public stems and required-refusal/numeric gold values. Because MrBubba wants zero leaks and 4 one-token prompts plus 360 one-token diagnostic metadata values were not scannable this way, WARN rather than PASS.

## 3. Public claim wording — FAIL

- **Date-stamped speed rows checked.** `README.md:41-48` speed values (74.73, 57.90, 32.18, 19.95, 24.22) round the source log means 74.729, 57.898, 32.18, 19.951, 24.219 found in `logs\phase2-benchmarks.txt` lines 30, 68, 92/94, 119, 143; vault `Benchmarks.md:11-15` copies them with dates 2026-12-17 (vault date 2026-12-18). Font/date/source are stated. Good.
- **Suite claims checked.** `README.md:67` "is built" for S1–S8, with Quick/Full counts, matches `diagnostic_bench.suite_catalog()` output: S1 12/60, S2 6/30, S3 10/40, S4 12/50, S5 12/50, S6 6/20, S7 9/36 (+24 long, 60 in C/D), S8 10/40, all `built=True`. No claim that a diagnostic suite was "passed", "complete" or "in line with" a model; reports 82–88 repeatedly say fakes only and no real run. Vault S7 real-token numbers 3993–30049 (Quick) and 3980–255323 (Full Mode D) match `logs\pass86-s7-token-ranges.txt` (min 3993, max 30049, min 3980, max 255323; tokenizer `training/base/Qwen3.5-4B/tokenizer.json`). Good.
- **Fault F2** (root README Bubba 4B quality bars from model cards, no local measurement) and **Fault F3** ("Only real measured numbers" contradicted by the model-card table) are the proven public-claim faults. Also note `README.md:60` says `LiveCodeBench` while the vault table (`Benchmarks.md:45`) says `LiveCodeBench v6 / LiveCodeBench`; cosmetic naming difference, covered by fixing F2's label.
- **Not verified:** upstream Qwen3.5-4B / Gemma 3 card values themselves were not fetched (offline audit). I verified the local numbers and the local "not measured" statements only.

## 4. Docs against code — FAIL

Checked in this session:

- **Limits:** `README.md` = 70 lines, six `##` sections (counted by command); `GamePlan\README.md` = 80 lines, six `##` sections. Both within limits.
- **Report 88 claims:** code has `PLAIN_CODE_IS_SCORE` at `scripts/diagnostic_bench.py:205`, `JUDGE_GAP_POINTS_DEFAULT = 10.0`, prompt id `judge-answer-pass-v1`, temperature 0, `gap_points` setting at `scripts/benchmark_service.py:3865-3876`, CSS `.dg-judge-gap` highlighted at `website/styles.css:1579`, page `W/O Judge` / `With Judge` at `website/app.js:3283-3300`, index static hint with plain line at `website/index.html:771`. Logs from pass 88 show `RESULT: PASS (383/383)` (`logs\pass88-finetune-bench-test.txt`), 190 `: True` lines (`logs\pass88-guard-test.txt`), `RESULT: PASS` (`logs\pass88-vault-check.txt`), 33 True lines (`logs\pass88-stop-ownership-test.txt`), `RESULT: FAIL (26/27)` only `live_website_data_untouched` (`logs\pass88-launcher-check.txt`). These match report 88's table.
- **Pass 82–87 reports:** counts, scorer ids and Quick/Full numbers match the catalog; the only contradiction found is F1 (all of them claim per-job/per-part bars are shown).
- **Faults:** F1 (per-part bars missing at the API), F4 (root README has no pass 88 judge/report 88), F5 (vault Benchmarks note stops at pass 74). F2/F3 also contradict vault line 39.

## 5. Judge wording — PASS

- The plain line appears in the page: `website/index.html:771` ("The code score is the score. The judge is a second opinion."), in the result box for every scored mode with or without a judge (`website/app.js:3303` uses `jg.plain_code_is_score`, line 3305 adds the same line when there is no judge pass), in the judge summary (`scripts/diagnostic_bench.py:205, 358, 369`), and in `run.md` (`scripts/diagnostic_bench.py:6441`).
- **Gap callout wording:** the summary line is `Judge and code differ by {diff} points: W/O Judge {code_score}% and With Judge {judge_score}%` (`scripts/diagnostic_bench.py:345-346`); the page adds `(gap setting {threshold} points)` and lists up to three items with `judge passed, code failed, code rule broken: {code_rule}` (`website/app.js:3294-3301`); the markdown says `judge passed, code failed ({code_rule})` (`scripts/diagnostic_bench.py:6440`). The list is deliberately one-sided (judge-passed, code-failed only); if the judge is lower, only the neutral two-number line appears with no "judge is right" claim. Nothing in the callout says the judge is more right than the code. The owner-purpose sentence in the vault (`vault/60 Website/Fine-tuner and Benchmarks.md:285`: "shows the code way is the better, stricter one without arguing") is not page text; the page itself stays neutral.
- **With Judge label:** `With Judge` is the judge's own pass rate over judged items, not a combined score; the always-visible plain line and the `Agreement` line (`website/app.js:3285`) keep the code score separate. Minor observation only: the labels `W/O Judge` / `With Judge` could be read as a combined score if the plain line were missed, but the plain line is rendered whenever the box is drawn.

## 6. Teaching rule — FAIL

- **Definitions and links:** the pass 86, 87 and 88 sections (`vault/60 Website/Fine-tuner and Benchmarks.md:259-286`) define their terms at first use: long context, token, tokenizer, context window, bucket, position sweep, refusal (S7); honesty, honesty item, banned value strings, required phrases, scripted call ids, needed text, recorded tool call, claim (S8); judge, code scorer, local model judge, chat-completions compatible endpoint, raw judge verdict, judge prompt version id, temperature 0, agreement rate, gap callout, gap setting (pass 88). Each section ends with wikilinks `[[Benchmarks]]`, `[[Phase 9 - Tests and Benchmarks]]`, `[[Trainer Website]]`, `[[Words List]]` (lines 268, 277, 286).
- **Stale for parts changed in 86–88:** F6 (five unqualified "no judge model is used" lines after the pass 88 optional judge), F7 (bad S3 report path), F4 (root README missing judge/report 88), F5 (Benchmarks note missing card H/judge/pass 75+ changes). Older dated sections (pass 77 "only S3 built", pass 79 "S4 to S8 not built yet") are read as history because each section is dated and later sections supersede them; I did not count those as stale faults, but a top-down reader meets "not built yet" before the pass 88 "all eight built" line.

## What is needed from MrBubba

1. **Public quality numbers decision (F2/F3):** choose whether to relabel the README/vault comparison as model-card values "not measured on this PC" or remove the Bubba 4B quality bars until a real public benchmark run is made on card E/F. If he wants real numbers, that needs a real GPU run (none exist: `benchmarks/runs` is empty).
2. **One real browser check after the one-line F1 fix:** a real diagnostic suite run (and optionally the judge pass) is needed to see card H with real scores, per-part bars, judge gap callout and resume. My audit was code, fake record and scan only; no page was viewed.
3. **Doc fixes:** approve the F1–F7 fixes (add `subscores` to `_diag_run_summary`; correct README/vault wording and the S3 report path; add the missing judge/report 88 pointers). No code or doc fix was applied in this audit.
4. **Leak-scan residual decision:** accept the six 2–3 token public stem matches (generic phrases/math digits/topic term) and the 4 one-token prompts (`Inflation`, `Osteoclasts`, `Theories`) as not leakage, or set a rule for them; also confirm whether the guard's 20-character prompt floor should stay. No diagnostic item text, judge prompt or 4+ token public prompt matched.
5. **Card values:** confirm the Qwen3.5-4B card numbers 79.1 / 76.2 / 55.8 and read date 2026-12-17; I did not fetch the upstream cards in this offline audit.

## Limits of this audit

- No GPU, model load, training or real benchmark run; `benchmarks/runs` had 0 folder entries.
- No browser view; page claims are from source reads and one fake-record command.
- I did not run the full no-model test suites in this pass; the evidence is the commands and file reads logged above and in `logs\pass90-leak-scan*.txt`. Only this report was written and committed.

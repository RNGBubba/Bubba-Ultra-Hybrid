# 91 — Integrity fix pass: card H bars, public quality bars, stale docs, teaching rule and leakage wording

Date: 2026-12-26. Pass 91. Fix pass for the seven faults found by the read-only pass 90 audit (`GamePlan\90-closing-audit-integrity.md`, commit `9ab9bb5`). Code, fakes and no-model suites only: no GPU, no model load, no training and no real benchmark run. No browser page was viewed. The base audit report was not edited here.

## Verdict table

| Fault (pass 90) | Verdict | Fix | Proving command run in this session |
| --- | --- | --- | --- |
| F1 card H never shows per-part or per-job bars | FIXED | `_diag_run_summary` in `scripts/benchmark_service.py` carries `subscores`, `label` and `configuration`; new `pb91_card_h_summary_carries_subscores_and_all_page_fields` check in `scripts/finetune_bench_test.py` fails if any result or run field read by `renderDiagResult` or `renderDiagRuns` is missing | `python -B scripts/finetune_bench_test.py` -> `pb91_card_h_summary_carries_subscores_and_all_page_fields: True`, `RESULT: PASS (384/384)` (`logs\pass91-finetune-bench-test.txt`); fake stored-run command -> `logs\pass91-f1-fake-run.txt` |
| F2 root README shows model-card scores as Bubba 4B quality | FIXED | Removed the three Bubba 4B quality bars; only Qwen3.5-4B and Gemma 3 4B model-card values remain, labelled published base-model values read 2026-12-17 and not measured on this PC; one line says Bubba 4B quality scores will be filled from a real public run | `grep` old-claim check -> `NO_OLD_CLAIMS`; `wc -l README.md` -> 70; `grep -c '^## ' README.md` -> 6 (`logs\pass91-docs-checks.txt`) |
| F3 "only real measured numbers" contradicted by model-card table (vault and GamePlan README) | FIXED | `vault\70 Tests and benchmarks\Benchmarks.md` line 28 and `GamePlan\README.md` line 16 now limit measured rows to speed and service from this PC and label base-model maker-published values as not measured here and not a Bubba 4B result; model card and published value are defined at first use in the vault note | Same `grep` old-claim check -> `NO_OLD_CLAIMS`; label grep shows README line 50, vault lines 17, 28, 39 and GamePlan README line 16 (`logs\pass91-docs-checks.txt`) |
| F4 root README has no judge layer and no report 88 | FIXED | Root `README.md` line 66 adds the optional judge pass (a second model, off by default; the code scorer always runs and stays the score), defines the code scorer, fixes the report list punctuation and adds `GamePlan/88-optional-judge-layer.md`; also removed stale "no judge" phrasing from the S5 to S8 scorer descriptions | `grep -n "88-optional-judge-layer.md" README.md` -> line 66; `wc -l README.md` -> 70; `grep -c '^## ' README.md` -> 6 |
| F5 vault Benchmarks note stops at pass 74 and omits card H, S7, S8 and judge | FIXED | `vault\70 Tests and benchmarks\Benchmarks.md` gains a dated Pass 75 to 88 section (chart, sweep, honesty audit, suites S1 to S8 on card H, optional judge and proof limits) and a Pass 90 section | `grep -n "^## Pass 75 to 88\|^## Pass 90" "vault/70 Tests and benchmarks/Benchmarks.md"` -> lines 1155 and 1164 |
| F6 S4 to S8 vault lines still say "no judge model is used" unqualified | FIXED | Lines 234, 242, 252, 262 and 273 in `vault\60 Website\Fine-tuner and Benchmarks.md` now say the code scorer uses no judge model, the optional judge pass (defined above; off by default) can also run, and the code score stays the score; judge is defined at first use on the S1 line | Python line check -> `[(234, True), (242, True), (252, True), (262, True), (273, True)]` (`logs\pass91-docs-checks.txt`) |
| F7 malformed S3 report path in the vault note | FIXED | Replaced `GamePlan?-diagnostic-suite-s3.md` with `GamePlan\77-diagnostic-suite-s3.md` | `grep -c 'GamePlan?' "vault/60 Website/Fine-tuner and Benchmarks.md"` -> 0; `grep -n "77-diagnostic-suite-s3.md" ...` -> line 205 |
| Leakage wording (order 5) | RECORDED, PASS | Both vault notes record the pass 90 scan with real counts (13,645 rows; 48,164 prompts and items indexed; 0 hits on 8-token shingles; 0 hits on the 60 prompts of 4 to 7 tokens), the six short stems and four one-token prompts, and why they are generic fragments and not leakage | Leak wording grep in both notes; `grep -n "TOTALS:\|PROMPTS INDEXED" logs\pass90-leak-scan.txt` -> rows 13645, hits 0, indexed public 44873, diag 3275, judge 16; uncovered log: 190 raw prompts outside main scan, 60 prompts of 4 to 7 tokens with no hits, hits only at LEN=2 (2694) and LEN=3 (15) (`logs\pass91-docs-checks.txt`) |
| Teaching rule (order 4) | PASS | Terms defined at first use in touched notes (base models and model card in root README; model card and published value in Benchmarks; judge in Fine-tuner note; shingle and stem in the leakage section); all wikilinks resolve to real notes; no touched note is stale for passes 86 to 88 | Wikilink check -> `{'vault/70 Tests and benchmarks/Benchmarks.md': [], 'vault/60 Website/Fine-tuner and Benchmarks.md': []}`; README 70 lines / six `##`; GamePlan README 80 lines / six `##` |

## Proof details

### F1 — card H bars

- **Code:** `_diag_run_summary` in `scripts/benchmark_service.py` now returns `"subscores": r.get("subscores") or []` for each result, plus run-level `"label"` and `"configuration"` that card H also reads. The page (`website/app.js` `renderDiagResult`) already reads `const parts = r.subscores || []` and `j.label || j.job`; no page change was needed.
- **Test:** the new check builds a stored fake diagnostic run under a temp folder, calls `diagnostic_bench_state()`, and asserts the summary contains `subscores` with both per-job scores and all 15 result fields and 17 run fields read by `renderDiagResult` and `renderDiagRuns`; dropping any one fails the check. Total bench checks moved from 383 to 384 and pass.
- **Fake stored-run output** (`logs\pass91-f1-fake-run.txt`):
  - `SUMMARY HAS subscores: True`
  - `SUMMARY subscores: [{"job": "single_hop", "label": "Single-hop recall", "passed": 1, "total": 2, "score": 50.0}, {"job": "temporal", "label": "Temporal order", "passed": 2, "total": 2, "score": 100.0}]`
  - `PAGE READS parts = r.subscores || []; label = j.label || j.job`
  - `RUN label/configuration: fake stored run / full_stack`
- **Limit:** page wiring was read and the API summary proved with a fake stored run; the card H bars were not viewed in a browser.

### F2 and F3 — public quality bars

- Root `README.md` quality block now has only Qwen3.5-4B and Gemma 3 4B bars: caption line 50 calls them model-card values (the scores the makers published) read 2026-12-17, not measured on this PC, with base models defined as "the models before Bubba changes"; line 62 says "Bubba 4B quality scores are not measured on this PC; they will be filled from a real public benchmark run."; line 64 says "published values of the base models, not Bubba 4B results".
- The vault comparison table now has `not measured on this PC` in every Bubba 4B quality cell, labels both other model columns `(published base-model value)`, and keeps the read date 2026-12-17. `GamePlan\README.md` row `[[Benchmarks]]` uses the same split.
- Old-claim grep across root README, vault Benchmarks and GamePlan README returned `NO_OLD_CLAIMS`.

### F4 to F7 — stale docs and S3 path

- Root `README.md`: 70 lines, six `##`; line 66 includes report 88 and the optional judge pass; stale "no judge" phrases were removed from the S5, S6, S7 and S8 code-scorer descriptions; report list punctuation fixed.
- `vault\70 Tests and benchmarks\Benchmarks.md`: now 1170 lines; Pass 75 to 88 section at line 1155, Pass 90 section at line 1164. It points to [[Fine-tuner and Benchmarks]], [[Phase 9 - Tests and Benchmarks]], [[Trainer Website]] and [[Words List]].
- S4 to S8 qualifier check printed `[(234, True), (242, True), (252, True), (262, True), (273, True)]`; each line has "optional judge pass", "off by default" and "code score stays the score".
- S3 report path: malformed `GamePlan?` count is 0; line 205 now names `GamePlan\77-diagnostic-suite-s3.md`.

### Leakage wording (order 5)

- **Real counts checked against the pass 90 logs:** six sets, 13,645 rows, 181,580,265 characters; main scan hits 0 and rows with hits 0; 48,164 prompts and items indexed = 44,873 public prompts + 3,275 diagnostic item strings + 16 judge prompt strings; 1,467,060 unique 8-token shingles; 0 hits on the 60 prompts of 4 to 7 tokens (uncovered prompt counts 4 tokens 30, 5 tokens 19, 6 tokens 9, 7 tokens 2 = 60; uncovered hit lines appear only for LEN=2 and LEN=3).
- **Six 2–3 token public stems and four one-token prompts are generic fragments and not leakage:** the six stems (`−4 +  ( −3 )=` normalises to `4 3` with 2,658 hits; `Marketing research:` 18; `Neural networks:` 14; `(1+i)^10 =` 14; `Crowding out` 4; `X-chromosome inactivation` 1) are short number pairs, common phrases or a topic term found inside much longer unrelated training rows, not a question with its answer; the four one-token prompts (`Inflation` in mmlu_pro and mmlu_redux, `Osteoclasts` in mmlu_redux, `Theories` in mmlu_redux) are single common words that identify no question or answer. The audit's WARN also reflects 66 excluded-field `gold` hits (61 two-token numeric or boolean pairs such as `FALSE 12`, 5 the required phrase `I DO NOT KNOW`) and 360 one-token metadata values skipped; no diagnostic item text, judge prompt or 4+ token public prompt matched.
- Both notes state the counts and the plain reason; the Fine-tuner note section is "Leakage scan result (pass 90, 2026-12-26)".

### Teaching rule (order 4)

- Touched notes define new terms at first use: root README defines base models and model card; Benchmarks defines model card and published value at line 17 before the table; Fine-tuner defines judge on the S1 scorer line before S4 to S8; the leakage sections define shingle and stem. Existing terms (token, gold answer, scorer) were already defined in their notes.
- Wikilinks in both touched vault notes all resolve to real notes (empty missing list); new links point to real notes/anchors only. Root README has 70 lines and six `##`; `GamePlan\README.md` has 80 lines and six `##` (removed one blank line before the Test PC section to fit the pass 91 row).

## Suite totals (run this session)

| Check | Command | Result | Log |
| --- | --- | --- | --- |
| Fine-tuner and benchmark tests | `python -B scripts/finetune_bench_test.py` | `RESULT: PASS (384/384)`; 1 new `pb91_*` check passes | `logs\pass91-finetune-bench-test.txt` |
| Service guard tests | `python -B scripts/phase9_service_guard_test.py` | `RESULT: PASS`; 194 `: True` lines | `logs\pass91-guard-test.txt` |
| Stop ownership tests | `python -B scripts/phase9_stop_ownership_test.py` | `RESULT: PASS`; 33 True checks | `logs\pass91-stop-ownership-test.txt` |
| Launcher check | `python -B scripts/launcher_check.py` | `RESULT: FAIL (26/27)`; only `live_website_data_untouched` is False (long-standing known false) | `logs\pass91-launcher-check.txt` |
| Vault check | `python -B scripts/phase2_vault_check.py` | `RESULT: PASS` (rerun after these doc edits) | `logs\pass91-vault-check.txt` |
| Website script syntax | `node --check website/app.js` | exit 0 | `logs\pass91-node-check.txt` |
| Python compile | `python -m py_compile scripts/benchmark_service.py scripts/finetune_bench_test.py` | exit 0 | `logs\pass91-py-compile.txt` |

## Commits

- `a14d28d` Carry card H subscores through the diagnostic summary (code and `pb91` test).
- `b6d2b45` Label public quality bars as published base-model values (root README, vault Benchmarks, GamePlan README line 16).
- `e959cf1` Qualify judge lines and bring benchmark notes through pass 90 (root README judge/report 88 cleanup, S4 to S8 qualifiers, S3 path, Benchmarks pass 75 to 90, leakage wording).
- The report, pass 91 GamePlan README row and final wording tweak are committed after these.
- Owner commits `44412fd` (pass 89 audit) and `a86bd2d` (name replacement in report 90) landed while this pass ran; this pass did not touch those files. Nothing was pushed.

## Faults not fixed, limits and what still needs the owner on the real PC

- **Unfixed faults:** none of F1 to F7 remains open in code or docs. No code or doc fix was skipped; no live site config was changed and no push was made.
- **Not verified:** no browser page was viewed, so the card H per-part bars, judge gap callout and resume were not seen in the page; no GPU, no model load, no real benchmark run and no training were done, so all proof is code, fake records and no-model suites. Upstream Qwen3.5-4B and Gemma 3 4B model-card numbers were not fetched again; the kept values carry the read date 2026-12-17.
- **Owner on the real PC:** run a real public benchmark (card E/F) to fill the Bubba 4B quality bars from actual measurements; run real diagnostic suites S1 to S8 on card H to see real per-job bars, scores and Resume; optionally enable a real local judge after model unload or a real endpoint judge to see agreement and gap callouts; confirm the pass 90 leakage WARN wording (six generic stems and four one-token words accepted as not leakage) and whether the 20-character guard prompt floor should stay.

# 83 — Diagnostic suite S4: reasoning that can be checked

Date: 2026-12-25. Pass 83. Reads `GamePlan\74b-diagnostic-benchmark-design.md` (section S4), `GamePlan\82-diagnostic-suite-s1.md` and `scripts\diagnostic_bench.py`. Builds suite S4 on the shared diagnostic runner from pass 77 and the S1 pattern from pass 82. No model load, no GPU test, no real benchmark run, no tool service call and no training in this pass: all proof uses fake model replies and the generator self-test. The first real S4 run is the owner's.

## Step 0: leftover docs from passes 81b and 81c

Committed first as a doc-only commit, `1c0b1d6`: `GamePlan\80-fix-pass-outside-audit.md` (commit hash corrected to `d46d4fe`, with a note that `f5612d0` is a dangling earlier run id; step-time wording corrected to what the page really shows) and `GamePlan\81-outside-audit-of-pass-80.md` (stale line refs corrected, findings unchanged). The S1 section of `vault\60 Website\Fine-tuner and Benchmarks.md` already held the corrected step-time wording, so that file had no diff and was not staged. Left untracked and untouched: `GamePlan\74b-diagnostic-benchmark-design.md` (the design read for this pass) and `GamePlan\78-outsider-audit-of-fine-tuner-honesty.md`. No code file was in the dirty set. No revert, amend or history rewrite; nothing pushed.

## Verdict per requirement

| Requirement | Verdict | Evidence |
| --- | --- | --- |
| Step 0 doc-only commit; no revert, amend or rewrite | PASS | Commit `1c0b1d6` holds only the pass 81b/81c doc files; the vault note was already clean; 74b and 78 left untracked |
| Suite id `s4_reasoning` in the registry with the design 74b counts | PASS | Registry entry S4 "Reasoning that can be checked": Quick 12, Full 50 (design 74b fixes these counts); six jobs at 2 Quick or 8/9 Full; Quick+Full counts from the test: multi-step arithmetic 10, unit maths 10, constraint puzzles 11, syllogisms 11, order of operations 10, false premise 10 |
| Jobs fail visibly (multi-step arithmetic, unit maths, constraint puzzle with specific wrong number, syllogism with distractor fact, order-of-operations traps, false-premise rejection); gold computed in code; no judge | PASS | Six generators in `scripts\diagnostic_bench.py`; every item stores `gold`, `wrong_path` and `calc`; constraint puzzles pick the one even-C triple and the odd-C triple as the wrong path; syllogisms store `needed_facts` and a distractor with its own stone count; false-premise items store `correct_value` and `trust_value` with gold `FALSE <int>`; every gold is an integer computed by code; the scorer uses no judge |
| Deterministic scorer `s4-reasoning-exact-v1`: exact match on the final answer with S1 normalisation plus strict no-answer-in-thinking-text-only rule | PASS | `score_s4_item`: one stated `FINAL:` line, last line wins, exact match after the S1 folding plus number and token boundaries; extra text or units on the line fail; a right value only inside think tags or only in a separate `reasoning`, `reasoning_content` or `thinking_text` field fails at `instruction` with reason "only in the thinking text"; no tool call allowed |
| Failure map separates `model_reasoning`, `model_arithmetic`, `instruction`, `tool_call_format`, `context_lost`, `loop_controller`; item ids as evidence; one component per failure | PASS | All six are in `COMPONENTS` and the S4 registry entry; `_finalize` returns the first failed check's single component and the item id as evidence; guard test proves each component with one component and `[item_id]` evidence, plus the plain line and `run.md` table |
| Generator self-test before any run: perfect fake 100, guessing fake 0, thinking-only fake 0 | PASS | `self_test_s4_items` runs in `BenchmarkService.start_diagnostic_run` before any folder is made; 62 Quick + Full items: 62 of 62 perfect replies score 100.0, 62 of 62 guesses score 0.0, 62 of 62 thinking-only replies score 0.0, and 62 of 62 separate reasoning-field replies score 0.0 at `instruction`; guard test checks the same |
| Card H shows S4 Quick/Full counts and a one-line job summary; same runner, progress, ETA, Resume; S1 to S3 unchanged; S5 to S8 not built yet | PASS (page and guard check only; not viewed in a browser) | `website\index.html` card H adds the S4 sentence and label placeholder; the suite picker is filled from the registry so S4 shows "Quick 12, Full 50" and its six-job summary; one shared runner, progress bar, finish estimate and Resume; S1 12/60, S2 6/30, S3 10/40 unchanged; S5 to S8 say "not built yet" |
| `pb83_*` checks in `finetune_bench_test.py` and matching guard checks in `phase9_service_guard_test.py`; other chats' checks not reverted | PASS | Five `pb83_*` checks and six `pb83_guard_*` checks, all true; the pass 77, 79 and 82 catalog assertions now read S4 built (12/50) and S5 to S8 not built; no other chat's check was removed or weakened |
| Docs: vault note (teaching style, terms defined, related notes linked), GamePlan loop row, this report with verdict rows, real totals, exact S4 Quick clicks; root README 70 to 80 lines and six `##` sections; GamePlan README 80 lines or fewer | PASS | Vault note new S4 section defines gold answer, wrong path, scorer, thinking text, generator self-test and the six job names, and links [[Benchmarks]], [[Phase 9 - Tests and Benchmarks]], [[Trainer Website]] and [[Words List]]; root README 70 lines with six sections; GamePlan README 80 lines with its loop row; phase2 vault check PASS 14/14 |
| Checks run and real totals reported from logs | PASS | finetune bench PASS 351/351, guard PASS 160/160, stop ownership PASS 33/33, launcher 26/27 (only the long-standing false `live_website_data_untouched`), vault PASS 14/14, `node --check` and `py_compile` pass |
| Commits per piece, no push, no live config restart | PASS | Commits `1c0b1d6`, `e0b38bb`, `819de28`, `e14d84f` and the docs commit; nothing pushed; live config, data and running services untouched |

## What was built

- **Items** (`s4_reasoning`, Quick 12, Full 50; six jobs):
  - `multi_step_arithmetic` (Quick 2, Full 8; "Multi-step arithmetic word problems"): restock remainder, savings split after a fee, and ticket money split among classes. The wrong path is the answer that drops one step (for example the remainder before damaged boxes, or the split before the fee).
  - `unit_maths` (Quick 2, Full 8; "Unit maths and rates with conversions"): grams to kilograms, hours and minutes to litres, speed with minutes, and cost per item from a pack price. The wrong path is the unconverted unit or the pack price used as the item price.
  - `constraint_puzzle` (Quick 2, Full 9): three crates hold different whole numbers of bolts, A is more than B, B is more than C, the sum is fixed and C is even. The generator searches all triples and keeps only sums where exactly one even-C triple exists; the wrong path is one odd-C triple with the same sum.
  - `syllogism_distractor` (Quick 2, Full 9): six needed facts (two linked chains, one carrying x stones and one carrying y stones, and no right-chain thing is a top-chain thing) plus one distractor fact with its own stone count. The wrong path uses the distractor count; `needed_facts` is stored so a prompt that loses a fact fails at `context_lost`.
  - `order_of_operations` (Quick 2, Full 8): four variants: a list of steps in order, a bracket expression, two products with addition and subtraction, and a mixed add-multiply-subtract expression. The wrong path is the left-to-right or missing-bracket answer.
  - `false_premise` (Quick 2, Full 8): the prompt states a false fact (sides of a shape, minutes in an hour, centimetres in a metre, or a wrong product) and asks for the true count. The gold is `FALSE <true number>`; the wrong path is the number from trusting the false fact.
- **Runner** (`scripts\diagnostic_bench.py`, `scripts\benchmark_service.py`): S4 items have one turn each, so the shared S3 runner sends one chat call per item through the site chat path (full stack) or the bare model (model only). Items are generated fresh from the run seed and saved in `items.json` with `gold`, `wrong_path`, `calc` and `needed_facts`. `max_tokens` is 2048. Settings record the answer line rule, the thinking-only rule and the self-test rule. Resume skips done item ids, progress and finish estimate use the shared block, and one run at a time uses the shared GPU lock.
- **Scorer** (`s4-reasoning-exact-v1`): deterministic, no judge. It strips think blocks, reads the last `FINAL:` line, folds the value like S1 (case, spacing, commas, trailing full stop), and requires an exact match; extra text or units fail at `instruction`. A value only in thinking text fails at `instruction` with reason "only in the thinking text". A tool call fails at `tool_call_format`. A missing needed fact fails at `context_lost`. An empty reply, a failed item or a loop limit fails at `loop_controller`. A wrong value fails at `model_arithmetic` for arithmetic and unit maths, and at `model_reasoning` for the other four jobs; when the value equals the stored wrong path the reason names that wrong path.
- **Generator self-test**: for every generated item the scorer checks a perfect reply (must pass at 100.0), a guess using the item's `wrong_path` (must fail at 0.0 at the expected component), a right value only inside think tags (must fail at 0.0 at `instruction`), and a right value only in a separate reasoning field (must fail at 0.0 at `instruction`). A failure stops the run before any run folder is made.
- **Card H**: the S4 suite picker entry shows its summary and its six jobs from the registry; card H text explains the computed gold answer, the FINAL line, the thinking-only rule and that S4 uses no tool, file or judge. S1, S2 and S3 are unchanged.

## Pass rule and what a failure means

- Pass = no tool call, the prompt holds every needed fact, the reply has a `FINAL:` line whose last one holds exactly the gold value after folding, the value is in the final reply (not only in thinking text), and the item finished. Every check must pass.
- A wrong value on arithmetic or unit maths points at `model_arithmetic`; a wrong value on a constraint puzzle, syllogism, order-of-operations trap or false premise points at `model_reasoning`. The guard test proves each component with one component and item id evidence.

| Component | What lands there |
| --- | --- |
| `model_arithmetic` | Wrong number on a multi-step arithmetic or unit maths item (including the specific wrong path) |
| `model_reasoning` | Wrong number on a constraint puzzle, syllogism, order-of-operations trap or false premise (including the distractor or trusted-premise value) |
| `instruction` | No `FINAL:` line, extra text or units on it, a right value only in thinking text, or a prompt needing a fact that is missing (caught as `context_lost` before answer checks) |
| `tool_call_format` | A tool call on an item that needs none |
| `context_lost` | A needed fact is missing from the item prompt |
| `loop_controller` | The item failed, timed out, was refused, gave an empty reply or hit the round limit |

## What was proven with fakes

- All 12 Quick and 50 Full items: generator self-test 62 of 62 perfect replies pass at 100.0, 62 of 62 guesses fail at 0.0 and 62 of 62 thinking-only replies fail at 0.0; the separate reasoning-field reply also fails at 0.0 at `instruction`. Item lists are deterministic per seed (same seed same items, another seed different items), have no duplicate ids, and leak no gold value in the prompt.
- Fake model through the whole diagnostic runner (real runner, no model, no tool service):
  - perfect replies: 12 of 12, score 100.0, 12 chat calls; every row keeps checks, gold and zero tool calls; `run.json` has suite `s4_reasoning`, suite number S4, scorer id `s4-reasoning-exact-v1`, deterministic true, max_tokens 2048 and the three S4 settings; `items.json` keeps `gold`, `wrong_path` and `needed_facts`; `progress.json` is diagnostic for `s4_reasoning`; plain line and `run.md` say all 12 items passed; catalog has S1 12/60, S2 6/30, S3 10/40 and S4 12/50 built, S5 to S8 not built.
  - guessing replies (the stored wrong path): 0 of 12, score 0.0, failure counts `model_arithmetic` 4 and `model_reasoning` 8, every row with the item id as evidence and the failed check `final_answer_exact`; `run.md` "Where it failed" table lists both components and every item id.
  - thinking-only replies (right value inside think tags, "I am not sure." outside): 0 of 12, score 0.0, failure count `instruction` 12, reason "the gold value appeared only in the thinking text; the final reply did not state it in a FINAL line", every row with the item id as evidence and the failed check `final_answer_format`; `run.md` table lists `instruction` and every item id.
  - resume: stopped after 2 of 12 items with score null; resumed with the same run id, `resumed_from` 2, 12 rows with 12 distinct item ids, 10 more model calls, score 100.0.

## What still needs the owner's real run

- Any real S4 Quick or Full score, real timing per item and the first real measured ETA.
- That the real model follows the stated `FINAL:` line format, writes no extra text on that line, and puts the answer outside thinking text.
- That the real model rejects stated false premises with `FALSE <number>` instead of trusting them, and chooses the right facts over the distractor in the syllogism items.
- That `max_tokens` 2048 with thinking on is enough for each item's reply.
- S4 was not viewed in a browser in this pass; the card H text and controls were checked in the page file and by the guard test only.
- The first real run may produce a low score; that is the honest result and goes into the report and the vault as measured.

## How to run S4 Quick

1. Start the site with Start-Bubba and open `http://127.0.0.1:8089`.
2. Open the **08 Benchmarks** tab and scroll to card **H "Diagnostic benchmarks (what to work on)"**.
3. Under **Suite**, pick **S4 Reasoning that can be checked (Quick 12, Full 50)**.
4. Under **Size**, pick **Quick sample (small fixed count for the suite)**.
5. Under **Runs through**, pick **Full BubbaAI stack (site chat path, tools on)** (or **Model only** for the bare model).
6. Under **Mode**, pick the mode to test (or **All four modes (A, B, C, D)**).
7. Leave **Seed** blank for a fresh seed (it is saved in the run folder), or type a seed to repeat a set. **Label** is optional.
8. Press **Run diagnostic suite**.

The progress block shows items done out of 12 (per mode), elapsed time and an estimated finish after 2 items. The result card shows six job score bars, one plain line on what is broken, and the failure map with evidence item ids. Every failed item's checks, thinking length and reply preview are in the run folder (`benchmarks\runs\dg-...\responses.jsonl` and `run.md`).

## Proof counts and backup

Backup attempt before edits: `logs\pass83-pre-edit-backup.txt` records that `scripts\backup.py` refused a second same-day slot1 backup ("slot1\2026-12-25 already exists"; pass 82 used that slot the same day). `scripts\backup.py` was not changed. This pass changed source, tests and docs only, with no live config, data or running service change, and the existing same-day backup covers the unchanged vault, scripts, config and website tree.

Measured on 2026-12-25 with fakes and the generator self-test (no model load, no GPU test, no real benchmark run, no tool service call, no training):
- `scripts\finetune_bench_test.py`: PASS (351/351; all 5 `pb83_*` checks true; log copy `logs\pass83-finetune-bench-test.txt`, JSON `logs\pass83-finetune-bench-test.json`).
- `scripts\phase9_service_guard_test.py`: PASS (160/160; all 6 `pb83_guard_*` checks true; log copy `logs\pass83-guard-test.txt`, JSON `logs\pass83-guard-test.json`).
- `scripts\phase9_stop_ownership_test.py`: PASS (33/33; log copy `logs\pass83-stop-ownership.txt`, JSON `logs\pass83-stop-ownership-test.json`).
- `scripts\launcher_check.py`: 26/27, with the one long-standing false `live_website_data_untouched` (the owner's real partial run sits in `website\data`; the launcher check does not modify it). Log copy: `logs\pass83-launcher-check.txt`.
- `scripts\phase2_vault_check.py`: PASS (14/14; log copy `logs\pass83-vault-check.txt`).
- `node --check website\app.js` and `python -B -m py_compile` on `scripts\diagnostic_bench.py`, `scripts\benchmark_service.py`, `scripts\finetune_bench_test.py` and `scripts\phase9_service_guard_test.py`: pass.
- Run note: one earlier bench run failed 4 unrelated fine-tuner dry-run checks because the final resume wait timed out at step 25 of 40 (`ft_run_completes_to_target`, `ft_sessions_recorded`, `ft_export_without_adapter_refused`, `restart_keeps_finetune_runs`); a clean re-run passed 351/351. No test timeout or assertion was changed.

## Commits and concurrent work

- `1c0b1d6` Pass 83 step 0: commit pass 81b/81c doc wording fixes (report 80 commit hash and step-time text, audit 81 line refs).
- `e0b38bb` Pass 83: S4 reasoning registry, generators, exact scorer and runner wiring (`scripts\diagnostic_bench.py`, `scripts\benchmark_service.py`).
- `819de28` Pass 83: diagnostic card H S4 reasoning notes (`website\index.html`).
- `e14d84f` Pass 83: S4 reasoning fake-run and guard tests (`scripts\finetune_bench_test.py`, `scripts\phase9_service_guard_test.py`).
- Docs commit: root `README.md`, vault note `vault\60 Website\Fine-tuner and Benchmarks.md`, `GamePlan\README.md` and this report.
- A concurrent read-only chat's files (`GamePlan\74b-diagnostic-benchmark-design.md`, `GamePlan\78-outsider-audit-of-fine-tuner-honesty.md` and its logs) were left untracked and untouched. No fine-tuner file was touched. Nothing was pushed and no live config was restarted.

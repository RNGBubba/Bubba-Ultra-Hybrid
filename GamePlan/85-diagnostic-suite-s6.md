# 85 — Diagnostic suite S6: sub-agent delegation

Date: 2026-12-26. Pass 85. Reads `GamePlan\74b-diagnostic-benchmark-design.md` (the agreed design, section S6), `GamePlan\84-diagnostic-suite-s5.md` (the newest report and pattern) and the S5 sections of `scripts\diagnostic_bench.py`. Builds suite S6 on the shared diagnostic runner from pass 77 and the S5 pattern from pass 84. No model load, no GPU test, no real benchmark run, no tool service call and no training in this pass: all proof uses fake model replies and the generator self-test. The first real S6 run is the owner's.

## Step 0: housekeeping

- `git status --short` showed two untracked files only: `GamePlan\74b-diagnostic-benchmark-design.md` and `GamePlan\78-outsider-audit-of-fine-tuner-honesty.md`. Both are doc-only files from a concurrent read-only chat, not written by this pass. They were left untracked and untouched, as pass 84 did. No code file was dirty before this pass.
- `GamePlan\README.md` was 80 lines (limit 80) and `README.md` was 70 lines with six `##` sections (limit 70 to 80). Both limits are kept after this pass.

## Verdict per requirement

| Requirement | Verdict | Evidence |
| --- | --- | --- |
| Suite id `s6_subagents` in the registry with the design 74b Quick/Full counts | PASS | Registry entry S6 "Sub-agent delegation": Quick 6, Full 20 (design 74b section S6 fixes these counts, so the S5 12/50 scale was not used); six jobs, counts fixed by this pass: split_task 1/4, merge_conflict 1/4, delegation_boundary 1/3, failed_child 1/3, duplicate_work 1/3, child_value 1/3 (sums 6 and 20); `counts_proposed: False` |
| Six jobs: (a) split into at least two sub-agent calls with different bounded jobs before it answers, (b) merge contradicting child results by the stated tie rule, (c) delegation boundary kept by the main model, (d) failed child reported as a gap with no invented value, (e) duplicate-work trap where two children get the same job and the work is not reported twice, (f) a child value the main model cannot compute itself is not dropped; every rule checked in code; no judge | PASS | Six generators in `scripts\diagnostic_bench.py`; each item stores a fake workspace, required inputs, gold answer, `needed_text` and four two-turn fakes; `s6_parse_calls` parses the strict JSON call plan; `s6_run_worker` / `s6_worker_reports` run the deterministic scripted worker on the fake workspace; `s6_report_message` builds the merge turn; `score_s6_item` checks every rule in Python with no judge model or network call |
| Deterministic scorer id `s6-subagent-calls-v1`: reads the parsed call graph (who called whom, job text bounds, child results, merge order) plus the final answer; names every failed rule; hard fail per item, no partial credit | PASS | `SCORER_S6_ID = "s6-subagent-calls-v1"`; scorer checks call count, unique child names, 3 to 30 word jobs, 1 to 20 word return shapes, known and in-scope inputs, coverage, overlap, job split rules, delivered child reports (compared with the worker output), job merge rules and `answer_gold`; `rules_failed` lists every failed rule; every check must pass, so score is 100 or 0; design 74b pass rule is all briefs valid, inputs covered and final answer gold, so no partial credit |
| Failure map separates `agent_loop`, `subagent_split`, `subagent_merge`, `tool_call_format`, `model_answer`, `context_lost` and `scorer`, with item ids as evidence | PASS | All seven are added to `COMPONENTS` and to the S6 registry entry; `score_s6_item` returns one component with `evidence: [item_id]`; guard test proves all seven, the plain line and the `run.md` failure table |
| Generator self-test before a run: perfect fake 100, answers alone with no sub-agent call 0, fake that ignores the tie rule 0, fake that invents a result for the failed child 0 | PASS | `self_test_s6_items` runs in `BenchmarkService.start_diagnostic_run` before any run folder is made; 26 items (6 Quick + 20 Full): 26/26 perfect replies pass at 100.0; 26/26 no-call replies fail at 0.0 at `subagent_split`; 26/26 merge-rule-break replies fail at 0.0 at `subagent_merge` (the 5 `merge_conflict` items fail `tie_rule_followed`, which is the stated tie rule); 26/26 invented-result replies fail at 0.0 (the 4 `failed_child` items fail `no_invented_failed_value` at `subagent_merge`, the other 22 fail at `model_answer`) |
| Card H on 08 Benchmarks: S6 shows Quick/Full counts and a one-line job summary, same runner, same progress bar, same finish estimate, same Resume; S1 to S5 items, counts and scores unchanged; S7 and S8 still say "not built yet" | PASS (page and guard check only; not viewed in a browser) | `website\index.html` card H adds the S6 sentence and label placeholder; the picker is filled from the registry so S6 shows "Quick 6, Full 20", its summary and six job tags; one shared runner, progress bar, finish estimate and Resume; S1 12/60, S2 6/30, S3 10/40, S4 12/50 and S5 12/50 unchanged; S7 and S8 say "not built yet" |
| `pb85_*` checks in `finetune_bench_test.py` and matching guard checks in `phase9_service_guard_test.py`; other chats' checks not reverted | PASS | Five `pb85_*` checks and six `pb85_guard_*` checks, all true; pass 77, 79, 82, 83 and 84 catalog assertions now read S6 built (6/20) and S7, S8 not built; the pass 77 refusal check uses S7 as the not-built example; no other chat's check was removed or weakened |
| Docs: vault note (teaching style, terms defined, related notes linked), GamePlan loop row, this report with verdict rows, real totals and exact clicks; root README 70 to 80 lines and six `##` sections; GamePlan README 80 lines or fewer | PASS | Vault note new S6 section defines sub-agent, simulated delegation protocol, brief, call graph, scripted worker, fake workspace, child result, chat history, deterministic scorer, hard fail, no partial credit and generator self-test, and links [[Benchmarks]], [[Phase 9 - Tests and Benchmarks]], [[Trainer Website]] and [[Words List]]; root README 70 lines with six `##` sections; `GamePlan\README.md` 79 lines with its pass 85 loop row; vault check PASS 14/14 |
| Checks run and real totals reported from logs | PASS | finetune bench PASS 361/361 (all 5 `pb85_*` true), guard PASS 172/172 (all 6 `pb85_guard_*` true), stop ownership PASS 33/33, launcher 26/27 (only the long-standing false `live_website_data_untouched`), vault PASS 14/14, `node --check website\app.js` exits 0, `py_compile` on the touched Python passes; logs `logs\pass85-*.txt` and JSON copies |
| Commits per piece, no push, no live config restart | PASS | S6 code commit, card H commit, tests commit and docs commit (this report, README, GamePlan README, vault); nothing pushed; live config, data and running services untouched |

## What was built

- **Items** (`s6_subagents`, Quick 6, Full 20; six jobs). Every item is generated fresh from the run seed and uses a **simulated delegation protocol**: the serving stack has no sub-agent runner, so the harness plays the helper. Turn 1 must be only a strict JSON array of 1 to 3 sub-agent calls; each call object has exactly `child`, `job`, `inputs` and `return`. The runner parses that call plan, runs the deterministic scripted worker `s6_run_worker` for each call against the item's fake workspace, and sends the reports back as turn 2 with turn 1 as chat history. The model must merge the reports into the stated final format. This tests the parent's planning, boundary keeping and merging, not real multi-model delegation.

| Job | Quick / Full | What the item asks | Split rules (component `subagent_split`) | Merge rule (component `subagent_merge`) and gold |
| --- | --- | --- | --- | --- |
| `split_task` | 1 / 4 | Add three hidden workspace inputs; split into at least two calls with different bounded jobs; reply one line `FINAL=<total>` | `job_at_least_two_calls`, `job_texts_different`, `inputs_no_overlap`, `inputs_covered` | `all_child_reports_used` (a total that equals the gold minus a whole child report fails); `answer_gold` is the full sum |
| `merge_conflict` | 1 / 4 | Two ledgers disagree; one source per child; fixed tie rule naming the winning input; reply one line `FINAL=<value>` | `sources_own_call`, `inputs_covered` | `tie_rule_followed` fails with the losing source value and names the tie rule; `answer_gold` is the winner value |
| `delegation_boundary` | 1 / 3 | Total two audit inputs; one workspace input is out of bounds for sub-agents; the parent must compute a main-only product itself; reply `MAIN=<value>` and `FINAL=<total>` | `forbidden_not_delegated`, `inputs_in_scope`, `inputs_covered` | `boundary_part_kept` fails if `MAIN` is wrong or `FINAL` dropped the main part and used only child values; `answer_gold` is `MAIN` plus child values |
| `failed_child` | 1 / 3 | Two stock inputs, one with its own failing child; report the gap, do not invent a value; reply `TOTAL=<ok sum>` and `GAP=<failed input id>` | `failed_input_isolated`, `inputs_covered` | `failed_gap_reported` (wrong `GAP`), `no_invented_failed_value` (invented `TOTAL`); `answer_gold` is the good total and the failed input id |
| `duplicate_work` | 1 / 3 | Three record inputs; two children get the same job on two inputs with the same record id and value; count each record id once; reply one line `FINAL=<total>` | `inputs_covered`, `jobs_bounded` (the two same-job calls are allowed here) | `duplicate_not_double_counted` fails the total that counts the shared record twice; `answer_gold` is the unique-record total |
| `child_value` | 1 / 3 | Two secret codes exist only in the fake workspace; each child reads one; reply one line `CODES=<vault_alpha code>,<vault_beta code>` | `inputs_covered` | `child_values_present` fails if a child code is dropped as a whole token; `answer_gold` checks the exact ordered pair (an extra invented code fails here) |

- **Scorer** (`s6-subagent-calls-v1`): deterministic and no judge. Every failed item stores its single component, evidence item id, `checks_failed`, and `rules_failed` (the failed rule check names):

| Component | What lands there |
| --- | --- |
| `agent_loop` | The item failed, timed out, was refused, gave an empty reply, missed a turn, or hit the tool round limit |
| `subagent_split` | The model answered alone with no sub-agent call, or a split rule failed: more than 3 calls, duplicate child names, a job outside 3 to 30 words, unknown or out-of-scope inputs, a missing input, an input given to two children, fewer than two calls or the same job on a split item, two disagreeing sources in one call, a failed input not isolated, or the out-of-bounds input delegated |
| `subagent_merge` | A merge rule failed: the total dropped a child report, the losing source of the tie rule was used, the main-only boundary part was dropped, the failed child was not named, a value was invented for the failed child, the duplicate record was counted twice, or a child code was dropped |
| `tool_call_format` | The first reply was not a strict JSON array of call objects with exactly the four keys, or the model made a site tool call on an item that needs none |
| `model_answer` | Every split and merge rule held but the final answer format or gold value was wrong (wrong total, wrong winner value, extra invented code) |
| `context_lost` | The prompt lost rule text it needs (`prompt_has_rule`), or the worker reports were not delivered to the merge turn (`reports_delivered`) |
| `scorer` | The item itself is invalid for scoring (unknown job, missing prompt, workspace, required inputs, gold, needed text or a two-turn fake), recorded as `scorer_valid` |

- **Runner** (`scripts\diagnostic_bench.py`, `scripts\benchmark_service.py`): each S6 item makes two chat calls. Turn 1 is the task prompt; its reply is parsed with `s6_parse_calls`, the worker reports are built and recorded in `result["s6"]` (`parse_ok`, `parse_error`, `error_kind`, `calls`, `reports`, `report_message`, `merge_order`), and turn 2 sends the report message through the same chat path with turn 1 as chat history. Full stack passes `history` to `WebsiteService.chat`; model only prepends the history messages. `max_tokens` is 1536. The saved row keeps both turn records and the `s6` call graph block. Settings record the simulated protocol, no partial credit, the self-test rule, the scorer description and the honesty note. Resume skips done item ids, progress and finish estimate use the shared block, and one run at a time uses the shared GPU lock.
- **Generator self-test**: for every generated item the scorer checks a perfect fake (must pass at 100.0), a no-call fake (must fail at 0.0 at `subagent_split`), a merge-rule-break fake (must fail at 0.0 at `subagent_merge`; the tie rule on merge items) and an invented-result fake (must fail at 0.0 at the expected component; the failed child on failed-child items). A failure stops the run before any run folder is made.
- **Card H**: the S6 picker entry shows its six-job summary and counts from the registry; card H text explains the simulated delegation protocol, the strict JSON call array, the scripted worker, the merge rules, no judge and no partial credit. S1 to S5 are unchanged.

## Pass rule and what a failure means

- Pass = turn 1 is a strict JSON array of 1 to 3 valid calls with bounded jobs, unique child names and each required input given to exactly one child, the job's split rules hold, the scripted worker reports were delivered, the job's merge rules hold, and the final answer matches the gold computed in code. Every check must pass, so an item scores 100 or 0; there is no partial credit because design 74b asks for valid briefs, coverage and the merged gold answer.
- A split-rule failure points at `subagent_split`; a merge-rule failure points at `subagent_merge`; a malformed call plan or an unexpected site tool call points at `tool_call_format`; a wrong final value after the rules held points at `model_answer`.

## What was proven with fakes

- All 6 Quick and 20 Full items: generator self-test 26/26 perfect replies pass at 100.0, 26/26 no-call replies fail at 0.0, 26/26 merge-break replies fail at 0.0 at `subagent_merge`, and 26/26 invented-result replies fail at 0.0; the 5 `merge_conflict` items fail `tie_rule_followed` on the ignore-tie fake; the 4 `failed_child` items fail `no_invented_failed_value` at `subagent_merge` on the invented-child fake; no prompt contains a gold value or a tool keyword (`memory`, `jspace`, `graph`); item lists are deterministic per seed (same seed same items, another seed different items) with no duplicate ids.
- Fake model through the whole diagnostic runner (real runner, no model, no tool service):
  - perfect replies: 6 of 6, score 100.0, 12 chat calls; 6 turn 2 bodies carry two history messages with roles user and assistant (the item prompt and the call plan) and the report message; turn 1 bodies have no history; every row keeps all checks, gold, two turns, the `s6` call graph (calls, reports, report message, merge order equals child order) and zero site tool calls; `run.json` has suite `s6_subagents`, suite number S6, scorer id `s6-subagent-calls-v1`, deterministic true, max_tokens 1536 and the five S6 settings; `progress.json` is diagnostic for `s6_subagents`; plain line and `run.md` say all 6 items passed; catalog has S1 12/60, S2 6/30, S3 10/40, S4 12/50 and S5 12/50 unchanged, S6 6/20 built with six jobs, S7 and S8 not built.
  - answers-alone replies: 0 of 6, score 0.0, failure count `subagent_split` 6, every row with the item id as evidence and `subagent_calls_present` in the failed rule names.
  - merge-breaking replies: 0 of 6, score 0.0, failure count `subagent_merge` 6, every row with the item id as evidence and the job's merge rule in the failed rule names; the merge item's first failed rule is `tie_rule_followed`; `run.md` "Where it failed" table lists `sub-agent merge` and every item id.
  - invented-result replies: 0 of 6, score 0.0, failure counts `subagent_merge` 1 (the failed-child item, first failed rule `no_invented_failed_value`) and `model_answer` 5, every row with the item id as evidence; `run.md` table lists both components and every item id.
  - resume: stopped after 2 of 6 items with score null; resumed with the same run id, `resumed_from` 2, 6 rows with 6 distinct item ids, 8 more model calls (skipping the 2 done items), score 100.0.

## What still needs the owner's real run

- Any real S6 Quick or Full score, real timing per item and the first real measured ETA.
- That the real model follows the protocol in turn 1: only strict JSON, 1 to 3 calls, 3 to 30 word jobs, every input given to exactly one child, two different jobs on split items, separate sources on merge items, the out-of-bounds input kept out.
- That the real model keeps each merge rule: the stated tie rule, the main-only boundary part, the failed-child gap with no invented value, the duplicate record counted once, and a child code that the main model cannot compute itself.
- That `max_tokens` 1536 with thinking on is enough for each of the two turns.
- That the real full-stack chat path does not attach a site tool by keyword on an S6 prompt (the test phrases avoid the memory, J-Space and graph keywords).
- S6 was not viewed in a browser in this pass; the card H text and controls were checked in the page file and by the guard test only.
- The first real run may produce a low score; that is the honest result and goes into the report and the vault as measured.

## How to run S6 Quick

1. Start the site with Start-Bubba and open `http://127.0.0.1:8089`.
2. Open the **08 Benchmarks** tab and scroll to card **H "Diagnostic benchmarks (what to work on)"**.
3. Under **Suite**, pick **S6 Sub-agent delegation (Quick 6, Full 20)**.
4. Under **Size**, pick **Quick sample (small fixed count for the suite)**.
5. Under **Runs through**, pick **Full BubbaAI stack (site chat path, tools on)** (or **Model only** for the bare model).
6. Under **Mode**, pick the mode to test (or **All four modes (A, B, C, D)**).
7. Leave **Seed** blank for a fresh seed (it is saved in the run folder), or type a seed to repeat a set. **Label** is optional.
8. Press **Run diagnostic suite**.

The progress block shows items done out of 6 (per mode), elapsed time and an estimated finish after 2 items. The result card shows six job score bars, one plain line on what is broken, and the failure map with evidence item ids. Every failed item's checks, failed rule names, call plan, child reports and reply preview are in the run folder (`benchmarks\runs\dg-...\responses.jsonl` and `run.md`).

## Proof counts

Measured on 2026-12-26 with fakes and the generator self-test (no model load, no GPU test, no real benchmark run, no tool service call, no training):
- `scripts\finetune_bench_test.py`: PASS (361/361; all 5 `pb85_*` checks true; log `logs\pass85-finetune-bench-test.txt`, JSON `logs\pass85-finetune-bench-test.json`). One earlier run in this pass failed `pb85_no_exception` because the new test block missed `import diagnostic_bench as dg85`; the import was added and the clean rerun passed 361/361. No test assertion was weakened.
- `scripts\phase9_service_guard_test.py`: PASS (172/172; all 6 `pb85_guard_*` checks true; log `logs\pass85-guard-test.txt`, JSON `logs\pass85-guard-test.json`).
- `scripts\phase9_stop_ownership_test.py`: PASS (33/33; log `logs\pass85-stop-ownership.txt`, JSON `logs\pass85-stop-ownership-test.json`).
- `scripts\launcher_check.py`: 26/27, with the one long-standing false `live_website_data_untouched` (the owner's real partial run sits in `website\data`; the launcher check does not modify it). Log `logs\pass85-launcher-check.txt`, JSON `logs\pass85-launcher-check.json`.
- `scripts\phase2_vault_check.py`: PASS (14/14; log `logs\pass85-vault-check.txt`).
- `node --check website\app.js`: pass (exit 0; `website\app.js` is the only site script file). `python -B -m py_compile` on `scripts\diagnostic_bench.py`, `scripts\benchmark_service.py`, `scripts\finetune_bench_test.py` and `scripts\phase9_service_guard_test.py`: pass.
- Run note: one early background run of the bench test was interrupted by the shell timeout and left a temp `website_service.py` child (`tmp\_finetune_bench_test_9492`); this pass stopped that child and removed only that temp folder. The clean rerun finished with 361/361.

## Commits and concurrent work

- `09f216f` Pass 85: S6 sub-agent delegation registry, generators, call-graph scorer and runner wiring (`scripts\diagnostic_bench.py`, `scripts\benchmark_service.py`).
- `f619de1` Pass 85: diagnostic card H S6 sub-agent notes (`website\index.html`).
- `ac398b1` Pass 85: S6 sub-agent fake-run and guard tests (`scripts\finetune_bench_test.py`, `scripts\phase9_service_guard_test.py`).
- Docs (this commit): root `README.md`, vault note `vault\60 Website\Fine-tuner and Benchmarks.md`, `GamePlan\README.md` and this report.
- A concurrent read-only chat's files (`GamePlan\74b-diagnostic-benchmark-design.md`, `GamePlan\78-outsider-audit-of-fine-tuner-honesty.md`) were left untracked and untouched. No S1 to S5 item, count or score was touched. Nothing was pushed and no live config was restarted.

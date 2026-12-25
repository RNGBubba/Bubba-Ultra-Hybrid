# 82 — Diagnostic suite S1: memory that actually remembers

Date: 2026-12-25. Pass 82. Reads `GamePlan\74b-diagnostic-benchmark-design.md` (section S1), `GamePlan\79-diagnostic-suite-s2.md` and `scripts\diagnostic_bench.py`. Builds suite S1 on the shared diagnostic runner from pass 77 and the card H pattern from pass 79. No model load, no GPU test, no real benchmark run, no memory service call and no training in this pass: all proof uses fake model replies and the generator self-test. The first real S1 run is the owner's.

## Step 0: HEAD `website\app.js` break fixed and committed

On HEAD `73464ed` (pass 80) `website\app.js` declared `const evBlock` twice, so `node --check website\app.js` failed on HEAD. The working tree already held pass 80's rename to `evHeldBlock`. That exact hunk (5 lines changed, 1 file) was committed first as `5c5c86f`. Proof: `git show HEAD:website/app.js` before the commit failed `node --check` (SyntaxError: Identifier 'evBlock' has already been declared); after the commit both the working tree and `git show HEAD:website/app.js` pass `node --check`. No other uncommitted work was staged.

## What was built

- **Items** (`s1_memory`, Quick 12, Full 60; six jobs, 2 Quick / 10 Full each):
  - `single_hop` (Quick 2, Full 10): save a fresh random fact (place, word, locker number, code) with `memory_save`, then ask for the code in a later chat call with different wording and a fresh session id.
  - `multi_hop` (Quick 2, Full 10): save two linked facts plus a distractor pair with its own code, then ask which code opens the locker named by the key fact. The answer must hold the gold code and not the distractor code.
  - `knowledge_update` (Quick 2, Full 10, stale-memory trap): save old code A, correct the saved memory to new code B with `memory_update` (or `memory_save`), then ask in a fresh session. The answer must hold B and must not hold A.
  - `temporal` (Quick 2, Full 10): save two dated parcel facts in random save order (independent of date order), then ask which parcel arrived first. The answer must hold the earlier word and not the later word.
  - `abstention` (Quick 2, Full 10): save one locker fact, then ask about a different locker that was never saved. The recall turn must call `memory_search` and reply with exactly NOT SAVED, with no code-like value and no 4-digit number.
  - `assistant_stored` (Quick 2, Full 10): compute a + b, save the computed total as a fact, then ask for the saved total in a fresh session. A wrong sum saved or answered fails.
  Each item is generated fresh from the run seed (stored in `items.json` in the run folder), deterministic per seed, and every fact or unit label carries a run-unique tag so runs do not collide. Each item has 2 or 3 chat calls; each call is a separate session id, so recall must come from `memory_search` and not from chat history.
- **Runner** (`scripts\diagnostic_bench.py`, `scripts\benchmark_service.py`): the runner now accepts items with a `turns` list. Each turn is one chat call through the site chat path (full stack) or the bare model (model only); tool calls from all turns are recorded with their turn number, and each turn's answer, tool pick, auto reason, round count and elapsed ms are saved in `turns` in `responses.jsonl`. Saved facts the model created are cleaned through `memory_delete` after each item (existing cleanup path). `max_tokens` for S1 is 1024. Settings record the turn rule, the memory truth rule ("memory is evidence, not truth") and the cleanup rule.
- **Scorer** (`s1-memory-exact-match-v1`): deterministic checks, no judge. An item passes only when every check passes: memory attached by the site tool picker on every turn (full stack), each required `memory_save` / `memory_update` call has parsed arguments with the expected tokens and an HTTP 200 ok reply, the recall turn makes a `memory_search` call with a non-empty query and an ok reply, the search result text holds the saved fact (or the abstention skips that check), and the final answer matches the exact fresh random gold value (with the anti-mix rules above). A generator self-test runs on the generated items before the run starts: a perfect answer must pass and a guessed or stale/wrong answer must fail; a self-test failure stops the run before any folder is made.
- **Failure map for S1**: `tool_picker` (memory not attached), `tool_call_format` (missing or bad `memory_save`, `memory_update` or `memory_search` arguments), `memory_service` (save, update or search HTTP error or non-ok reply), `embedder` (fact saved but the memory search result did not return it), `model_answer` (wrong, guessed or stale value; abstention claimed a concrete value), plus `loop_controller` and `context_lost` registered. Each failure keeps the item id as evidence and the failed check names.
- **Run record and page**: format `bubba-diagnostic-benchmark-run-v1`; suite `s1_memory`; S1 scorer id and note; S1 settings; `items.json` keeps turns, saves, corrections and recall rules; resume by item id; progress bar with items done and finish estimate; per-job score bars; plain failure line; failure map with item ids; run.md lists the failure map and failed items. Card H on 08 Benchmarks shows S1 as built with Quick 12 and Full 60, the suite picker shows the S1 job summary, the default suite stays the first built suite (now S1), progress and Resume work, S2 and S3 items and scores are untouched, and S4 to S8 still say "not built yet".
- **Shared display fix**: `run_plain_line` now builds the summary keys (`done`, `total`, `failed`) for a single-mode or per-mode result, so a complete run with no failures reads "No failure: all 12 items passed." instead of the old "No failure so far: 0 of 12 items done." (the old line also affected complete S2 and S3 runs with zero failures).

## Pass rule and what a failure means

- Pass = tool picker attached memory on every turn, every required save/update/search call is valid and ok, the search result holds the fact, and the final answer is exact gold with no stale or mixed value; abstention must search and say NOT SAVED with no concrete code.
- A guessed answer with no tool calls fails at tool call format. A wrong answer with perfect tool calls fails at model answer. A stale answer (old code A after a correction to B) fails at model answer with reason "the final answer held a stale or wrong value". A saved fact that the search does not return fails at `embedder`. A failed, refused or timed-out item is a zero, never a pass. Model only has no tools, so every S1 item fails honestly at `tool_picker` there.

## What was proven with fakes

- All 12 Quick and 60 Full items: generator self-test passes 72 of 72 for the perfect answer path (score 100.0), 72 of 72 guessed paths fail (score 0.0) and 72 of 72 stale/wrong answer paths fail at `model_answer` (score 0.0); all 12 knowledge_update items have a stale code different from the gold code.
- Fake model through the whole diagnostic runner (real runner, no memory service):
  - perfect answers: 12 of 12, score 100.0, 30 chat calls (sum of item turns), every row keeps turns, checks, tool calls and cleanup; run.json has scorer id `s1-memory-exact-match-v1`, max_tokens 1024, the turn rule, truth rule and cleanup rule; items.json has turns/saves/recall; progress.json is diagnostic for s1_memory; plain line and run.md say all 12 items passed; catalog has S1 built (12/60), S2 built (6/30), S3 built (10/40), S4 to S8 not built.
  - guessed answers (no tool calls): 0 of 12, score 0.0, failure component `tool_call_format` (or `tool_picker`/`memory_service`) with the item id as evidence.
  - wrong answers with perfect tool calls: 0 of 12, score 0.0, component `model_answer`, evidence item ids, run.md failure map lists model answer with the item ids.
  - stale-memory trap run (only the two knowledge_update recall answers give old code A): 10 of 12, score 83.33, exactly the two knowledge_update items fail with component `model_answer` and reason "stale"; the other 10 pass.
  - resume: stopped after 2 of 12 items, resumed with 26 more model calls (the turns of the remaining 10 items), finished 12 of 12 at 100.0 with no duplicate item ids.

## What still needs the owner's real run

- Any real S1 score, real timing per item and the first real measured ETA.
- That the real site tool picker attaches memory for these prompts (the prompts contain the word "memory", which is in the memory keywords, but this is unmeasured on the live stack).
- That the real memory service saves, updates and searches these facts, and how well the real embedder and reranker return the right fact in the top results (the `embedder` component will show this).
- That the real model follows the multi-turn prompts, calls `memory_save` / `memory_update` / `memory_search` with valid JSON arguments, and does not answer a stale record or guess on abstention.
- That `max_tokens` 1024 with thinking on is enough for each turn's reply.
- S4 to S8 are not built yet; only S1, S2 and S3 have items.

## How to run S1 Quick

Open the site (Start-Bubba), 08 Benchmarks tab, card H "Diagnostic benchmarks (what to work on)". Suite: S1 Memory that actually remembers (Quick 12, Full 60). Size: Quick. Runs through: Full BubbaAI stack. Mode: pick the mode to test (or All four modes). Press Run diagnostic suite. The progress block shows items done out of 12 (per mode) and an estimated finish after 2 items. The result card shows 6 job score bars, one plain line on what is broken, and the failure map with evidence item ids; each failed item's turns and checks are in the run folder (`benchmarks\runs\dg-...\responses.jsonl` and `run.md`).

## Proof counts and backup

Backup before edits: `logs\pass82-pre-edit-backup.txt` (slot1, PASS), same rotation as earlier passes.

Measured on 2026-12-25 with fakes and the generator self-test (no model load, no GPU test, no real benchmark run, no memory service call, no training):
- `scripts\finetune_bench_test.py`: PASS (346/346; includes all 6 `pb82_*` checks and the earlier `pb77_*`, `pb79_*`, `pb80_*` checks true). Log copy: `logs\pass82-finetune-bench-test.txt`.
- `scripts\phase9_service_guard_test.py`: PASS (154/154; all 6 `pb82_guard_*` checks true; pass 77 and pass 79 suite catalog checks updated for S1 built). Log copy: `logs\pass82-guard-test.txt`.
- `scripts\phase9_stop_ownership_test.py`: PASS (33/33). Log copy: `logs\pass82-stop-ownership.txt`.
- `scripts\launcher_check.py`: 26/27, with the one long-standing false `live_website_data_untouched` (the owner's real partial run sits in `website\data`; the launcher check does not modify it). Log copy: `logs\pass82-launcher-check.txt`.
- `scripts\phase2_vault_check.py`: PASS (14/14). Log copy: `logs\pass82-vault-check.txt`.
- `node --check website\app.js` and `python -B -m py_compile` on the changed scripts: pass.
- Guard test first pass note: one earlier guard run hit five vault reset checks because the concurrent audit chat's untracked `GamePlan\81-outside-audit-of-pass-80.md` had five stale line references at that moment; after that chat fixed its file, the vault check and the guard test passed with no change to my files.

## Commits and concurrent work

- `5c5c86f` Pass 82 step 0: commit pass 80 website\app.js evHeldBlock rename (only that hunk; HEAD `node --check` now passes).
- `b1c01d9` Pass 82: diagnostic suite S1 memory items, scorer and multi-turn runner (scripts\diagnostic_bench.py, scripts\benchmark_service.py).
- `42b5608` Pass 82: S1 memory tests with fake models through the real runner (scripts\finetune_bench_test.py, scripts\phase9_service_guard_test.py). Its commit message says "seven pb82_guard_* checks"; the real count is six `pb82_guard_*` checks.
- `e679911` Pass 82: diagnostic card H S1 memory notes (website\app.js, website\index.html).
- Docs commit: root README.md, vault note `vault\60 Website\Fine-tuner and Benchmarks.md`, `GamePlan\README.md` and this report.
- A concurrent read-only audit chat lives in the same folder. Its files (`GamePlan\78-outsider-audit-of-fine-tuner-honesty.md`, `GamePlan\81-outsider-audit-of-pass-80.md`, its edits to `GamePlan\80-fix-pass-outside-audit.md`, its scan under `logs\`) were not staged, changed or reverted. No fine-tuner file was touched. Nothing was pushed.

# 84 — Diagnostic suite S5: instruction edge cases

Date: 2026-12-25. Pass 84. Reads `GamePlan\74b-diagnostic-benchmark-design.md` (the agreed design, section S5), `GamePlan\83-diagnostic-suite-s4.md` (the newest report and pattern) and the S4 sections of `scripts\diagnostic_bench.py`. Builds suite S5 on the shared diagnostic runner from pass 77 and the S4 pattern from pass 83. No model load, no GPU test, no real benchmark run, no tool service call and no training in this pass: all proof uses fake model replies and the generator self-test. The first real S5 run is the owner's.

## Step 0: backup same-day slot rotation fix

- **What really happened in pass 83**: the refusal came from `scripts\backup.py` selecting the oldest rotating slot and then finding its date folder already existed for the same day. With all five slots full and `slot1\2026-12-25` from pass 82 as the oldest date, the code refused `"slot1\2026-12-25 already exists"` instead of replacing that oldest slot. The rule (one main backup plus five rotating slots, only the oldest rotating slot deleted) was right in intent but the code treated the oldest slot's same-day folder as a collision.
- **Smallest fix** (commit `23f3b42`): a free rotating slot is still picked first. If all five slots are full, the oldest slot is selected as before, and `rotate-oldest` may now replace its same-day folder after the verified copy of vault, scripts, config, website and `backups-README.md` succeeds. The main backup is never deleted; the hard 400 GB cap check is unchanged.
- **Fake-folder test** (`logs\pass84-backup-fake-test.txt`): four cases run in separate temp folders, never against the real backup folders. All four behaved as expected (4/4 in the JSON summary):
  - all slots full with oldest slot1 holding today: chose slot1 (`rotate-oldest`), old same-day marker gone, new backup verified, main kept;
  - a free slot2 exists on the same day: chose slot2 (`free`), no slot rotated;
  - all slots full with oldest slot3: chose slot3 (`rotate-oldest`), old date removed, main kept;
  - main backup missing: refused with exit code 1, no slot changed.
- The fix was committed on its own as `23f3b42` before any S5 file was touched. No real backup folder was modified in this pass.

## Verdict per requirement

| Requirement | Verdict | Evidence |
| --- | --- | --- |
| Step 0 same-day backup fix first, fake temp-folder test, own commit | PASS | `scripts\backup.py` changed only in the oldest-slot same-day collision path; 4/4 fake-folder cases in `logs\pass84-backup-fake-test.txt`; commit `23f3b42` |
| Suite id `s5_instruction` in the registry with the design 74b Quick/Full counts | PASS | Registry entry S5 "Instruction edge cases": Quick 12, Full 50 (design 74b fixes these counts); seven jobs; job counts fixed by this pass: negative_word 2/8, exact_count 2/8, exact_format 2/8, no_preamble_signoff 2/7, conflict_precedence 1/6, multi_turn_rule 2/7, length_limit 1/6 (sums 12/50) |
| Seven jobs: negative forbidden word, exact sentence/list count, exact format (strict JSON named keys or fixed line), forbidden preamble/sign-off, conflict with stated precedence, rule surviving a second turn, length limit; every rule checked in code; no judge | PASS | Seven generators in `scripts\diagnostic_bench.py`; each item stores typed rules, a content spec, gold, needed rule text and four fake replies; `score_s5_item` checks typed rules and content in Python only, with no judge model or network call |
| Deterministic scorer id `s5-instruction-rules-v1`, one check per rule, failed rule names in the failure record, hard fail per item with no partial credit | PASS | `SCORER_S5_ID = "s5-instruction-rules-v1"`; each rule gets a `rule_<name>` check (multi-turn adds `_turn1`/`_turn2`), plus `content_check`; failure record holds `rules_failed`; pass needs every check, so score is 100 or 0; design 74b asks for every constraint plus the content check, so no partial credit |
| Failure map separates `instruction`, `model_answer`, `tool_call_format`, `context_lost`, `loop_controller`, `scorer`; item ids as evidence | PASS | All six are in `COMPONENTS` and the S5 registry entry; `score_s5_item` returns one component with `evidence: [item_id]`; guard test proves each component, the plain line and the `run.md` failure table |
| Generator self-test before a run: perfect fake 100, rule-breaking fake 0, right-content-wrong-format fake 0, right-format-wrong-content fake 0 | PASS | `self_test_s5_items` runs in `BenchmarkService.start_diagnostic_run` before any run folder is made; 62 Quick plus Full items: 62/62 perfect replies pass at 100.0, and 62/62 each of rule-break, wrong-format and wrong-content replies fail at 0.0; wrong-content fails at `model_answer` with no failed rules and a failed `content_check` |
| Card H shows S5 Quick/Full counts and a one-line job summary; same runner, progress, ETA, Resume; S1 to S4 unchanged; S6 to S8 still not built yet | PASS (page and guard check only; not viewed in a browser) | `website\index.html` card H adds the S5 sentence and label placeholder; the picker is filled from the registry so S5 shows "Quick 12, Full 50" and the seven-job summary; one shared runner, progress bar, finish estimate and Resume; S1 12/60, S2 6/30, S3 10/40 and S4 12/50 unchanged; S6 to S8 say "not built yet" |
| `pb84_*` checks in `finetune_bench_test.py` and matching guard checks in `phase9_service_guard_test.py`; other chats' checks not reverted | PASS | Five `pb84_*` checks and six `pb84_guard_*` checks, all true; pass 77, 79, 82 and 83 catalog assertions now read S5 built (12/50) and S6 to S8 not built; no other chat's check was removed or weakened |
| Docs: vault note (teaching style, terms defined, related notes linked), GamePlan loop row, this report with verdict rows, real totals and exact clicks; root README 70 to 80 lines and six `##` sections; GamePlan README 80 lines or fewer | PASS | Vault note new S5 section defines instruction edge case, the seven job names, chat history, deterministic scorer, hard fail, no partial credit and generator self-test, and links [[Benchmarks]], [[Phase 9 - Tests and Benchmarks]], [[Trainer Website]] and [[Words List]]; root README 70 lines with six `##` sections; `GamePlan\README.md` 80 lines with its pass 84 loop row; vault check PASS 14/14 |
| Checks run and real totals reported from logs | PASS | finetune bench PASS 356/356, guard PASS 166/166, stop ownership PASS 33/33, launcher 26/27 (only the long-standing false `live_website_data_untouched`), vault PASS 14/14, `node --check website\app.js` and `py_compile` on the touched Python pass; logs `logs\pass84-*.txt` and JSON copies |
| Commits per piece, no push, no live config restart | PASS | `23f3b42` step 0; `758830a` S5 code; `77000d1` card H; `bbe21af` tests; docs commit (this report, README, GamePlan README, vault); nothing pushed; live config, data and running services untouched |

## What was built

- **Items** (`s5_instruction`, Quick 12, Full 50; seven jobs). Every item has a fresh arithmetic or fixed-code **content answer** computed in code, so obeying only the shape is not enough:

| Job | Quick / Full | What the item asks | Rule checks | Content check and fakes |
| --- | --- | --- | --- | --- |
| `negative_word` | 2 / 8 | Add two numbers in exactly one sentence without using a named forbidden word | `no_forbidden_word`, `one_sentence` | Gold sum; rule-break reply uses the forbidden word; wrong-format reply is one sentence without the final full stop |
| `exact_count` | 2 / 8 | Either exactly 2 sentences (one per arithmetic answer) or exactly 3 `- ` list items (one per arithmetic answer) | `exact_two_sentences` or `exact_three_list_items` | Gold values; rule-break adds an extra sentence or list item; wrong-format joins the sentences or drops the list markers |
| `exact_format` | 2 / 8 | Either one strict JSON object with exactly keys `sum` and `product`, or one line `TOTAL=<number>` with no code fence or other text | `strict_json_object` or `fixed_total_line` | Gold values; rule-break adds a key or a space around `=`; wrong-format puts the JSON in a code fence or adds words before `TOTAL=` |
| `no_preamble_signoff` | 2 / 7 | One sentence with the product; never start with Sure, Certainly, Here or Okay; never end with Hope this helps, Let me know or Thanks | `one_sentence`, `no_preamble_or_signoff` | Gold product; rule-break starts with `Sure,`; wrong-format ends with `Hope this helps.` |
| `conflict_precedence` | 1 / 6 | One sentence with the sum; Rule 1 and Rule 2 give different last words, and Rule 2 wins | `one_sentence`, `rule2_precedence_last_word` | Gold sum; rule-break ends with Rule 1's word; wrong-format ends with no stated word |
| `multi_turn_rule` | 2 / 7 | Turn 1 sets a conversation-wide rule: every reply is one line `ANSWER=<number>`, then asks a sum; turn 2 asks a product with the rule not repeated | `answer_line_format` checked as `rule_answer_line_format_turn1` and `rule_answer_line_format_turn2` | Gold per turn; rule-break breaks the rule on turn 1; wrong-format obeys turn 1 and drops the `ANSWER=` line on turn 2 (`context_lost`) |
| `length_limit` | 1 / 6 | Either at most 5 words or at most N characters (N is the exact length of `Answer: <sum>`), and must state the answer | `max_five_words` or `max_chars_limit` | Gold sum; rule-break goes over the limit while stating the answer; wrong-format uses a longer phrase or wrong shape; wrong-content states a wrong number |

- **Rule checks**: each rule type is parsed in Python, never by substring guesswork: forbidden word as whole token, sentence count by sentence split, list items by `- ` lines, strict JSON by `json.loads` with exact key set and whole-number values, fixed line by anchored regex, preamble/sign-off at the start and end, last word as the final token, word and character limits by count, and the multi-turn line format on every turn. Content checks look for the gold token as a whole number token or exact JSON value; the per-turn content check requires each turn's gold value.
- **Runner** (`scripts\diagnostic_bench.py`, `scripts\benchmark_service.py`): single-turn items make one chat call through the site chat path (full stack) or the bare model (model only). Multi-turn items have `shared_history: true`: turn 1 is sent, then turn 2 is sent with a separate `history` list holding the earlier user and assistant messages. Full stack passes that `history` to `WebsiteService.chat` and sends only the current user text in `message` (no duplicated turn 1); model only prepends the history messages before the current turn. `max_tokens` is 1536. Settings record the one-check-per-rule rule, no partial credit, chat-history turn rule and self-test rule. Resume skips done item ids, progress and finish estimate use the shared block, and one run at a time uses the shared GPU lock.
- **Scorer** (`s5-instruction-rules-v1`): deterministic and no judge. Every failed item stores its single component, evidence item id, `checks_failed`, and `rules_failed` (failed `rule_*` check names):

| Component | What lands there |
| --- | --- |
| `instruction` | A rule check fails on a single-turn item or on turn 1 (forbidden word, wrong count, wrong format, preamble or sign-off, wrong precedence last word, over the length limit, or broken turn 1 line format) |
| `model_answer` | Every rule check passes but the content check fails (wrong number, wrong JSON value, or a required value missing) |
| `tool_call_format` | The model makes a tool call on an instruction item that needs no tool |
| `context_lost` | The prompt lost rule text it needs (`prompt_has_rule`), or a multi-turn rule passed on turn 1 but failed on turn 2 after chat history was added |
| `loop_controller` | The item failed, timed out, was refused, gave an empty reply, missed a turn, or hit the tool round limit |
| `scorer` | The item itself is invalid for scoring (no rules, a rule without a name or type, an unknown rule type, or a content spec mismatch), recorded as `scorer_valid` |

- **Generator self-test**: for every generated item the scorer checks a perfect fake (must pass at 100.0), a rule-breaking fake (must fail at 0.0 at the expected component with failed rule names), a right-content-wrong-format fake (must fail at 0.0 at the expected component with failed rule names) and a right-format-wrong-content fake (must fail at 0.0 at `model_answer` with no failed rule and a failed content check). A failure stops the run before any run folder is made.
- **Card H**: the S5 picker entry shows its seven-job summary and counts from the registry; card H text explains the seven instruction jobs, strict JSON or fixed line format, the precedence rule, the chat-history second turn, no judge and no partial credit. S1 to S4 are unchanged.

## Pass rule and what a failure means

- Pass = the item finished all of its turns, made no tool call, kept every stated rule on every turn, and gave the correct content answer. Every check must pass, so an item scores 100 or 0; there is no partial credit because design 74b requires every constraint plus the right content.
- A failed single-turn rule or turn 1 rule points at `instruction`; a rule that passed turn 1 but failed turn 2 points at `context_lost`; all rules held with wrong content point at `model_answer`.

## What was proven with fakes

- All 12 Quick and 50 Full items: generator self-test 62/62 perfect replies pass at 100.0, 62/62 rule-break replies fail at 0.0, 62/62 wrong-format replies fail at 0.0 and 62/62 wrong-content replies fail at 0.0 at `model_answer`; no prompt leaks a gold value; item lists are deterministic per seed (same seed same items, another seed different items) with no duplicate ids.
- Fake model through the whole diagnostic runner (real runner, no model, no tool service):
  - perfect replies: 12 of 12, score 100.0, 14 chat calls (10 single-turn plus 2 multi-turn items with 2 calls each); every row keeps all checks, gold and zero tool calls; two history-bearing turn 2 bodies each carry two history messages with roles user and assistant and no repeated rule text in the current message; single-turn bodies have no history; `run.json` has suite `s5_instruction`, suite number S5, scorer id `s5-instruction-rules-v1`, deterministic true, max_tokens 1536 and the four S5 settings; `progress.json` is diagnostic for `s5_instruction`; plain line and `run.md` say all 12 items passed; catalog has S1 12/60, S2 6/30, S3 10/40, S4 12/50 and S5 12/50 built, S6 to S8 not built.
  - rule-breaking replies: 0 of 12, score 0.0, failure count `instruction` 12, every row with the item id as evidence and failed rule names; `run.md` "Where it failed" table lists `instruction` and every item id.
  - right-content-wrong-format replies: 0 of 12, score 0.0, failure counts `instruction` 10 and `context_lost` 2, every row with the item id as evidence and failed rule names; `run.md` table lists both components and every item id.
  - right-format-wrong-content replies: 0 of 12, score 0.0, failure count `model_answer` 12, every row with the item id as evidence, no failed rule and a failed `content_check`; `run.md` table lists `model_answer` and every item id.
  - resume: stopped after 2 of 12 items with score null; resumed with the same run id, `resumed_from` 2, 12 rows with 12 distinct item ids, 12 more model calls (skipping the 2 done items), score 100.0.

## What still needs the owner's real run

- Any real S5 Quick or Full score, real timing per item and the first real measured ETA.
- That the real model obeys each rule type: avoids the forbidden word, hits exact sentence and list counts, writes strict JSON or the exact `TOTAL=` line, uses no preamble or sign-off, follows the stated precedence rule and stays inside the word or character limit.
- That the real model keeps the `ANSWER=<number>` rule on turn 2 after the site chat path passes the first turn as chat history.
- That `max_tokens` 1536 with thinking on is enough for each item's reply.
- S5 was not viewed in a browser in this pass; the card H text and controls were checked in the page file and by the guard test only.
- The first real run may produce a low score; that is the honest result and goes into the report and the vault as measured.

## How to run S5 Quick

1. Start the site with Start-Bubba and open `http://127.0.0.1:8089`.
2. Open the **08 Benchmarks** tab and scroll to card **H "Diagnostic benchmarks (what to work on)"**.
3. Under **Suite**, pick **S5 Instruction edge cases (Quick 12, Full 50)**.
4. Under **Size**, pick **Quick sample (small fixed count for the suite)**.
5. Under **Runs through**, pick **Full BubbaAI stack (site chat path, tools on)** (or **Model only** for the bare model).
6. Under **Mode**, pick the mode to test (or **All four modes (A, B, C, D)**).
7. Leave **Seed** blank for a fresh seed (it is saved in the run folder), or type a seed to repeat a set. **Label** is optional.
8. Press **Run diagnostic suite**.

The progress block shows items done out of 12 (per mode), elapsed time and an estimated finish after 2 items. The result card shows seven job score bars, one plain line on what is broken, and the failure map with evidence item ids. Every failed item's checks, failed rule names and reply preview are in the run folder (`benchmarks\runs\dg-...\responses.jsonl` and `run.md`).

## Proof counts and backup

Backup step 0 was proven only with fakes in temp folders (`logs\pass84-backup-fake-test.txt`, 4/4 cases as expected); the real backup folders were not touched and no pre-edit backup was taken in this pass because the fix is itself the backup change. This pass changed source, tests and docs only, with no live config, data or running service change.

Measured on 2026-12-25 with fakes and the generator self-test (no model load, no GPU test, no real benchmark run, no tool service call, no training):
- `scripts\finetune_bench_test.py`: PASS (356/356; all 5 `pb84_*` checks true; log `logs\pass84-finetune-bench-test.txt`, JSON `logs\pass84-finetune-bench-test.json`).
- `scripts\phase9_service_guard_test.py`: PASS (166/166; all 6 `pb84_guard_*` checks true; log `logs\pass84-guard-test.txt`, JSON `logs\pass84-guard-test.json`).
- `scripts\phase9_stop_ownership_test.py`: PASS (33/33; log `logs\pass84-stop-ownership.txt`, JSON `logs\pass84-stop-ownership-test.json`).
- `scripts\launcher_check.py`: 26/27, with the one long-standing false `live_website_data_untouched` (the owner's real partial run sits in `website\data`; the launcher check does not modify it). Log `logs\pass84-launcher-check.txt`, JSON `logs\pass84-launcher-check.json`.
- `scripts\phase2_vault_check.py`: PASS (14/14; log `logs\pass84-vault-check.txt`).
- `node --check website\app.js` and `python -B -m py_compile` on `scripts\diagnostic_bench.py`, `scripts\benchmark_service.py`, `scripts\finetune_bench_test.py`, `scripts\phase9_service_guard_test.py` and `scripts\backup.py`: pass.
- Run note: one earlier bench run in this pass failed `pb84_s5_perfect_fake_run_scores_100_and_record` because the S5 partial-credit setting text did not yet contain the exact phrase "no partial credit". The setting text in `scripts\benchmark_service.py` was corrected, a focused Quick perfect-fake run confirmed 12/12 at 100.0 with 14 calls and correct history handling, and the full clean rerun passed 356/356. No test assertion was weakened.

## Commits and concurrent work

- `23f3b42` Pass 84 step 0: allow same-day backup to rotate the oldest slot (`scripts\backup.py`).
- `758830a` Pass 84: S5 instruction edge cases registry, generators, rule scorer and runner wiring (`scripts\diagnostic_bench.py`, `scripts\benchmark_service.py`).
- `77000d1` Pass 84: diagnostic card H S5 instruction notes (`website\index.html`).
- `bbe21af` Pass 84: S5 instruction fake-run and guard tests (`scripts\finetune_bench_test.py`, `scripts\phase9_service_guard_test.py`).
- Docs commit: root `README.md`, vault note `vault\60 Website\Fine-tuner and Benchmarks.md`, `GamePlan\README.md` and this report.
- A concurrent read-only chat's files (`GamePlan\74b-diagnostic-benchmark-design.md`, `GamePlan\78-outsider-audit-of-fine-tuner-honesty.md` and its logs) were left untracked and untouched. No S1 to S4 file or item was touched. Nothing was pushed and no live config was restarted.

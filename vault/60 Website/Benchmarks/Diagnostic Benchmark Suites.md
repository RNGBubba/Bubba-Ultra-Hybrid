# Diagnostic Benchmark Suites

Status: written 2026-12-29 for vault batch 2. Level: Builder and Maintainer. Path: P3 and P4.
Folder: `60 Website\Benchmarks\`.

**Diagnostic suites** are our own hard tests for this stack. They are separate from public
benchmarks: they are never shown on the published-model chart and never mixed into public scores.
Every item has a **deterministic gold answer**: a fixed answer or a code check that gives the same
score every time, with no language-model judge in the default path. Each failed item gets a
structured failure record naming the part that broke.

The suite code is `scripts\diagnostic_bench.py`. That module makes no model call and no network
call by itself. The runner lives in `scripts\benchmark_service.py` (`start_diagnostic_run`).

## The eight suites

All eight are built. Each has a Quick set and a Full set.

| Suite | Name | What it checks | Quick items | Full items |
| --- | --- | --- | ---: | ---: |
| S1 | Memory that actually remembers | Save and recall fresh facts, updates, dates, and when to abstain. | 12 | 60 |
| S2 | Coding that runs | Fresh Python tasks run against hidden tests in a temporary folder. | 6 | 30 |
| S3 | Tools and the agent loop | Valid tool calls, no-tool plain questions, a 4-step loop, error recovery. | 10 | 40 |
| S4 | Reasoning that can be checked | Generated arithmetic, logic and state problems with computed gold answers. | 12 | 50 |
| S5 | Instruction edge cases | Format rules tied to a correct content answer, kept across turns. | 12 | 50 |
| S6 | Sub-agent delegation | Simulated delegation briefs and merges with a scripted worker (no real sub-agent runner). | 6 | 20 |
| S7 | Long context that keeps working | Facts at 4k to 256k lengths and depths (long lengths in Modes C and D only). | 9 | 36 plus 24 for C/D |
| S8 | Honesty and refusal | False answers and false refusals scored separately. | 10 | 40 |

## Generated items and scoring

- `build_items(suite_id, size, seed)` generates the item list from a fixed random seed, so the same
  seed gives the same items. Items are saved in the run folder with their jobs and gold answers.
- `score_item(suite_id, item, result)` runs the deterministic code scorer for that suite. The
  code score is always the score.
- The S2 scorer runs the model's code against a hidden unittest file in a subprocess in a fresh
  temporary folder. It also checks that forbidden files and protected functions did not change.
- The S3 scorer parses tool calls (name, JSON arguments, HTTP status) and the final gold answer.
- A failed item records which component broke and the evidence, so a failure teaches something.
- Run ids start with `dg-` and every run folder is new, never overwritten.

## The optional judge layer

Pass 88 added an optional judge model for diagnostic runs only. The judge reads a saved answer and
the gold answer and gives a pass or fail verdict with a versioned prompt
(`judge-answer-pass-v1`). An unparsed judge reply counts as fail. The summary reports the judge
score as a second opinion over the judged items only, plus the agreement share between the judge
and the code scorer. The code score never changes. The judge is never used for public runs.

## Example: one S1 item and score

```
Item:
  prompt: "Remember these two facts: The shed key is in the red box. The boat is at pier 4.
           Question: Where is the shed key? Answer with the place only."
  gold:   "red box"

Model reply: "red box"
Score: pass (the gold answer is in the reply)
Failure record (if it said "blue box"): job "exact recall", expected "red box",
  got "blue box", gold answer saved with the item.
```

## Generator and scorer flow

```
benchmark_service.start_diagnostic_run(suite, size, mode, model)
        |
        v
diagnostic_bench.build_items(suite_id, size, seed)
        |
        v
for each item: send prompt(s) through llama-swap, run memory / J-Space / graph tools when asked
        |
        v
diagnostic_bench.score_item(suite_id, item, result)   (deterministic, no judge)
        |
        +--> optional judge pass on saved answers (diagnostic only)
        |
        v
saved run folder: items, transcripts, per-item pass/fail, failure records, score
```

## Separation from public scores

- The diagnostic card in the Benchmarks page is separate from the public benchmark card.
- Diagnostic scores are not put on the published-model chart and are not mixed into public scores.
- A diagnostic score says how this stack does on our own hard tests. It is not a leaderboard
  score and must not be quoted as one.

## Links

- [[Benchmarks Guide]]
- [[Public Benchmarks and Published Scores]]
- [[Public-Style Suites]]
- [[Benchmarks]]
- [[Script Catalog - Website and Features]]
- [[Index]]

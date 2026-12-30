# Benchmark Judge and Honesty Rules

Status: written 2026-12-30 for vault batch 3. Level: Builder and Maintainer. Path: P3 and P4.
Folder: `60 Website\Benchmarks\`.

A **judge** is an optional second language model that reads a saved answer and a **gold answer** (the fixed right answer) and gives a pass or fail verdict. A **code scorer** is a fixed program that checks an answer with rules or code. In this project the code scorer decides the score. The judge is a second opinion for diagnostic runs only. The honesty rules stop a weak number or a base-model number from looking like a Bubba result.

## The judge is off by default and diagnostic only

`scripts/benchmark_service.py` carries one optional judge layer, built in pass 88. The default is off. Public benchmark runs always show the judge as off with the label `W/O Judge` and the status `off` (`PUBLIC_JUDGE_OFF`). The route `POST /api/benchmarks/diagnostic/judge` runs the judge pass on a stored finished diagnostic run only.

The judge settings accept two methods:

- `local_model`: a model id from the llama-swap list on this PC. llama-swap is the local model switcher on port 8080.
- `endpoint`: a chat-completions compatible base URL plus a model name. That means a server that answers in the same request shape as a chat model API.

`_diag_judge_config` checks the settings before anything runs. A missing method, a missing local model or a missing endpoint name returns a plain sentence and makes no run record. The local model is checked against the live llama-swap list.

## The judge prompt and its limits

`scripts/diagnostic_bench.py` holds the judge code:

| Constant or function | Meaning |
| --- | --- |
| `JUDGE_LAYER_VERSION = "pb88-1"` | Version tag of the judge layer. |
| `JUDGE_PROMPT_VERSION = "judge-answer-pass-v1"` | Version tag saved with every judged run. |
| `JUDGE_TEMPERATURE = 0` | The judge model runs with no random sampling. |
| `JUDGE_PROMPT_CLIP_CHARS = 4000` | Long item prompts are clipped to head and tail so a small local judge can read them. |
| `JUDGE_OUTPUT_TOKENS = 256` | Output cap for one judge reply. |
| `judge_prompt(item, answer)` | Builds the versioned messages from the saved item and saved answer only. The gold answer is always given in full. |
| `parse_judge_reply(text)` | Reads one reply into pass or fail. An unparsed reply counts as fail. |
| `build_judge_mode_summary(...)` | Summarises the judge pass from saved rows and verdicts only. |

The summary keeps the code score unchanged. It reports the judge score over judged items only, the **agreement share** (the share of judged items where the judge verdict and the code pass or fail match), the skipped items with their reasons, and a gap line when the two scores differ by `JUDGE_GAP_POINTS_DEFAULT` (10.0) points or more. The plain rule line is "The code score is the score. The judge is a second opinion."

## Honesty rules

1. A **published score** is a number the model maker printed on its model card. It is stored as the exact printed text. It is never shown as a Bubba result.
2. A missing published score stays blank and is listed as "not published". It is never shown as zero.
3. A **dry run** is marked `dry_run: true` and is never a measurement. It shows sample scores only to prove the flow.
4. No completed public benchmark score for Bubba 4B exists at the 2026-12-29 release audit. Only stopped or partial public runs exist. Do not claim a full public score.
5. Base-model card values are the makers' measurements of the base model, not of Bubba 4B.
6. Diagnostic suites and public benchmarks stay separate. A diagnostic score is never put on the published-model chart and never mixed into public scores.
7. The judge never changes a public score. It is never used for public runs.
8. Fine-tune data goes through the **leak check** in `scripts/trainer_data.py`: it refuses training rows that copy public benchmark questions or answers. See [[Fine-tune Data Guard and Leak Check]].

## Worked example: scorer against judge

Suppose a finished diagnostic item asked for the capital city of France and the saved answer is "Paris is the capital of France.".

| Layer | Who checks | Verdict | Effect on score |
| --- | --- | --- | --- |
| Code scorer | `score_item()` exact or keyword rule | pass | This is the score. |
| Judge (optional) | `judge_prompt` with `judge-answer-pass-v1` | pass | Second opinion only. |
| Agreement | `build_judge_mode_summary` compares both | match | Agreement share goes up. |

If the judge says fail while the code scorer says pass, the code score stays the same. The record adds a gap callout and names the difference in points.

## Flow

```
saved diagnostic answer + gold answer
        |
        +--> code scorer (always) ---------> code score (the score)
        |
        +--> optional judge (diagnostic only)
                 |  judge-answer-pass-v1, temp 0
                 v
             pass / fail verdict (unparsed = fail)
                 |
                 v
   summary: judge score over judged items, agreement share,
            skipped items, gap callout at 10 points or more
        |
        v
saved run record: code score unchanged, judge block labelled
```

## Links

- Hub: [[Benchmarks Guide]]
- Siblings: [[Benchmark Run Controls and Resume]], [[Benchmark Data, Runs and Gates]], [[Diagnostic Benchmark Suites]], [[Public Benchmarks and Published Scores]], [[Public-Style Suites]]
- Related: [[Benchmarks]], [[Fine-tuner and Benchmarks]], [[Fine-tune Data Guard and Leak Check]], [[Words - Training, Benchmarks, Safety and Release]], [[Index]]

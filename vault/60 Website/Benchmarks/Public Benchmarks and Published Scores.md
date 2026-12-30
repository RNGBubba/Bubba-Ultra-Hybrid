# Public Benchmarks and Published Scores

Status: written 2026-12-29 for vault batch 2. Level: User and Builder. Path: P2 and P3.
Folder: `60 Website\Benchmarks\`.

A **public benchmark** is a test made by another group, with a fixed dataset and a published
scoring method. A **published score** is a number the model maker printed on its model card.
BubbaAI keeps the two separate: the makers' numbers are reference bars, and our own runs are ours
only when a real run finishes and saves a score.

## The 18 benchmarks in the catalogue

`scripts\public_bench.py` holds the catalogue. Seven can run here with official data and an
official scorer:

| Benchmark | Category |
| --- | --- |
| GPQA Diamond | Science questions |
| MMLU-Pro | Knowledge and reasoning |
| MMLU-Redux 2.0 | Knowledge |
| SuperGPQA | Graduate knowledge |
| IFEval | Instruction following |
| HMMT February 2025 | Competition math |
| HMMT November 2025 | Competition math |

Eleven more are listed with their published bars but cannot run at the published setting on this
PC (too much memory, too much time, or a harness this project does not ship): AA-LCR, LongBench v2,
IFBench, MultiChallenge, LiveCodeBench v6, OJBench, BFCL-V4, TAU2-Bench, HLE (no tools),
SWE-bench Verified and Terminal-Bench 2.1. They stay blank, never zero.

## The reference models

The comparison table has these columns: **Bubba 4B (this PC)**, **Qwen3.5-4B (base)**,
**Qwen3.5-9B**, **Qwen3.5-2B**, **Qwen3.5-0.8B**, **Ornith-1.5-9B** and
**Qwen3-4B-2507 (thinking)**. Published values are stored as the exact strings printed on the
model card. A missing value stays blank and is listed as "not published". Nothing is rounded or
estimated.

## Model only vs full stack

The run form offers two configurations:

- **Model only:** the bare model through llama-swap, with no tools, no memory and no extra system
  prompt. This matches how the published numbers were measured and is the fair base line.
- **Full BubbaAI stack:** the whole system, with the website prompts and tools.

Both labels are shown on every chart bar and every saved run, so a full-stack score is never
presented as a model-only score. The page can sweep all four serving modes (A to D) in one run.

## Fetching the official data

The official datasets do not ship. Fetch them once into `benchmarks\data\`:

```
python -B scripts/fetch_public_benchmarks.py
```

Use `--only gpqa_diamond,mmlu_pro` to fetch selected benchmarks. The fetch script is
`scripts\fetch_public_benchmarks.py`. A single run can also use **All benchmarks (one after
another)**, driven by `scripts\public_all_sweep.py`.

## Honesty rules

1. A published score is never shown as a Bubba result. Each bar has a source label.
2. A missing published score is blank, never zero.
3. A dry run is marked `dry_run: true` and is never a measurement.
4. No completed public benchmark score exists for Bubba 4B at the 2026-12-29 release audit. Four
   stopped or partial public runs exist in `benchmarks\runs\`. Do not claim otherwise.
5. The page keeps the honesty note with each run record and each chart. The judge pass is off for
   public runs; the code scorer is the score. Judge and gap callouts are for diagnostic runs only.
6. Base-model card values are the makers' measurements of the base model, not of Bubba 4B.

## Example compare table

Example shape of the comparison view (values are placeholders):

| Benchmark | Model | Config | Bubba 4B score | Published | Source |
| --- | --- | --- | ---: | --- | --- |
| GPQA Diamond | Bubba 4B | model only | not run | | this PC |
| GPQA Diamond | Qwen3.5-4B (base) | model only | | value from maker card | maker card |
| IFEval | Qwen3.5-4B (base) | model only | | value from maker card | maker card |

The real chart draws one row per benchmark with a labelled bar for each model that has a value. It
uses page styles and inline drawing, with no external chart library and no external request.

## Definition to score flow

```
scripts/public_bench.py catalog entry (id, title, category, runnable)
        |
        v
fetch_public_benchmarks.py -> benchmarks\data\<benchmark>\ (official files)
        |
        v
benchmark_service selects items -> sends prompts through llama-swap (model only or full stack)
        |
        v
official code scorer -> score (correct of total, pass@1, or the benchmark's own score)
        |
        v
saved run folder -> compare chart: Bubba bar with source label, published bars separate
```

## Links

- [[Benchmarks Guide]]
- [[Public-Style Suites]]
- [[Diagnostic Benchmark Suites]]
- [[Benchmarks]]
- [[Fine-tuner and Benchmarks]]
- [[Fine-tune Data Guard and Leak Check]]
- [[Index]]

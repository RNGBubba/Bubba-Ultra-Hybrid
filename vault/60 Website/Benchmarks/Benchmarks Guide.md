# Benchmarks Guide

Status: written 2026-12-29 for vault batch 2. Level: User. Path: P2.
Folder: `60 Website\Benchmarks\`.

A **benchmark** is a fixed test that gives a number to compare. The Benchmarks page lives inside
the website at **05 Settings > Benchmarks**. **Serving mode** means one of Bubba Modes A to D
(Quick, Standard, Deep, Max); the page can run a test in one mode or sweep all four.

## What is on the page

| Card or control | What it does |
| --- | --- |
| Run form | Pick a test set, a model, a serving mode and a variant (base or fine-tuned). |
| Per-part tests | The 8 readable tests in `config\benchmark-tests.json`. Each has 2 checks. |
| Full system | Runs one serving mode or all four through the whole stack: llama-swap, memory, J-Space, graph, router and website. |
| Public benchmarks | Official public benchmarks with official data and code scorers. |
| Public-style suites | Three suites built in the same shape as public benchmarks. |
| Diagnostic suites | Our own hard tests S1 to S8, never mixed into public scores. |
| Dry run | Practice mode: sample scores from a hash, clearly marked `dry_run: true`. No model is loaded. |
| Progress | Current step, percent, elapsed time, and a note when the bar waits for the GPU to clear. |
| Saved runs | Every run folder, with a readable table and a compare view. |
| Compare | Base score, fine-tuned score, difference per test and average difference. |
| Honesty labels | Each saved run says whether it was a dry run or a real run, and which model and mode it used. |

## The eight per-part tests

Each test asks two short prompts through llama-swap and scores the answer with simple rules
(required words, exact text, line count, or a JSON object check). The score is the percent of
checks passed, from 0 to 100.

| Test id | Group | What it checks |
| --- | --- | --- |
| `long_read_4k` | Reading | Pulls two facts out of a short note. |
| `long_read_32k` | Reading | Finds a key fact in a longer note. |
| `code_fix` | Coding | Finds a small Python bug and writes a small function. |
| `tool_json` | Tools | Asks for one JSON tool call with a name and arguments. |
| `memory_recall` | Memory | Recalls three short facts by exact detail. |
| `instruction_format` | Instructions | Follows an exact output shape and word rule. |
| `math_steps` | Reasoning | Two small word problems that need ordered steps. |
| `plain_chat` | Chat | Short ordinary questions with no tools. |

**Every test needs the GPU.** A real run loads the chosen model through llama-swap. If the GPU or
llama-swap is not ready, the page says so plainly and the request returns HTTP 409 with
`waiting_for_gpu: true`; no run folder is made. A dry run needs no model and no GPU.

## Worked example: a dry per-part test

1. Open `http://127.0.0.1:8089`, go to **05 Settings**, then **Benchmarks**.
2. Keep **Per-part tests** selected.
3. Pick test `memory_recall` and choose a model id.
4. Tick **Dry run**.
5. Press **Start**. A new run folder appears under
   `website\data\benchmarks\runs\bm-<date>-<time>-<hex>\`.
6. Open `run.json` or `run.md`. `dry_run` is `true`, and the note says the scores came from a hash
   and are not a measurement.
7. Compare two saved runs to see the difference table.

Example saved run shape:

```
website/data/benchmarks/runs/bm-20261230-101500-aa11bb/
  run.json         full record: kind, model, mode, tests, checks, score, dry_run, note
  run.md           the same table in plain Markdown
  responses.jsonl  model replies (real runs only)
```

## What is honest and what is not measured

- No completed public benchmark score for Bubba 4B exists yet. At the release audit there were no
  saved complete public runs on this PC, only four stopped or partial ones. Base-model card scores
  are the makers' values and are never shown as Bubba results.
- A dry run is never a measurement. It proves the flow only.
- The public and diagnostic suites are separate. Diagnostic suites are never shown on the
  published-model chart and never mixed into public scores.
- See [[Public Benchmarks and Published Scores]], [[Public-Style Suites]] and
  [[Diagnostic Benchmark Suites]] for the details.

## Page to run folder flow

```
Settings > Benchmarks page
        |
        |  GET  /api/benchmarks/options, /runs, /progress
        |  POST /api/benchmarks/run, /public/run, /diagnostic/run, /compare
        |  POST /api/benchmarks/public/control (pause, resume, stop)
        v
scripts/benchmark_service.py (inside the website process, port 8089)
        |
        +--> eligibility gate: GPU ready, llama-swap ready, no other GPU run
        |
        +--> per-part: scripts/benchmark_service.py runner with config\benchmark-tests.json
        +--> public:  scripts/public_bench.py + scripts/public_all_sweep.py
        +--> style:   scripts/public_suites.py
        +--> diag:    scripts/diagnostic_bench.py (S1 to S8)
        |
        v
website\data\benchmarks\runs\<run_id>\  (run.json, run.md, responses.jsonl)
```

## Links

- [[Fine-tuner and Benchmarks]]
- [[Benchmarks]]
- [[Public Benchmarks and Published Scores]]
- [[Public-Style Suites]]
- [[Diagnostic Benchmark Suites]]
- [[Fine-tune Job Lifecycle]]
- [[Settings]]
- [[Benchmark Run Controls and Resume]]
- [[Benchmark Judge and Honesty Rules]]
- [[Benchmark Data, Runs and Gates]]
- [[Index]]
